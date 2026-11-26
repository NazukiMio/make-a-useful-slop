package store

import (
	"os"
	"path/filepath"
	"sync"
	"sync/atomic"
	"testing"

	"pettycash/internal/ledger"
)

func TestStorePermissionsAndPersistence(t *testing.T) {
	dir := filepath.Join(t.TempDir(), "data")
	st, err := New(dir)
	if err != nil {
		t.Fatalf("New failed: %v", err)
	}
	if err := st.Update(func(state *ledger.State) error {
		_, err := state.SetDepartment("ops", 5000)
		return err
	}); err != nil {
		t.Fatalf("Update failed: %v", err)
	}

	for _, name := range []string{"ledger.json", "ledger.lock"} {
		info, err := os.Stat(filepath.Join(dir, name))
		if err != nil {
			t.Fatalf("Stat(%s) failed: %v", name, err)
		}
		if perm := info.Mode().Perm(); perm != 0o600 {
			t.Fatalf("%s perm = %o, want 0600", name, perm)
		}
	}

	looseDir := os.FileMode(0o700) | 0o055
	if err := os.Chmod(dir, looseDir); err != nil {
		t.Fatalf("Chmod dir failed: %v", err)
	}
	looseFile := os.FileMode(0o600) | 0o044
	for _, name := range []string{"ledger.json", "ledger.lock"} {
		if err := os.Chmod(filepath.Join(dir, name), looseFile); err != nil {
			t.Fatalf("Chmod %s failed: %v", name, err)
		}
	}
	if err := st.Update(func(state *ledger.State) error {
		_, err := state.SetDepartment("ops", 6000)
		return err
	}); err != nil {
		t.Fatalf("Update after chmod failed: %v", err)
	}
	dirInfo, err := os.Stat(dir)
	if err != nil {
		t.Fatalf("Stat dir failed: %v", err)
	}
	if perm := dirInfo.Mode().Perm(); perm != 0o700 {
		t.Fatalf("dir perm = %o, want 0700", perm)
	}
	for _, name := range []string{"ledger.json", "ledger.lock"} {
		info, err := os.Stat(filepath.Join(dir, name))
		if err != nil {
			t.Fatalf("Stat(%s) after re-harden failed: %v", name, err)
		}
		if perm := info.Mode().Perm(); perm != 0o600 {
			t.Fatalf("%s perm after re-harden = %o, want 0600", name, perm)
		}
	}

	var gotLimit int64
	if err := st.Read(func(state *ledger.State) error {
		sum, err := state.MonthlySummary("ops", "2026-05")
		if err != nil {
			return err
		}
		gotLimit = sum.MonthlyLimit
		return nil
	}); err != nil {
		t.Fatalf("Read failed: %v", err)
	}
	if gotLimit != 6000 {
		t.Fatalf("gotLimit = %d, want 6000", gotLimit)
	}
}

func TestStoreConcurrentApprovalsRespectBudget(t *testing.T) {
	dir := t.TempDir()
	st, err := New(dir)
	if err != nil {
		t.Fatalf("New failed: %v", err)
	}

	const workers = 10
	claimIDs := make([]string, workers)
	if err := st.Update(func(state *ledger.State) error {
		if _, err := state.SetDepartment("eng", 3000); err != nil {
			return err
		}
		for i := range workers {
			c, err := state.SubmitClaim("eng", "alice", 1000, "2026-06", "coffee")
			if err != nil {
				return err
			}
			claimIDs[i] = c.ID
		}
		return nil
	}); err != nil {
		t.Fatalf("setup failed: %v", err)
	}

	var approvedCount atomic.Int32
	var wg sync.WaitGroup
	for i := range workers {
		wg.Add(1)
		go func(id string) {
			defer wg.Done()
			err := st.Update(func(state *ledger.State) error {
				_, err := state.ApproveClaim(id, "bob")
				return err
			})
			if err == nil {
				approvedCount.Add(1)
			}
		}(claimIDs[i])
	}
	wg.Wait()

	if got := approvedCount.Load(); got != 3 {
		t.Fatalf("approvedCount = %d, want 3", got)
	}

	var sum ledger.Summary
	if err := st.Read(func(state *ledger.State) error {
		var err error
		sum, err = state.MonthlySummary("eng", "2026-06")
		return err
	}); err != nil {
		t.Fatalf("Read failed: %v", err)
	}
	if sum.ApprovedTotal != 3000 || sum.Remaining != 0 {
		t.Fatalf("unexpected summary after concurrent approvals: %+v", sum)
	}
}
