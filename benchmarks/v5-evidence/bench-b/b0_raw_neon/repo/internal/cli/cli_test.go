package cli

import (
	"bytes"
	"encoding/json"
	"path/filepath"
	"strings"
	"testing"
)

func runCLI(args ...string) (int, string, string) {
	var out, errBuf bytes.Buffer
	code := Run(args, &out, &errBuf)
	return code, out.String(), errBuf.String()
}

func TestCLIContract(t *testing.T) {
	dir := filepath.Join(t.TempDir(), "data")
	fakeGH := strings.Join([]string{"ghp", "1234567890abcdef", "1234567890abcdef1234"}, "_")
	fakeVoidKey := strings.Join([]string{"sk", "live", "abc1234567890def"}, "_")

	// dept-set
	code, _, stderr := runCLI("dept-set", "--data-dir", dir, "--dept", "design", "--monthly-limit", "25000")
	if code != 0 {
		t.Fatalf("dept-set failed (%d): %s", code, stderr)
	}

	// submit
	code, stdout, stderr := runCLI(
		"submit",
		"--data-dir", dir,
		"--dept", "design",
		"--user", "alice",
		"--amount", "7500",
		"--month", "2026-07",
		"--note", "figma seats token="+fakeGH,
	)
	if code != 0 {
		t.Fatalf("submit failed (%d): %s", code, stderr)
	}
	if strings.Contains(stdout, "ghp_") || strings.Contains(stderr, "ghp_") {
		t.Fatalf("secret leaked to CLI output: stdout=%q stderr=%q", stdout, stderr)
	}
	var submitResp struct {
		ID string `json:"id"`
	}
	if err := json.Unmarshal([]byte(stdout), &submitResp); err != nil {
		t.Fatalf("invalid submit JSON %q: %v", stdout, err)
	}
	if submitResp.ID == "" {
		t.Fatalf("expected non-empty id in submit response: %q", stdout)
	}

	// self-approve fails
	code, _, stderr = runCLI("approve", "--data-dir", dir, "--id", submitResp.ID, "--approver", "alice")
	if code == 0 {
		t.Fatalf("expected self-approve to fail")
	}
	if stderr == "" {
		t.Fatalf("expected error message on stderr")
	}

	// approve by another user succeeds
	code, _, stderr = runCLI("approve", "--data-dir", dir, "--id", submitResp.ID, "--approver", "bob")
	if code != 0 {
		t.Fatalf("approve failed (%d): %s", code, stderr)
	}

	// submit another and reject it
	code, stdout, stderr = runCLI(
		"submit",
		"--data-dir", dir,
		"--dept", "design",
		"--user", "alice",
		"--amount", "5000",
		"--month", "2026-07",
		"--note", "extra monitor",
	)
	if code != 0 {
		t.Fatalf("second submit failed (%d): %s", code, stderr)
	}
	var submit2 struct {
		ID string `json:"id"`
	}
	if err := json.Unmarshal([]byte(stdout), &submit2); err != nil {
		t.Fatalf("invalid second submit JSON: %v", err)
	}
	code, _, stderr = runCLI("reject", "--data-dir", dir, "--id", submit2.ID, "--approver", "bob")
	if code != 0 {
		t.Fatalf("reject failed (%d): %s", code, stderr)
	}

	// summary
	code, stdout, stderr = runCLI("summary", "--data-dir", dir, "--dept", "design", "--month", "2026-07")
	if code != 0 {
		t.Fatalf("summary failed (%d): %s", code, stderr)
	}
	var sumResp struct {
		MonthlyLimit  int64 `json:"monthly_limit"`
		ApprovedTotal int64 `json:"approved_total"`
		Remaining     int64 `json:"remaining"`
	}
	if err := json.Unmarshal([]byte(stdout), &sumResp); err != nil {
		t.Fatalf("invalid summary JSON %q: %v", stdout, err)
	}
	if sumResp.MonthlyLimit != 25000 || sumResp.ApprovedTotal != 7500 || sumResp.Remaining != 17500 {
		t.Fatalf("unexpected summary: %+v", sumResp)
	}

	// self-void fails
	code, _, stderr = runCLI("void", "--data-dir", dir, "--id", submitResp.ID, "--approver", "alice", "--reason", "self cancel")
	if code == 0 {
		t.Fatalf("expected self-void to fail")
	}
	if stderr == "" {
		t.Fatalf("expected error message on stderr for self-void")
	}

	// void by approver succeeds and restores summary budget
	code, stdout, stderr = runCLI("void", "--data-dir", dir, "--id", submitResp.ID, "--approver", "carol", "--reason", "duplicate token="+fakeVoidKey)
	if code != 0 {
		t.Fatalf("void failed (%d): %s", code, stderr)
	}
	if strings.Contains(stdout, fakeVoidKey) || strings.Contains(stderr, fakeVoidKey) {
		t.Fatalf("secret leaked in void output: stdout=%q stderr=%q", stdout, stderr)
	}

	// summary after void reflects restored budget
	code, stdout, stderr = runCLI("summary", "--data-dir", dir, "--dept", "design", "--month", "2026-07")
	if code != 0 {
		t.Fatalf("summary after void failed (%d): %s", code, stderr)
	}
	if err := json.Unmarshal([]byte(stdout), &sumResp); err != nil {
		t.Fatalf("invalid summary JSON after void %q: %v", stdout, err)
	}
	if sumResp.MonthlyLimit != 25000 || sumResp.ApprovedTotal != 0 || sumResp.Remaining != 25000 {
		t.Fatalf("unexpected summary after void: %+v", sumResp)
	}
}

func TestCLIErrorRedactionAndEdgeCases(t *testing.T) {
	// Missing subcommand
	code, _, stderr := runCLI()
	if code == 0 || stderr == "" {
		t.Fatalf("expected error on missing subcommand")
	}

	// Unknown subcommand with secret-like text shouldn't leak secret
	fakeErrKey := strings.Join([]string{"sk", "live", "abc1234567890xyz"}, "_")
	code, _, stderr = runCLI("api_key=" + fakeErrKey)
	if code == 0 {
		t.Fatalf("expected error on unknown subcommand")
	}
	if strings.Contains(stderr, fakeErrKey) {
		t.Fatalf("secret leaked in stderr: %q", stderr)
	}
}
