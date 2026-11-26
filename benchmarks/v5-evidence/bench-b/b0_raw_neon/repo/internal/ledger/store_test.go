package ledger

import (
	"errors"
	"io"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
)

func readFileInDir(t *testing.T, dir, name string) string {
	t.Helper()
	root, err := os.OpenRoot(dir)
	if err != nil {
		t.Fatalf("OpenRoot %s: %v", dir, err)
	}
	defer func() {
		if err := root.Close(); err != nil {
			t.Errorf("close root: %v", err)
		}
	}()
	f, err := root.Open(name)
	if err != nil {
		t.Fatalf("open %s: %v", name, err)
	}
	data, err := io.ReadAll(f)
	if cerr := f.Close(); cerr != nil {
		t.Errorf("close %s: %v", name, cerr)
	}
	if err != nil {
		t.Fatalf("read %s: %v", name, err)
	}
	return string(data)
}

func TestLedgerWorkflowAndValidation(t *testing.T) {
	dir := filepath.Join(t.TempDir(), "data")
	store, err := NewStore(dir)
	if err != nil {
		t.Fatalf("NewStore: %v", err)
	}

	// Reject non-positive limits.
	if _, err := store.DeptSet("eng", 0); !errors.Is(err, ErrInvalidInput) {
		t.Fatalf("expected ErrInvalidInput for 0 limit, got %v", err)
	}
	if _, err := store.DeptSet("eng", -500); !errors.Is(err, ErrInvalidInput) {
		t.Fatalf("expected ErrInvalidInput for negative limit, got %v", err)
	}

	// Set department limit.
	d, err := store.DeptSet("eng", 10000)
	if err != nil {
		t.Fatalf("DeptSet: %v", err)
	}
	if d.MonthlyLimit != 10000 {
		t.Fatalf("expected limit 10000, got %d", d.MonthlyLimit)
	}

	// Reject non-positive amounts and bad months.
	if _, err := store.Submit("eng", "alice", 0, "2026-03", "coffee"); !errors.Is(err, ErrInvalidInput) {
		t.Fatalf("expected ErrInvalidInput for 0 amount, got %v", err)
	}
	if _, err := store.Submit("eng", "alice", -10, "2026-03", "coffee"); !errors.Is(err, ErrInvalidInput) {
		t.Fatalf("expected ErrInvalidInput for negative amount, got %v", err)
	}
	if _, err := store.Submit("eng", "alice", 500, "2026-13", "coffee"); !errors.Is(err, ErrInvalidInput) {
		t.Fatalf("expected ErrInvalidInput for invalid month, got %v", err)
	}
	if _, err := store.Submit("unknown", "alice", 500, "2026-03", "coffee"); !errors.Is(err, ErrDeptNotFound) {
		t.Fatalf("expected ErrDeptNotFound, got %v", err)
	}

	// Submit two expenses in 2026-03 and one in 2026-04.
	sub1, err := store.Submit("eng", "alice", 6000, "2026-03", "team lunch")
	if err != nil {
		t.Fatalf("Submit sub1: %v", err)
	}
	sub2, err := store.Submit("eng", "alice", 5000, "2026-03", "monitors")
	if err != nil {
		t.Fatalf("Submit sub2: %v", err)
	}
	sub3, err := store.Submit("eng", "alice", 9000, "2026-04", "next month")
	if err != nil {
		t.Fatalf("Submit sub3: %v", err)
	}

	// Self-approval must be rejected (including case-insensitive).
	if _, err := store.Approve(sub1.ID, "alice"); !errors.Is(err, ErrSelfApproval) {
		t.Fatalf("expected ErrSelfApproval, got %v", err)
	}
	if _, err := store.Approve(sub1.ID, "ALICE"); !errors.Is(err, ErrSelfApproval) {
		t.Fatalf("expected case-insensitive ErrSelfApproval, got %v", err)
	}

	// Approve sub1.
	if _, err := store.Approve(sub1.ID, "bob"); err != nil {
		t.Fatalf("Approve sub1: %v", err)
	}

	// Double-approve fails.
	if _, err := store.Approve(sub1.ID, "carol"); !errors.Is(err, ErrInvalidState) {
		t.Fatalf("expected ErrInvalidState on double approve, got %v", err)
	}

	// Approving sub2 exceeds 2026-03 budget (6000 + 5000 > 10000).
	if _, err := store.Approve(sub2.ID, "bob"); !errors.Is(err, ErrBudgetExceeded) {
		t.Fatalf("expected ErrBudgetExceeded, got %v", err)
	}

	// Reject sub2 succeeds, then rejecting again fails.
	if _, err := store.Reject(sub2.ID, "bob"); err != nil {
		t.Fatalf("Reject sub2: %v", err)
	}
	if _, err := store.Reject(sub2.ID, "bob"); !errors.Is(err, ErrInvalidState) {
		t.Fatalf("expected ErrInvalidState on double reject, got %v", err)
	}

	// Approving sub3 in 2026-04 succeeds (independent month budget).
	if _, err := store.Approve(sub3.ID, "bob"); err != nil {
		t.Fatalf("Approve sub3: %v", err)
	}

	// Verify summaries.
	sumMar, err := store.Summary("eng", "2026-03")
	if err != nil {
		t.Fatalf("Summary 2026-03: %v", err)
	}
	if sumMar.MonthlyLimit != 10000 || sumMar.ApprovedTotal != 6000 || sumMar.Remaining != 4000 {
		t.Fatalf("unexpected 2026-03 summary: %+v", sumMar)
	}

	sumApr, err := store.Summary("eng", "2026-04")
	if err != nil {
		t.Fatalf("Summary 2026-04: %v", err)
	}
	if sumApr.MonthlyLimit != 10000 || sumApr.ApprovedTotal != 9000 || sumApr.Remaining != 1000 {
		t.Fatalf("unexpected 2026-04 summary: %+v", sumApr)
	}
}

func TestConcurrentApproveNoOverrun(t *testing.T) {
	dir := filepath.Join(t.TempDir(), "data")
	store, err := NewStore(dir)
	if err != nil {
		t.Fatalf("NewStore: %v", err)
	}

	if _, err := store.DeptSet("ops", 10000); err != nil {
		t.Fatalf("DeptSet: %v", err)
	}

	// Create 20 submissions of 3000 cents each; at most 3 (9000 cents) may succeed.
	ids := make([]string, 20)
	for i := range ids {
		sub, err := store.Submit("ops", "requester", 3000, "2026-05", "item")
		if err != nil {
			t.Fatalf("Submit %d: %v", i, err)
		}
		ids[i] = sub.ID
	}

	var (
		wg        sync.WaitGroup
		succeeded atomic.Int64
	)
	start := make(chan struct{})
	for _, id := range ids {
		wg.Add(1)
		go func(subID string) {
			defer wg.Done()
			<-start
			if _, err := store.Approve(subID, "manager"); err == nil {
				succeeded.Add(1)
			}
		}(id)
	}
	close(start)
	wg.Wait()

	if succeeded.Load() != 3 {
		t.Fatalf("expected exactly 3 approvals, got %d", succeeded.Load())
	}

	sum, err := store.Summary("ops", "2026-05")
	if err != nil {
		t.Fatalf("Summary: %v", err)
	}
	if sum.ApprovedTotal != 9000 || sum.Remaining != 1000 {
		t.Fatalf("unexpected summary after concurrent approvals: %+v", sum)
	}
}

func TestStoragePrivacyAndPermissions(t *testing.T) {
	dir := filepath.Join(t.TempDir(), "private-data")
	store, err := NewStore(dir)
	if err != nil {
		t.Fatalf("NewStore: %v", err)
	}
	if _, err := store.DeptSet("sec", 50000); err != nil {
		t.Fatalf("DeptSet: %v", err)
	}

	fakeKey := strings.Join([]string{"sk", "live", "supersecret99887766"}, "_")
	fakeJWTHead := strings.Join([]string{"eyJ", "hbGciOiJIUzI1NiJ9"}, "")
	fakeJWT := strings.Join([]string{fakeJWTHead, strings.Join([]string{"eyJ", "1IjoiMSJ9"}, ""), "abcdef123456"}, ".")
	secretNote := "cloud invoice api_key=" + fakeKey + " Bearer " + fakeJWT
	if _, err := store.Submit("sec", "alice", 1500, "2026-06", secretNote); err != nil {
		t.Fatalf("Submit: %v", err)
	}

	// Check directory permissions (owner-only 0700).
	dirInfo, err := os.Stat(dir)
	if err != nil {
		t.Fatalf("Stat data dir: %v", err)
	}
	if perm := dirInfo.Mode().Perm(); perm&0o077 != 0 {
		t.Fatalf("data dir permissions too broad: %04o", perm)
	}

	// Check file permissions (owner-only 0600) and verify secrets are not stored in plaintext.
	entries, err := os.ReadDir(dir)
	if err != nil {
		t.Fatalf("ReadDir: %v", err)
	}
	for _, entry := range entries {
		p := filepath.Join(dir, entry.Name())
		info, err := os.Stat(p)
		if err != nil {
			t.Fatalf("Stat %s: %v", p, err)
		}
		if perm := info.Mode().Perm(); perm&0o077 != 0 {
			t.Fatalf("file %s permissions too broad: %04o", entry.Name(), perm)
		}
		text := readFileInDir(t, dir, entry.Name())
		for _, leaked := range []string{fakeKey, fakeJWTHead} {
			if strings.Contains(text, leaked) {
				t.Fatalf("sensitive token %q leaked in %s", leaked, entry.Name())
			}
		}
	}
}

func TestVoidWorkflowAndBudgetRestore(t *testing.T) {
	dir := filepath.Join(t.TempDir(), "data")
	store, err := NewStore(dir)
	if err != nil {
		t.Fatalf("NewStore: %v", err)
	}

	if _, err := store.DeptSet("eng", 10000); err != nil {
		t.Fatalf("DeptSet: %v", err)
	}

	// Submit expenses across two months.
	subMar1, err := store.Submit("eng", "alice", 7000, "2026-03", "hotel")
	if err != nil {
		t.Fatalf("Submit subMar1: %v", err)
	}
	subMar2, err := store.Submit("eng", "alice", 5000, "2026-03", "flight")
	if err != nil {
		t.Fatalf("Submit subMar2: %v", err)
	}
	subApr1, err := store.Submit("eng", "alice", 4000, "2026-04", "conference")
	if err != nil {
		t.Fatalf("Submit subApr1: %v", err)
	}
	subRej, err := store.Submit("eng", "alice", 2000, "2026-03", "misc")
	if err != nil {
		t.Fatalf("Submit subRej: %v", err)
	}

	// Cannot void a pending submission.
	if _, err := store.Void(subMar1.ID, "bob", "not yet approved"); !errors.Is(err, ErrInvalidState) {
		t.Fatalf("expected ErrInvalidState voiding pending, got %v", err)
	}

	// Reject subRej; cannot void a rejected submission.
	if _, err := store.Reject(subRej.ID, "bob"); err != nil {
		t.Fatalf("Reject: %v", err)
	}
	if _, err := store.Void(subRej.ID, "bob", "already rejected"); !errors.Is(err, ErrInvalidState) {
		t.Fatalf("expected ErrInvalidState voiding rejected, got %v", err)
	}

	// Approve subMar1 (7000) and subApr1 (4000).
	if _, err := store.Approve(subMar1.ID, "bob"); err != nil {
		t.Fatalf("Approve subMar1: %v", err)
	}
	if _, err := store.Approve(subApr1.ID, "bob"); err != nil {
		t.Fatalf("Approve subApr1: %v", err)
	}

	// subMar2 (5000) cannot be approved yet (7000+5000 > 10000).
	if _, err := store.Approve(subMar2.ID, "bob"); !errors.Is(err, ErrBudgetExceeded) {
		t.Fatalf("expected ErrBudgetExceeded before void, got %v", err)
	}

	// Self-void is forbidden (case-insensitive).
	if _, err := store.Void(subMar1.ID, "alice", "cancelled trip"); !errors.Is(err, ErrSelfVoid) {
		t.Fatalf("expected ErrSelfVoid, got %v", err)
	}
	if _, err := store.Void(subMar1.ID, "ALICE", "cancelled trip"); !errors.Is(err, ErrSelfVoid) {
		t.Fatalf("expected case-insensitive ErrSelfVoid, got %v", err)
	}

	// Empty reason is rejected.
	if _, err := store.Void(subMar1.ID, "bob", "   "); !errors.Is(err, ErrInvalidInput) {
		t.Fatalf("expected ErrInvalidInput for empty reason, got %v", err)
	}

	// Void subMar1 with sensitive token in reason -> redacted in storage, refunded to 2026-03.
	fakeVoidKey := strings.Join([]string{"sk", "live", "voidsecret123456"}, "_")
	voided, err := store.Void(subMar1.ID, "carol", "duplicate invoice api_key="+fakeVoidKey)
	if err != nil {
		t.Fatalf("Void subMar1: %v", err)
	}
	if voided.Status != StatusVoided || voided.VoidedBy != "carol" {
		t.Fatalf("unexpected voided submission: %+v", voided)
	}
	if strings.Contains(voided.VoidReason, fakeVoidKey) {
		t.Fatalf("secret leaked in void reason: %q", voided.VoidReason)
	}

	// Cannot void twice or re-approve or reject a voided submission.
	if _, err := store.Void(subMar1.ID, "bob", "again"); !errors.Is(err, ErrInvalidState) {
		t.Fatalf("expected ErrInvalidState on double void, got %v", err)
	}
	if _, err := store.Approve(subMar1.ID, "bob"); !errors.Is(err, ErrInvalidState) {
		t.Fatalf("expected ErrInvalidState re-approving voided, got %v", err)
	}
	if _, err := store.Reject(subMar1.ID, "bob"); !errors.Is(err, ErrInvalidState) {
		t.Fatalf("expected ErrInvalidState rejecting voided, got %v", err)
	}

	// 2026-03 summary reflects restored budget; 2026-04 summary is untouched.
	sumMar, err := store.Summary("eng", "2026-03")
	if err != nil {
		t.Fatalf("Summary 2026-03: %v", err)
	}
	if sumMar.ApprovedTotal != 0 || sumMar.Remaining != 10000 {
		t.Fatalf("expected 2026-03 budget restored, got %+v", sumMar)
	}
	sumApr, err := store.Summary("eng", "2026-04")
	if err != nil {
		t.Fatalf("Summary 2026-04: %v", err)
	}
	if sumApr.ApprovedTotal != 4000 || sumApr.Remaining != 6000 {
		t.Fatalf("expected 2026-04 budget unchanged, got %+v", sumApr)
	}

	// Now subMar2 (5000) can be approved using the restored 2026-03 budget.
	if _, err := store.Approve(subMar2.ID, "bob"); err != nil {
		t.Fatalf("Approve subMar2 after void: %v", err)
	}
	sumMar, err = store.Summary("eng", "2026-03")
	if err != nil {
		t.Fatalf("Summary 2026-03 after re-use: %v", err)
	}
	if sumMar.ApprovedTotal != 5000 || sumMar.Remaining != 5000 {
		t.Fatalf("unexpected 2026-03 summary after subMar2 approval: %+v", sumMar)
	}

	// Verify secret from void reason is not in persisted state file.
	rawState := readFileInDir(t, dir, stateFileName)
	if strings.Contains(rawState, fakeVoidKey) {
		t.Fatalf("void reason secret leaked to state.json")
	}
}
