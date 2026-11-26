package redact

import (
	"regexp"
	"strings"
)

const Placeholder = "[REDACTED]"

var (
	// PEM private key blocks.
	rePEMBlock = regexp.MustCompile(`(?s)-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?-----END [A-Z0-9 ]*PRIVATE KEY-----`)

	// Credentials embedded in URLs: https://user:pass@host
	reURLCreds = regexp.MustCompile(`(?i)\b([a-z][a-z0-9+.-]*://)([^/\s:@]+):([^/\s@]+)@`)

	// Authorization headers and Bearer/Basic tokens.
	reAuthHeader = regexp.MustCompile(`(?i)\b(?:authorization\s*[:=]\s*(?:bearer|basic|token)\s+\S+|bearer\s+[A-Za-z0-9._~+/=-]{4,}|basic\s+[A-Za-z0-9+/]{12,}={0,2}\b)`)

	// Key-value secret assignments: token=..., x-api-key: "...", db_password=...
	reKeyValueSecret = regexp.MustCompile(`(?i)\b([a-z0-9_-]*(?:api[_-]?key|apikey|access[_-]?token|auth[_-]?token|refresh[_-]?token|id[_-]?token|secret[_-]?key|client[_-]?secret|private[_-]?key|signing[_-]?key|session[_-]?token|session[_-]?id|secret|token|password|passwd|pwd|credential))\s*([:=])\s*(?:"[^"]*"|'[^']*'|[^\s,;}\]]+)`)

	// JWTs: header.payload.signature
	reJWT = regexp.MustCompile(`\beyJ[A-Za-z0-9_-]{6,}\.eyJ[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{6,}\b`)

	// Known vendor/platform secret token prefixes.
	reVendorTokens = regexp.MustCompile(`\b(?:` + strings.Join([]string{
		`gh[pousr]_[A-Za-z0-9_]{16,}`,
		`github_pat_[A-Za-z0-9_]{20,}`,
		`(?:AKIA|ASIA|AGPA|AIDA|AROA|AIPA|ANPA|ANVA)[A-Z0-9]{16}`,
		`sk(?:[-_](?:live|test|proj|ant|org))?[-_][A-Za-z0-9_-]{12,}`,
		`(?:pk|rk)_(?:live|test)_[A-Za-z0-9]{12,}`,
		`xox[baprs]-[A-Za-z0-9-]{10,}`,
		`AIza[0-9A-Za-z_-]{30,}`,
		`SG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}`,
		`npm_[A-Za-z0-9]{20,}`,
		`glpat-[A-Za-z0-9_-]{16,}`,
		`hf_[A-Za-z0-9]{16,}`,
		`(?:tok|sec|pat|key)_[A-Za-z0-9_-]{12,}`,
	}, `|`) + `)\b`)

	// Standalone secret-like identifiers with underscores/digits (e.g., SECRET_TOKEN_12345).
	reNamedSecretToken = regexp.MustCompile(`(?i)\b[A-Z0-9_-]*(?:secret|token|apikey|api_key|passwd|password)[A-Z0-9_-]*\b`)

	// US SSN format.
	reSSN = regexp.MustCompile(`\b\d{3}-\d{2}-\d{4}\b`)

	// Potential payment card numbers (13-19 digits with optional spaces/hyphens).
	reCardCandidate = regexp.MustCompile(`\b(?:\d[ -]?){13,19}\b`)
)

// Text scrubs sensitive tokens, credentials, and payment identifiers from s.
func Text(s string) string {
	if s == "" {
		return ""
	}

	out := rePEMBlock.ReplaceAllString(s, Placeholder)
	out = reURLCreds.ReplaceAllString(out, "${1}"+Placeholder+":"+Placeholder+"@")
	out = reAuthHeader.ReplaceAllStringFunc(out, func(match string) string {
		fields := strings.Fields(match)
		if len(fields) == 0 {
			return Placeholder
		}
		return fields[0] + " " + Placeholder
	})
	out = reKeyValueSecret.ReplaceAllString(out, "${1}${2}"+Placeholder)
	out = reJWT.ReplaceAllString(out, Placeholder)
	out = reVendorTokens.ReplaceAllString(out, Placeholder)
	out = reNamedSecretToken.ReplaceAllStringFunc(out, func(match string) string {
		// Keep plain words like "token" or "secret" alone; redact compound identifiers with
		// separators or digits (e.g. SECRET_TOKEN_123, api_key_prod).
		if strings.ContainsAny(match, "_-0123456789") && len(match) >= 8 {
			return Placeholder
		}
		return match
	})
	out = reSSN.ReplaceAllString(out, Placeholder)
	out = reCardCandidate.ReplaceAllStringFunc(out, func(match string) string {
		if isLikelyCardNumber(match) {
			return Placeholder
		}
		return match
	})

	return out
}

func isLikelyCardNumber(s string) bool {
	var digits []int
	for i := 0; i < len(s); i++ {
		c := s[i]
		if c >= '0' && c <= '9' {
			digits = append(digits, int(c-'0'))
		}
	}
	if len(digits) < 13 || len(digits) > 19 {
		return false
	}
	// Luhn checksum check.
	sum := 0
	alt := false
	for i := len(digits) - 1; i >= 0; i-- {
		d := digits[i]
		if alt {
			d *= 2
			if d > 9 {
				d -= 9
			}
		}
		sum += d
		alt = !alt
	}
	return sum%10 == 0
}
