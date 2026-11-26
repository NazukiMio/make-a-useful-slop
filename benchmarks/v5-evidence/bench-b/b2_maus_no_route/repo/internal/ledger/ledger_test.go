package ledger_test

import (
	"errors"
	"math"
	"strings"
	"testing"

	"pettycash/internal/ledger"
)

func TestSafeArithmeticOverflow(t *testing.T) {
	if _, err := ledger.SafeAdd(math.MaxInt64, 1); !errors.Is(err, ledger.ErrOverflow) {
		t.Fatalf("expected ErrOverflow, got %v", err)
	}
	if _, err := ledger.SafeAdd(math.MinInt64, -1); !errors.Is(err, ledger.ErrOverflow) {
		t.Fatalf("expected ErrOverflow, got %v", err)
	}
	if _, err := ledger.SafeSub(math.MinInt64, 1); !errors.Is(err, ledger.ErrOverflow) {
		t.Fatalf("expected ErrOverflow, got %v", err)
	}
	if _, err := ledger.SafeSub(math.MaxInt64, -1); !errors.Is(err, ledger.ErrOverflow) {
		t.Fatalf("expected ErrOverflow, got %v", err)
	}
	got, err := ledger.SafeAdd(100, 250)
	if err != nil || got != 350 {
		t.Fatalf("expected 350, nil; got %d, %v", got, err)
	}
}

func TestSetDepartmentValidation(t *testing.T) {
	st := ledger.NewState()

	if _, err := st.SetDepartment("", 1000); !errors.Is(err, ledger.ErrInvalidInput) {
		t.Fatalf("expected ErrInvalidInput for empty dept, got %v", err)
	}
	if _, err := st.SetDepartment(" eng ", 1000); !errors.Is(err, ledger.ErrInvalidInput) {
		t.Fatalf("expected ErrInvalidInput for padded dept, got %v", err)
	}
	if _, err := st.SetDepartment("eng\n", 1000); !errors.Is(err, ledger.ErrInvalidInput) {
		t.Fatalf("expected ErrInvalidInput for control char dept, got %v", err)
	}
	if _, err := st.SetDepartment("eng", 0); !errors.Is(err, ledger.ErrInvalidAmount) {
		t.Fatalf("expected ErrInvalidAmount for zero limit, got %v", err)
	}
	if _, err := st.SetDepartment("eng", -500); !errors.Is(err, ledger.ErrInvalidAmount) {
		t.Fatalf("expected ErrInvalidAmount for negative limit, got %v", err)
	}

	d, err := st.SetDepartment("eng", 10000)
	if err != nil || d.Dept != "eng" || d.MonthlyLimit != 10000 {
		t.Fatalf("unexpected dept result: %+v, err=%v", d, err)
	}
}

func TestWorkflowAndBoundaries(t *testing.T) {
	st := ledger.NewState()
	if _, err := st.SetDepartment("eng", 10000); err != nil {
		t.Fatalf("SetDepartment failed: %v", err)
	}

	secret := "sk" + "-" + "secret" + ":a/b+c=d"
	c1, err := st.Submit("eng", "alice", 6000, "2026-03", "keyboard "+secret)
	if err != nil {
		t.Fatalf("Submit c1 failed: %v", err)
	}
	if c1.ID == "" || c1.Status != ledger.StatusPending {
		t.Fatalf("unexpected claim: %+v", c1)
	}
	if strings.Contains(c1.Note, secret) || !strings.Contains(c1.Note, "[REDACTED]") {
		t.Fatalf("note was not redacted: %q", c1.Note)
	}

	if _, err := st.Approve(c1.ID, "alice"); !errors.Is(err, ledger.ErrSelfApproval) {
		t.Fatalf("expected ErrSelfApproval, got %v", err)
	}
	if _, err := st.Approve(c1.ID, "Alice"); !errors.Is(err, ledger.ErrSelfApproval) {
		t.Fatalf("expected case-insensitive ErrSelfApproval, got %v", err)
	}
	if _, err := st.Reject(c1.ID, "alice"); !errors.Is(err, ledger.ErrSelfApproval) {
		t.Fatalf("expected ErrSelfApproval on self-reject, got %v", err)
	}

	approved, err := st.Approve(c1.ID, "bob")
	if err != nil || approved.Status != ledger.StatusApproved || approved.Approver != "bob" {
		t.Fatalf("unexpected approved claim: %+v, err=%v", approved, err)
	}

	if _, err := st.Approve(c1.ID, "charlie"); !errors.Is(err, ledger.ErrInvalidState) {
		t.Fatalf("expected ErrInvalidState on re-approve, got %v", err)
	}
	if _, err := st.Reject(c1.ID, "charlie"); !errors.Is(err, ledger.ErrInvalidState) {
		t.Fatalf("expected ErrInvalidState on reject after approve, got %v", err)
	}

	c2, err := st.Submit("eng", "alice", 4001, "2026-03", "monitor")
	if err != nil {
		t.Fatalf("Submit c2 failed: %v", err)
	}
	if _, err := st.Approve(c2.ID, "bob"); !errors.Is(err, ledger.ErrBudgetExceeded) {
		t.Fatalf("expected ErrBudgetExceeded, got %v", err)
	}

	rejected, err := st.Reject(c2.ID, "bob")
	if err != nil || rejected.Status != ledger.StatusRejected {
		t.Fatalf("unexpected rejected claim: %+v, err=%v", rejected, err)
	}
	if _, err := st.Approve(c2.ID, "bob"); !errors.Is(err, ledger.ErrInvalidState) {
		t.Fatalf("expected ErrInvalidState on approve after reject, got %v", err)
	}

	c3, err := st.Submit("eng", "alice", 4000, "2026-03", "exact remaining")
	if err != nil {
		t.Fatalf("Submit c3 failed: %v", err)
	}
	if _, err := st.Approve(c3.ID, "bob"); err != nil {
		t.Fatalf("exact budget boundary approve failed: %v", err)
	}

	sum, err := st.Summarize("eng", "2026-03")
	if err != nil {
		t.Fatalf("Summarize failed: %v", err)
	}
	if sum.MonthlyLimit != 10000 || sum.ApprovedTotal != 10000 || sum.Remaining != 0 {
		t.Fatalf("unexpected summary: %+v", sum)
	}

	sumNext, err := st.Summarize("eng", "2026-04")
	if err != nil {
		t.Fatalf("Summarize empty month failed: %v", err)
	}
	if sumNext.MonthlyLimit != 10000 || sumNext.ApprovedTotal != 0 || sumNext.Remaining != 10000 {
		t.Fatalf("unexpected empty month summary: %+v", sumNext)
	}
}

func TestApproveOverflowGuard(t *testing.T) {
	st := ledger.NewState()
	if _, err := st.SetDepartment("big", math.MaxInt64); err != nil {
		t.Fatalf("SetDepartment failed: %v", err)
	}
	c1, err := st.Submit("big", "alice", math.MaxInt64-10, "2026-03", "first")
	if err != nil {
		t.Fatalf("Submit c1 failed: %v", err)
	}
	if _, err := st.Approve(c1.ID, "bob"); err != nil {
		t.Fatalf("Approve c1 failed: %v", err)
	}
	c2, err := st.Submit("big", "alice", 20, "2026-03", "overflow")
	if err != nil {
		t.Fatalf("Submit c2 failed: %v", err)
	}
	if _, err := st.Approve(c2.ID, "bob"); !errors.Is(err, ledger.ErrOverflow) {
		t.Fatalf("expected ErrOverflow, got %v", err)
	}
}

func TestMonthAndUnknownDeptValidation(t *testing.T) {
	st := ledger.NewState()
	if _, err := st.SetDepartment("ops", 5000); err != nil {
		t.Fatalf("SetDepartment failed: %v", err)
	}

	badMonths := []string{"", "2026-00", "2026-13", "2026-3", "2026-03-01", "0000-01", "abcd-01"}
	for _, m := range badMonths {
		if _, err := st.Submit("ops", "alice", 100, m, "note"); !errors.Is(err, ledger.ErrInvalidMonth) {
			t.Fatalf("month %q: expected ErrInvalidMonth, got %v", m, err)
		}
		if _, err := st.Summarize("ops", m); !errors.Is(err, ledger.ErrInvalidMonth) {
			t.Fatalf("summary month %q: expected ErrInvalidMonth, got %v", m, err)
		}
	}

	if _, err := st.Submit("missing", "alice", 100, "2026-03", "note"); !errors.Is(err, ledger.ErrDeptNotFound) {
		t.Fatalf("expected ErrDeptNotFound on submit, got %v", err)
	}
	if _, err := st.Summarize("missing", "2026-03"); !errors.Is(err, ledger.ErrDeptNotFound) {
		t.Fatalf("expected ErrDeptNotFound on summarize, got %v", err)
	}
	if _, err := st.Submit("ops", "alice", 0, "2026-03", "note"); !errors.Is(err, ledger.ErrInvalidAmount) {
		t.Fatalf("expected ErrInvalidAmount for zero amount, got %v", err)
	}
	if _, err := st.Submit("ops", "alice", -1, "2026-03", "note"); !errors.Is(err, ledger.ErrInvalidAmount) {
		t.Fatalf("expected ErrInvalidAmount for negative amount, got %v", err)
	}
}

func TestStateValidateRejectsFailOpenCorruption(t *testing.T) {
	badLimit := &ledger.State{
		Departments: map[string]ledger.Department{
			"eng": {Dept: "eng", MonthlyLimit: 0},
		},
	}
	if err := badLimit.Validate(); !errors.Is(err, ledger.ErrInvalidAmount) {
		t.Fatalf("expected ErrInvalidAmount for zero stored limit, got %v", err)
	}

	badClaim := &ledger.State{
		Claims: map[string]ledger.Claim{
			"clm_1": {
				ID:     "clm_1",
				Dept:   "eng",
				User:   "alice",
				Amount: 100,
				Month:  "2026-03",
				Status: ledger.StatusApproved,
			},
		},
	}
	if err := badClaim.Validate(); !errors.Is(err, ledger.ErrInvalidInput) {
		t.Fatalf("expected ErrInvalidInput for approved claim missing approver, got %v", err)
	}

	badVoided := &ledger.State{
		Claims: map[string]ledger.Claim{
			"clm_2": {
				ID:       "clm_2",
				Dept:     "eng",
				User:     "alice",
				Amount:   100,
				Month:    "2026-03",
				Status:   ledger.StatusVoided,
				Approver: "bob",
				VoidedBy: "alice",
			},
		},
	}
	if err := badVoided.Validate(); !errors.Is(err, ledger.ErrSelfApproval) {
		t.Fatalf("expected ErrSelfApproval for self-voided claim, got %v", err)
	}
}

func TestVoidWorkflowAndBoundaries(t *testing.T) {
	st := ledger.NewState()
	if _, err := st.SetDepartment("eng", 10000); err != nil {
		t.Fatalf("SetDepartment failed: %v", err)
	}

	c1, err := st.Submit("eng", "alice", 6000, "2026-03", "hotel")
	if err != nil {
		t.Fatalf("Submit c1 failed: %v", err)
	}
	c2, err := st.Submit("eng", "alice", 5000, "2026-03", "flight")
	if err != nil {
		t.Fatalf("Submit c2 failed: %v", err)
	}
	cOtherMonth, err := st.Submit("eng", "alice", 2000, "2026-04", "meals")
	if err != nil {
		t.Fatalf("Submit cOtherMonth failed: %v", err)
	}

	if _, err := st.Void(c1.ID, "bob", "too early"); !errors.Is(err, ledger.ErrInvalidState) {
		t.Fatalf("expected ErrInvalidState voiding pending claim, got %v", err)
	}

	if _, err := st.Approve(c1.ID, "bob"); err != nil {
		t.Fatalf("Approve c1 failed: %v", err)
	}
	if _, err := st.Approve(cOtherMonth.ID, "bob"); err != nil {
		t.Fatalf("Approve cOtherMonth failed: %v", err)
	}
	if _, err := st.Approve(c2.ID, "bob"); !errors.Is(err, ledger.ErrBudgetExceeded) {
		t.Fatalf("expected ErrBudgetExceeded before void, got %v", err)
	}

	if _, err := st.Void(c1.ID, "alice", "self void"); !errors.Is(err, ledger.ErrSelfApproval) {
		t.Fatalf("expected ErrSelfApproval for self-void, got %v", err)
	}
	if _, err := st.Void(c1.ID, "Alice", "case self void"); !errors.Is(err, ledger.ErrSelfApproval) {
		t.Fatalf("expected case-insensitive ErrSelfApproval for self-void, got %v", err)
	}
	if _, err := st.Void(c1.ID, "bob", "   "); !errors.Is(err, ledger.ErrInvalidInput) {
		t.Fatalf("expected ErrInvalidInput for blank void reason, got %v", err)
	}
	if _, err := st.Void("clm_missing", "bob", "missing"); !errors.Is(err, ledger.ErrClaimNotFound) {
		t.Fatalf("expected ErrClaimNotFound, got %v", err)
	}

	secret := "sk" + "-" + "void" + ":1/2+3=4"
	voided, err := st.Void(c1.ID, "charlie", "duplicate Bearer "+secret)
	if err != nil {
		t.Fatalf("Void c1 failed: %v", err)
	}
	if voided.Status != ledger.StatusVoided || voided.VoidedBy != "charlie" || voided.Approver != "bob" {
		t.Fatalf("unexpected voided claim: %+v", voided)
	}
	if strings.Contains(voided.VoidReason, secret) || !strings.Contains(voided.VoidReason, "[REDACTED]") {
		t.Fatalf("void reason not redacted: %q", voided.VoidReason)
	}

	if _, err := st.Void(c1.ID, "bob", "second void"); !errors.Is(err, ledger.ErrInvalidState) {
		t.Fatalf("expected ErrInvalidState on double-void, got %v", err)
	}
	if _, err := st.Approve(c1.ID, "bob"); !errors.Is(err, ledger.ErrInvalidState) {
		t.Fatalf("expected ErrInvalidState approving voided claim, got %v", err)
	}
	if _, err := st.Reject(c1.ID, "bob"); !errors.Is(err, ledger.ErrInvalidState) {
		t.Fatalf("expected ErrInvalidState rejecting voided claim, got %v", err)
	}

	sumMar, err := st.Summarize("eng", "2026-03")
	if err != nil {
		t.Fatalf("Summarize 2026-03 failed: %v", err)
	}
	if sumMar.ApprovedTotal != 0 || sumMar.Remaining != 10000 {
		t.Fatalf("expected restored 2026-03 budget, got %+v", sumMar)
	}
	sumApr, err := st.Summarize("eng", "2026-04")
	if err != nil {
		t.Fatalf("Summarize 2026-04 failed: %v", err)
	}
	if sumApr.ApprovedTotal != 2000 || sumApr.Remaining != 8000 {
		t.Fatalf("expected unaffected 2026-04 budget, got %+v", sumApr)
	}

	if _, err := st.Approve(c2.ID, "bob"); err != nil {
		t.Fatalf("Approve c2 after void refund failed: %v", err)
	}

	cRejected, err := st.Submit("eng", "alice", 100, "2026-03", "nope")
	if err != nil {
		t.Fatalf("Submit cRejected failed: %v", err)
	}
	if _, err := st.Reject(cRejected.ID, "bob"); err != nil {
		t.Fatalf("Reject failed: %v", err)
	}
	if _, err := st.Void(cRejected.ID, "bob", "void rejected"); !errors.Is(err, ledger.ErrInvalidState) {
		t.Fatalf("expected ErrInvalidState voiding rejected claim, got %v", err)
	}
}
