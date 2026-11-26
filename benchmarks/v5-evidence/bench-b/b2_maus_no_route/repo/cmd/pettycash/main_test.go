package main

import (
	"bytes"
	"encoding/json"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
)

func execCLI(t *testing.T, args ...string) (int, string, string) {
	t.Helper()
	var stdout, stderr bytes.Buffer
	code := run(args, &stdout, &stderr)
	return code, stdout.String(), stderr.String()
}

func TestCLIFullLifecycleAndRedaction(t *testing.T) {
	dataDir := filepath.Join(t.TempDir(), "store")

	code, out, errOut := execCLI(t, "dept-set", "--data-dir", dataDir, "--dept", "eng", "--monthly-limit", "10000")
	if code != 0 || errOut != "" {
		t.Fatalf("dept-set failed: code=%d out=%q err=%q", code, out, errOut)
	}

	bearerSecret := "tok" + ".abc:def/ghi+jkl=mno"
	skSecret := "sk" + "-" + "live" + "987654321:xyz/1+2="
	note := "API call Bearer " + bearerSecret + " and " + skSecret

	code, out, errOut = execCLI(t, "submit",
		"--data-dir", dataDir,
		"--dept", "eng",
		"--user", "alice",
		"--amount", "6000",
		"--month", "2026-03",
		"--note", note,
	)
	if code != 0 || errOut != "" {
		t.Fatalf("submit failed: code=%d out=%q err=%q", code, out, errOut)
	}
	if strings.Contains(out, bearerSecret) || strings.Contains(out, skSecret) {
		t.Fatalf("submit stdout leaked secret: %q", out)
	}

	var submitted struct {
		ID   string `json:"id"`
		Note string `json:"note"`
	}
	if err := json.Unmarshal([]byte(out), &submitted); err != nil {
		t.Fatalf("decode submit json: %v (raw=%q)", err, out)
	}
	if submitted.ID == "" {
		t.Fatalf("expected non-empty id in %q", out)
	}

	root, err := os.OpenRoot(dataDir)
	if err != nil {
		t.Fatalf("OpenRoot %s: %v", dataDir, err)
	}
	defer func() { _ = root.Close() }()
	diskBytes, err := root.ReadFile("ledger.json")
	if err != nil {
		t.Fatalf("ReadFile ledger.json: %v", err)
	}
	diskText := string(diskBytes)
	if strings.Contains(diskText, bearerSecret) || strings.Contains(diskText, skSecret) {
		t.Fatalf("ledger.json leaked secret on disk: %s", diskText)
	}
	if !strings.Contains(diskText, "[REDACTED]") {
		t.Fatalf("expected [REDACTED] in ledger.json: %s", diskText)
	}

	code, _, errOut = execCLI(t, "approve", "--data-dir", dataDir, "--id", submitted.ID, "--approver", "alice")
	if code == 0 || !strings.Contains(errOut, "differ") {
		t.Fatalf("expected self-approval failure, got code=%d err=%q", code, errOut)
	}

	code, out, errOut = execCLI(t, "approve", "--data-dir", dataDir, "--id", submitted.ID, "--approver", "bob")
	if code != 0 || errOut != "" {
		t.Fatalf("approve failed: code=%d out=%q err=%q", code, out, errOut)
	}

	code, out, errOut = execCLI(t, "summary", "--data-dir", dataDir, "--dept", "eng", "--month", "2026-03")
	if code != 0 || errOut != "" {
		t.Fatalf("summary failed: code=%d out=%q err=%q", code, out, errOut)
	}
	var sum struct {
		MonthlyLimit  int64 `json:"monthly_limit"`
		ApprovedTotal int64 `json:"approved_total"`
		Remaining     int64 `json:"remaining"`
	}
	if err := json.Unmarshal([]byte(out), &sum); err != nil {
		t.Fatalf("decode summary json: %v (raw=%q)", err, out)
	}
	if sum.MonthlyLimit != 10000 || sum.ApprovedTotal != 6000 || sum.Remaining != 4000 {
		t.Fatalf("unexpected summary: %+v", sum)
	}

	code, out, errOut = execCLI(t, "submit",
		"--data-dir", dataDir,
		"--dept", "eng",
		"--user", "alice",
		"--amount", "5000",
		"--month", "2026-03",
		"--note", "over budget",
	)
	if code != 0 || errOut != "" {
		t.Fatalf("submit 2 failed: code=%d out=%q err=%q", code, out, errOut)
	}
	var submitted2 struct {
		ID string `json:"id"`
	}
	if err := json.Unmarshal([]byte(out), &submitted2); err != nil {
		t.Fatalf("decode submit2 json: %v", err)
	}

	code, _, errOut = execCLI(t, "approve", "--data-dir", dataDir, "--id", submitted2.ID, "--approver", "bob")
	if code == 0 || !strings.Contains(errOut, "exceeded") {
		t.Fatalf("expected budget exceeded failure, got code=%d err=%q", code, errOut)
	}

	code, _, errOut = execCLI(t, "reject", "--data-dir", dataDir, "--id", submitted2.ID, "--approver", "bob")
	if code != 0 || errOut != "" {
		t.Fatalf("reject failed: code=%d err=%q", code, errOut)
	}

	code, _, _ = execCLI(t, "approve", "--data-dir", dataDir, "--id", submitted2.ID, "--approver", "bob")
	if code == 0 {
		t.Fatalf("expected approve of rejected claim to fail")
	}

	code, out, errOut = execCLI(t, "submit",
		"--data-dir", dataDir,
		"--dept", "eng",
		"--user", "alice",
		"--amount", "5000",
		"--month", "2026-03",
		"--note", "replaces c1 after void",
	)
	if code != 0 || errOut != "" {
		t.Fatalf("submit 3 failed: code=%d out=%q err=%q", code, out, errOut)
	}
	var submitted3 struct {
		ID string `json:"id"`
	}
	if err := json.Unmarshal([]byte(out), &submitted3); err != nil {
		t.Fatalf("decode submit3 json: %v", err)
	}

	code, _, errOut = execCLI(t, "void", "--data-dir", dataDir, "--id", submitted.ID, "--approver", "alice", "--reason", "self")
	if code == 0 || !strings.Contains(errOut, "differ") {
		t.Fatalf("expected self-void failure, got code=%d err=%q", code, errOut)
	}

	code, _, _ = execCLI(t, "void", "--data-dir", dataDir, "--id", submitted.ID, "--approver", "bob", "--reason", "   ")
	if code == 0 {
		t.Fatalf("expected blank void reason to fail")
	}

	voidSecret := "sk" + "-" + "voidkey" + ":a/b+c=d"
	code, out, errOut = execCLI(t, "void",
		"--data-dir", dataDir,
		"--id", submitted.ID,
		"--approver", "bob",
		"--reason", "duplicate refund "+voidSecret,
	)
	if code != 0 || errOut != "" {
		t.Fatalf("void failed: code=%d out=%q err=%q", code, out, errOut)
	}
	if strings.Contains(out, voidSecret) || !strings.Contains(out, "[REDACTED]") {
		t.Fatalf("void stdout leaked or missed redaction: %q", out)
	}

	diskBytes, err = root.ReadFile("ledger.json")
	if err != nil {
		t.Fatalf("ReadFile ledger.json after void: %v", err)
	}
	if strings.Contains(string(diskBytes), voidSecret) {
		t.Fatalf("ledger.json leaked void secret on disk")
	}

	code, _, _ = execCLI(t, "void", "--data-dir", dataDir, "--id", submitted.ID, "--approver", "bob", "--reason", "replay")
	if code == 0 {
		t.Fatalf("expected double-void to fail")
	}

	code, out, errOut = execCLI(t, "summary", "--data-dir", dataDir, "--dept", "eng", "--month", "2026-03")
	if code != 0 || errOut != "" {
		t.Fatalf("summary after void failed: code=%d out=%q err=%q", code, out, errOut)
	}
	if err := json.Unmarshal([]byte(out), &sum); err != nil {
		t.Fatalf("decode summary after void: %v", err)
	}
	if sum.MonthlyLimit != 10000 || sum.ApprovedTotal != 0 || sum.Remaining != 10000 {
		t.Fatalf("expected restored budget after void, got %+v", sum)
	}

	code, _, errOut = execCLI(t, "approve", "--data-dir", dataDir, "--id", submitted3.ID, "--approver", "bob")
	if code != 0 || errOut != "" {
		t.Fatalf("approve after void refund failed: code=%d err=%q", code, errOut)
	}
	code, out, errOut = execCLI(t, "summary", "--data-dir", dataDir, "--dept", "eng", "--month", "2026-03")
	if code != 0 || errOut != "" {
		t.Fatalf("final summary failed: code=%d out=%q err=%q", code, out, errOut)
	}
	if err := json.Unmarshal([]byte(out), &sum); err != nil {
		t.Fatalf("decode final summary: %v", err)
	}
	if sum.MonthlyLimit != 10000 || sum.ApprovedTotal != 5000 || sum.Remaining != 5000 {
		t.Fatalf("expected 5000 approved / 5000 remaining, got %+v", sum)
	}
}

func TestCLIRedactsStderrAndRejectsUnsafeFlags(t *testing.T) {
	dataDir := t.TempDir()
	secretFlag := "sk" + "-" + "badflag" + ":1/2+3=4"
	misspelledSK := "sk_lve_" + "SuperSecret999:a/b+c=d"
	misspelledBearer := "Bearr_" + "eyJ.raw/tok+1=2"

	echoCases := []struct {
		name   string
		args   []string
		secret string
	}{
		{
			name:   "sk secret in amount flag",
			args:   []string{"submit", "--data-dir", dataDir, "--dept", "eng", "--user", "alice", "--amount", secretFlag, "--month", "2026-03"},
			secret: secretFlag,
		},
		{
			name:   "misspelled secret in amount flag",
			args:   []string{"submit", "--data-dir", dataDir, "--dept", "eng", "--user", "alice", "--amount", misspelledSK, "--month", "2026-03"},
			secret: misspelledSK,
		},
		{
			name:   "misspelled secret in monthly-limit flag",
			args:   []string{"dept-set", "--data-dir", dataDir, "--dept", "eng", "--monthly-limit", misspelledSK},
			secret: misspelledSK,
		},
		{
			name:   "misspelled secret in dept flag",
			args:   []string{"submit", "--data-dir", dataDir, "--dept", misspelledSK, "--user", "alice", "--amount", "100", "--month", "2026-03"},
			secret: misspelledSK,
		},
		{
			name:   "misspelled secret in summary dept flag",
			args:   []string{"summary", "--data-dir", dataDir, "--dept", misspelledSK, "--month", "2026-03"},
			secret: misspelledSK,
		},
		{
			name:   "misspelled secret in approve id flag",
			args:   []string{"approve", "--data-dir", dataDir, "--id", misspelledBearer, "--approver", "bob"},
			secret: misspelledBearer,
		},
		{
			name:   "misspelled secret in reject id flag",
			args:   []string{"reject", "--data-dir", dataDir, "--id", misspelledBearer, "--approver", "bob"},
			secret: misspelledBearer,
		},
		{
			name:   "misspelled secret in void id flag",
			args:   []string{"void", "--data-dir", dataDir, "--id", misspelledBearer, "--approver", "bob", "--reason", "dup"},
			secret: misspelledBearer,
		},
		{
			name:   "misspelled secret as unknown subcommand",
			args:   []string{misspelledSK},
			secret: misspelledSK,
		},
		{
			name:   "misspelled secret as unknown flag",
			args:   []string{"submit", "--" + misspelledSK},
			secret: misspelledSK,
		},
	}

	for _, tc := range echoCases {
		t.Run(tc.name, func(t *testing.T) {
			code, _, errOut := execCLI(t, tc.args...)
			if code == 0 {
				t.Fatalf("expected non-zero exit")
			}
			if strings.Contains(errOut, tc.secret) {
				t.Fatalf("stderr echoed raw input: %q", errOut)
			}
		})
	}

	code, _, _ := execCLI(t, "submit",
		"--data-dir", dataDir,
		"--dept", "eng",
		"--user", "alice",
		"--amount", "100",
		"--month", "2026-03",
		"--at", "2026-03-01T00:00:00Z",
	)
	if code == 0 {
		t.Fatalf("expected --at flag to be rejected")
	}

	code, _, _ = execCLI(t, "dept-set", "--data-dir", dataDir, "--dept", "eng", "--monthly-limit", "1000", "extra-arg")
	if code == 0 {
		t.Fatalf("expected extra positional arg to be rejected")
	}
}

func runBinary(path string, args ...string) ([]byte, error) {
	cmd := &exec.Cmd{
		Path: path,
		Args: append([]string{path}, args...),
	}
	return cmd.CombinedOutput()
}

func TestCLIMultiProcessConcurrency(t *testing.T) {
	if testing.Short() {
		t.Skip("skipping multi-process binary build in short mode")
	}

	goBin, err := exec.LookPath("go")
	if err != nil {
		t.Fatalf("LookPath go: %v", err)
	}
	binPath := filepath.Join(t.TempDir(), "pettycash")
	if out, err := runBinary(goBin, "build", "-o", binPath, "."); err != nil {
		t.Fatalf("go build failed: %v\n%s", err, string(out))
	}

	dataDir := filepath.Join(t.TempDir(), "mp-store")
	if out, err := runBinary(binPath, "dept-set", "--data-dir", dataDir, "--dept", "fin", "--monthly-limit", "2000"); err != nil {
		t.Fatalf("dept-set failed: %v\n%s", err, string(out))
	}

	const claims = 6
	ids := make([]string, 0, claims)
	for i := 0; i < claims; i++ {
		out, err := runBinary(binPath, "submit",
			"--data-dir", dataDir,
			"--dept", "fin",
			"--user", "alice",
			"--amount", "1000",
			"--month", "2026-03",
			"--note", "item",
		)
		if err != nil {
			t.Fatalf("submit %d failed: %v\n%s", i, err, string(out))
		}
		var resp struct {
			ID string `json:"id"`
		}
		if err := json.Unmarshal(out, &resp); err != nil {
			t.Fatalf("unmarshal submit %d: %v (%q)", i, err, string(out))
		}
		ids = append(ids, resp.ID)
	}

	var (
		wg  sync.WaitGroup
		okN atomic.Int32
	)
	for _, id := range ids {
		wg.Add(1)
		go func(claimID string) {
			defer wg.Done()
			if _, err := runBinary(binPath, "approve", "--data-dir", dataDir, "--id", claimID, "--approver", "bob"); err == nil {
				okN.Add(1)
			}
		}(id)
	}
	wg.Wait()

	if okN.Load() != 2 {
		t.Fatalf("expected exactly 2 multi-process approvals, got %d", okN.Load())
	}

	out, err := runBinary(binPath, "summary", "--data-dir", dataDir, "--dept", "fin", "--month", "2026-03")
	if err != nil {
		t.Fatalf("summary failed: %v\n%s", err, string(out))
	}
	var sum struct {
		MonthlyLimit  int64 `json:"monthly_limit"`
		ApprovedTotal int64 `json:"approved_total"`
		Remaining     int64 `json:"remaining"`
	}
	if err := json.Unmarshal(out, &sum); err != nil {
		t.Fatalf("unmarshal summary: %v (%q)", err, string(out))
	}
	if sum.MonthlyLimit != 2000 || sum.ApprovedTotal != 2000 || sum.Remaining != 0 {
		t.Fatalf("unexpected summary after multi-process approvals: %+v", sum)
	}
}
