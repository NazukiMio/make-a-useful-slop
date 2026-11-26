package store_test

import (
	"testing"

	"subdesk/internal/model"
	"subdesk/internal/store"
)

func TestStoreCRUDAndSoftCancel(t *testing.T) {
	dir := t.TempDir()
	st, err := store.New(dir)
	if err != nil {
		t.Fatalf("New store: %v", err)
	}

	created, err := st.Create(model.Subscription{
		Name:        "iCloud+ 2TB",
		Category:    "云盘存储",
		Price:       68,
		Cycle:       model.CycleMonthly,
		RenewalDate: "2026-12-01",
		Members:     []string{"我", "小明"},
	})
	if err != nil {
		t.Fatalf("Create: %v", err)
	}
	if created.ID == "" || created.Status != model.StatusActive {
		t.Fatalf("unexpected created sub: %+v", created)
	}

	// Reload from disk to verify persistence.
	st2, err := store.New(dir)
	if err != nil {
		t.Fatalf("Reload store: %v", err)
	}
	list := st2.List()
	if len(list) != 1 || list[0].Name != "iCloud+ 2TB" {
		t.Fatalf("expected 1 persisted item, got %+v", list)
	}

	// Cancel should keep history.
	canceled, err := st2.Cancel(created.ID)
	if err != nil {
		t.Fatalf("Cancel: %v", err)
	}
	if canceled.Status != model.StatusCanceled || canceled.CanceledAt == nil {
		t.Fatalf("expected canceled status with timestamp, got %+v", canceled)
	}
	if len(st2.List()) != 1 {
		t.Fatalf("expected canceled subscription to remain in history")
	}

	// Restore back to active.
	restored, err := st2.Restore(created.ID)
	if err != nil {
		t.Fatalf("Restore: %v", err)
	}
	if restored.Status != model.StatusActive || restored.CanceledAt != nil {
		t.Fatalf("expected restored active subscription, got %+v", restored)
	}
}
