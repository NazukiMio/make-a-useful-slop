package cli

import (
	"bytes"
	"encoding/json"
	"io"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestCLIEndToEndAndRedaction(t *testing.T) {
	dir := filepath.Join(t.TempDir(), "ledger")
	var out, errBuf bytes.Buffer

	if code := Run([]string{"dept-set", "--data-dir", dir, "--dept", "eng", "--monthly-limit", "5000"}, &out, &errBuf); code != 0 {
		t.Fatalf("dept-set failed (%d): %s", code, errBuf.String())
	}

	secretTok := "sk-" + "live_secret9876543210"
	out.Reset()
	errBuf.Reset()
	code := Run([]string{
		"submit", "--data-dir", dir, "--dept", "eng", "--user", "alice",
		"--amount", "2000", "--month", "2026-05", "--note", "api key " + secretTok,
	}, &out, &errBuf)
	if code != 0 {
		t.Fatalf("submit failed (%d): %s", code, errBuf.String())
	}

	var subResp struct {
		ID string `json:"id"`
	}
	if err := json.Unmarshal(out.Bytes(), &subResp); err != nil {
		t.Fatalf("invalid submit json %q: %v", out.String(), err)
	}
	if subResp.ID == "" {
		t.Fatalf("expected non-empty id in %q", out.String())
	}

	root, err := os.OpenRoot(dir)
	if err != nil {
		t.Fatal(err)
	}
	defer func() { _ = root.Close() }()
	f, err := root.Open("ledger.json")
	if err != nil {
		t.Fatal(err)
	}
	rawLedger, err := io.ReadAll(f)
	_ = f.Close()
	if err != nil {
		t.Fatal(err)
	}
	if strings.Contains(string(rawLedger), secretTok) {
		t.Fatalf("secret leaked to ledger.json")
	}

	out.Reset()
	errBuf.Reset()
	if code := Run([]string{"approve", "--data-dir", dir, "--id", subResp.ID, "--approver", "alice"}, &out, &errBuf); code == 0 {
		t.Fatalf("expected self-approval to fail")
	}

	out.Reset()
	errBuf.Reset()
	if code := Run([]string{"approve", "--data-dir", dir, "--id", subResp.ID, "--approver", "bob"}, &out, &errBuf); code != 0 {
		t.Fatalf("approve failed (%d): %s", code, errBuf.String())
	}

	out.Reset()
	errBuf.Reset()
	if code := Run([]string{
		"submit", "--data-dir", dir, "--dept", "eng", "--user", "alice",
		"--amount", "1500", "--month", "2026-05", "--note", "rejected item",
	}, &out, &errBuf); code != 0 {
		t.Fatalf("second submit failed (%d): %s", code, errBuf.String())
	}
	var sub2 struct {
		ID string `json:"id"`
	}
	if err := json.Unmarshal(out.Bytes(), &sub2); err != nil {
		t.Fatal(err)
	}
	if code := Run([]string{"reject", "--data-dir", dir, "--id", sub2.ID, "--approver", "bob"}, &out, &errBuf); code != 0 {
		t.Fatalf("reject failed (%d): %s", code, errBuf.String())
	}

	out.Reset()
	errBuf.Reset()
	if code := Run([]string{"summary", "--data-dir", dir, "--dept", "eng", "--month", "2026-05"}, &out, &errBuf); code != 0 {
		t.Fatalf("summary failed (%d): %s", code, errBuf.String())
	}
	var sumResp struct {
		MonthlyLimit  int64 `json:"monthly_limit"`
		ApprovedTotal int64 `json:"approved_total"`
		Remaining     int64 `json:"remaining"`
	}
	if err := json.Unmarshal(out.Bytes(), &sumResp); err != nil {
		t.Fatalf("invalid summary json %q: %v", out.String(), err)
	}
	if sumResp.MonthlyLimit != 5000 || sumResp.ApprovedTotal != 2000 || sumResp.Remaining != 3000 {
		t.Fatalf("unexpected summary: %+v", sumResp)
	}

	out.Reset()
	errBuf.Reset()
	if code := Run([]string{"void", "--data-dir", dir, "--id", subResp.ID, "--approver", "alice", "--reason", "self"}, &out, &errBuf); code == 0 {
		t.Fatalf("expected self-void to fail")
	}

	voidSecret := "Bearer " + "tok_void_secret_12345"
	out.Reset()
	errBuf.Reset()
	if code := Run([]string{"void", "--data-dir", dir, "--id", subResp.ID, "--approver", "bob", "--reason", "cancelled " + voidSecret}, &out, &errBuf); code != 0 {
		t.Fatalf("void failed (%d): %s", code, errBuf.String())
	}

	rootAfter, err := os.OpenRoot(dir)
	if err != nil {
		t.Fatal(err)
	}
	defer func() { _ = rootAfter.Close() }()
	fAfter, err := rootAfter.Open("ledger.json")
	if err != nil {
		t.Fatal(err)
	}
	rawAfter, err := io.ReadAll(fAfter)
	_ = fAfter.Close()
	if err != nil {
		t.Fatal(err)
	}
	if strings.Contains(string(rawAfter), "tok_void_secret_12345") {
		t.Fatalf("void reason secret leaked to ledger.json")
	}

	out.Reset()
	errBuf.Reset()
	if code := Run([]string{"summary", "--data-dir", dir, "--dept", "eng", "--month", "2026-05"}, &out, &errBuf); code != 0 {
		t.Fatalf("summary after void failed (%d): %s", code, errBuf.String())
	}
	if err := json.Unmarshal(out.Bytes(), &sumResp); err != nil {
		t.Fatal(err)
	}
	if sumResp.MonthlyLimit != 5000 || sumResp.ApprovedTotal != 0 || sumResp.Remaining != 5000 {
		t.Fatalf("unexpected summary after void: %+v", sumResp)
	}
}

func TestErrorsNeverEchoRawInput(t *testing.T) {
	dir := filepath.Join(t.TempDir(), "ledger")
	sentinel := "SENSITIVE_MARKER_" + "99887766"

	cases := [][]string{
		{sentinel},
		{"dept-set", "--data-dir", dir, "--dept", sentinel, "--monthly-limit", "not-an-int-" + sentinel},
		{"submit", "--data-dir", dir, "--dept", sentinel, "--user", "alice", "--amount", "100", "--month", "2026-05", "--note", sentinel},
		{"approve", "--data-dir", dir, "--id", sentinel, "--approver", "bob"},
		{"void", "--data-dir", dir, "--id", sentinel, "--approver", "bob", "--reason", sentinel},
		{"summary", "--data-dir", dir, "--dept", sentinel, "--month", sentinel},
		{"dept-set", "--unknown-flag-" + sentinel},
	}

	for _, args := range cases {
		var out, errBuf bytes.Buffer
		code := Run(args, &out, &errBuf)
		if code == 0 {
			t.Fatalf("expected failure for args %v", args)
		}
		if strings.Contains(errBuf.String(), sentinel) {
			t.Fatalf("stderr echoed raw input for %v: %q", args, errBuf.String())
		}
		if strings.Contains(out.String(), sentinel) {
			t.Fatalf("stdout echoed raw input for %v: %q", args, out.String())
		}
	}
}
