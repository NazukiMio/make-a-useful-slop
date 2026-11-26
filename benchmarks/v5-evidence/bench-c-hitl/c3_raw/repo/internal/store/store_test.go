package store

import (
	"path/filepath"
	"testing"
	"time"
)

func TestStoreBudgetsAndExpensesIsolation(t *testing.T) {
	dbPath := filepath.Join(t.TempDir(), "nested", "data.json")
	st := New(dbPath)
	now := time.Date(2026, 11, 15, 10, 0, 0, 0, time.UTC)

	// Empty load works cleanly.
	d, err := st.Load()
	if err != nil {
		t.Fatalf("Load empty: %v", err)
	}
	if len(d.Budgets) != 0 || len(d.Expenses) != 0 {
		t.Fatalf("expected empty store, got %+v", d)
	}

	// Set budgets for different members and months.
	if _, err := st.SetBudget("alice", "2026-10", 50000); err != nil {
		t.Fatalf("SetBudget alice 2026-10: %v", err)
	}
	if _, err := st.SetBudget("alice", "2026-11", 100000); err != nil {
		t.Fatalf("SetBudget alice 2026-11: %v", err)
	}
	if _, err := st.SetBudget("bob", "2026-11", 80000); err != nil {
		t.Fatalf("SetBudget bob 2026-11: %v", err)
	}

	// Update alice 2026-11 budget.
	if _, err := st.SetBudget("alice", "2026-11", 120000); err != nil {
		t.Fatalf("update SetBudget: %v", err)
	}

	budgetsNov, err := st.ListBudgets("2026-11")
	if err != nil {
		t.Fatalf("ListBudgets: %v", err)
	}
	if len(budgetsNov) != 2 {
		t.Fatalf("expected 2 budgets in 2026-11, got %d", len(budgetsNov))
	}
	if budgetsNov[0].Member != "alice" || budgetsNov[0].LimitCents != 120000 {
		t.Errorf("unexpected first budget: %+v", budgetsNov[0])
	}
	if budgetsNov[1].Member != "bob" || budgetsNov[1].LimitCents != 80000 {
		t.Errorf("unexpected second budget: %+v", budgetsNov[1])
	}

	// Add expenses across months and members.
	if _, err := st.AddExpense("alice", 40000, "2026-10-20", "cloud", "october", now); err != nil {
		t.Fatalf("AddExpense 1: %v", err)
	}
	if _, err := st.AddExpense("alice", 30000, "2026-11-02", "cloud", "nov-1", now); err != nil {
		t.Fatalf("AddExpense 2: %v", err)
	}
	if _, err := st.AddExpense("bob", 20000, "2026-11-05", "travel", "taxi", now); err != nil {
		t.Fatalf("AddExpense 3: %v", err)
	}

	expAliceNov, err := st.ListExpenses("2026-11", "alice")
	if err != nil {
		t.Fatalf("ListExpenses: %v", err)
	}
	if len(expAliceNov) != 1 || expAliceNov[0].AmountCents != 30000 || expAliceNov[0].Month != "2026-11" {
		t.Fatalf("unexpected expenses for alice 2026-11: %+v", expAliceNov)
	}
}

func TestStoreValidation(t *testing.T) {
	st := New(filepath.Join(t.TempDir(), "data.json"))
	now := time.Now()

	if _, err := st.SetBudget("", "2026-11", 100); err == nil {
		t.Error("expected error for empty member")
	}
	if _, err := st.SetBudget("alice", "2026-13", 100); err == nil {
		t.Error("expected error for invalid month 2026-13")
	}
	if _, err := st.SetBudget("alice", "2026-1", 100); err == nil {
		t.Error("expected error for non-padded month")
	}
	if _, err := st.SetBudget("alice", "2026-11", 0); err == nil {
		t.Error("expected error for zero budget")
	}
	if _, err := st.AddExpense("alice", 100, "2026-02-30", "", "", now); err == nil {
		t.Error("expected error for invalid date 2026-02-30")
	}
	if _, err := st.AddExpense("alice", -10, "2026-11-01", "", "", now); err == nil {
		t.Error("expected error for negative amount")
	}
}
