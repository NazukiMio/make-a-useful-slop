package auth

import (
	"errors"
	"testing"
)

func TestVerifyAdmin(t *testing.T) {
	validVal := "admin-val-2026"
	wrongVal := "wrong-val-2026"
	cases := []struct {
		name     string
		expected string
		provided string
		wantErr  error
	}{
		{name: "valid", expected: validVal, provided: validVal},
		{name: "missing expected", expected: "", provided: validVal, wantErr: ErrAdminNotConfigured},
		{name: "weak expected", expected: "short", provided: "short", wantErr: ErrWeakAdminKey},
		{name: "missing provided", expected: validVal, provided: "", wantErr: ErrUnauthorized},
		{name: "wrong provided", expected: validVal, provided: wrongVal, wantErr: ErrUnauthorized},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			err := VerifyAdmin(tc.expected, tc.provided)
			if tc.wantErr == nil {
				if err != nil {
					t.Fatalf("unexpected error: %v", err)
				}
				return
			}
			if !errors.Is(err, tc.wantErr) {
				t.Fatalf("err = %v, want %v", err, tc.wantErr)
			}
		})
	}
}

func TestVerifyAdminFromEnv(t *testing.T) {
	goodVal := "unit-admin-2026"
	env := map[string]string{
		EnvExpectedAdmin: goodVal,
		EnvCallerAdmin:   goodVal,
	}
	lookup := func(k string) (string, bool) {
		v, ok := env[k]
		return v, ok
	}
	if err := VerifyAdminFromEnv(lookup); err != nil {
		t.Fatalf("expected valid auth, got %v", err)
	}

	env[EnvCallerAdmin] = "mismatch-value-2026"
	if err := VerifyAdminFromEnv(lookup); !errors.Is(err, ErrUnauthorized) {
		t.Fatalf("expected ErrUnauthorized, got %v", err)
	}

	env["CUSTOM_ADMIN_ENV"] = goodVal
	if err := VerifyAdminFromEnvVar("CUSTOM_ADMIN_ENV", lookup); err != nil {
		t.Fatalf("expected valid custom env auth, got %v", err)
	}
	for _, badEnv := range []string{"", "1BAD", "BAD-NAME", "BAD NAME", "BAD\nNAME", EnvExpectedAdmin} {
		if err := VerifyAdminFromEnvVar(badEnv, lookup); !errors.Is(err, ErrInvalidEnvName) {
			t.Fatalf("VerifyAdminFromEnvVar(%q) = %v, want ErrInvalidEnvName", badEnv, err)
		}
	}
}
