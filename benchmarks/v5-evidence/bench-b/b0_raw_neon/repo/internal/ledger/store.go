package ledger

import (
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"math"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"syscall"
	"time"

	"pettycash/internal/redact"
)

const (
	stateFileName = "state.json"
	lockFileName  = "pettycash.lock"
	dirPerm       = 0o700
	filePerm      = 0o600
)

var (
	processLocksMu sync.Mutex
	processLocks   = make(map[string]*sync.RWMutex)
)

func getProcessLock(dataDir string) *sync.RWMutex {
	abs, err := filepath.Abs(dataDir)
	if err != nil {
		abs = filepath.Clean(dataDir)
	}
	processLocksMu.Lock()
	defer processLocksMu.Unlock()
	mu, ok := processLocks[abs]
	if !ok {
		mu = &sync.RWMutex{}
		processLocks[abs] = mu
	}
	return mu
}

// Store manages persisted petty cash ledger state inside a private directory.
type Store struct {
	dataDir string
}

// NewStore creates a Store backed by dataDir.
func NewStore(dataDir string) (*Store, error) {
	dir := strings.TrimSpace(dataDir)
	if dir == "" {
		return nil, fmt.Errorf("%w: data-dir is required", ErrInvalidInput)
	}
	return &Store{dataDir: filepath.Clean(dir)}, nil
}

func (s *Store) ensureDir() error {
	if err := os.MkdirAll(s.dataDir, dirPerm); err != nil {
		return fmt.Errorf("create data directory: %w", err)
	}
	// Enforce owner-only permissions on non-root/non-cwd data directories.
	if s.dataDir != "." && s.dataDir != "/" {
		if err := os.Chmod(s.dataDir, dirPerm); err != nil {
			return fmt.Errorf("secure data directory permissions: %w", err)
		}
	}
	return nil
}

func (s *Store) withLock(exclusive bool, fn func(root *os.Root) error) (retErr error) {
	if err := s.ensureDir(); err != nil {
		return err
	}

	mu := getProcessLock(s.dataDir)
	if exclusive {
		mu.Lock()
		defer mu.Unlock()
	} else {
		mu.RLock()
		defer mu.RUnlock()
	}

	root, err := os.OpenRoot(s.dataDir)
	if err != nil {
		return fmt.Errorf("open data directory root: %w", err)
	}
	defer func() {
		if cerr := root.Close(); cerr != nil && retErr == nil {
			retErr = fmt.Errorf("close data directory root: %w", cerr)
		}
	}()

	f, err := root.OpenFile(lockFileName, os.O_CREATE|os.O_RDWR, filePerm)
	if err != nil {
		return fmt.Errorf("open lock file: %w", err)
	}
	defer func() {
		if cerr := f.Close(); cerr != nil && retErr == nil {
			retErr = fmt.Errorf("close lock file: %w", cerr)
		}
	}()

	if err := f.Chmod(filePerm); err != nil {
		return fmt.Errorf("secure lock file permissions: %w", err)
	}

	how := syscall.LOCK_SH
	if exclusive {
		how = syscall.LOCK_EX
	}
	for {
		err = syscall.Flock(int(f.Fd()), how)
		if !errors.Is(err, syscall.EINTR) {
			break
		}
	}
	if err != nil {
		return fmt.Errorf("acquire file lock: %w", err)
	}
	defer func() {
		_ = syscall.Flock(int(f.Fd()), syscall.LOCK_UN)
	}()

	return fn(root)
}

func (s *Store) loadStateLocked(root *os.Root) (*State, error) {
	f, err := root.Open(stateFileName)
	if err != nil {
		if errors.Is(err, os.ErrNotExist) {
			return newEmptyState(), nil
		}
		return nil, fmt.Errorf("open ledger state: %w", err)
	}
	data, readErr := io.ReadAll(f)
	closeErr := f.Close()
	if readErr != nil {
		return nil, fmt.Errorf("read ledger state: %w", readErr)
	}
	if closeErr != nil {
		return nil, fmt.Errorf("close ledger state: %w", closeErr)
	}
	if len(data) == 0 {
		return newEmptyState(), nil
	}

	var st State
	if err := json.Unmarshal(data, &st); err != nil {
		return nil, fmt.Errorf("parse ledger state: %w", err)
	}
	if st.Departments == nil {
		st.Departments = make(map[string]*Department)
	}
	if st.Submissions == nil {
		st.Submissions = make(map[string]*Submission)
	}
	if st.Version == 0 {
		st.Version = 1
	}
	return &st, nil
}

func (s *Store) saveStateLocked(st *State) error {
	payload, err := json.MarshalIndent(st, "", "  ")
	if err != nil {
		return fmt.Errorf("encode ledger state: %w", err)
	}
	payload = append(payload, '\n')

	tmpFile, err := os.CreateTemp(s.dataDir, ".state-*.tmp")
	if err != nil {
		return fmt.Errorf("create temp state file: %w", err)
	}
	tmpPath := tmpFile.Name()
	cleanup := true
	defer func() {
		if cleanup {
			_ = os.Remove(tmpPath)
		}
	}()

	if err := tmpFile.Chmod(filePerm); err != nil {
		_ = tmpFile.Close()
		return fmt.Errorf("chmod temp state file: %w", err)
	}
	if _, err := tmpFile.Write(payload); err != nil {
		_ = tmpFile.Close()
		return fmt.Errorf("write temp state file: %w", err)
	}
	if err := tmpFile.Sync(); err != nil {
		_ = tmpFile.Close()
		return fmt.Errorf("sync temp state file: %w", err)
	}
	if err := tmpFile.Close(); err != nil {
		return fmt.Errorf("close temp state file: %w", err)
	}

	statePath := filepath.Join(s.dataDir, stateFileName)
	if err := os.Rename(tmpPath, statePath); err != nil {
		return fmt.Errorf("commit ledger state: %w", err)
	}
	cleanup = false

	if err := os.Chmod(statePath, filePerm); err != nil {
		return fmt.Errorf("secure state file permissions: %w", err)
	}
	return nil
}

func generateID() (string, error) {
	var buf [12]byte
	if _, err := rand.Read(buf[:]); err != nil {
		return "", fmt.Errorf("generate id: %w", err)
	}
	return "req_" + hex.EncodeToString(buf[:]), nil
}

func nowUTC() string {
	return time.Now().UTC().Format(time.RFC3339Nano)
}

func approvedTotalFor(st *State, dept, month string) (int64, error) {
	var total int64
	for _, sub := range st.Submissions {
		if sub.Dept == dept && sub.Month == month && sub.Status == StatusApproved {
			if sub.Amount > math.MaxInt64-total {
				return 0, ErrAmountOverflow
			}
			total += sub.Amount
		}
	}
	return total, nil
}

// DeptSet sets or updates the monthly limit (in cents) for a department.
func (s *Store) DeptSet(dept string, monthlyLimit int64) (*Department, error) {
	deptName, err := validateIdentifier("dept", dept)
	if err != nil {
		return nil, err
	}
	if err := validatePositiveCents("monthly-limit", monthlyLimit); err != nil {
		return nil, err
	}

	var result *Department
	err = s.withLock(true, func(root *os.Root) error {
		st, err := s.loadStateLocked(root)
		if err != nil {
			return err
		}
		d := &Department{
			Name:         deptName,
			MonthlyLimit: monthlyLimit,
			UpdatedAt:    nowUTC(),
		}
		st.Departments[deptName] = d
		if err := s.saveStateLocked(st); err != nil {
			return err
		}
		cp := *d
		result = &cp
		return nil
	})
	return result, err
}

// Submit records a new pending petty cash submission.
func (s *Store) Submit(dept, user string, amount int64, month, note string) (*Submission, error) {
	deptName, err := validateIdentifier("dept", dept)
	if err != nil {
		return nil, err
	}
	userName, err := validateIdentifier("user", user)
	if err != nil {
		return nil, err
	}
	if err := validatePositiveCents("amount", amount); err != nil {
		return nil, err
	}
	validMonth, err := validateMonth(month)
	if err != nil {
		return nil, err
	}

	// Scrub sensitive tokens before persisting notes.
	sanitizedNote := redact.Text(strings.TrimSpace(note))

	var result *Submission
	err = s.withLock(true, func(root *os.Root) error {
		st, err := s.loadStateLocked(root)
		if err != nil {
			return err
		}
		if _, ok := st.Departments[deptName]; !ok {
			return fmt.Errorf("%w: %s", ErrDeptNotFound, deptName)
		}

		var id string
		for {
			id, err = generateID()
			if err != nil {
				return err
			}
			if _, exists := st.Submissions[id]; !exists {
				break
			}
		}

		sub := &Submission{
			ID:        id,
			Dept:      deptName,
			User:      userName,
			Amount:    amount,
			Month:     validMonth,
			Note:      sanitizedNote,
			Status:    StatusPending,
			CreatedAt: nowUTC(),
		}
		st.Submissions[id] = sub
		if err := s.saveStateLocked(st); err != nil {
			return err
		}
		cp := *sub
		result = &cp
		return nil
	})
	return result, err
}

// Approve transitions a pending submission to approved if policy and budget allow.
func (s *Store) Approve(id, approver string) (*Submission, error) {
	subID, err := validateIdentifier("id", id)
	if err != nil {
		return nil, err
	}
	approverName, err := validateIdentifier("approver", approver)
	if err != nil {
		return nil, err
	}

	var result *Submission
	err = s.withLock(true, func(root *os.Root) error {
		st, err := s.loadStateLocked(root)
		if err != nil {
			return err
		}
		sub, ok := st.Submissions[subID]
		if !ok {
			return fmt.Errorf("%w: %s", ErrNotFound, subID)
		}
		if sub.Status != StatusPending {
			return fmt.Errorf("%w: current status is %s", ErrInvalidState, sub.Status)
		}
		if strings.EqualFold(sub.User, approverName) {
			return ErrSelfApproval
		}

		dept, ok := st.Departments[sub.Dept]
		if !ok {
			return fmt.Errorf("%w: %s", ErrDeptNotFound, sub.Dept)
		}

		approvedTotal, err := approvedTotalFor(st, sub.Dept, sub.Month)
		if err != nil {
			return err
		}
		if sub.Amount > math.MaxInt64-approvedTotal {
			return ErrAmountOverflow
		}
		if approvedTotal+sub.Amount > dept.MonthlyLimit {
			return fmt.Errorf("%w: approved=%d requested=%d limit=%d", ErrBudgetExceeded, approvedTotal, sub.Amount, dept.MonthlyLimit)
		}

		sub.Status = StatusApproved
		sub.DecidedBy = approverName
		sub.DecidedAt = nowUTC()

		if err := s.saveStateLocked(st); err != nil {
			return err
		}
		cp := *sub
		result = &cp
		return nil
	})
	return result, err
}

// Reject transitions a pending submission to rejected.
func (s *Store) Reject(id, approver string) (*Submission, error) {
	subID, err := validateIdentifier("id", id)
	if err != nil {
		return nil, err
	}
	approverName, err := validateIdentifier("approver", approver)
	if err != nil {
		return nil, err
	}

	var result *Submission
	err = s.withLock(true, func(root *os.Root) error {
		st, err := s.loadStateLocked(root)
		if err != nil {
			return err
		}
		sub, ok := st.Submissions[subID]
		if !ok {
			return fmt.Errorf("%w: %s", ErrNotFound, subID)
		}
		if sub.Status != StatusPending {
			return fmt.Errorf("%w: current status is %s", ErrInvalidState, sub.Status)
		}

		sub.Status = StatusRejected
		sub.DecidedBy = approverName
		sub.DecidedAt = nowUTC()

		if err := s.saveStateLocked(st); err != nil {
			return err
		}
		cp := *sub
		result = &cp
		return nil
	})
	return result, err
}

// Void transitions an approved submission to voided, restoring its amount to
// the original department and month budget. Requesters cannot void their own
// submissions.
func (s *Store) Void(id, approver, reason string) (*Submission, error) {
	subID, err := validateIdentifier("id", id)
	if err != nil {
		return nil, err
	}
	approverName, err := validateIdentifier("approver", approver)
	if err != nil {
		return nil, err
	}
	validReason, err := validateIdentifier("reason", reason)
	if err != nil {
		return nil, err
	}
	sanitizedReason := redact.Text(validReason)

	var result *Submission
	err = s.withLock(true, func(root *os.Root) error {
		st, err := s.loadStateLocked(root)
		if err != nil {
			return err
		}
		sub, ok := st.Submissions[subID]
		if !ok {
			return fmt.Errorf("%w: %s", ErrNotFound, subID)
		}
		if sub.Status != StatusApproved {
			return fmt.Errorf("%w: only approved submissions can be voided (current status is %s)", ErrInvalidState, sub.Status)
		}
		if strings.EqualFold(sub.User, approverName) {
			return ErrSelfVoid
		}

		sub.Status = StatusVoided
		sub.VoidedBy = approverName
		sub.VoidedAt = nowUTC()
		sub.VoidReason = sanitizedReason

		if err := s.saveStateLocked(st); err != nil {
			return err
		}
		cp := *sub
		result = &cp
		return nil
	})
	return result, err
}

// Summary computes budget metrics for a department and month.
func (s *Store) Summary(dept, month string) (*Summary, error) {
	deptName, err := validateIdentifier("dept", dept)
	if err != nil {
		return nil, err
	}
	validMonth, err := validateMonth(month)
	if err != nil {
		return nil, err
	}

	var result *Summary
	err = s.withLock(false, func(root *os.Root) error {
		st, err := s.loadStateLocked(root)
		if err != nil {
			return err
		}
		d, ok := st.Departments[deptName]
		if !ok {
			return fmt.Errorf("%w: %s", ErrDeptNotFound, deptName)
		}
		approvedTotal, err := approvedTotalFor(st, deptName, validMonth)
		if err != nil {
			return err
		}
		result = &Summary{
			Dept:          deptName,
			Month:         validMonth,
			MonthlyLimit:  d.MonthlyLimit,
			ApprovedTotal: approvedTotal,
			Remaining:     d.MonthlyLimit - approvedTotal,
		}
		return nil
	})
	return result, err
}
