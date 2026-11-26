package store

import (
	"os"
	"path/filepath"
	"testing"

	"spendwatch/internal/domain"
)

func TestLoadMissingReturnsEmptyLedger(t *testing.T) {
	path := filepath.Join(t.TempDir(), "nested", "spendwatch.json")
	l, err := Load(path)
	if err != nil {
		t.Fatalf("Load missing file returned error: %v", err)
	}
	if len(l.Budgets) != 0 || len(l.Expenses) != 0 {
		t.Fatalf("expected empty ledger, got %+v", l)
	}
}

func TestSaveAndLoadRoundTrip(t *testing.T) {
	path := filepath.Join(t.TempDir(), "sub", "spendwatch.json")
	var l domain.Ledger
	if _, err := l.SetBudget("Alice", "2026-10", 100000); err != nil {
		t.Fatalf("SetBudget: %v", err)
	}
	if _, err := l.AddExpense("Alice", "2026-10", 25050, "cloud"); err != nil {
		t.Fatalf("AddExpense: %v", err)
	}

	if err := Save(path, &l); err != nil {
		t.Fatalf("Save: %v", err)
	}

	loaded, err := Load(path)
	if err != nil {
		t.Fatalf("Load: %v", err)
	}
	s := loaded.EvaluateOne("Alice", "2026-10")
	if !s.HasBudget || s.LimitCents != 100000 || s.SpentCents != 25050 {
		t.Fatalf("unexpected loaded summary: %+v", s)
	}
}

func TestLoadCorruptJSONReturnsError(t *testing.T) {
	path := filepath.Join(t.TempDir(), "bad.json")
	if err := os.WriteFile(path, []byte("{corrupt"), 0o600); err != nil {
		t.Fatalf("WriteFile: %v", err)
	}
	if _, err := Load(path); err == nil {
		t.Fatalf("expected error on corrupt JSON, got nil")
	}
}
