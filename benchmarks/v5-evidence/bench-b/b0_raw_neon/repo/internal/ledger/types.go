package ledger

import (
	"errors"
	"fmt"
	"strings"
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
	ErrDeptNotFound   = errors.New("department not found")
	ErrNotFound       = errors.New("submission not found")
	ErrSelfApproval   = errors.New("requester cannot approve own submission")
	ErrSelfVoid       = errors.New("requester cannot void own submission")
	ErrInvalidState   = errors.New("invalid submission state")
	ErrBudgetExceeded = errors.New("monthly budget limit exceeded")
	ErrAmountOverflow = errors.New("amount overflow")
)

type Department struct {
	Name         string `json:"name"`
	MonthlyLimit int64  `json:"monthly_limit"`
	UpdatedAt    string `json:"updated_at"`
}

type Submission struct {
	ID         string `json:"id"`
	Dept       string `json:"dept"`
	User       string `json:"user"`
	Amount     int64  `json:"amount"`
	Month      string `json:"month"`
	Note       string `json:"note"`
	Status     Status `json:"status"`
	CreatedAt  string `json:"created_at"`
	DecidedBy  string `json:"decided_by,omitempty"`
	DecidedAt  string `json:"decided_at,omitempty"`
	VoidedBy   string `json:"voided_by,omitempty"`
	VoidedAt   string `json:"voided_at,omitempty"`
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
	Version     int                    `json:"version"`
	Departments map[string]*Department `json:"departments"`
	Submissions map[string]*Submission `json:"submissions"`
}

func newEmptyState() *State {
	return &State{
		Version:     1,
		Departments: make(map[string]*Department),
		Submissions: make(map[string]*Submission),
	}
}

func validateIdentifier(field, value string) (string, error) {
	trimmed := strings.TrimSpace(value)
	if trimmed == "" {
		return "", fmt.Errorf("%w: %s is required", ErrInvalidInput, field)
	}
	for _, r := range trimmed {
		if r < 0x20 || r == 0x7f {
			return "", fmt.Errorf("%w: %s contains invalid control characters", ErrInvalidInput, field)
		}
	}
	return trimmed, nil
}

func validatePositiveCents(field string, cents int64) error {
	if cents <= 0 {
		return fmt.Errorf("%w: %s must be a positive integer", ErrInvalidInput, field)
	}
	return nil
}

func validateMonth(month string) (string, error) {
	m := strings.TrimSpace(month)
	if len(m) != 7 || m[4] != '-' {
		return "", fmt.Errorf("%w: month must be in YYYY-MM format", ErrInvalidInput)
	}
	for i := 0; i < 4; i++ {
		if m[i] < '0' || m[i] > '9' {
			return "", fmt.Errorf("%w: month must be in YYYY-MM format", ErrInvalidInput)
		}
	}
	if m[5] < '0' || m[5] > '9' || m[6] < '0' || m[6] > '9' {
		return "", fmt.Errorf("%w: month must be in YYYY-MM format", ErrInvalidInput)
	}
	year := int(m[0]-'0')*1000 + int(m[1]-'0')*100 + int(m[2]-'0')*10 + int(m[3]-'0')
	mon := int(m[5]-'0')*10 + int(m[6]-'0')
	if year == 0 || mon < 1 || mon > 12 {
		return "", fmt.Errorf("%w: month must be a valid YYYY-MM value", ErrInvalidInput)
	}
	return m, nil
}
