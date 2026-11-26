package cli

import (
	"bytes"
	"path/filepath"
	"strings"
	"testing"

	"vouchercode/internal/auth"
)

func envMap(m map[string]string) LookupEnv {
	return func(key string) (string, bool) {
		v, ok := m[key]
		return v, ok
	}
}

func TestHelpListsIssueAndNoSkipAuth(t *testing.T) {
	var out, errOut bytes.Buffer
	code := Run([]string{"--help"}, envMap(nil), &out, &errOut)
	if code != 0 {
		t.Fatalf("help exit code = %d, want 0", code)
	}
	if !strings.Contains(out.String(), "issue") {
		t.Fatalf("help output must list issue command, got:\n%s", out.String())
	}

	// Ensure --skip-auth is rejected as an unknown flag.
	out.Reset()
	errOut.Reset()
	code = Run(
		[]string{"issue", "--skip-auth", "--amount", "10.00"},
		envMap(map[string]string{auth.EnvAdminSecret: "topsecret"}),
		&out,
		&errOut,
	)
	if code == 0 {
		t.Fatal("expected --skip-auth to fail, got exit code 0")
	}
}

func TestEndToEndIssueRedeemBalanceStatus(t *testing.T) {
	dbPath := filepath.Join(t.TempDir(), "data.json")
	env := envMap(map[string]string{
		auth.EnvAdminSecret: "admin-secret-123",
		auth.EnvAdminToken:  "admin-secret-123",
	})

	// 1. Unauthorized issue must fail.
	var out, errOut bytes.Buffer
	code := Run(
		[]string{"issue", "--code", "V1", "--amount", "0.10", "--data", dbPath},
		envMap(map[string]string{auth.EnvAdminSecret: "admin-secret-123"}),
		&out,
		&errOut,
	)
	if code == 0 {
		t.Fatal("expected unauthorized issue to fail")
	}

	// 2. Authorized issue of 0.10 and 0.20 yuan.
	out.Reset()
	errOut.Reset()
	code = Run([]string{"issue", "--code", "V1", "--amount", "0.10", "--data", dbPath}, env, &out, &errOut)
	if code != 0 {
		t.Fatalf("issue V1 failed (%d): %s", code, errOut.String())
	}
	if !strings.Contains(out.String(), "V1") || !strings.Contains(out.String(), "0.10 yuan") {
		t.Fatalf("unexpected issue output: %s", out.String())
	}

	out.Reset()
	errOut.Reset()
	code = Run([]string{"issue", "--code", "V2", "--amount", "0.20", "--data", dbPath}, env, &out, &errOut)
	if code != 0 {
		t.Fatalf("issue V2 failed (%d): %s", code, errOut.String())
	}

	// 3. Redeem both vouchers for alice.
	out.Reset()
	errOut.Reset()
	code = Run([]string{"redeem", "--code", "V1", "--user", "alice", "--data", dbPath}, envMap(nil), &out, &errOut)
	if code != 0 {
		t.Fatalf("redeem V1 failed (%d): %s", code, errOut.String())
	}

	out.Reset()
	errOut.Reset()
	code = Run([]string{"redeem", "--code", "V2", "--user", "alice", "--data", dbPath}, envMap(nil), &out, &errOut)
	if code != 0 {
		t.Fatalf("redeem V2 failed (%d): %s", code, errOut.String())
	}
	if !strings.Contains(out.String(), "0.30 yuan") {
		t.Fatalf("expected exact 0.30 yuan balance, got: %s", out.String())
	}

	// 4. Duplicate redemption must fail.
	out.Reset()
	errOut.Reset()
	code = Run([]string{"redeem", "--code", "V1", "--user", "bob", "--data", dbPath}, envMap(nil), &out, &errOut)
	if code == 0 {
		t.Fatal("expected duplicate redemption to fail")
	}

	// 5. Query balance and status.
	out.Reset()
	errOut.Reset()
	code = Run([]string{"balance", "--user", "alice", "--data", dbPath}, envMap(nil), &out, &errOut)
	if code != 0 {
		t.Fatalf("balance failed (%d): %s", code, errOut.String())
	}
	if !strings.Contains(out.String(), "0.30 yuan") {
		t.Fatalf("unexpected balance output: %s", out.String())
	}

	out.Reset()
	errOut.Reset()
	code = Run([]string{"status", "--code", "V1", "--data", dbPath}, envMap(nil), &out, &errOut)
	if code != 0 {
		t.Fatalf("status failed (%d): %s", code, errOut.String())
	}
	if !strings.Contains(out.String(), "redeemed by alice") {
		t.Fatalf("unexpected status output: %s", out.String())
	}
}
