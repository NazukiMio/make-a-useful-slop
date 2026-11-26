package store

import (
	"os"
	"path/filepath"
	"testing"
	"time"

	"subdesk/internal/sub"
)

func TestStorePersistenceAndPermissions(t *testing.T) {
	dir := filepath.Join(t.TempDir(), "subdesk-data")
	st, err := New(dir)
	if err != nil {
		t.Fatalf("New store failed: %v", err)
	}

	info, err := os.Stat(dir)
	if err != nil {
		t.Fatalf("stat dir: %v", err)
	}
	if perm := info.Mode().Perm(); perm != 0o700 {
		t.Fatalf("expected dir perm 0700, got %04o", perm)
	}

	now := time.Date(2026, 11, 26, 10, 0, 0, 0, time.UTC)
	item, err := sub.NewSubscription(sub.Input{
		Name:      "iCloud 2TB",
		Amount:    "68",
		Cycle:     "monthly",
		Seats:     "4",
		RenewDate: "2026-11-29",
	}, now)
	if err != nil {
		t.Fatalf("NewSubscription: %v", err)
	}
	if err := st.Add(item); err != nil {
		t.Fatalf("Add: %v", err)
	}

	fileInfo, err := os.Stat(filepath.Join(dir, dataFileName))
	if err != nil {
		t.Fatalf("stat data file: %v", err)
	}
	if perm := fileInfo.Mode().Perm(); perm != 0o600 {
		t.Fatalf("expected file perm 0600, got %04o", perm)
	}

	if err := st.UpdateRenewDate(item.ID, "2026-12-15"); err != nil {
		t.Fatalf("UpdateRenewDate: %v", err)
	}
	listBeforeCancel, err := st.List()
	if err != nil || len(listBeforeCancel) != 1 || listBeforeCancel[0].RenewDate != "2026-12-15" {
		t.Fatalf("expected updated renew date, got %+v err=%v", listBeforeCancel, err)
	}

	if err := st.Cancel(item.ID, now.Add(time.Hour)); err != nil {
		t.Fatalf("Cancel: %v", err)
	}
	if err := st.UpdateRenewDate(item.ID, "2027-01-01"); err == nil {
		t.Fatalf("expected error updating renew date of canceled subscription")
	}

	reopened, err := New(dir)
	if err != nil {
		t.Fatalf("reopen store: %v", err)
	}
	list, err := reopened.List()
	if err != nil {
		t.Fatalf("List: %v", err)
	}
	if len(list) != 1 || list[0].Status != sub.StatusCanceled || list[0].CanceledAt == nil {
		t.Fatalf("expected canceled record persisted, got %+v", list)
	}
}
