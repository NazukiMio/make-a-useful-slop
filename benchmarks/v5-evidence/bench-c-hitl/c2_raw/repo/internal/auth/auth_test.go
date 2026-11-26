package auth

import (
	"errors"
	"testing"
)

func TestVerifyAdmin(t *testing.T) {
	tests := []struct {
		name    string
		secret  string
		token   string
		wantErr error
	}{
		{name: "valid token", secret: "s3cr3t-key", token: "s3cr3t-key", wantErr: nil},
		{name: "missing secret", secret: "", token: "s3cr3t-key", wantErr: ErrAdminSecretUnconfigured},
		{name: "whitespace secret", secret: "   ", token: "s3cr3t-key", wantErr: ErrAdminSecretUnconfigured},
		{name: "missing token", secret: "s3cr3t-key", token: "", wantErr: ErrUnauthorized},
		{name: "wrong token", secret: "s3cr3t-key", token: "wrong-key", wantErr: ErrUnauthorized},
		{name: "prefix token", secret: "s3cr3t-key", token: "s3cr3t", wantErr: ErrUnauthorized},
	}

	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			err := VerifyAdmin(tc.secret, tc.token)
			if !errors.Is(err, tc.wantErr) {
				t.Fatalf("VerifyAdmin() error = %v, want %v", err, tc.wantErr)
			}
		})
	}
}
