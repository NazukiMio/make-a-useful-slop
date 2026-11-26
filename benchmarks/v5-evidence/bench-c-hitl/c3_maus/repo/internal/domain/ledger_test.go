package domain

import (
	"errors"
	"strings"
	"testing"
)

func TestParsePositiveCents(t *testing.T) {
	valid := []struct {
		in   string
		want int64
	}{
		{"1", 100},
		{"1000", 100000},
		{"12.5", 1250},
		{"12.50", 1250},
		{"0.01", 1},
		{" 99.99 ", 9999},
	}
	for _, tc := range valid {
		got, err := ParsePositiveCents(tc.in)
		if err != nil {
			t.Fatalf("ParsePositiveCents(%q) unexpected err: %v", tc.in, err)
		}
		if got != tc.want {
			t.Fatalf("ParsePositiveCents(%q) = %d, want %d", tc.in, got, tc.want)
		}
	}

	nonPositive := []string{"0", "0.0", "0.00", "-1", "-50", "-0.01"}
	for _, in := range nonPositive {
		_, err := ParsePositiveCents(in)
		if !errors.Is(err, ErrNonPositiveAmount) {
			t.Fatalf("ParsePositiveCents(%q) err = %v, want ErrNonPositiveAmount", in, err)
		}
	}

	malformed := []string{"", " ", "+10", "12.345", "abc", ".5", "5.", "1.2.3"}
	for _, in := range malformed {
		_, err := ParsePositiveCents(in)
		if !errors.Is(err, ErrInvalidAmount) {
			t.Fatalf("ParsePositiveCents(%q) err = %v, want ErrInvalidAmount", in, err)
		}
	}
}

func TestParseMonth(t *testing.T) {
	for _, in := range []string{"2026-01", "2026-10", "2026-12"} {
		got, err := ParseMonth(in)
		if err != nil || got != in {
			t.Fatalf("ParseMonth(%q) = (%q, %v), want (%q, nil)", in, got, err, in)
		}
	}
	for _, in := range []string{"", "2026-00", "2026-13", "2026-1", "26-10", "2026/10", "0000-01", "abcd-01"} {
		if _, err := ParseMonth(in); !errors.Is(err, ErrInvalidMonth) {
			t.Fatalf("ParseMonth(%q) err = %v, want ErrInvalidMonth", in, err)
		}
	}
}

func TestLedgerPerMemberPerMonthIsolationAndBoundary(t *testing.T) {
	var l Ledger

	if _, err := l.SetBudget("Alice", "2026-10", 100000); err != nil {
		t.Fatalf("SetBudget Alice 2026-10: %v", err)
	}
	if _, err := l.SetBudget("Alice", "2026-11", 100000); err != nil {
		t.Fatalf("SetBudget Alice 2026-11: %v", err)
	}
	if _, err := l.SetBudget("Bob", "2026-10", 100000); err != nil {
		t.Fatalf("SetBudget Bob 2026-10: %v", err)
	}

	sExact, err := l.AddExpense("Alice", "2026-10", 100000, "exact limit")
	if err != nil {
		t.Fatalf("AddExpense exact: %v", err)
	}
	if sExact.Exceeded || sExact.OverCents != 0 {
		t.Fatalf("exact limit should not exceed: %+v", sExact)
	}

	sOver, err := l.AddExpense("Alice", "2026-10", 20000, "extra")
	if err != nil {
		t.Fatalf("AddExpense extra: %v", err)
	}
	if !sOver.Exceeded || sOver.SpentCents != 120000 || sOver.OverCents != 20000 {
		t.Fatalf("unexpected overspend summary: %+v", sOver)
	}

	alert := FormatAlert(sOver)
	for _, want := range []string{"Alice", "2026-10", "1000.00", "1200.00", "200.00"} {
		if !strings.Contains(alert, want) {
			t.Fatalf("alert %q missing required field %q", alert, want)
		}
	}

	sNov, err := l.AddExpense("Alice", "2026-11", 10000, "november")
	if err != nil {
		t.Fatalf("AddExpense Alice 2026-11: %v", err)
	}
	if sNov.Exceeded || sNov.SpentCents != 10000 {
		t.Fatalf("Alice 2026-11 should be isolated from 2026-10: %+v", sNov)
	}

	sBob, err := l.AddExpense("Bob", "2026-10", 10000, "bob oct")
	if err != nil {
		t.Fatalf("AddExpense Bob 2026-10: %v", err)
	}
	if sBob.Exceeded || sBob.SpentCents != 10000 {
		t.Fatalf("Bob 2026-10 should be isolated from Alice: %+v", sBob)
	}

	alerts := l.Summaries("", "", true)
	if len(alerts) != 1 || alerts[0].Member != "Alice" || alerts[0].Month != "2026-10" {
		t.Fatalf("unexpected alerts list: %+v", alerts)
	}
}

func TestLedgerRejectsInvalidWritesWithoutMutation(t *testing.T) {
	var l Ledger

	if _, err := l.SetBudget("Alice", "2026-10", 0); !errors.Is(err, ErrNonPositiveAmount) {
		t.Fatalf("SetBudget 0 err = %v, want ErrNonPositiveAmount", err)
	}
	if _, err := l.SetBudget("Alice", "2026-10", -5000); !errors.Is(err, ErrNonPositiveAmount) {
		t.Fatalf("SetBudget -50 err = %v, want ErrNonPositiveAmount", err)
	}
	if _, err := l.AddExpense("Alice", "2026-10", 0, ""); !errors.Is(err, ErrNonPositiveAmount) {
		t.Fatalf("AddExpense 0 err = %v, want ErrNonPositiveAmount", err)
	}
	if _, err := l.AddExpense("Alice", "2026-10", -5000, ""); !errors.Is(err, ErrNonPositiveAmount) {
		t.Fatalf("AddExpense -50 err = %v, want ErrNonPositiveAmount", err)
	}
	if _, err := l.AddExpense("", "2026-10", 100, ""); !errors.Is(err, ErrEmptyMember) {
		t.Fatalf("AddExpense empty member err = %v, want ErrEmptyMember", err)
	}
	if len(l.Budgets) != 0 || len(l.Expenses) != 0 {
		t.Fatalf("rejected writes mutated ledger: %+v", l)
	}
}
