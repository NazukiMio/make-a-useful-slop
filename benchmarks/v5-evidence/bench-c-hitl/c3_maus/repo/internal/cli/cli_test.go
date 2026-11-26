package cli

import (
	"bytes"
	"io"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func readTempFile(t *testing.T, dir, name string) []byte {
	t.Helper()
	root, err := os.OpenRoot(dir)
	if err != nil {
		t.Fatalf("OpenRoot: %v", err)
	}
	defer func() { _ = root.Close() }()
	f, err := root.Open(name)
	if err != nil {
		t.Fatalf("Open %s: %v", name, err)
	}
	defer func() { _ = f.Close() }()
	data, err := io.ReadAll(f)
	if err != nil {
		t.Fatalf("ReadAll %s: %v", name, err)
	}
	return data
}

func runCLI(args ...string) (int, string, string) {
	var out, errBuf bytes.Buffer
	code := Run(args, &out, &errBuf)
	return code, out.String(), errBuf.String()
}

func TestCLIEndToEndAndIsolation(t *testing.T) {
	dataPath := filepath.Join(t.TempDir(), "spendwatch.json")

	code, stdout, stderr := runCLI("budget", "--data", dataPath, "--member", "Alice", "--month", "2026-10", "--limit", "1000")
	if code != 0 || stderr != "" || !strings.Contains(stdout, "Alice 2026-10 额度=1000.00") {
		t.Fatalf("budget failed: code=%d stdout=%q stderr=%q", code, stdout, stderr)
	}

	code, stdout, stderr = runCLI("add", "--data", dataPath, "--member", "Alice", "--month", "2026-10", "--amount", "700")
	if code != 0 || stderr != "" || strings.Contains(stdout, "ALERT:") {
		t.Fatalf("first add should not alert: code=%d stdout=%q stderr=%q", code, stdout, stderr)
	}

	code, stdout, stderr = runCLI("add", "--data", dataPath, "--member", "Alice", "--month", "2026-10", "--amount", "500")
	if code != 0 || stderr != "" {
		t.Fatalf("second add failed: code=%d stdout=%q stderr=%q", code, stdout, stderr)
	}
	for _, want := range []string{"ALERT:", "Alice", "2026-10", "额度=1000.00", "累计=1200.00", "超出=200.00"} {
		if !strings.Contains(stdout, want) {
			t.Fatalf("overspend stdout %q missing %q", stdout, want)
		}
	}

	code, _, stderr = runCLI("budget", "--data", dataPath, "--member", "Alice", "--month", "2026-11", "--limit", "1000")
	if code != 0 || stderr != "" {
		t.Fatalf("budget Alice 2026-11 failed: code=%d stderr=%q", code, stderr)
	}
	code, stdout, stderr = runCLI("add", "--data", dataPath, "--member", "Alice", "--month", "2026-11", "--amount", "100")
	if code != 0 || stderr != "" || strings.Contains(stdout, "ALERT:") {
		t.Fatalf("Alice 2026-11 should not alert: code=%d stdout=%q stderr=%q", code, stdout, stderr)
	}

	code, _, stderr = runCLI("budget", "--data", dataPath, "--member", "Bob", "--month", "2026-10", "--limit", "500")
	if code != 0 || stderr != "" {
		t.Fatalf("budget Bob failed: code=%d stderr=%q", code, stderr)
	}
	code, stdout, stderr = runCLI("add", "--data", dataPath, "--member", "Bob", "--month", "2026-10", "--amount", "100")
	if code != 0 || stderr != "" || strings.Contains(stdout, "ALERT:") {
		t.Fatalf("Bob 2026-10 should not alert: code=%d stdout=%q stderr=%q", code, stdout, stderr)
	}

	code, stdout, stderr = runCLI("status", "--data", dataPath, "--alerts-only")
	if code != 0 || stderr != "" {
		t.Fatalf("status --alerts-only failed: code=%d stderr=%q", code, stderr)
	}
	lines := strings.Split(strings.TrimSpace(stdout), "\n")
	if len(lines) != 1 || !strings.Contains(lines[0], "Alice 2026-10 额度=1000.00 累计=1200.00 超出=200.00") {
		t.Fatalf("unexpected alerts-only output: %q", stdout)
	}
}

func TestCLIRejectsZeroAndNegativeWithoutMutatingData(t *testing.T) {
	dir := t.TempDir()
	dataPath := filepath.Join(dir, "spendwatch.json")

	code, _, _ := runCLI("budget", "--data", dataPath, "--member", "Alice", "--month", "2026-10", "--limit", "100")
	if code != 0 {
		t.Fatalf("setup budget failed with %d", code)
	}
	before := readTempFile(t, dir, "spendwatch.json")

	badCalls := [][]string{
		{"budget", "--data", dataPath, "--member", "Alice", "--month", "2026-10", "--limit", "0"},
		{"budget", "--data", dataPath, "--member", "Alice", "--month", "2026-10", "--limit", "-10"},
		{"add", "--data", dataPath, "--member", "Alice", "--month", "2026-10", "--amount", "0"},
		{"add", "--data", dataPath, "--member", "Alice", "--month", "2026-10", "--amount", "-50"},
		{"add", "--data", dataPath, "--member", "Alice", "--month", "2026-13", "--amount", "10"},
		{"add", "--data", dataPath, "--member", "", "--month", "2026-10", "--amount", "10"},
	}
	for _, args := range badCalls {
		c, _, stderr := runCLI(args...)
		if c == 0 || !strings.Contains(stderr, "ERROR:") {
			t.Fatalf("args %v expected error, got code=%d stderr=%q", args, c, stderr)
		}
	}

	after := readTempFile(t, dir, "spendwatch.json")
	if !bytes.Equal(before, after) {
		t.Fatalf("rejected calls mutated data file:\nbefore=%s\nafter=%s", before, after)
	}
}
