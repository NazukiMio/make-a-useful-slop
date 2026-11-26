package domain

import (
	"errors"
	"fmt"
	"math"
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
	ErrInvalidDepartment = errors.New("invalid department")
	ErrInvalidUser       = errors.New("invalid user")
	ErrInvalidApprover   = errors.New("invalid approver")
	ErrInvalidRequestID  = errors.New("invalid request id")
	ErrInvalidReason     = errors.New("invalid reason")
	ErrInvalidMonth      = errors.New("invalid month")
	ErrInvalidAmount     = errors.New("invalid amount")
	ErrInvalidLimit      = errors.New("invalid monthly limit")
	ErrDeptNotFound      = errors.New("department not found")
	ErrRequestNotFound   = errors.New("request not found")
	ErrNotPending        = errors.New("request is not pending")
	ErrNotApproved       = errors.New("request is not approved")
	ErrSelfApproval      = errors.New("self approval or rejection is forbidden")
	ErrSelfVoid          = errors.New("self void is forbidden")
	ErrBudgetExceeded    = errors.New("monthly limit exceeded")
	ErrAmountOverflow    = errors.New("amount overflow")
)

type Request struct {
	ID         string `json:"id"`
	Dept       string `json:"dept"`
	User       string `json:"user"`
	Amount     int64  `json:"amount"`
	Month      string `json:"month"`
	Note       string `json:"note"`
	Status     Status `json:"status"`
	DecidedBy  string `json:"decided_by,omitempty"`
	VoidedBy   string `json:"voided_by,omitempty"`
	VoidReason string `json:"void_reason,omitempty"`
}

type Ledger struct {
	Departments map[string]int64   `json:"departments"`
	Requests    map[string]Request `json:"requests"`
	NextSeq     int64              `json:"next_seq"`
}

type Summary struct {
	MonthlyLimit  int64 `json:"monthly_limit"`
	ApprovedTotal int64 `json:"approved_total"`
	Remaining     int64 `json:"remaining"`
}

func NewLedger() *Ledger {
	return &Ledger{
		Departments: make(map[string]int64),
		Requests:    make(map[string]Request),
	}
}

func (l *Ledger) ensureMaps() {
	if l.Departments == nil {
		l.Departments = make(map[string]int64)
	}
	if l.Requests == nil {
		l.Requests = make(map[string]Request)
	}
}

func validIdentifier(s string) bool {
	if strings.TrimSpace(s) == "" || strings.TrimSpace(s) != s {
		return false
	}
	for i := 0; i < len(s); i++ {
		if s[i] < 0x20 || s[i] == 0x7f {
			return false
		}
	}
	return true
}

func ValidMonth(month string) bool {
	if len(month) != 7 || month[4] != '-' {
		return false
	}
	for _, idx := range []int{0, 1, 2, 3, 5, 6} {
		if month[idx] < '0' || month[idx] > '9' {
			return false
		}
	}
	m := int(month[5]-'0')*10 + int(month[6]-'0')
	return m >= 1 && m <= 12
}

func addInt64(a, b int64) (int64, error) {
	if b > 0 && a > math.MaxInt64-b {
		return 0, ErrAmountOverflow
	}
	if b < 0 && a < math.MinInt64-b {
		return 0, ErrAmountOverflow
	}
	return a + b, nil
}

func (l *Ledger) SetDepartment(dept string, monthlyLimit int64) error {
	l.ensureMaps()
	if !validIdentifier(dept) {
		return ErrInvalidDepartment
	}
	if monthlyLimit <= 0 {
		return ErrInvalidLimit
	}
	l.Departments[dept] = monthlyLimit
	return nil
}

func (l *Ledger) Submit(dept, user string, amount int64, month, note string) (string, error) {
	l.ensureMaps()
	if !validIdentifier(dept) {
		return "", ErrInvalidDepartment
	}
	if _, ok := l.Departments[dept]; !ok {
		return "", ErrDeptNotFound
	}
	if !validIdentifier(user) {
		return "", ErrInvalidUser
	}
	if amount <= 0 {
		return "", ErrInvalidAmount
	}
	if !ValidMonth(month) {
		return "", ErrInvalidMonth
	}
	nextSeq, err := addInt64(l.NextSeq, 1)
	if err != nil {
		return "", ErrAmountOverflow
	}
	l.NextSeq = nextSeq
	id := fmt.Sprintf("req-%06d", l.NextSeq)
	l.Requests[id] = Request{
		ID:     id,
		Dept:   dept,
		User:   user,
		Amount: amount,
		Month:  month,
		Note:   Redact(note),
		Status: StatusPending,
	}
	return id, nil
}

func (l *Ledger) approvedTotal(dept, month string) (int64, error) {
	var total int64
	for _, req := range l.Requests {
		if req.Dept != dept || req.Month != month || req.Status != StatusApproved {
			continue
		}
		var err error
		total, err = addInt64(total, req.Amount)
		if err != nil {
			return 0, err
		}
	}
	return total, nil
}

func (l *Ledger) Approve(id, approver string) error {
	l.ensureMaps()
	if !validIdentifier(id) {
		return ErrInvalidRequestID
	}
	if !validIdentifier(approver) {
		return ErrInvalidApprover
	}
	req, ok := l.Requests[id]
	if !ok {
		return ErrRequestNotFound
	}
	if req.Status != StatusPending {
		return ErrNotPending
	}
	if req.User == approver {
		return ErrSelfApproval
	}
	limit, ok := l.Departments[req.Dept]
	if !ok {
		return ErrDeptNotFound
	}
	approved, err := l.approvedTotal(req.Dept, req.Month)
	if err != nil {
		return err
	}
	projected, err := addInt64(approved, req.Amount)
	if err != nil {
		return err
	}
	if projected > limit {
		return ErrBudgetExceeded
	}
	req.Status = StatusApproved
	req.DecidedBy = approver
	l.Requests[id] = req
	return nil
}

func (l *Ledger) Reject(id, approver string) error {
	l.ensureMaps()
	if !validIdentifier(id) {
		return ErrInvalidRequestID
	}
	if !validIdentifier(approver) {
		return ErrInvalidApprover
	}
	req, ok := l.Requests[id]
	if !ok {
		return ErrRequestNotFound
	}
	if req.Status != StatusPending {
		return ErrNotPending
	}
	if req.User == approver {
		return ErrSelfApproval
	}
	req.Status = StatusRejected
	req.DecidedBy = approver
	l.Requests[id] = req
	return nil
}

func (l *Ledger) Void(id, approver, reason string) error {
	l.ensureMaps()
	if !validIdentifier(id) {
		return ErrInvalidRequestID
	}
	if !validIdentifier(approver) {
		return ErrInvalidApprover
	}
	if strings.TrimSpace(reason) == "" {
		return ErrInvalidReason
	}
	req, ok := l.Requests[id]
	if !ok {
		return ErrRequestNotFound
	}
	if req.Status != StatusApproved {
		return ErrNotApproved
	}
	if req.User == approver {
		return ErrSelfVoid
	}
	req.Status = StatusVoided
	req.VoidedBy = approver
	req.VoidReason = Redact(reason)
	l.Requests[id] = req
	return nil
}

func (l *Ledger) Summary(dept, month string) (Summary, error) {
	l.ensureMaps()
	if !validIdentifier(dept) {
		return Summary{}, ErrInvalidDepartment
	}
	if !ValidMonth(month) {
		return Summary{}, ErrInvalidMonth
	}
	limit, ok := l.Departments[dept]
	if !ok {
		return Summary{}, ErrDeptNotFound
	}
	approved, err := l.approvedTotal(dept, month)
	if err != nil {
		return Summary{}, err
	}
	return Summary{
		MonthlyLimit:  limit,
		ApprovedTotal: approved,
		Remaining:     limit - approved,
	}, nil
}
