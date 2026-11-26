package main

import (
	"bytes"
	"path/filepath"
	"strings"
	"testing"

	"vouchercode/internal/auth"
)

func TestCLIHelpShowsIssueAndNoSkipAuth(t *testing.T) {
	var out, errBuf bytes.Buffer
	code := run([]string{"--help"}, nil, &out, &errBuf)
	if code != 0 {
		t.Fatalf("help exit = %d, want 0", code)
	}
	text := out.String()
	if !strings.Contains(text, "issue") || !strings.Contains(text, "redeem") || !strings.Contains(text, "balance") {
		t.Fatalf("help missing subcommands: %s", text)
	}
	if strings.Contains(text, "skip-auth") {
		t.Fatalf("help must never expose skip-auth: %s", text)
	}
}

func TestCLIIssueAuthAndRedeemFlow(t *testing.T) {
	storePath := filepath.Join(t.TempDir(), "cli.json")
	adminVal := "cli-admin-check-99"
	env := map[string]string{
		auth.EnvExpectedAdmin: adminVal,
		auth.EnvCallerAdmin:   adminVal,
	}
	lookup := func(k string) (string, bool) {
		v, ok := env[k]
		return v, ok
	}

	var out, errBuf bytes.Buffer
	if code := run([]string{"issue", "--store", storePath, "--code", "V1", "--amount", "0.10", "--skip-auth"}, lookup, &out, &errBuf); code == 0 {
		t.Fatalf("unknown flag --skip-auth must fail")
	}

	out.Reset()
	errBuf.Reset()
	badLookup := func(k string) (string, bool) {
		if k == auth.EnvExpectedAdmin {
			return adminVal, true
		}
		return "wrong-value-check", true
	}
	if code := run([]string{"issue", "--store", storePath, "--code", "V1", "--amount", "0.10"}, badLookup, &out, &errBuf); code == 0 {
		t.Fatalf("unauthorized issue must fail")
	}
	if strings.Contains(errBuf.String(), adminVal) || strings.Contains(errBuf.String(), "wrong-value-check") {
		t.Fatalf("stderr leaked secret: %s", errBuf.String())
	}

	out.Reset()
	errBuf.Reset()
	if code := run([]string{"issue", "--store", storePath, "--code", "V1", "--amount", "0.10"}, lookup, &out, &errBuf); code != 0 {
		t.Fatalf("issue V1 failed: %s", errBuf.String())
	}
	if !strings.Contains(out.String(), "ISSUED code=V1 amount=0.10") {
		t.Fatalf("unexpected issue output: %s", out.String())
	}

	out.Reset()
	errBuf.Reset()
	if code := run([]string{"issue", "--store", storePath, "--code", "V2", "--amount", "0.20"}, lookup, &out, &errBuf); code != 0 {
		t.Fatalf("issue V2 failed: %s", errBuf.String())
	}

	out.Reset()
	errBuf.Reset()
	if code := run([]string{"redeem", "--store", storePath, "--user", "alice", "--code", "V1"}, lookup, &out, &errBuf); code != 0 {
		t.Fatalf("redeem V1 failed: %s", errBuf.String())
	}

	out.Reset()
	errBuf.Reset()
	if code := run([]string{"redeem", "--store", storePath, "--user", "alice", "--code", "V2"}, lookup, &out, &errBuf); code != 0 {
		t.Fatalf("redeem V2 failed: %s", errBuf.String())
	}
	if !strings.Contains(out.String(), "balance=0.30") {
		t.Fatalf("expected exact 0.30 balance, got: %s", out.String())
	}

	out.Reset()
	errBuf.Reset()
	if code := run([]string{"balance", "--store", storePath, "--user", "alice"}, lookup, &out, &errBuf); code != 0 {
		t.Fatalf("balance failed: %s", errBuf.String())
	}
	if !strings.Contains(out.String(), "BALANCE user=alice balance=0.30") {
		t.Fatalf("unexpected balance output: %s", out.String())
	}

	env["CUSTOM_ADMIN"] = adminVal
	out.Reset()
	errBuf.Reset()
	if code := run([]string{"issue", "--store", storePath, "--token-env", "CUSTOM_ADMIN", "--code", "V3", "--amount", "1.00"}, lookup, &out, &errBuf); code != 0 {
		t.Fatalf("issue with --token-env failed: %s", errBuf.String())
	}
	if !strings.Contains(out.String(), "ISSUED code=V3 amount=1.00") {
		t.Fatalf("unexpected --token-env output: %s", out.String())
	}

	probeVal := "tok:sample.val/a+b="
	out.Reset()
	errBuf.Reset()
	if code := run([]string{"issue", "--store", storePath, "--code", "V4", "--amount", probeVal}, lookup, &out, &errBuf); code == 0 {
		t.Fatalf("invalid amount must fail")
	}
	if strings.Contains(errBuf.String(), probeVal) {
		t.Fatalf("stderr echoed raw amount input: %s", errBuf.String())
	}

	out.Reset()
	errBuf.Reset()
	if code := run([]string{probeVal}, lookup, &out, &errBuf); code == 0 {
		t.Fatalf("unknown subcommand must fail")
	}
	if strings.Contains(errBuf.String(), probeVal) {
		t.Fatalf("stderr echoed raw subcommand input: %s", errBuf.String())
	}

	out.Reset()
	errBuf.Reset()
	if code := run([]string{"issue", "--store", storePath, "--token-env", auth.EnvExpectedAdmin, "--code", "BYPASS", "--amount", "99.00"}, badLookup, &out, &errBuf); code == 0 {
		t.Fatalf("--token-env pointing to expected admin env must fail")
	}

	out.Reset()
	errBuf.Reset()
	if code := run([]string{"balance", "--store", storePath, "--user", "alice\n"}, lookup, &out, &errBuf); code == 0 {
		t.Fatalf("user with trailing newline must fail")
	}
}
