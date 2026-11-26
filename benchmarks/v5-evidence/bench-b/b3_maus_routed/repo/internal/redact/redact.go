package redact

import "regexp"

const replacement = "[REDACTED]"

type rule struct {
	re   *regexp.Regexp
	repl string
}

var rules = []rule{
	{
		re:   regexp.MustCompile(`(?i)\b(Bearer|Basic)(\s+)[^\s,;"']+`),
		repl: "${1}${2}" + replacement,
	},
	{
		re:   regexp.MustCompile(`\beyJ[^\s,;"']+\.[^\s,;"']+\.[^\s,;"']+`),
		repl: replacement,
	},
	{
		re:   regexp.MustCompile(`\b(?:sk|pk|rk)[-_][^\s,;"']{6,}`),
		repl: replacement,
	},
	{
		re:   regexp.MustCompile(`\b(?:gh[pousr]_|github_pat_)[^\s,;"']{6,}`),
		repl: replacement,
	},
	{
		re:   regexp.MustCompile(`\b(?:AKIA|ASIA)[0-9A-Z]{16}[^\s,;"']*`),
		repl: replacement,
	},
	{
		re:   regexp.MustCompile(`\bxox[baprs]-[^\s,;"']{6,}`),
		repl: replacement,
	},
	{
		re:   regexp.MustCompile(`(?i)\b(api[_-]?key|access[_-]?token|auth[_-]?token|secret[_-]?key|password|passwd|token|secret)(\s*[:=]\s*)(?:"[^"]*"|'[^']*'|[^\s,;]+)`),
		repl: "${1}${2}" + replacement,
	},
}

func Text(s string) string {
	out := s
	for _, r := range rules {
		out = r.re.ReplaceAllString(out, r.repl)
	}
	return out
}
