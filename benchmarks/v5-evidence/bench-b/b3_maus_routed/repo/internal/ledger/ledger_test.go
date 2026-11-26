package ledger

import (
	"errors"
	"math"
	"strings"
	"testing"
)

func TestSafeArithmeticOverflow(t *testing.T) {
	if _, err := SafeAdd(math.MaxInt64, 1); !errors.Is(err, ErrOverflow) {
		t.Fatalf("expected ErrOverflow, got %v", err)
	}
	if _, err := SafeAdd(math.MinInt64, -1); !errors.Is(err, ErrOverflow) {
		t.Fatalf("expected ErrOverflow, got %v", err)
	}
	if _, err := SafeSub(math.MinInt64, 1); !errors.Is(err, ErrOverflow) {
		t.Fatalf("expected ErrOverflow, got %v", err)
	}
	sum, err := SafeAdd(100, 250)
	if err != nil || sum != 350 {
		t.Fatalf("SafeAdd(100,250) = (%d, %v), want (350, nil)", sum, err)
	}
}

func TestWorkflowAndGuards(t *testing.T) {
	st := NewState()

	if _, err := st.SetDepartment("eng", 0); !errors.Is(err, ErrInvalidInput) {
		t.Fatalf("expected ErrInvalidInput for zero limit, got %v", err)
	}
	if _, err := st.SetDepartment("eng", -500); !errors.Is(err, ErrInvalidInput) {
		t.Fatalf("expected ErrInvalidInput for negative limit, got %v", err)
	}
	if _, err := st.SetDepartment("eng", 10000); err != nil {
		t.Fatalf("SetDepartment failed: %v", err)
	}

	if _, err := st.SubmitClaim("unknown", "alice", 100, "2026-05", "snacks"); !errors.Is(err, ErrDeptNotFound) {
		t.Fatalf("expected ErrDeptNotFound, got %v", err)
	}
	if _, err := st.SubmitClaim("eng", "alice", 0, "2026-05", "snacks"); !errors.Is(err, ErrInvalidInput) {
		t.Fatalf("expected ErrInvalidInput for zero amount, got %v", err)
	}
	if _, err := st.SubmitClaim("eng", "alice", 100, "2026-13", "snacks"); !errors.Is(err, ErrInvalidInput) {
		t.Fatalf("expected ErrInvalidInput for bad month, got %v", err)
	}

	secret := strings.Join([]string{"s", "k-", "test_", "1234567890abcdef"}, "")
	c1, err := st.SubmitClaim("eng", "alice", 6000, "2026-05", "key "+secret)
	if err != nil {
		t.Fatalf("SubmitClaim c1 failed: %v", err)
	}
	if strings.Contains(c1.Note, secret) || !strings.Contains(c1.Note, "[REDACTED]") {
		t.Fatalf("claim note was not redacted: %q", c1.Note)
	}

	if _, err := st.ApproveClaim(c1.ID, "alice"); !errors.Is(err, ErrSelfApproval) {
		t.Fatalf("expected ErrSelfApproval, got %v", err)
	}
	if _, err := st.ApproveClaim(c1.ID, "ALICE"); !errors.Is(err, ErrSelfApproval) {
		t.Fatalf("expected case-insensitive ErrSelfApproval, got %v", err)
	}

	if _, err := st.ApproveClaim(c1.ID, "bob"); err != nil {
		t.Fatalf("ApproveClaim c1 failed: %v", err)
	}
	if _, err := st.ApproveClaim(c1.ID, "carol"); !errors.Is(err, ErrInvalidState) {
		t.Fatalf("expected ErrInvalidState on double approve, got %v", err)
	}

	c2, err := st.SubmitClaim("eng", "alice", 5000, "2026-05", "over budget")
	if err != nil {
		t.Fatalf("SubmitClaim c2 failed: %v", err)
	}
	if _, err := st.ApproveClaim(c2.ID, "bob"); !errors.Is(err, ErrBudgetExceeded) {
		t.Fatalf("expected ErrBudgetExceeded, got %v", err)
	}

	if _, err := st.RejectClaim(c2.ID, "bob", "over limit"); err != nil {
		t.Fatalf("RejectClaim c2 failed: %v", err)
	}
	if _, err := st.ApproveClaim(c2.ID, "bob"); !errors.Is(err, ErrInvalidState) {
		t.Fatalf("expected ErrInvalidState approving rejected claim, got %v", err)
	}

	sum, err := st.MonthlySummary("eng", "2026-05")
	if err != nil {
		t.Fatalf("MonthlySummary failed: %v", err)
	}
	if sum.MonthlyLimit != 10000 || sum.ApprovedTotal != 6000 || sum.Remaining != 4000 {
		t.Fatalf("unexpected summary: %+v", sum)
	}
}

func TestApproveOverflowGuard(t *testing.T) {
	st := NewState()
	if _, err := st.SetDepartment("eng", math.MaxInt64); err != nil {
		t.Fatalf("SetDepartment failed: %v", err)
	}
	c1, err := st.SubmitClaim("eng", "alice", math.MaxInt64-10, "2026-05", "big")
	if err != nil {
		t.Fatalf("SubmitClaim c1 failed: %v", err)
	}
	if _, err := st.ApproveClaim(c1.ID, "bob"); err != nil {
		t.Fatalf("ApproveClaim c1 failed: %v", err)
	}
	c2, err := st.SubmitClaim("eng", "alice", 20, "2026-05", "overflow")
	if err != nil {
		t.Fatalf("SubmitClaim c2 failed: %v", err)
	}
	if _, err := st.ApproveClaim(c2.ID, "bob"); !errors.Is(err, ErrOverflow) {
		t.Fatalf("expected ErrOverflow, got %v", err)
	}
}

func TestVoidClaimRestoresBudgetAndGuards(t *testing.T) {
	st := NewState()
	if _, err := st.SetDepartment("eng", 10000); err != nil {
		t.Fatalf("SetDepartment failed: %v", err)
	}
	c1, err := st.SubmitClaim("eng", "alice", 7000, "2026-05", "equipment")
	if err != nil {
		t.Fatalf("SubmitClaim c1 failed: %v", err)
	}
	c2, err := st.SubmitClaim("eng", "alice", 5000, "2026-05", "travel")
	if err != nil {
		t.Fatalf("SubmitClaim c2 failed: %v", err)
	}
	c3, err := st.SubmitClaim("eng", "alice", 2000, "2026-06", "next month")
	if err != nil {
		t.Fatalf("SubmitClaim c3 failed: %v", err)
	}

	if _, err := st.VoidClaim(c1.ID, "bob", "not approved yet"); !errors.Is(err, ErrInvalidState) {
		t.Fatalf("expected ErrInvalidState voiding pending claim, got %v", err)
	}
	if _, err := st.VoidClaim("clm_missing", "bob", "missing"); !errors.Is(err, ErrClaimNotFound) {
		t.Fatalf("expected ErrClaimNotFound, got %v", err)
	}
	if _, err := st.ApproveClaim(c1.ID, "bob"); err != nil {
		t.Fatalf("ApproveClaim c1 failed: %v", err)
	}
	if _, err := st.ApproveClaim(c3.ID, "bob"); err != nil {
		t.Fatalf("ApproveClaim c3 failed: %v", err)
	}
	if _, err := st.ApproveClaim(c2.ID, "bob"); !errors.Is(err, ErrBudgetExceeded) {
		t.Fatalf("expected ErrBudgetExceeded before void, got %v", err)
	}

	if _, err := st.VoidClaim(c1.ID, "alice", "self void"); !errors.Is(err, ErrSelfVoid) {
		t.Fatalf("expected ErrSelfVoid, got %v", err)
	}
	if _, err := st.VoidClaim(c1.ID, "ALICE", "self void upper"); !errors.Is(err, ErrSelfVoid) {
		t.Fatalf("expected case-insensitive ErrSelfVoid, got %v", err)
	}
	if _, err := st.VoidClaim(c1.ID, "carol", "   "); !errors.Is(err, ErrInvalidInput) {
		t.Fatalf("expected ErrInvalidInput for blank reason, got %v", err)
	}

	secret := strings.Join([]string{"s", "k-", "live_", "voidsecret123456"}, "")
	voided, err := st.VoidClaim(c1.ID, "carol", "duplicate invoice "+secret)
	if err != nil {
		t.Fatalf("VoidClaim failed: %v", err)
	}
	if voided.Status != StatusVoided || voided.VoidedBy != "carol" {
		t.Fatalf("unexpected voided claim: %+v", voided)
	}
	if strings.Contains(voided.VoidReason, secret) || !strings.Contains(voided.VoidReason, "[REDACTED]") {
		t.Fatalf("void reason not redacted: %q", voided.VoidReason)
	}
	if _, err := st.VoidClaim(c1.ID, "carol", "double void"); !errors.Is(err, ErrInvalidState) {
		t.Fatalf("expected ErrInvalidState on double void, got %v", err)
	}

	sumMay, err := st.MonthlySummary("eng", "2026-05")
	if err != nil {
		t.Fatalf("MonthlySummary May failed: %v", err)
	}
	if sumMay.ApprovedTotal != 0 || sumMay.Remaining != 10000 {
		t.Fatalf("unexpected May summary after void: %+v", sumMay)
	}

	sumJun, err := st.MonthlySummary("eng", "2026-06")
	if err != nil {
		t.Fatalf("MonthlySummary June failed: %v", err)
	}
	if sumJun.ApprovedTotal != 2000 || sumJun.Remaining != 8000 {
		t.Fatalf("June summary should be unaffected: %+v", sumJun)
	}

	if _, err := st.ApproveClaim(c2.ID, "bob"); err != nil {
		t.Fatalf("ApproveClaim c2 after void should succeed: %v", err)
	}
	sumMayAfter, err := st.MonthlySummary("eng", "2026-05")
	if err != nil {
		t.Fatalf("MonthlySummary May after c2 failed: %v", err)
	}
	if sumMayAfter.ApprovedTotal != 5000 || sumMayAfter.Remaining != 5000 {
		t.Fatalf("unexpected May summary after approving c2: %+v", sumMayAfter)
	}
}
