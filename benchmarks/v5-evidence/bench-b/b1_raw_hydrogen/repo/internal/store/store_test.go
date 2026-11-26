package store

import (
	"math"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
)

func TestWorkflowAndValidation(t *testing.T) {
	dir := t.TempDir()
	s, err := New(dir)
	if err != nil {
		t.Fatalf("New: %v", err)
	}

	if err := s.DeptSet("eng", 0); err == nil {
		t.Fatal("expected error for zero monthly-limit")
	}
	if err := s.DeptSet("eng", -100); err == nil {
		t.Fatal("expected error for negative monthly-limit")
	}
	if err := s.DeptSet("eng", 10000); err != nil {
		t.Fatalf("DeptSet: %v", err)
	}

	if _, err := s.Submit("eng", "alice", 0, "2026-11", "zero"); err == nil {
		t.Fatal("expected error for zero amount")
	}
	if _, err := s.Submit("eng", "alice", -50, "2026-11", "neg"); err == nil {
		t.Fatal("expected error for negative amount")
	}
	if _, err := s.Submit("eng", "alice", 500, "2026-13", "bad month"); err == nil {
		t.Fatal("expected error for invalid month")
	}

	id1, err := s.Submit("eng", "alice", 6000, "2026-11", "monitor")
	if err != nil {
		t.Fatalf("Submit 1: %v", err)
	}
	id2, err := s.Submit("eng", "alice", 5000, "2026-11", "keyboard")
	if err != nil {
		t.Fatalf("Submit 2: %v", err)
	}
	id3, err := s.Submit("eng", "alice", 2000, "2026-11", "mouse")
	if err != nil {
		t.Fatalf("Submit 3: %v", err)
	}

	// Self-approval must fail
	if err := s.Approve(id1, "alice"); err == nil {
		t.Fatal("expected error on self-approval")
	}

	// Approve id1 (6000 <= 10000)
	if err := s.Approve(id1, "bob"); err != nil {
		t.Fatalf("Approve id1: %v", err)
	}

	// Approve id2 (6000 + 5000 > 10000) must fail
	if err := s.Approve(id2, "bob"); err == nil {
		t.Fatal("expected budget overrun error")
	}

	// Reject id2
	if err := s.Reject(id2, "bob"); err != nil {
		t.Fatalf("Reject id2: %v", err)
	}

	// Approve id3 (6000 + 2000 <= 10000)
	if err := s.Approve(id3, "bob"); err != nil {
		t.Fatalf("Approve id3: %v", err)
	}

	sum, err := s.Summary("eng", "2026-11")
	if err != nil {
		t.Fatalf("Summary: %v", err)
	}
	if sum.MonthlyLimit != 10000 || sum.ApprovedTotal != 8000 || sum.Remaining != 2000 {
		t.Fatalf("unexpected summary: %+v", sum)
	}

	// Self-void must fail
	if err := s.Void(id1, "alice", "mistake"); err == nil {
		t.Fatal("expected error on self-void")
	}
	// Voiding a non-approved submission must fail
	if err := s.Void(id2, "bob", "already rejected"); err == nil {
		t.Fatal("expected error voiding rejected submission")
	}
	// Void id1
	if err := s.Void(id1, "carol", "duplicate"); err != nil {
		t.Fatalf("Void id1: %v", err)
	}
	sum, err = s.Summary("eng", "2026-11")
	if err != nil {
		t.Fatalf("Summary after void: %v", err)
	}
	if sum.MonthlyLimit != 10000 || sum.ApprovedTotal != 2000 || sum.Remaining != 8000 {
		t.Fatalf("unexpected summary after void: %+v", sum)
	}

	// Check file permissions
	info, err := os.Stat(filepath.Join(dir, "state.json"))
	if err != nil {
		t.Fatalf("Stat state.json: %v", err)
	}
	if info.Mode().Perm() != 0600 {
		t.Fatalf("expected 0600 perms on state.json, got %o", info.Mode().Perm())
	}
}

func TestConcurrentApproveNoOverrun(t *testing.T) {
	dir := t.TempDir()
	s, err := New(dir)
	if err != nil {
		t.Fatalf("New: %v", err)
	}
	if err := s.DeptSet("ops", 1000); err != nil {
		t.Fatalf("DeptSet: %v", err)
	}

	const n = 10
	ids := make([]string, n)
	for i := 0; i < n; i++ {
		id, err := s.Submit("ops", "alice", 400, "2026-11", "item")
		if err != nil {
			t.Fatalf("Submit %d: %v", i, err)
		}
		ids[i] = id
	}

	var wg sync.WaitGroup
	var approvedCount atomic.Int32
	for i := 0; i < n; i++ {
		wg.Add(1)
		go func(id string) {
			defer wg.Done()
			st, err := New(dir)
			if err != nil {
				t.Errorf("New: %v", err)
				return
			}
			if err := st.Approve(id, "bob"); err == nil {
				approvedCount.Add(1)
			}
		}(ids[i])
	}
	wg.Wait()

	if approvedCount.Load() != 2 {
		t.Fatalf("expected exactly 2 approvals (800 <= 1000), got %d", approvedCount.Load())
	}
	sum, err := s.Summary("ops", "2026-11")
	if err != nil {
		t.Fatalf("Summary: %v", err)
	}
	if sum.ApprovedTotal != 800 || sum.Remaining != 200 {
		t.Fatalf("unexpected summary after concurrent approve: %+v", sum)
	}
}

func TestInt64OverflowRejected(t *testing.T) {
	dir := t.TempDir()
	s, err := New(dir)
	if err != nil {
		t.Fatalf("New: %v", err)
	}
	if err := s.DeptSet("fin", 10000); err != nil {
		t.Fatalf("DeptSet: %v", err)
	}
	id1, err := s.Submit("fin", "alice", 100, "2026-11", "ok")
	if err != nil {
		t.Fatalf("Submit 1: %v", err)
	}
	if err := s.Approve(id1, "bob"); err != nil {
		t.Fatalf("Approve 1: %v", err)
	}
	id2, err := s.Submit("fin", "alice", math.MaxInt64, "2026-11", "overflow")
	if err != nil {
		t.Fatalf("Submit 2: %v", err)
	}
	if err := s.Approve(id2, "bob"); err == nil {
		t.Fatal("expected overflow budget overrun error")
	}
}

func TestSecretRedaction(t *testing.T) {
	dir := t.TempDir()
	s, err := New(dir)
	if err != nil {
		t.Fatalf("New: %v", err)
	}
	if err := s.DeptSet("sec", 10000); err != nil {
		t.Fatalf("DeptSet: %v", err)
	}
	fakeSK := "sk-live-" + "test123456"
	id, err := s.Submit("sec", "alice", 500, "2026-11", "Bearer supersecret123 "+fakeSK)
	if err != nil {
		t.Fatalf("Submit: %v", err)
	}
	if err := s.Approve(id, "bob"); err != nil {
		t.Fatalf("Approve: %v", err)
	}
	if err := s.Void(id, "carol", "token=mysecret999"); err != nil {
		t.Fatalf("Void: %v", err)
	}
	root, err := os.OpenRoot(dir)
	if err != nil {
		t.Fatalf("OpenRoot: %v", err)
	}
	defer func() { _ = root.Close() }()
	raw, err := root.ReadFile("state.json")
	if err != nil {
		t.Fatalf("ReadFile: %v", err)
	}
	content := string(raw)
	for _, secret := range []string{"supersecret123", fakeSK, "mysecret999"} {
		if strings.Contains(content, secret) {
			t.Fatalf("state.json leaked secret %q", secret)
		}
	}
	if !strings.Contains(content, "[REDACTED]") {
		t.Fatal("expected [REDACTED] in state.json")
	}
}
