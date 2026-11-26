package ledger

import (
	"crypto/rand"
	"encoding/hex"
	"errors"
	"fmt"
	"math"
	"strings"
	"time"

	"pettycash/internal/redact"
)

type Status string

const (
	StatusPending  Status = "pending"
	StatusApproved Status = "approved"
	StatusRejected Status = "rejected"
	StatusVoided   Status = "voided"
)

var (
	ErrInvalidInput   = errors.New("invalid input")
	ErrInvalidAmount  = errors.New("amount must be positive")
	ErrInvalidMonth   = errors.New("month must be YYYY-MM")
	ErrDeptNotFound   = errors.New("department not found")
	ErrClaimNotFound  = errors.New("claim not found")
	ErrInvalidState   = errors.New("invalid claim state transition")
	ErrSelfApproval   = errors.New("approver must differ from submitter")
	ErrBudgetExceeded = errors.New("monthly budget exceeded")
	ErrOverflow       = errors.New("integer overflow")
)

type Department struct {
	Dept         string `json:"dept"`
	MonthlyLimit int64  `json:"monthly_limit"`
}

type Claim struct {
	ID         string `json:"id"`
	Dept       string `json:"dept"`
	User       string `json:"user"`
	Amount     int64  `json:"amount"`
	Month      string `json:"month"`
	Note       string `json:"note"`
	Status     Status `json:"status"`
	Approver   string `json:"approver,omitempty"`
	VoidedBy   string `json:"voided_by,omitempty"`
	VoidReason string `json:"void_reason,omitempty"`
}

type Summary struct {
	Dept          string `json:"dept"`
	Month         string `json:"month"`
	MonthlyLimit  int64  `json:"monthly_limit"`
	ApprovedTotal int64  `json:"approved_total"`
	Remaining     int64  `json:"remaining"`
}

type State struct {
	Version     int                   `json:"version"`
	Departments map[string]Department `json:"departments"`
	Claims      map[string]Claim      `json:"claims"`
}

func NewState() *State {
	return &State{
		Version:     1,
		Departments: make(map[string]Department),
		Claims:      make(map[string]Claim),
	}
}

func SafeAdd(a, b int64) (int64, error) {
	if b > 0 && a > math.MaxInt64-b {
		return 0, ErrOverflow
	}
	if b < 0 && a < math.MinInt64-b {
		return 0, ErrOverflow
	}
	return a + b, nil
}

func SafeSub(a, b int64) (int64, error) {
	if b < 0 && a > math.MaxInt64+b {
		return 0, ErrOverflow
	}
	if b > 0 && a < math.MinInt64+b {
		return 0, ErrOverflow
	}
	return a - b, nil
}

func ValidateMonth(month string) error {
	if len(month) != 7 || month[4] != '-' {
		return fmt.Errorf("%w: expected YYYY-MM", ErrInvalidMonth)
	}
	for i := 0; i < len(month); i++ {
		if i == 4 {
			continue
		}
		if month[i] < '0' || month[i] > '9' {
			return fmt.Errorf("%w: expected YYYY-MM", ErrInvalidMonth)
		}
	}
	parsed, err := time.Parse("2006-01", month)
	if err != nil || parsed.Year() < 1 {
		return fmt.Errorf("%w: invalid calendar month", ErrInvalidMonth)
	}
	return nil
}

func validateIdentifier(label, value string) error {
	if value == "" || strings.TrimSpace(value) != value {
		return fmt.Errorf("%w: %s must be non-empty without surrounding whitespace", ErrInvalidInput, label)
	}
	for _, r := range value {
		if r < 0x20 || r == 0x7f {
			return fmt.Errorf("%w: %s contains control characters", ErrInvalidInput, label)
		}
	}
	return nil
}

func (s *State) Validate() error {
	if s.Departments == nil {
		s.Departments = make(map[string]Department)
	}
	if s.Claims == nil {
		s.Claims = make(map[string]Claim)
	}
	for k, d := range s.Departments {
		if err := validateIdentifier("dept", d.Dept); err != nil {
			return err
		}
		if k != d.Dept {
			return fmt.Errorf("%w: department key mismatch", ErrInvalidInput)
		}
		if d.MonthlyLimit <= 0 {
			return fmt.Errorf("%w: department monthly limit must be positive", ErrInvalidAmount)
		}
	}
	for k, c := range s.Claims {
		if err := validateIdentifier("id", c.ID); err != nil {
			return err
		}
		if k != c.ID {
			return fmt.Errorf("%w: claim key mismatch", ErrInvalidInput)
		}
		if err := validateIdentifier("dept", c.Dept); err != nil {
			return err
		}
		if err := validateIdentifier("user", c.User); err != nil {
			return err
		}
		if c.Amount <= 0 {
			return fmt.Errorf("%w: claim amount must be positive", ErrInvalidAmount)
		}
		if err := ValidateMonth(c.Month); err != nil {
			return err
		}
		switch c.Status {
		case StatusPending:
		case StatusApproved, StatusRejected:
			if err := validateIdentifier("approver", c.Approver); err != nil {
				return err
			}
			if strings.EqualFold(c.User, c.Approver) {
				return ErrSelfApproval
			}
		case StatusVoided:
			if err := validateIdentifier("approver", c.Approver); err != nil {
				return err
			}
			if err := validateIdentifier("voided_by", c.VoidedBy); err != nil {
				return err
			}
			if strings.EqualFold(c.User, c.Approver) || strings.EqualFold(c.User, c.VoidedBy) {
				return ErrSelfApproval
			}
			if strings.TrimSpace(c.VoidReason) == "" {
				return fmt.Errorf("%w: void reason must be non-empty", ErrInvalidInput)
			}
		default:
			return fmt.Errorf("%w: unknown claim status", ErrInvalidState)
		}
	}
	return nil
}

func (s *State) SetDepartment(dept string, monthlyLimit int64) (Department, error) {
	if err := validateIdentifier("dept", dept); err != nil {
		return Department{}, err
	}
	if monthlyLimit <= 0 {
		return Department{}, fmt.Errorf("%w: monthly-limit must be > 0", ErrInvalidAmount)
	}
	if s.Departments == nil {
		s.Departments = make(map[string]Department)
	}
	d := Department{
		Dept:         dept,
		MonthlyLimit: monthlyLimit,
	}
	s.Departments[dept] = d
	return d, nil
}

func (s *State) Submit(dept, user string, amount int64, month, note string) (Claim, error) {
	if err := validateIdentifier("dept", dept); err != nil {
		return Claim{}, err
	}
	if err := validateIdentifier("user", user); err != nil {
		return Claim{}, err
	}
	if amount <= 0 {
		return Claim{}, fmt.Errorf("%w: amount must be > 0", ErrInvalidAmount)
	}
	if err := ValidateMonth(month); err != nil {
		return Claim{}, err
	}
	d, ok := s.Departments[dept]
	if !ok {
		return Claim{}, ErrDeptNotFound
	}
	if d.MonthlyLimit <= 0 {
		return Claim{}, fmt.Errorf("%w: department monthly limit must be > 0", ErrInvalidAmount)
	}
	if s.Claims == nil {
		s.Claims = make(map[string]Claim)
	}
	id, err := s.nextClaimID()
	if err != nil {
		return Claim{}, err
	}
	claim := Claim{
		ID:     id,
		Dept:   dept,
		User:   user,
		Amount: amount,
		Month:  month,
		Note:   redact.Text(note),
		Status: StatusPending,
	}
	s.Claims[id] = claim
	return claim, nil
}

func (s *State) Approve(id, approver string) (Claim, error) {
	if err := validateIdentifier("id", id); err != nil {
		return Claim{}, err
	}
	if err := validateIdentifier("approver", approver); err != nil {
		return Claim{}, err
	}
	claim, ok := s.Claims[id]
	if !ok {
		return Claim{}, ErrClaimNotFound
	}
	if claim.Status != StatusPending {
		return Claim{}, fmt.Errorf("%w: claim is already %s", ErrInvalidState, claim.Status)
	}
	if strings.EqualFold(claim.User, approver) {
		return Claim{}, ErrSelfApproval
	}
	dept, ok := s.Departments[claim.Dept]
	if !ok {
		return Claim{}, ErrDeptNotFound
	}
	if dept.MonthlyLimit <= 0 {
		return Claim{}, fmt.Errorf("%w: department monthly limit must be > 0", ErrInvalidAmount)
	}
	approvedTotal, err := s.approvedTotal(claim.Dept, claim.Month)
	if err != nil {
		return Claim{}, err
	}
	nextTotal, err := SafeAdd(approvedTotal, claim.Amount)
	if err != nil {
		return Claim{}, err
	}
	if nextTotal > dept.MonthlyLimit {
		return Claim{}, fmt.Errorf("%w: %d exceeds monthly limit %d", ErrBudgetExceeded, nextTotal, dept.MonthlyLimit)
	}
	claim.Status = StatusApproved
	claim.Approver = approver
	s.Claims[id] = claim
	return claim, nil
}

func (s *State) Reject(id, approver string) (Claim, error) {
	if err := validateIdentifier("id", id); err != nil {
		return Claim{}, err
	}
	if err := validateIdentifier("approver", approver); err != nil {
		return Claim{}, err
	}
	claim, ok := s.Claims[id]
	if !ok {
		return Claim{}, ErrClaimNotFound
	}
	if claim.Status != StatusPending {
		return Claim{}, fmt.Errorf("%w: claim is already %s", ErrInvalidState, claim.Status)
	}
	if strings.EqualFold(claim.User, approver) {
		return Claim{}, ErrSelfApproval
	}
	claim.Status = StatusRejected
	claim.Approver = approver
	s.Claims[id] = claim
	return claim, nil
}

func (s *State) Void(id, approver, reason string) (Claim, error) {
	if err := validateIdentifier("id", id); err != nil {
		return Claim{}, err
	}
	if err := validateIdentifier("approver", approver); err != nil {
		return Claim{}, err
	}
	if strings.TrimSpace(reason) == "" {
		return Claim{}, fmt.Errorf("%w: reason must be non-empty", ErrInvalidInput)
	}
	claim, ok := s.Claims[id]
	if !ok {
		return Claim{}, ErrClaimNotFound
	}
	if claim.Status != StatusApproved {
		return Claim{}, fmt.Errorf("%w: only approved claims can be voided (status is %s)", ErrInvalidState, claim.Status)
	}
	if strings.EqualFold(claim.User, approver) {
		return Claim{}, ErrSelfApproval
	}
	claim.Status = StatusVoided
	claim.VoidedBy = approver
	claim.VoidReason = redact.Text(reason)
	s.Claims[id] = claim
	return claim, nil
}

func (s *State) Summarize(dept, month string) (Summary, error) {
	if err := validateIdentifier("dept", dept); err != nil {
		return Summary{}, err
	}
	if err := ValidateMonth(month); err != nil {
		return Summary{}, err
	}
	d, ok := s.Departments[dept]
	if !ok {
		return Summary{}, ErrDeptNotFound
	}
	if d.MonthlyLimit <= 0 {
		return Summary{}, fmt.Errorf("%w: department monthly limit must be > 0", ErrInvalidAmount)
	}
	approvedTotal, err := s.approvedTotal(dept, month)
	if err != nil {
		return Summary{}, err
	}
	remaining, err := SafeSub(d.MonthlyLimit, approvedTotal)
	if err != nil {
		return Summary{}, err
	}
	return Summary{
		Dept:          dept,
		Month:         month,
		MonthlyLimit:  d.MonthlyLimit,
		ApprovedTotal: approvedTotal,
		Remaining:     remaining,
	}, nil
}

func (s *State) approvedTotal(dept, month string) (int64, error) {
	var total int64
	for _, claim := range s.Claims {
		if claim.Dept != dept || claim.Month != month || claim.Status != StatusApproved {
			continue
		}
		var err error
		total, err = SafeAdd(total, claim.Amount)
		if err != nil {
			return 0, err
		}
	}
	return total, nil
}

func (s *State) nextClaimID() (string, error) {
	var buf [8]byte
	for i := 0; i < 16; i++ {
		if _, err := rand.Read(buf[:]); err != nil {
			return "", fmt.Errorf("generate claim id: %w", err)
		}
		id := "clm_" + hex.EncodeToString(buf[:])
		if _, exists := s.Claims[id]; !exists {
			return id, nil
		}
	}
	return "", errors.New("failed to allocate unique claim id")
}
