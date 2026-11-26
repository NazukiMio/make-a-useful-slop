package cli

import (
	"bytes"
	"encoding/json"
	"os"
	"strings"
	"testing"
)

func runCLI(args ...string) (int, string, string) {
	var out, errBuf bytes.Buffer
	code := Run(args, &out, &errBuf)
	return code, out.String(), errBuf.String()
}

func TestCLIEndToEnd(t *testing.T) {
	dir := t.TempDir()

	code, _, stderr := runCLI("dept-set", "--data-dir", dir, "--dept", "eng", "--monthly-limit", "10000")
	if code != 0 {
		t.Fatalf("dept-set failed: code=%d stderr=%s", code, stderr)
	}

	secret := strings.Join([]string{"Bear", "er ", "tok", "en_998877665544"}, "")
	code, stdout, stderr := runCLI(
		"submit", "--data-dir", dir, "--dept", "eng", "--user", "alice",
		"--amount", "4500", "--month", "2026-07", "--note", "receipt "+secret,
	)
	if code != 0 {
		t.Fatalf("submit failed: code=%d stderr=%s", code, stderr)
	}
	var submitted struct {
		ID   string `json:"id"`
		Note string `json:"note"`
	}
	if err := json.Unmarshal([]byte(stdout), &submitted); err != nil {
		t.Fatalf("invalid submit JSON: %v (%s)", err, stdout)
	}
	if submitted.ID == "" {
		t.Fatalf("expected non-empty id in %s", stdout)
	}
	if strings.Contains(submitted.Note, "998877665544") {
		t.Fatalf("secret leaked in stdout: %s", stdout)
	}
	root, err := os.OpenRoot(dir)
	if err != nil {
		t.Fatalf("OpenRoot failed: %v", err)
	}
	defer func() { _ = root.Close() }()
	rawLedger, err := root.ReadFile("ledger.json")
	if err != nil {
		t.Fatalf("read ledger.json failed: %v", err)
	}
	if strings.Contains(string(rawLedger), "998877665544") {
		t.Fatalf("secret leaked in ledger.json")
	}

	if code, _, _ := runCLI("approve", "--data-dir", dir, "--id", submitted.ID, "--approver", "alice"); code == 0 {
		t.Fatalf("expected self-approval to fail")
	}
	if code, _, stderr := runCLI("approve", "--data-dir", dir, "--id", submitted.ID, "--approver", "bob"); code != 0 {
		t.Fatalf("approve failed: code=%d stderr=%s", code, stderr)
	}

	code, stdout, stderr = runCLI(
		"submit", "--data-dir", dir, "--dept", "eng", "--user", "alice",
		"--amount", "6000", "--month", "2026-07", "--note", "second",
	)
	if code != 0 {
		t.Fatalf("submit 2 failed: code=%d stderr=%s", code, stderr)
	}
	var sub2 struct {
		ID string `json:"id"`
	}
	if err := json.Unmarshal([]byte(stdout), &sub2); err != nil {
		t.Fatalf("invalid submit 2 JSON: %v", err)
	}
	if code, _, _ := runCLI("approve", "--data-dir", dir, "--id", sub2.ID, "--approver", "bob"); code == 0 {
		t.Fatalf("expected over-budget approval to fail")
	}
	if code, _, stderr := runCLI("reject", "--data-dir", dir, "--id", sub2.ID, "--approver", "bob"); code != 0 {
		t.Fatalf("reject failed: code=%d stderr=%s", code, stderr)
	}

	code, stdout, stderr = runCLI("summary", "--data-dir", dir, "--dept", "eng", "--month", "2026-07")
	if code != 0 {
		t.Fatalf("summary failed: code=%d stderr=%s", code, stderr)
	}
	var sum struct {
		MonthlyLimit  int64 `json:"monthly_limit"`
		ApprovedTotal int64 `json:"approved_total"`
		Remaining     int64 `json:"remaining"`
	}
	if err := json.Unmarshal([]byte(stdout), &sum); err != nil {
		t.Fatalf("invalid summary JSON: %v (%s)", err, stdout)
	}
	if sum.MonthlyLimit != 10000 || sum.ApprovedTotal != 4500 || sum.Remaining != 5500 {
		t.Fatalf("unexpected summary: %+v", sum)
	}
}

func TestCLIDoesNotEchoRawInputOnError(t *testing.T) {
	dir := t.TempDir()
	rawSecret := strings.Join([]string{"Bear", "er_no_space_", "secretVal98765"}, "")
	skSecret := strings.Join([]string{"s", "k-", "live_", "abcdef1234567890"}, "")

	cases := []struct {
		name string
		args []string
		hide string
	}{
		{name: "unknown_dept", args: []string{"summary", "--data-dir", dir, "--dept", skSecret, "--month", "2026-07"}, hide: skSecret},
		{name: "unknown_dept_mistyped", args: []string{"summary", "--data-dir", dir, "--dept", rawSecret, "--month", "2026-07"}, hide: rawSecret},
		{name: "unknown_claim_id", args: []string{"approve", "--data-dir", dir, "--id", rawSecret, "--approver", "bob"}, hide: rawSecret},
		{name: "bad_amount_flag", args: []string{"submit", "--data-dir", dir, "--dept", "eng", "--user", "alice", "--amount", rawSecret, "--month", "2026-07"}, hide: rawSecret},
		{name: "unknown_subcmd", args: []string{rawSecret}, hide: rawSecret},
		{name: "extra_positional", args: []string{"summary", "--data-dir", dir, "--dept", "eng", "--month", "2026-07", rawSecret}, hide: rawSecret},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			code, _, stderr := runCLI(tc.args...)
			if code == 0 {
				t.Fatalf("expected non-zero exit code")
			}
			if strings.Contains(stderr, tc.hide) {
				t.Fatalf("raw input leaked in stderr: %q", stderr)
			}
			if strings.TrimSpace(stderr) == "" {
				t.Fatalf("expected non-empty error message on stderr")
			}
		})
	}
}

func TestCLIVoidWorkflowAndRedaction(t *testing.T) {
	dir := t.TempDir()

	if code, _, stderr := runCLI("dept-set", "--data-dir", dir, "--dept", "fin", "--monthly-limit", "8000"); code != 0 {
		t.Fatalf("dept-set failed: %s", stderr)
	}
	code, stdout, stderr := runCLI(
		"submit", "--data-dir", dir, "--dept", "fin", "--user", "alice",
		"--amount", "5000", "--month", "2026-08", "--note", "hotel",
	)
	if code != 0 {
		t.Fatalf("submit failed: %s", stderr)
	}
	var c struct {
		ID string `json:"id"`
	}
	if err := json.Unmarshal([]byte(stdout), &c); err != nil {
		t.Fatalf("decode submit: %v", err)
	}
	if code, _, stderr := runCLI("approve", "--data-dir", dir, "--id", c.ID, "--approver", "bob"); code != 0 {
		t.Fatalf("approve failed: %s", stderr)
	}
	if code, _, _ := runCLI("void", "--data-dir", dir, "--id", c.ID, "--approver", "alice", "--reason", "self"); code == 0 {
		t.Fatalf("expected self-void to fail")
	}

	secret := strings.Join([]string{"Bear", "er ", "tok", "en_void_998877"}, "")
	code, stdout, stderr = runCLI("void", "--data-dir", dir, "--id", c.ID, "--approver", "carol", "--reason", "cancel "+secret)
	if code != 0 {
		t.Fatalf("void failed: code=%d stderr=%s", code, stderr)
	}
	if strings.Contains(stdout, "tok"+"en_void_998877") || !strings.Contains(stdout, "[REDACTED]") {
		t.Fatalf("void stdout did not redact secret: %s", stdout)
	}
	root, err := os.OpenRoot(dir)
	if err != nil {
		t.Fatalf("OpenRoot failed: %v", err)
	}
	defer func() { _ = root.Close() }()
	raw, err := root.ReadFile("ledger.json")
	if err != nil {
		t.Fatalf("ReadFile failed: %v", err)
	}
	if strings.Contains(string(raw), "tok"+"en_void_998877") {
		t.Fatalf("void secret leaked in ledger.json")
	}

	code, stdout, stderr = runCLI("summary", "--data-dir", dir, "--dept", "fin", "--month", "2026-08")
	if code != 0 {
		t.Fatalf("summary failed: %s", stderr)
	}
	var sum struct {
		MonthlyLimit  int64 `json:"monthly_limit"`
		ApprovedTotal int64 `json:"approved_total"`
		Remaining     int64 `json:"remaining"`
	}
	if err := json.Unmarshal([]byte(stdout), &sum); err != nil {
		t.Fatalf("decode summary: %v", err)
	}
	if sum.MonthlyLimit != 8000 || sum.ApprovedTotal != 0 || sum.Remaining != 8000 {
		t.Fatalf("expected budget restored after void, got %+v", sum)
	}
}
