package main

import (
	"bytes"
	"encoding/json"
	"path/filepath"
	"sync"
	"sync/atomic"
	"testing"

	"pettycash/internal/cli"
)

func execCLI(args ...string) (int, string, string) {
	var stdout, stderr bytes.Buffer
	code := cli.Run(args, &stdout, &stderr)
	return code, stdout.String(), stderr.String()
}

func TestMainConcurrentApproveAndVoid(t *testing.T) {
	dataDir := filepath.Join(t.TempDir(), "data")

	// Set monthly limit to 10000 cents.
	if code, _, stderr := execCLI("dept-set", "--data-dir", dataDir, "--dept", "eng", "--monthly-limit", "10000"); code != 0 {
		t.Fatalf("dept-set failed (%d): %s", code, stderr)
	}

	// Submit 12 requests of 4000 cents each (at most 2 = 8000 cents can be approved).
	ids := make([]string, 12)
	for i := range ids {
		code, stdout, stderr := execCLI(
			"submit",
			"--data-dir", dataDir,
			"--dept", "eng",
			"--user", "alice",
			"--amount", "4000",
			"--month", "2026-08",
			"--note", "server credits",
		)
		if code != 0 {
			t.Fatalf("submit %d failed (%d): %s", i, code, stderr)
		}
		var resp struct {
			ID string `json:"id"`
		}
		if err := json.Unmarshal([]byte(stdout), &resp); err != nil {
			t.Fatalf("unmarshal submit %d (%q): %v", i, stdout, err)
		}
		ids[i] = resp.ID
	}

	// Race 12 concurrent approve calls.
	var (
		wg       sync.WaitGroup
		approved atomic.Int64
	)
	start := make(chan struct{})
	for _, id := range ids {
		wg.Add(1)
		go func(subID string) {
			defer wg.Done()
			<-start
			if code, _, _ := execCLI("approve", "--data-dir", dataDir, "--id", subID, "--approver", "bob"); code == 0 {
				approved.Add(1)
			}
		}(id)
	}
	close(start)
	wg.Wait()

	if approved.Load() != 2 {
		t.Fatalf("expected exactly 2 approved concurrently, got %d", approved.Load())
	}

	// Verify summary after approvals.
	code, stdout, stderr := execCLI("summary", "--data-dir", dataDir, "--dept", "eng", "--month", "2026-08")
	if code != 0 {
		t.Fatalf("summary failed (%d): %s", code, stderr)
	}
	var sum struct {
		MonthlyLimit  int64 `json:"monthly_limit"`
		ApprovedTotal int64 `json:"approved_total"`
		Remaining     int64 `json:"remaining"`
	}
	if err := json.Unmarshal([]byte(stdout), &sum); err != nil {
		t.Fatalf("unmarshal summary (%q): %v", stdout, err)
	}
	if sum.MonthlyLimit != 10000 || sum.ApprovedTotal != 8000 || sum.Remaining != 2000 {
		t.Fatalf("unexpected summary: %+v", sum)
	}

	// Race concurrent void calls on all 12 IDs (2 attempts each): only the 2 approved ones can succeed once.
	var voided atomic.Int64
	startVoid := make(chan struct{})
	for _, id := range ids {
		for attempt := 0; attempt < 2; attempt++ {
			wg.Add(1)
			go func(subID string) {
				defer wg.Done()
				<-startVoid
				if code, _, _ := execCLI("void", "--data-dir", dataDir, "--id", subID, "--approver", "carol", "--reason", "refund"); code == 0 {
					voided.Add(1)
				}
			}(id)
		}
	}
	close(startVoid)
	wg.Wait()

	if voided.Load() != 2 {
		t.Fatalf("expected exactly 2 voided concurrently, got %d", voided.Load())
	}

	// Final summary should show full budget restored.
	code, stdout, stderr = execCLI("summary", "--data-dir", dataDir, "--dept", "eng", "--month", "2026-08")
	if code != 0 {
		t.Fatalf("summary after void failed (%d): %s", code, stderr)
	}
	if err := json.Unmarshal([]byte(stdout), &sum); err != nil {
		t.Fatalf("unmarshal summary after void (%q): %v", stdout, err)
	}
	if sum.MonthlyLimit != 10000 || sum.ApprovedTotal != 0 || sum.Remaining != 10000 {
		t.Fatalf("unexpected summary after void: %+v", sum)
	}
}
