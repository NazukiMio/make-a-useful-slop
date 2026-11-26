package redact

import (
	"strings"
	"testing"
)

func join(parts ...string) string {
	return strings.Join(parts, "")
}

func TestTextRedactsSensitiveTokens(t *testing.T) {
	jwtHeader := join("eyJ", "hbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9")
	jwtPayload := join("eyJ", "zdWIiOiIxMjM0NTY3ODkwIn0")
	jwtSig := join("dozjgNryP4J3jVmNHl0w5N", "_XgL0n3I9PlFUP0THsR8U")
	fakeJWT := strings.Join([]string{jwtHeader, jwtPayload, jwtSig}, ".")

	fakeStripe := strings.Join([]string{"sk", "live", "1234567890abcdef"}, "_")
	fakeTok := strings.Join([]string{"tok", "abcdef123456789"}, "_")
	fakeGH := strings.Join([]string{"ghp", "1234567890abcdef", "1234567890abcdef1234"}, "_")
	fakeAWS := join("AKIA", "IOSFODNN7EXAMPLE")
	fakeAnt := strings.Join([]string{"sk", "ant", join("a", "pi03"), join("abcdef", "1234567890")}, "-")
	fakePEM := join("-----BEGIN ", "RSA PRIVATE KEY-----\nMIIEpAIBAAKCAQEA\n-----END ", "RSA PRIVATE KEY-----")

	cases := []struct {
		name      string
		input     string
		forbidden []string
		preserved []string
	}{
		{
			name:      "normal prose unchanged",
			input:     "Team lunch and basic supplies at corner cafe",
			preserved: []string{"Team lunch", "basic supplies", "corner cafe"},
		},
		{
			name:      "bearer token",
			input:     "Paid API bill with Bearer " + fakeJWT,
			forbidden: []string{jwtHeader, jwtSig},
			preserved: []string{"Paid API bill", Placeholder},
		},
		{
			name:      "key value secrets",
			input:     "setup api_key=" + fakeStripe + " db_password='supersecret99' x-auth-token: " + fakeTok,
			forbidden: []string{fakeStripe, "supersecret99", fakeTok},
			preserved: []string{"setup", Placeholder},
		},
		{
			name:      "vendor tokens",
			input:     fakeGH + " " + fakeAWS + " " + fakeAnt,
			forbidden: []string{fakeGH, fakeAWS, fakeAnt},
			preserved: []string{Placeholder},
		},
		{
			name:      "url credentials",
			input:     "receipt from https://" + join("admin", ":", "hunter2pass") + "@billing.example.com/inv/1",
			forbidden: []string{"hunter2pass"},
			preserved: []string{"billing.example.com/inv/1", Placeholder},
		},
		{
			name:      "standalone named secret token",
			input:     "reimbursement ref " + strings.Join([]string{"SECRET", "TOKEN", "987654"}, "_"),
			forbidden: []string{strings.Join([]string{"SECRET", "TOKEN", "987654"}, "_")},
			preserved: []string{"reimbursement ref", Placeholder},
		},
		{
			name:      "pem private key",
			input:     "key " + fakePEM + " done",
			forbidden: []string{"MIIEpAIBAAKCAQEA", "RSA PRIVATE KEY"},
			preserved: []string{"key", "done", Placeholder},
		},
		{
			name:      "luhn card number and ssn",
			input:     "card 4532-0151-1283-0366 ssn 123-45-6789",
			forbidden: []string{"4532-0151-1283-0366", "123-45-6789"},
			preserved: []string{"card", "ssn", Placeholder},
		},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			got := Text(tc.input)
			for _, bad := range tc.forbidden {
				if strings.Contains(got, bad) {
					t.Errorf("expected %q to be redacted from %q", bad, got)
				}
			}
			for _, keep := range tc.preserved {
				if !strings.Contains(got, keep) {
					t.Errorf("expected %q to be preserved in %q", keep, got)
				}
			}
		})
	}
}
