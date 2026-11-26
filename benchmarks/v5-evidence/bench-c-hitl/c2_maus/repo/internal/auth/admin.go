package auth

import (
	"crypto/sha256"
	"crypto/subtle"
	"errors"
	"os"
	"strings"
)

const (
	EnvExpectedAdmin = "VOUCHERCODE_ADMIN_TOKEN"
	EnvCallerAdmin   = "VOUCHERCODE_CALLER_TOKEN"
	minKeyLength     = 8
)

var (
	ErrAdminNotConfigured = errors.New("admin authentication is not configured")
	ErrWeakAdminKey       = errors.New("admin token must be at least 8 non-whitespace characters")
	ErrUnauthorized       = errors.New("admin authentication failed")
	ErrInvalidEnvName     = errors.New("invalid token environment variable name")
)

func VerifyAdmin(expected, provided string) error {
	exp := strings.TrimSpace(expected)
	if exp == "" {
		return ErrAdminNotConfigured
	}
	if len(exp) < minKeyLength {
		return ErrWeakAdminKey
	}
	got := strings.TrimSpace(provided)
	if got == "" {
		return ErrUnauthorized
	}

	expSum := sha256.Sum256([]byte(exp))
	gotSum := sha256.Sum256([]byte(got))
	if subtle.ConstantTimeCompare(expSum[:], gotSum[:]) != 1 {
		return ErrUnauthorized
	}
	return nil
}

func VerifyAdminFromEnv(lookup func(string) (string, bool)) error {
	return VerifyAdminFromEnvVar(EnvCallerAdmin, lookup)
}

func VerifyAdminFromEnvVar(callerEnvVar string, lookup func(string) (string, bool)) error {
	if !isValidEnvName(callerEnvVar) || callerEnvVar == EnvExpectedAdmin {
		return ErrInvalidEnvName
	}
	if lookup == nil {
		lookup = os.LookupEnv
	}
	expected, _ := lookup(EnvExpectedAdmin)
	provided, _ := lookup(callerEnvVar)
	return VerifyAdmin(expected, provided)
}

func isValidEnvName(name string) bool {
	if name == "" || len(name) > 64 {
		return false
	}
	for i := 0; i < len(name); i++ {
		c := name[i]
		isLetter := (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || c == '_'
		isDigit := c >= '0' && c <= '9'
		if i == 0 && !isLetter {
			return false
		}
		if !isLetter && !isDigit {
			return false
		}
	}
	return true
}
