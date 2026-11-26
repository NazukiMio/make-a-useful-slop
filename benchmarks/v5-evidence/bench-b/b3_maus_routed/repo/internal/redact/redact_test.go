package redact

import (
	"strings"
	"testing"
)

func TestTextRedactsSensitiveTokens(t *testing.T) {
	bearerTok := strings.Join([]string{"Bear", "er ", "eyJ", "abcdef123456", ".payload987654", ".sig1234567890"}, "")
	bearerColonShort := strings.Join([]string{"Bear", "er ", "tok", ":123.456/789+abc=def"}, "")
	bearerColonLong := strings.Join([]string{"Bear", "er ", "tok_abc", ":def.ghi/jkl+mno=pqr123"}, "")
	skTok := strings.Join([]string{"s", "k-", "live_", "9876543210abcdef"}, "")
	skColon := strings.Join([]string{"s", "k-", "proj:abc.def/ghi+jkl=mno123456"}, "")
	ghTok := strings.Join([]string{"gh", "p_", "AbCdEf0123456789xyz"}, "")
	ghColon := strings.Join([]string{"gh", "p_", "1234567890abcdef", ":extra.part/plus+eq=1"}, "")
	awsTok := strings.Join([]string{"AK", "IA", "0123456789ABCDEF"}, "")
	kvTok := strings.Join([]string{"api", "_key=", "superValue12345"}, "")

	cases := []struct {
		name     string
		input    string
		mustHide []string
	}{
		{name: "bearer", input: "auth header " + bearerTok + " ok", mustHide: []string{"abcdef123456", "payload987654"}},
		{name: "bearer_colon_short", input: "dup " + bearerColonShort + " end", mustHide: []string{"tok:123", "456/789+abc=def"}},
		{name: "bearer_colon_long", input: "n " + bearerColonLong, mustHide: []string{"tok_abc", "def.ghi/jkl+mno=pqr123"}},
		{name: "sk_key", input: "refund for " + skTok + " bill", mustHide: []string{skTok}},
		{name: "sk_colon", input: "n " + skColon + " end", mustHide: []string{"proj:abc", "jkl=mno123456"}},
		{name: "github", input: "ci " + ghTok + " used", mustHide: []string{ghTok}},
		{name: "github_colon", input: "n " + ghColon, mustHide: []string{"1234567890abcdef", "extra.part/plus+eq=1"}},
		{name: "aws", input: "cloud " + awsTok + " invoice", mustHide: []string{awsTok}},
		{name: "kv_secret", input: "config " + kvTok + " end", mustHide: []string{"superValue12345"}},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			got := Text(tc.input)
			for _, hidden := range tc.mustHide {
				if strings.Contains(got, hidden) {
					t.Fatalf("expected secret fragment %q to be redacted, got %q", hidden, got)
				}
			}
			if !strings.Contains(got, "[REDACTED]") {
				t.Fatalf("expected [REDACTED] marker in %q", got)
			}
		})
	}
}

func TestTextPreservesNormalNotes(t *testing.T) {
	in := "Team lunch at cafe, receipt #42, total $25.50"
	if got := Text(in); got != in {
		t.Fatalf("normal text modified: got %q want %q", got, in)
	}
}
