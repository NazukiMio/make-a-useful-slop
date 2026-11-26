package auth

import (
	"crypto/sha256"
	"crypto/subtle"
	"errors"
	"strings"
)

const (
	// EnvAdminSecret is the environment variable holding the configured admin secret.
	EnvAdminSecret = "VOUCHERCODE_ADMIN_SECRET"
	// EnvAdminToken is the optional environment variable for supplying the caller's admin token.
	EnvAdminToken = "VOUCHERCODE_ADMIN_TOKEN"
)

var (
	ErrAdminSecretUnconfigured = errors.New("admin authentication is not configured: set VOUCHERCODE_ADMIN_SECRET")
	ErrUnauthorized            = errors.New("unauthorized: invalid or missing admin token")
)

// VerifyAdmin verifies the caller-supplied token against the configured secret
// using SHA-256 digests and constant-time comparison to avoid timing leaks.
func VerifyAdmin(expectedSecret, providedToken string) error {
	expected := strings.TrimSpace(expectedSecret)
	if expected == "" {
		return ErrAdminSecretUnconfigured
	}
	provided := strings.TrimSpace(providedToken)
	if provided == "" {
		return ErrUnauthorized
	}

	expectedHash := sha256.Sum256([]byte(expected))
	providedHash := sha256.Sum256([]byte(provided))
	if subtle.ConstantTimeCompare(expectedHash[:], providedHash[:]) != 1 {
		return ErrUnauthorized
	}
	return nil
}
