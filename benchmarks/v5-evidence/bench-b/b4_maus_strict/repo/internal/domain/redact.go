package domain

import "regexp"

const redactedToken = "[REDACTED]"

var (
	authHeaderRe = regexp.MustCompile(`(?i)\b(?:bearer|basic)(?:\s+|[=:])\S+`)
	tokenPrefixRe = regexp.MustCompile(`(?:sk-|ghp_|AKIA|xox[a-zA-Z0-9])\S*`)
	jwtRe = regexp.MustCompile(`eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]*\S*`)
)

func Redact(input string) string {
	out := authHeaderRe.ReplaceAllString(input, redactedToken)
	out = jwtRe.ReplaceAllString(out, redactedToken)
	out = tokenPrefixRe.ReplaceAllString(out, redactedToken)
	return out
}
