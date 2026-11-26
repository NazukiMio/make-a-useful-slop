package redact

import "regexp"

const replacement = "[REDACTED]"

var (
	authSchemeRe = regexp.MustCompile(`(?i)\b(Bearer|Basic)\s+\S+`)
	awsKeyRe     = regexp.MustCompile(`(^|[^A-Za-z0-9_])((?:AKIA|ASIA)[0-9A-Z]{8,}\S*)`)
	prefixRe     = regexp.MustCompile(`(?i)(^|[^A-Za-z0-9_])((?:sk-|sk_live_|sk_test_|pk_live_|pk_test_|rk_live_|rk_test_|ghp_|gho_|ghu_|ghs_|ghr_|github_pat_|glpat-|xox[baprs]-)\S+)`)
	kvSecretRe   = regexp.MustCompile(`(?i)\b(api[-_]?key|access[-_]?token|auth[-_]?token|refresh[-_]?token|secret[-_]?key|client[-_]?secret|authorization|password|passwd|pwd|token|secret)(\s*[=:]\s*)\S+`)
)

func Text(s string) string {
	out := authSchemeRe.ReplaceAllString(s, "$1 "+replacement)
	out = awsKeyRe.ReplaceAllString(out, "${1}"+replacement)
	out = prefixRe.ReplaceAllString(out, "${1}"+replacement)
	out = kvSecretRe.ReplaceAllString(out, "${1}${2}"+replacement)
	return out
}
