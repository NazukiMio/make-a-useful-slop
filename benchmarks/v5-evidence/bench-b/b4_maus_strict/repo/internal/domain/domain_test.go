package domain

import (
	"errors"
	"math"
	"strings"
	"testing"
)

func TestSetDepartmentValidation(t *testing.T) {
	l := NewLedger()
	if err := l.SetDepartment("eng", 50000); err != nil {
		t.Fatalf("expected valid dept-set, got %v", err)
	}
	if err := l.SetDepartment("eng", 75000); err != nil {
		t.Fatalf("expected valid dept update, got %v", err)
	}
	if got := l.Departments["eng"]; got != 75000 {
		t.Fatalf("expected 75000, got %d", got)
	}

	for _, badDept := range []string{"", " ", " eng", "eng\n", "eng\x00"} {
		if err := l.SetDepartment(badDept, 100); !errors.Is(err, ErrInvalidDepartment) {
			t.Fatalf("dept %q: expected ErrInvalidDepartment, got %v", badDept, err)
		}
	}
	for _, badLimit := range []int64{0, -1, math.MinInt64} {
		if err := l.SetDepartment("eng", badLimit); !errors.Is(err, ErrInvalidLimit) {
			t.Fatalf("limit %d: expected ErrInvalidLimit, got %v", badLimit, err)
		}
	}
}

func TestSubmitApproveRejectSummary(t *testing.T) {
	l := NewLedger()
	if err := l.SetDepartment("ops", 10000); err != nil {
		t.Fatal(err)
	}

	if _, err := l.Submit("missing", "alice", 100, "2026-05", "snacks"); !errors.Is(err, ErrDeptNotFound) {
		t.Fatalf("expected ErrDeptNotFound, got %v", err)
	}
	if _, err := l.Submit("ops", "", 100, "2026-05", "snacks"); !errors.Is(err, ErrInvalidUser) {
		t.Fatalf("expected ErrInvalidUser, got %v", err)
	}
	if _, err := l.Submit("ops", "alice", 0, "2026-05", "snacks"); !errors.Is(err, ErrInvalidAmount) {
		t.Fatalf("expected ErrInvalidAmount, got %v", err)
	}
	if _, err := l.Submit("ops", "alice", -50, "2026-05", "snacks"); !errors.Is(err, ErrInvalidAmount) {
		t.Fatalf("expected ErrInvalidAmount, got %v", err)
	}
	for _, badMonth := range []string{"", "2026-00", "2026-13", "2026-1", "26-05", "2026/05", "abcd-01"} {
		if _, err := l.Submit("ops", "alice", 100, badMonth, "snacks"); !errors.Is(err, ErrInvalidMonth) {
			t.Fatalf("month %q: expected ErrInvalidMonth, got %v", badMonth, err)
		}
	}

	id1, err := l.Submit("ops", "alice", 6000, "2026-05", "team lunch")
	if err != nil {
		t.Fatal(err)
	}
	id2, err := l.Submit("ops", "alice", 4000, "2026-05", "coffee")
	if err != nil {
		t.Fatal(err)
	}
	id3, err := l.Submit("ops", "alice", 1, "2026-05", "over budget")
	if err != nil {
		t.Fatal(err)
	}
	id4, err := l.Submit("ops", "alice", 5000, "2026-06", "next month")
	if err != nil {
		t.Fatal(err)
	}

	if err := l.Approve(id1, "alice"); !errors.Is(err, ErrSelfApproval) {
		t.Fatalf("expected ErrSelfApproval, got %v", err)
	}
	if err := l.Reject(id1, "alice"); !errors.Is(err, ErrSelfApproval) {
		t.Fatalf("expected ErrSelfApproval on reject, got %v", err)
	}
	if err := l.Approve(id1, "bob"); err != nil {
		t.Fatalf("expected approve id1 to succeed, got %v", err)
	}
	if err := l.Approve(id1, "charlie"); !errors.Is(err, ErrNotPending) {
		t.Fatalf("expected ErrNotPending on re-approve, got %v", err)
	}
	if err := l.Approve(id2, "bob"); err != nil {
		t.Fatalf("expected exact limit approve id2 to succeed, got %v", err)
	}
	if err := l.Approve(id3, "bob"); !errors.Is(err, ErrBudgetExceeded) {
		t.Fatalf("expected ErrBudgetExceeded on id3, got %v", err)
	}
	if err := l.Reject(id3, "bob"); err != nil {
		t.Fatalf("expected reject id3 to succeed, got %v", err)
	}
	if err := l.Reject(id3, "charlie"); !errors.Is(err, ErrNotPending) {
		t.Fatalf("expected ErrNotPending on re-reject, got %v", err)
	}
	if err := l.Approve(id4, "bob"); err != nil {
		t.Fatalf("expected next month approve id4 to succeed, got %v", err)
	}

	sum, err := l.Summary("ops", "2026-05")
	if err != nil {
		t.Fatal(err)
	}
	if sum.MonthlyLimit != 10000 || sum.ApprovedTotal != 10000 || sum.Remaining != 0 {
		t.Fatalf("unexpected 2026-05 summary: %+v", sum)
	}

	sumJune, err := l.Summary("ops", "2026-06")
	if err != nil {
		t.Fatal(err)
	}
	if sumJune.MonthlyLimit != 10000 || sumJune.ApprovedTotal != 5000 || sumJune.Remaining != 5000 {
		t.Fatalf("unexpected 2026-06 summary: %+v", sumJune)
	}
}

func TestInt64OverflowGuard(t *testing.T) {
	l := NewLedger()
	if err := l.SetDepartment("mega", math.MaxInt64); err != nil {
		t.Fatal(err)
	}
	id1, err := l.Submit("mega", "alice", math.MaxInt64-10, "2026-05", "large")
	if err != nil {
		t.Fatal(err)
	}
	id2, err := l.Submit("mega", "alice", 20, "2026-05", "overflow")
	if err != nil {
		t.Fatal(err)
	}
	if err := l.Approve(id1, "bob"); err != nil {
		t.Fatalf("expected id1 approve to succeed, got %v", err)
	}
	if err := l.Approve(id2, "bob"); !errors.Is(err, ErrAmountOverflow) {
		t.Fatalf("expected ErrAmountOverflow, got %v", err)
	}
}

func TestRedactSensitiveTokens(t *testing.T) {
	bearerTok := "tok" + "en_abc123.xyz/99"
	basicTok := "dXNlc" + "jpwYXNz=="
	skTok := "sk-" + "proj-abc1234567890XYZ!@#"
	ghpTok := "ghp_" + "1234567890abcdef1234567890abcdef1234"
	akiaTok := "AKIA" + "IOSFODNN7EXAMPLE"
	xoxTok := "xoxb-" + "123456-789012-abcdef987654"
	jwtTok := "eyJ" + "hbGciOiJIUzI1NiJ9." + "eyJzdWIiOiIxMjM0In0." + "sigPart12345_-"

	cases := []struct {
		name   string
		input  string
		secret string
	}{
		{"bearer", "auth Bearer " + bearerTok + " done", bearerTok},
		{"basic", "header Basic " + basicTok + " ok", basicTok},
		{"sk", "key=" + skTok + " end", skTok},
		{"ghp", "git " + ghpTok + " push", ghpTok},
		{"akia", "aws " + akiaTok + " bucket", akiaTok},
		{"xox", "slack " + xoxTok + " msg", xoxTok},
		{"jwt", "jwt " + jwtTok + " end", jwtTok},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			got := Redact(tc.input)
			if strings.Contains(got, tc.secret) {
				t.Fatalf("secret leaked in redacted output: %q", got)
			}
			if !strings.Contains(got, redactedToken) {
				t.Fatalf("expected %s marker in %q", redactedToken, got)
			}
		})
	}

	clean := "office supplies: 3 boxes of pens ($12.50)"
	if got := Redact(clean); got != clean {
		t.Fatalf("clean note modified: got %q, want %q", got, clean)
	}
}

func TestVoidApprovedRestoresBudgetAndGuards(t *testing.T) {
	l := NewLedger()
	if err := l.SetDepartment("eng", 5000); err != nil {
		t.Fatal(err)
	}
	id1, err := l.Submit("eng", "alice", 4000, "2026-05", "equipment")
	if err != nil {
		t.Fatal(err)
	}
	id2, err := l.Submit("eng", "alice", 3000, "2026-05", "books")
	if err != nil {
		t.Fatal(err)
	}
	id3, err := l.Submit("eng", "alice", 1000, "2026-06", "next month")
	if err != nil {
		t.Fatal(err)
	}

	if err := l.Void(id1, "bob", "not approved yet"); !errors.Is(err, ErrNotApproved) {
		t.Fatalf("expected ErrNotApproved for pending, got %v", err)
	}
	if err := l.Approve(id1, "bob"); err != nil {
		t.Fatal(err)
	}
	if err := l.Approve(id3, "bob"); err != nil {
		t.Fatal(err)
	}
	if err := l.Approve(id2, "bob"); !errors.Is(err, ErrBudgetExceeded) {
		t.Fatalf("expected ErrBudgetExceeded before void, got %v", err)
	}

	if err := l.Void("missing", "bob", "reason"); !errors.Is(err, ErrRequestNotFound) {
		t.Fatalf("expected ErrRequestNotFound, got %v", err)
	}
	if err := l.Void(id1, "", "reason"); !errors.Is(err, ErrInvalidApprover) {
		t.Fatalf("expected ErrInvalidApprover, got %v", err)
	}
	if err := l.Void(id1, "bob", "   "); !errors.Is(err, ErrInvalidReason) {
		t.Fatalf("expected ErrInvalidReason, got %v", err)
	}
	if err := l.Void(id1, "alice", "self void"); !errors.Is(err, ErrSelfVoid) {
		t.Fatalf("expected ErrSelfVoid, got %v", err)
	}

	secret := "ghp_" + "9876543210abcdef9876543210abcdef1234"
	if err := l.Void(id1, "carol", "duplicate invoice "+secret); err != nil {
		t.Fatalf("expected void to succeed, got %v", err)
	}
	if err := l.Void(id1, "carol", "double void"); !errors.Is(err, ErrNotApproved) {
		t.Fatalf("expected ErrNotApproved on double void, got %v", err)
	}
	if strings.Contains(l.Requests[id1].VoidReason, secret) {
		t.Fatalf("void reason leaked secret: %q", l.Requests[id1].VoidReason)
	}

	sumMay, err := l.Summary("eng", "2026-05")
	if err != nil {
		t.Fatal(err)
	}
	if sumMay.ApprovedTotal != 0 || sumMay.Remaining != 5000 {
		t.Fatalf("expected restored 2026-05 budget, got %+v", sumMay)
	}
	sumJune, err := l.Summary("eng", "2026-06")
	if err != nil {
		t.Fatal(err)
	}
	if sumJune.ApprovedTotal != 1000 || sumJune.Remaining != 4000 {
		t.Fatalf("expected 2026-06 untouched, got %+v", sumJune)
	}

	if err := l.Approve(id2, "bob"); err != nil {
		t.Fatalf("expected id2 approve to succeed after void restored budget, got %v", err)
	}
}
