package redact_test

import (
	"strings"
	"testing"

	"pettycash/internal/redact"
)

func TestTextRedactsSensitiveTokens(t *testing.T) {
	bearerSecret := "eyJ" + "hbGciOiJIUzI1NiJ9" + ".a:b/c+d=e"
	basicSecret := "dXN" + "lcjpwYXNz" + ":1/2+3=4"
	skSecret := "sk" + "-" + "proj" + "-abc123:def/ghi+jkl=mno"
	skLive := "sk" + "_live_" + "999888777:abc/def+ghi="
	ghpSecret := "ghp" + "_" + "1234567890" + "abcdefghij" + "1234567890" + "abcdef"
	awsSecret := "AK" + "IA" + "IOSFODNN7" + "EXAMPLE1"
	kvSecret := "super" + "Secret" + ":1/2+3=4.5"

	cases := []struct {
		name   string
		input  string
		secret string
	}{
		{
			name:   "bearer header with special chars",
			input:  "reimbursed call with Bearer " + bearerSecret + " for client",
			secret: bearerSecret,
		},
		{
			name:   "basic header with special chars",
			input:  "auth Basic " + basicSecret + " failed",
			secret: basicSecret,
		},
		{
			name:   "sk dash key",
			input:  "used key " + skSecret + " on receipt",
			secret: skSecret,
		},
		{
			name:   "sk live key",
			input:  `invalid value "` + skLive + `" for flag -amount`,
			secret: skLive,
		},
		{
			name:   "github token",
			input:  "token=" + ghpSecret,
			secret: ghpSecret,
		},
		{
			name:   "aws access key",
			input:  "aws key " + awsSecret + " leaked",
			secret: awsSecret,
		},
		{
			name:   "kv api key",
			input:  "api_key=" + kvSecret + " done",
			secret: kvSecret,
		},
		{
			name:   "kv password colon",
			input:  "password: " + kvSecret,
			secret: kvSecret,
		},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			got := redact.Text(tc.input)
			if strings.Contains(got, tc.secret) {
				t.Fatalf("redacted output still contains secret: %q", got)
			}
			if !strings.Contains(got, "[REDACTED]") {
				t.Fatalf("expected [REDACTED] marker in %q", got)
			}
		})
	}
}

func TestTextPreservesNormalNotes(t *testing.T) {
	input := "Bought desk-chair and task-1 supplies for 12.50 USD"
	if got := redact.Text(input); got != input {
		t.Fatalf("expected %q unchanged, got %q", input, got)
	}
}
