package store_test

import (
	"errors"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"sync/atomic"
	"testing"

	"pettycash/internal/ledger"
	"pettycash/internal/store"
)

func TestStorePersistenceAndPermissions(t *testing.T) {
	dataDir := filepath.Join(t.TempDir(), "data")
	st, err := store.Open(dataDir)
	if err != nil {
		t.Fatalf("Open failed: %v", err)
	}
	defer func() { _ = st.Close() }()

	if err := st.Update(func(state *ledger.State) error {
		_, err := state.SetDepartment("eng", 5000)
		return err
	}); err != nil {
		t.Fatalf("Update failed: %v", err)
	}

	dirInfo, err := os.Stat(dataDir)
	if err != nil {
		t.Fatalf("Stat dataDir failed: %v", err)
	}
	if perm := dirInfo.Mode().Perm(); perm != 0o700 {
		t.Fatalf("expected dataDir perm 0700, got %04o", perm)
	}

	for _, name := range []string{"ledger.json", ".lock"} {
		info, err := os.Stat(filepath.Join(dataDir, name))
		if err != nil {
			t.Fatalf("Stat %s failed: %v", name, err)
		}
		if perm := info.Mode().Perm(); perm != 0o600 {
			t.Fatalf("expected %s perm 0600, got %04o", name, perm)
		}
	}

	entries, err := os.ReadDir(dataDir)
	if err != nil {
		t.Fatalf("ReadDir failed: %v", err)
	}
	for _, entry := range entries {
		if strings.HasPrefix(entry.Name(), ".ledger.tmp.") {
			t.Fatalf("unexpected leftover temp file: %s", entry.Name())
		}
	}
}

func TestStoreRejectsSymlinkEscapeAndCorruption(t *testing.T) {
	outside := filepath.Join(t.TempDir(), "outside.json")
	if err := os.WriteFile(outside, []byte(`{"version":1,"departments":{},"claims":{}}`), 0o600); err != nil {
		t.Fatalf("WriteFile outside failed: %v", err)
	}

	dataDir := t.TempDir()
	if err := os.Symlink(outside, filepath.Join(dataDir, "ledger.json")); err != nil {
		t.Fatalf("Symlink failed: %v", err)
	}

	st, err := store.Open(dataDir)
	if err != nil {
		t.Fatalf("Open failed: %v", err)
	}
	defer func() { _ = st.Close() }()

	if err := st.Read(func(*ledger.State) error { return nil }); err == nil {
		t.Fatalf("expected symlink escape to be rejected by os.OpenRoot")
	}

	corruptDir := t.TempDir()
	if err := os.WriteFile(filepath.Join(corruptDir, "ledger.json"), []byte("   "), 0o600); err != nil {
		t.Fatalf("WriteFile empty failed: %v", err)
	}
	corruptStore, err := store.Open(corruptDir)
	if err != nil {
		t.Fatalf("Open corruptDir failed: %v", err)
	}
	defer func() { _ = corruptStore.Close() }()

	if err := corruptStore.Read(func(*ledger.State) error { return nil }); err == nil {
		t.Fatalf("expected empty corrupted ledger file to fail closed")
	}
}

func TestStoreConcurrentApprovalsNeverExceedBudget(t *testing.T) {
	dataDir := t.TempDir()
	st, err := store.Open(dataDir)
	if err != nil {
		t.Fatalf("Open failed: %v", err)
	}
	defer func() { _ = st.Close() }()

	const (
		totalClaims = 12
		claimAmount = 1000
		budget      = 3000
	)
	ids := make([]string, 0, totalClaims)
	if err := st.Update(func(state *ledger.State) error {
		if _, err := state.SetDepartment("eng", budget); err != nil {
			return err
		}
		for i := 0; i < totalClaims; i++ {
			c, err := state.Submit("eng", "alice", claimAmount, "2026-03", "concurrent item")
			if err != nil {
				return err
			}
			ids = append(ids, c.ID)
		}
		return nil
	}); err != nil {
		t.Fatalf("setup failed: %v", err)
	}

	var (
		wg        sync.WaitGroup
		approvedN atomic.Int32
		budgetErr atomic.Int32
	)
	for _, id := range ids {
		wg.Add(1)
		go func(claimID string) {
			defer wg.Done()
			worker, err := store.Open(dataDir)
			if err != nil {
				t.Errorf("worker Open failed: %v", err)
				return
			}
			defer func() { _ = worker.Close() }()

			err = worker.Update(func(state *ledger.State) error {
				_, aerr := state.Approve(claimID, "bob")
				return aerr
			})
			switch {
			case err == nil:
				approvedN.Add(1)
			case errors.Is(err, ledger.ErrBudgetExceeded):
				budgetErr.Add(1)
			default:
				t.Errorf("unexpected approve error: %v", err)
			}
		}(id)
	}
	wg.Wait()

	if approvedN.Load() != 3 || budgetErr.Load() != totalClaims-3 {
		t.Fatalf("expected 3 approved and %d budget exceeded; got %d and %d",
			totalClaims-3, approvedN.Load(), budgetErr.Load())
	}

	var sum ledger.Summary
	if err := st.Read(func(state *ledger.State) error {
		var rerr error
		sum, rerr = state.Summarize("eng", "2026-03")
		return rerr
	}); err != nil {
		t.Fatalf("Summarize failed: %v", err)
	}
	if sum.ApprovedTotal != budget || sum.Remaining != 0 {
		t.Fatalf("unexpected summary after concurrent approvals: %+v", sum)
	}
}

func TestStoreConcurrentVoidIsIdempotentFailClosed(t *testing.T) {
	dataDir := t.TempDir()
	st, err := store.Open(dataDir)
	if err != nil {
		t.Fatalf("Open failed: %v", err)
	}
	defer func() { _ = st.Close() }()

	var claimID string
	if err := st.Update(func(state *ledger.State) error {
		if _, err := state.SetDepartment("eng", 5000); err != nil {
			return err
		}
		c, err := state.Submit("eng", "alice", 4000, "2026-03", "equipment")
		if err != nil {
			return err
		}
		if _, err := state.Approve(c.ID, "bob"); err != nil {
			return err
		}
		claimID = c.ID
		return nil
	}); err != nil {
		t.Fatalf("setup failed: %v", err)
	}

	const workers = 8
	var (
		wg        sync.WaitGroup
		voidedN   atomic.Int32
		stateErrN atomic.Int32
	)
	for i := 0; i < workers; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			w, err := store.Open(dataDir)
			if err != nil {
				t.Errorf("worker Open failed: %v", err)
				return
			}
			defer func() { _ = w.Close() }()

			err = w.Update(func(state *ledger.State) error {
				_, verr := state.Void(claimID, "charlie", "duplicate payment")
				return verr
			})
			switch {
			case err == nil:
				voidedN.Add(1)
			case errors.Is(err, ledger.ErrInvalidState):
				stateErrN.Add(1)
			default:
				t.Errorf("unexpected void error: %v", err)
			}
		}()
	}
	wg.Wait()

	if voidedN.Load() != 1 || stateErrN.Load() != workers-1 {
		t.Fatalf("expected 1 void and %d state errors, got %d and %d", workers-1, voidedN.Load(), stateErrN.Load())
	}

	var sum ledger.Summary
	if err := st.Read(func(state *ledger.State) error {
		var rerr error
		sum, rerr = state.Summarize("eng", "2026-03")
		return rerr
	}); err != nil {
		t.Fatalf("Summarize failed: %v", err)
	}
	if sum.ApprovedTotal != 0 || sum.Remaining != 5000 {
		t.Fatalf("expected restored summary, got %+v", sum)
	}
}
