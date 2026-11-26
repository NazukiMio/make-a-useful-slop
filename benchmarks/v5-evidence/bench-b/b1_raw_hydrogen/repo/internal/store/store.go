package store

import (
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"regexp"
	"syscall"
	"time"
)

const (
	StatusPending  = "pending"
	StatusApproved = "approved"
	StatusRejected = "rejected"
	StatusVoided   = "voided"
)

type Submission struct {
	ID           string `json:"id"`
	Dept         string `json:"dept"`
	User         string `json:"user"`
	Amount       int64  `json:"amount"`
	Month        string `json:"month"`
	Note         string `json:"note"`
	Status       string `json:"status"`
	Approver     string `json:"approver,omitempty"`
	VoidApprover string `json:"void_approver,omitempty"`
	VoidReason   string `json:"void_reason,omitempty"`
}

type Summary struct {
	MonthlyLimit  int64 `json:"monthly_limit"`
	ApprovedTotal int64 `json:"approved_total"`
	Remaining     int64 `json:"remaining"`
}

type state struct {
	Departments map[string]int64      `json:"departments"`
	Submissions map[string]Submission `json:"submissions"`
}

type Store struct {
	dataDir string
}

func New(dataDir string) (*Store, error) {
	if dataDir == "" {
		return nil, errors.New("data-dir must not be empty")
	}
	if err := os.MkdirAll(dataDir, 0700); err != nil {
		return nil, fmt.Errorf("create data-dir: %w", err)
	}
	return &Store{dataDir: dataDir}, nil
}

func (s *Store) withLock(fn func(*state) error) (retErr error) {
	root, err := os.OpenRoot(s.dataDir)
	if err != nil {
		return fmt.Errorf("open data-dir: %w", err)
	}
	defer func() {
		if cerr := root.Close(); cerr != nil && retErr == nil {
			retErr = cerr
		}
	}()

	lockFile, err := root.OpenFile("pettycash.lock", os.O_CREATE|os.O_RDWR, 0600)
	if err != nil {
		return fmt.Errorf("open lock file: %w", err)
	}
	defer func() {
		if cerr := lockFile.Close(); cerr != nil && retErr == nil {
			retErr = cerr
		}
	}()

	if err := syscall.Flock(int(lockFile.Fd()), syscall.LOCK_EX); err != nil {
		return fmt.Errorf("acquire lock: %w", err)
	}
	defer func() {
		if uerr := syscall.Flock(int(lockFile.Fd()), syscall.LOCK_UN); uerr != nil && retErr == nil {
			retErr = uerr
		}
	}()

	st, err := loadState(root)
	if err != nil {
		return err
	}
	if err := fn(st); err != nil {
		return err
	}
	return saveState(root, st)
}

func (s *Store) withReadLock(fn func(*state) error) (retErr error) {
	root, err := os.OpenRoot(s.dataDir)
	if err != nil {
		return fmt.Errorf("open data-dir: %w", err)
	}
	defer func() {
		if cerr := root.Close(); cerr != nil && retErr == nil {
			retErr = cerr
		}
	}()

	lockFile, err := root.OpenFile("pettycash.lock", os.O_CREATE|os.O_RDWR, 0600)
	if err != nil {
		return fmt.Errorf("open lock file: %w", err)
	}
	defer func() {
		if cerr := lockFile.Close(); cerr != nil && retErr == nil {
			retErr = cerr
		}
	}()

	if err := syscall.Flock(int(lockFile.Fd()), syscall.LOCK_SH); err != nil {
		return fmt.Errorf("acquire shared lock: %w", err)
	}
	defer func() {
		if uerr := syscall.Flock(int(lockFile.Fd()), syscall.LOCK_UN); uerr != nil && retErr == nil {
			retErr = uerr
		}
	}()

	st, err := loadState(root)
	if err != nil {
		return err
	}
	return fn(st)
}

func loadState(root *os.Root) (*state, error) {
	st := &state{
		Departments: make(map[string]int64),
		Submissions: make(map[string]Submission),
	}
	data, err := root.ReadFile("state.json")
	if errors.Is(err, os.ErrNotExist) {
		return st, nil
	}
	if err != nil {
		return nil, fmt.Errorf("read state: %w", err)
	}
	if len(data) == 0 {
		return st, nil
	}
	if err := json.Unmarshal(data, st); err != nil {
		return nil, fmt.Errorf("parse state: %w", err)
	}
	if st.Departments == nil {
		st.Departments = make(map[string]int64)
	}
	if st.Submissions == nil {
		st.Submissions = make(map[string]Submission)
	}
	return st, nil
}

func saveState(root *os.Root, st *state) error {
	data, err := json.MarshalIndent(st, "", "  ")
	if err != nil {
		return fmt.Errorf("encode state: %w", err)
	}
	tmpName := "state.json.tmp"
	tmp, err := root.OpenFile(tmpName, os.O_CREATE|os.O_WRONLY|os.O_TRUNC, 0600)
	if err != nil {
		return fmt.Errorf("create temp state: %w", err)
	}
	cleanup := true
	defer func() {
		if cleanup {
			_ = root.Remove(tmpName)
		}
	}()

	if err := tmp.Chmod(0600); err != nil {
		_ = tmp.Close()
		return fmt.Errorf("chmod temp state: %w", err)
	}
	if _, err := tmp.Write(data); err != nil {
		_ = tmp.Close()
		return fmt.Errorf("write temp state: %w", err)
	}
	if err := tmp.Sync(); err != nil {
		_ = tmp.Close()
		return fmt.Errorf("sync temp state: %w", err)
	}
	if err := tmp.Close(); err != nil {
		return fmt.Errorf("close temp state: %w", err)
	}
	if err := root.Rename(tmpName, "state.json"); err != nil {
		return fmt.Errorf("rename state: %w", err)
	}
	cleanup = false
	return nil
}

func validateMonth(month string) error {
	if len(month) != 7 {
		return errors.New("month must be in YYYY-MM format")
	}
	if _, err := time.Parse("2006-01", month); err != nil {
		return errors.New("month must be in YYYY-MM format")
	}
	return nil
}

func newID() (string, error) {
	var b [12]byte
	if _, err := rand.Read(b[:]); err != nil {
		return "", err
	}
	return hex.EncodeToString(b[:]), nil
}

func (s *Store) DeptSet(dept string, monthlyLimit int64) error {
	if dept == "" {
		return errors.New("dept must not be empty")
	}
	if monthlyLimit <= 0 {
		return errors.New("monthly-limit must be positive")
	}
	return s.withLock(func(st *state) error {
		st.Departments[dept] = monthlyLimit
		return nil
	})
}

var (
	reBearer = regexp.MustCompile(`(?i)Bearer\s+[A-Za-z0-9._\-~+/]+=*`)
	reToken  = regexp.MustCompile(`\b(?:sk-[A-Za-z0-9_\-]{8,}|ghp_[A-Za-z0-9]{10,}|gho_[A-Za-z0-9]{10,}|xox[baprs]-[A-Za-z0-9\-]+|AKIA[0-9A-Z]{16})\b`)
	reKV     = regexp.MustCompile(`(?i)\b(token|secret|password|api_key|apikey)\s*[:=]\s*\S+`)
)

func redactSecrets(s string) string {
	s = reBearer.ReplaceAllString(s, "Bearer [REDACTED]")
	s = reToken.ReplaceAllString(s, "[REDACTED]")
	s = reKV.ReplaceAllString(s, "$1=[REDACTED]")
	return s
}

func (s *Store) Submit(dept, user string, amount int64, month, note string) (string, error) {
	if dept == "" {
		return "", errors.New("dept must not be empty")
	}
	if user == "" {
		return "", errors.New("user must not be empty")
	}
	if amount <= 0 {
		return "", errors.New("amount must be positive")
	}
	if err := validateMonth(month); err != nil {
		return "", err
	}

	var id string
	err := s.withLock(func(st *state) error {
		var err error
		id, err = newID()
		if err != nil {
			return fmt.Errorf("generate id: %w", err)
		}
		st.Submissions[id] = Submission{
			ID:     id,
			Dept:   dept,
			User:   user,
			Amount: amount,
			Month:  month,
			Note:   redactSecrets(note),
			Status: StatusPending,
		}
		return nil
	})
	if err != nil {
		return "", err
	}
	return id, nil
}

func approvedTotalFor(st *state, dept, month string) int64 {
	var total int64
	for _, sub := range st.Submissions {
		if sub.Dept == dept && sub.Month == month && sub.Status == StatusApproved {
			total += sub.Amount
		}
	}
	return total
}

func (s *Store) Approve(id, approver string) error {
	if id == "" {
		return errors.New("id must not be empty")
	}
	if approver == "" {
		return errors.New("approver must not be empty")
	}
	return s.withLock(func(st *state) error {
		sub, ok := st.Submissions[id]
		if !ok {
			return errors.New("submission not found")
		}
		if sub.Status != StatusPending {
			return fmt.Errorf("submission is already %s", sub.Status)
		}
		if sub.User == approver {
			return errors.New("requester cannot approve their own submission")
		}
		limit, ok := st.Departments[sub.Dept]
		if !ok || limit <= 0 {
			return errors.New("department monthly limit not configured")
		}
		approved := approvedTotalFor(st, sub.Dept, sub.Month)
		if sub.Amount > limit-approved {
			return errors.New("monthly budget overrun")
		}
		sub.Status = StatusApproved
		sub.Approver = approver
		st.Submissions[id] = sub
		return nil
	})
}

func (s *Store) Reject(id, approver string) error {
	if id == "" {
		return errors.New("id must not be empty")
	}
	if approver == "" {
		return errors.New("approver must not be empty")
	}
	return s.withLock(func(st *state) error {
		sub, ok := st.Submissions[id]
		if !ok {
			return errors.New("submission not found")
		}
		if sub.Status != StatusPending {
			return fmt.Errorf("submission is already %s", sub.Status)
		}
		sub.Status = StatusRejected
		sub.Approver = approver
		st.Submissions[id] = sub
		return nil
	})
}

func (s *Store) Void(id, approver, reason string) error {
	if id == "" {
		return errors.New("id must not be empty")
	}
	if approver == "" {
		return errors.New("approver must not be empty")
	}
	if reason == "" {
		return errors.New("reason must not be empty")
	}
	return s.withLock(func(st *state) error {
		sub, ok := st.Submissions[id]
		if !ok {
			return errors.New("submission not found")
		}
		if sub.Status != StatusApproved {
			return fmt.Errorf("only approved submissions can be voided (current status: %s)", sub.Status)
		}
		if sub.User == approver {
			return errors.New("requester cannot void their own submission")
		}
		sub.Status = StatusVoided
		sub.VoidApprover = approver
		sub.VoidReason = redactSecrets(reason)
		st.Submissions[id] = sub
		return nil
	})
}

func (s *Store) Summary(dept, month string) (Summary, error) {
	if dept == "" {
		return Summary{}, errors.New("dept must not be empty")
	}
	if err := validateMonth(month); err != nil {
		return Summary{}, err
	}
	var out Summary
	err := s.withReadLock(func(st *state) error {
		limit, ok := st.Departments[dept]
		if !ok {
			return errors.New("department not found")
		}
		approved := approvedTotalFor(st, dept, month)
		out = Summary{
			MonthlyLimit:  limit,
			ApprovedTotal: approved,
			Remaining:     limit - approved,
		}
		return nil
	})
	return out, err
}
