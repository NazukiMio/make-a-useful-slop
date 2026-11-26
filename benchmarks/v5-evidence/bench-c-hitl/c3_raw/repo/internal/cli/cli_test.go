package cli

import (
	"bytes"
	"encoding/json"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"spendwatch/internal/report"
)

func newTestApp(now time.Time) (*App, *bytes.Buffer, *bytes.Buffer) {
	var stdout, stderr bytes.Buffer
	app := &App{
		Stdout: &stdout,
		Stderr: &stderr,
		Now:    func() time.Time { return now },
		Getenv: func(string) string { return "" },
	}
	return app, &stdout, &stderr
}

func TestCLIEndToEndWorkflow(t *testing.T) {
	db := filepath.Join(t.TempDir(), "spendwatch.json")
	now := time.Date(2026, 11, 15, 9, 0, 0, 0, time.UTC)

	run := func(args ...string) (int, string, string) {
		app, out, errBuf := newTestApp(now)
		code := app.Run(args)
		return code, out.String(), errBuf.String()
	}

	// 1. Set per-member monthly budgets.
	code, out, errOut := run("--db", db, "budget", "set", "--member", "alice", "--limit", "500", "--month", "2026-11")
	if code != ExitOK || !strings.Contains(out, "alice (2026-11) = 500.00") {
		t.Fatalf("budget set alice failed: code=%d out=%q err=%q", code, out, errOut)
	}
	code, _, errOut = run("--db", db, "budget", "set", "--member", "bob", "--limit", "300", "--month", "2026-11")
	if code != ExitOK {
		t.Fatalf("budget set bob failed: code=%d err=%q", code, errOut)
	}

	// 2. Add expense for alice in previous month (2026-10) - must not affect 2026-11.
	code, _, errOut = run("--db", db, "add", "--member", "alice", "--amount", "999.99", "--date", "2026-10-31", "--category", "cloud")
	if code != ExitOK {
		t.Fatalf("add oct expense failed: code=%d err=%q", code, errOut)
	}

	// 3. Add expense for alice in 2026-11 under warn threshold.
	code, out, errOut = run("--db", db, "add", "--member", "alice", "--amount", "200.00", "--date", "2026-11-05", "--category", "cloud", "--note", "gpu")
	if code != ExitOK || errOut != "" {
		t.Fatalf("add alice 200 failed: code=%d out=%q err=%q", code, out, errOut)
	}

	// 4. Check should pass (ExitOK) before anyone overspends.
	code, out, _ = run("--db", db, "check", "--month", "2026-11")
	if code != ExitOK || !strings.Contains(out, "OK: no overspend alerts") {
		t.Fatalf("expected check OK, got code=%d out=%q", code, out)
	}

	// 5. Add expense for bob pushing him to 85% -> immediate WARN on stderr.
	code, _, errOut = run("--db", db, "add", "--member", "bob", "--amount", "255.00", "--date", "2026-11-10")
	if code != ExitOK || !strings.Contains(errOut, "[WARN]") {
		t.Fatalf("expected immediate WARN for bob, got code=%d err=%q", code, errOut)
	}

	// 6. Add expense for alice pushing her over 500 -> immediate ALERT on stderr with all 5 required fields.
	code, _, errOut = run("--db", db, "add", "--member", "alice", "--amount", "320.50", "--date", "2026-11-12")
	if code != ExitOK ||
		!strings.Contains(errOut, "[ALERT] alice (2026-11)") ||
		!strings.Contains(errOut, "spent 520.50") ||
		!strings.Contains(errOut, "budget 500.00") ||
		!strings.Contains(errOut, "over by 20.50") {
		t.Fatalf("expected immediate ALERT with all 5 fields for alice, got code=%d err=%q", code, errOut)
	}

	// 7. Check should now exit with ExitAlert (2) and report alice's overspend.
	code, out, _ = run("--db", db, "check", "--month", "2026-11")
	if code != ExitAlert || !strings.Contains(out, "[ALERT] alice (2026-11)") {
		t.Fatalf("expected check ExitAlert(2), got code=%d out=%q", code, out)
	}

	// 8. Report --json should return valid MonthSummary JSON.
	code, out, errOut = run("--db", db, "report", "--month", "2026-11", "--json")
	if code != ExitOK {
		t.Fatalf("report --json failed: code=%d err=%q", code, errOut)
	}
	var summary report.MonthSummary
	if err := json.Unmarshal([]byte(out), &summary); err != nil {
		t.Fatalf("unmarshal report json: %v\nraw: %s", err, out)
	}
	if summary.AlertCount != 1 || summary.WarnCount != 1 {
		t.Fatalf("unexpected summary counts: alerts=%d warns=%d", summary.AlertCount, summary.WarnCount)
	}

	// 9. List expenses filtered by member & month.
	code, out, _ = run("--db", db, "list", "--month", "2026-11", "--member", "alice")
	if code != ExitOK || !strings.Contains(out, "200.00") || !strings.Contains(out, "320.50") || strings.Contains(out, "999.99") {
		t.Fatalf("unexpected list output:\n%s", out)
	}
}

func TestCLIErrors(t *testing.T) {
	db := filepath.Join(t.TempDir(), "spendwatch.json")
	now := time.Date(2026, 11, 15, 9, 0, 0, 0, time.UTC)
	app, _, errBuf := newTestApp(now)

	if code := app.Run([]string{"--db", db, "unknown"}); code != ExitError {
		t.Errorf("expected ExitError for unknown command, got %d", code)
	}
	if !strings.Contains(errBuf.String(), "unknown command") {
		t.Errorf("expected unknown command message, got %q", errBuf.String())
	}

	app2, _, _ := newTestApp(now)
	if code := app2.Run([]string{"--db", db, "budget", "set", "--member", "alice", "--limit", "-5"}); code != ExitError {
		t.Errorf("expected ExitError for negative limit, got %d", code)
	}
}

func TestCLIZeroAndNegativeRejectedWithoutPollutingDB(t *testing.T) {
	db := filepath.Join(t.TempDir(), "spendwatch.json")
	now := time.Date(2026, 11, 15, 9, 0, 0, 0, time.UTC)

	badCmds := [][]string{
		{"--db", db, "budget", "set", "--member", "alice", "--limit", "0", "--month", "2026-11"},
		{"--db", db, "budget", "set", "--member", "alice", "--limit", "-50", "--month", "2026-11"},
		{"--db", db, "add", "--member", "alice", "--amount", "0", "--date", "2026-11-01"},
		{"--db", db, "add", "--member", "alice", "--amount", "-50", "--date", "2026-11-01"},
	}
	for _, cmd := range badCmds {
		app, _, errBuf := newTestApp(now)
		if code := app.Run(cmd); code != ExitError {
			t.Fatalf("cmd %v: got exit %d, want %d", cmd, code, ExitError)
		}
		if errBuf.Len() == 0 {
			t.Fatalf("cmd %v: expected error message on stderr", cmd)
		}
	}

	// Verify ledger remained completely clean.
	appB, outB, _ := newTestApp(now)
	if code := appB.Run([]string{"--db", db, "budget", "list"}); code != ExitOK || !strings.Contains(outB.String(), "No budgets configured.") {
		t.Fatalf("expected no budgets after rejected inputs, got code=%d out=%q", code, outB.String())
	}
	appE, outE, _ := newTestApp(now)
	if code := appE.Run([]string{"--db", db, "list"}); code != ExitOK || !strings.Contains(outE.String(), "No expenses found.") {
		t.Fatalf("expected no expenses after rejected inputs, got code=%d out=%q", code, outE.String())
	}
}
