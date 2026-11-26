package store

import (
	"errors"
	"os"
	"path/filepath"
	"sync"
	"sync/atomic"
	"testing"

	"pettycash/internal/domain"
)

func TestPermissionsEnforced(t *testing.T) {
	dir := filepath.Join(t.TempDir(), "data")
	if err := os.MkdirAll(dir, 0o750); err != nil {
		t.Fatal(err)
	}

	err := WithLock(dir, true, func(l *domain.Ledger) error {
		return l.SetDepartment("eng", 10000)
	})
	if err != nil {
		t.Fatal(err)
	}

	dirInfo, err := os.Stat(dir)
	if err != nil {
		t.Fatal(err)
	}
	if dirInfo.Mode().Perm() != 0o700 {
		t.Fatalf("expected dir perm 0700, got %04o", dirInfo.Mode().Perm())
	}

	for _, name := range []string{ledgerFileName, lockFileName} {
		fi, err := os.Stat(filepath.Join(dir, name))
		if err != nil {
			t.Fatal(err)
		}
		if fi.Mode().Perm() != 0o600 {
			t.Fatalf("%s: expected perm 0600, got %04o", name, fi.Mode().Perm())
		}
	}

	loosePerm := os.FileMode(0o600)
	loosePerm |= 0o044
	if err := os.Chmod(filepath.Join(dir, ledgerFileName), loosePerm); err != nil {
		t.Fatal(err)
	}
	if err := WithLock(dir, false, func(l *domain.Ledger) error { return nil }); err != nil {
		t.Fatal(err)
	}
	fi, err := os.Stat(filepath.Join(dir, ledgerFileName))
	if err != nil {
		t.Fatal(err)
	}
	if fi.Mode().Perm() != 0o600 {
		t.Fatalf("expected Chmod to re-enforce 0600 on read, got %04o", fi.Mode().Perm())
	}
}

func TestSymlinkEscapeBlocked(t *testing.T) {
	outside := filepath.Join(t.TempDir(), "outside.json")
	if err := os.WriteFile(outside, []byte(`{"departments":{"eng":100}}`), 0o600); err != nil {
		t.Fatal(err)
	}
	dir := filepath.Join(t.TempDir(), "data")
	if err := os.MkdirAll(dir, 0o700); err != nil {
		t.Fatal(err)
	}
	if err := os.Symlink(outside, filepath.Join(dir, ledgerFileName)); err != nil {
		t.Fatal(err)
	}

	err := WithLock(dir, false, func(l *domain.Ledger) error { return nil })
	if !errors.Is(err, ErrStoreIO) {
		t.Fatalf("expected ErrStoreIO on symlink escape, got %v", err)
	}
}

func TestCorruptLedgerRejected(t *testing.T) {
	dir := filepath.Join(t.TempDir(), "data")
	if err := os.MkdirAll(dir, 0o700); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(dir, ledgerFileName), []byte("{bad json"), 0o600); err != nil {
		t.Fatal(err)
	}
	err := WithLock(dir, false, func(l *domain.Ledger) error { return nil })
	if !errors.Is(err, ErrCorruptLedger) {
		t.Fatalf("expected ErrCorruptLedger, got %v", err)
	}
}

func TestConcurrentApprovalsRespectBudget(t *testing.T) {
	dir := filepath.Join(t.TempDir(), "data")
	const workers = 10
	ids := make([]string, workers)

	err := WithLock(dir, true, func(l *domain.Ledger) error {
		if err := l.SetDepartment("eng", 3000); err != nil {
			return err
		}
		for i := 0; i < workers; i++ {
			id, err := l.Submit("eng", "alice", 1000, "2026-05", "item")
			if err != nil {
				return err
			}
			ids[i] = id
		}
		return nil
	})
	if err != nil {
		t.Fatal(err)
	}

	var approvedCount atomic.Int64
	var wg sync.WaitGroup
	for _, id := range ids {
		wg.Add(1)
		go func(reqID string) {
			defer wg.Done()
			err := WithLock(dir, true, func(l *domain.Ledger) error {
				return l.Approve(reqID, "bob")
			})
			if err == nil {
				approvedCount.Add(1)
			} else if !errors.Is(err, domain.ErrBudgetExceeded) {
				t.Errorf("unexpected error approving %s: %v", reqID, err)
			}
		}(id)
	}
	wg.Wait()

	if approvedCount.Load() != 3 {
		t.Fatalf("expected exactly 3 approvals within budget, got %d", approvedCount.Load())
	}

	var sum domain.Summary
	err = WithLock(dir, false, func(l *domain.Ledger) error {
		var serr error
		sum, serr = l.Summary("eng", "2026-05")
		return serr
	})
	if err != nil {
		t.Fatal(err)
	}
	if sum.ApprovedTotal != 3000 || sum.Remaining != 0 {
		t.Fatalf("unexpected summary after concurrent approvals: %+v", sum)
	}
}
