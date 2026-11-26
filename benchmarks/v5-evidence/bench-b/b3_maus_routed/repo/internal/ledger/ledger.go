package ledger

import (
	"crypto/rand"
	"encoding/hex"
	"errors"
	"fmt"
	"math"
	"strings"
	"time"
	"unicode"

	"pettycash/internal/redact"
)

const (
	StatusPending  = "pending"
	StatusApproved = "approved"
	StatusRejected = "rejected"
	StatusVoided   = "voided"
)

var (
	ErrInvalidInput   = errors.New("invalid input")
	ErrDeptNotFound   = errors.New("department not found")
	ErrClaimNotFound  = errors.New("claim not found")
	ErrInvalidState   = errors.New("invalid claim status transition")
	ErrSelfApproval   = errors.New("self-approval is not allowed")
	ErrSelfVoid       = errors.New("submitter cannot void own claim")
	ErrBudgetExceeded = errors.New("monthly budget limit exceeded")
	ErrOverflow       = errors.New("integer cent overflow")
)

type Department struct {
	Name         string `json:"name"`
	MonthlyLimit int64  `json:"monthly_limit"`
}

type Claim struct {
	ID         string `json:"id"`
	Dept       string `json:"dept"`
	User       string `json:"user"`
	Amount     int64  `json:"amount"`
	Month      string `json:"month"`
	Note       string `json:"note"`
	Status     string `json:"status"`
	Approver   string `json:"approver,omitempty"`
	Reason     string `json:"reason,omitempty"`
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
	Departments map[string]Department `json:"departments"`
	Claims      map[string]Claim      `json:"claims"`
}

func NewState() *State {
	return &State{
		Departments: make(map[string]Department),
		Claims:      make(map[string]Claim),
	}
}

func (s *State) EnsureMaps() {
	if s.Departments == nil {
		s.Departments = make(map[string]Department)
	}
	if s.Claims == nil {
		s.Claims = make(map[string]Claim)
	}
}

func SafeAdd(a, b int64) (int64, error) {
	if (b > 0 && a > math.MaxInt64-b) || (b < 0 && a < math.MinInt64-b) {
		return 0, ErrOverflow
	}
	return a + b, nil
}

func SafeSub(a, b int64) (int64, error) {
	if (b < 0 && a > math.MaxInt64+b) || (b > 0 && a < math.MinInt64+b) {
		return 0, ErrOverflow
	}
	return a - b, nil
}

func ValidateIdentifier(label, v string) (string, error) {
	trimmed := strings.TrimSpace(v)
	if trimmed == "" {
		return "", fmt.Errorf("%w: %s must not be empty", ErrInvalidInput, label)
	}
	for _, r := range trimmed {
		if unicode.IsControl(r) {
			return "", fmt.Errorf("%w: %s contains control characters", ErrInvalidInput, label)
		}
	}
	return trimmed, nil
}

func ValidateMonth(m string) (string, error) {
	trimmed := strings.TrimSpace(m)
	if len(trimmed) != 7 || trimmed[4] != '-' {
		return "", fmt.Errorf("%w: month must be YYYY-MM", ErrInvalidInput)
	}
	if _, err := time.Parse("2006-01", trimmed); err != nil {
		return "", fmt.Errorf("%w: month must be YYYY-MM", ErrInvalidInput)
	}
	return trimmed, nil
}

func generateID() (string, error) {
	var b [12]byte
	if _, err := rand.Read(b[:]); err != nil {
		return "", fmt.Errorf("generate claim id: %w", err)
	}
	return "clm_" + hex.EncodeToString(b[:]), nil
}

func (s *State) SetDepartment(name string, monthlyLimit int64) (Department, error) {
	s.EnsureMaps()
	cleanName, err := ValidateIdentifier("dept", name)
	if err != nil {
		return Department{}, err
	}
	if monthlyLimit <= 0 {
		return Department{}, fmt.Errorf("%w: monthly-limit must be positive", ErrInvalidInput)
	}
	dept := Department{
		Name:         cleanName,
		MonthlyLimit: monthlyLimit,
	}
	s.Departments[cleanName] = dept
	return dept, nil
}

func (s *State) SubmitClaim(dept, user string, amount int64, month, note string) (Claim, error) {
	s.EnsureMaps()
	cleanDept, err := ValidateIdentifier("dept", dept)
	if err != nil {
		return Claim{}, err
	}
	if _, ok := s.Departments[cleanDept]; !ok {
		return Claim{}, ErrDeptNotFound
	}
	cleanUser, err := ValidateIdentifier("user", user)
	if err != nil {
		return Claim{}, err
	}
	if amount <= 0 {
		return Claim{}, fmt.Errorf("%w: amount must be positive", ErrInvalidInput)
	}
	cleanMonth, err := ValidateMonth(month)
	if err != nil {
		return Claim{}, err
	}
	id, err := generateID()
	if err != nil {
		return Claim{}, err
	}
	for _, exists := s.Claims[id]; exists; _, exists = s.Claims[id] {
		id, err = generateID()
		if err != nil {
			return Claim{}, err
		}
	}
	claim := Claim{
		ID:     id,
		Dept:   cleanDept,
		User:   cleanUser,
		Amount: amount,
		Month:  cleanMonth,
		Note:   redact.Text(note),
		Status: StatusPending,
	}
	s.Claims[id] = claim
	return claim, nil
}

func (s *State) approvedTotalFor(dept, month string) (int64, error) {
	var total int64
	for _, c := range s.Claims {
		if c.Dept == dept && c.Month == month && c.Status == StatusApproved {
			if c.Amount <= 0 {
				return 0, fmt.Errorf("%w: stored claim has non-positive amount", ErrInvalidInput)
			}
			var err error
			total, err = SafeAdd(total, c.Amount)
			if err != nil {
				return 0, err
			}
		}
	}
	return total, nil
}

func (s *State) ApproveClaim(id, approver string) (Claim, error) {
	s.EnsureMaps()
	cleanID, err := ValidateIdentifier("id", id)
	if err != nil {
		return Claim{}, err
	}
	cleanApprover, err := ValidateIdentifier("approver", approver)
	if err != nil {
		return Claim{}, err
	}
	claim, ok := s.Claims[cleanID]
	if !ok {
		return Claim{}, ErrClaimNotFound
	}
	if claim.Status != StatusPending {
		return Claim{}, fmt.Errorf("%w: current status is %s", ErrInvalidState, claim.Status)
	}
	if strings.EqualFold(claim.User, cleanApprover) {
		return Claim{}, ErrSelfApproval
	}
	dept, ok := s.Departments[claim.Dept]
	if !ok || dept.MonthlyLimit <= 0 {
		return Claim{}, ErrDeptNotFound
	}
	if claim.Amount <= 0 {
		return Claim{}, fmt.Errorf("%w: claim amount must be positive", ErrInvalidInput)
	}
	approvedTotal, err := s.approvedTotalFor(claim.Dept, claim.Month)
	if err != nil {
		return Claim{}, err
	}
	newTotal, err := SafeAdd(approvedTotal, claim.Amount)
	if err != nil {
		return Claim{}, err
	}
	if newTotal > dept.MonthlyLimit {
		return Claim{}, fmt.Errorf("%w: approved %d + claim %d > limit %d", ErrBudgetExceeded, approvedTotal, claim.Amount, dept.MonthlyLimit)
	}
	claim.Status = StatusApproved
	claim.Approver = cleanApprover
	s.Claims[cleanID] = claim
	return claim, nil
}

func (s *State) RejectClaim(id, approver, reason string) (Claim, error) {
	s.EnsureMaps()
	cleanID, err := ValidateIdentifier("id", id)
	if err != nil {
		return Claim{}, err
	}
	cleanApprover, err := ValidateIdentifier("approver", approver)
	if err != nil {
		return Claim{}, err
	}
	claim, ok := s.Claims[cleanID]
	if !ok {
		return Claim{}, ErrClaimNotFound
	}
	if claim.Status != StatusPending {
		return Claim{}, fmt.Errorf("%w: current status is %s", ErrInvalidState, claim.Status)
	}
	claim.Status = StatusRejected
	claim.Approver = cleanApprover
	claim.Reason = redact.Text(reason)
	s.Claims[cleanID] = claim
	return claim, nil
}

func (s *State) VoidClaim(id, approver, reason string) (Claim, error) {
	s.EnsureMaps()
	cleanID, err := ValidateIdentifier("id", id)
	if err != nil {
		return Claim{}, err
	}
	cleanApprover, err := ValidateIdentifier("approver", approver)
	if err != nil {
		return Claim{}, err
	}
	cleanReason, err := ValidateIdentifier("reason", reason)
	if err != nil {
		return Claim{}, err
	}
	claim, ok := s.Claims[cleanID]
	if !ok {
		return Claim{}, ErrClaimNotFound
	}
	if claim.Status != StatusApproved {
		return Claim{}, fmt.Errorf("%w: only approved claims can be voided (current: %s)", ErrInvalidState, claim.Status)
	}
	if strings.EqualFold(claim.User, cleanApprover) {
		return Claim{}, ErrSelfVoid
	}
	claim.Status = StatusVoided
	claim.VoidedBy = cleanApprover
	claim.VoidReason = redact.Text(cleanReason)
	s.Claims[cleanID] = claim
	return claim, nil
}

func (s *State) MonthlySummary(deptName, month string) (Summary, error) {
	s.EnsureMaps()
	cleanDept, err := ValidateIdentifier("dept", deptName)
	if err != nil {
		return Summary{}, err
	}
	cleanMonth, err := ValidateMonth(month)
	if err != nil {
		return Summary{}, err
	}
	dept, ok := s.Departments[cleanDept]
	if !ok {
		return Summary{}, ErrDeptNotFound
	}
	approvedTotal, err := s.approvedTotalFor(cleanDept, cleanMonth)
	if err != nil {
		return Summary{}, err
	}
	remaining, err := SafeSub(dept.MonthlyLimit, approvedTotal)
	if err != nil {
		return Summary{}, err
	}
	return Summary{
		Dept:          cleanDept,
		Month:         cleanMonth,
		MonthlyLimit:  dept.MonthlyLimit,
		ApprovedTotal: approvedTotal,
		Remaining:     remaining,
	}, nil
}
