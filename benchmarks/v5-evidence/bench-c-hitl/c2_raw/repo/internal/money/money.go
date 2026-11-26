package money

import (
	"errors"
	"fmt"
	"math"
	"strconv"
	"strings"
)

// Cents represents a monetary amount in integer fen (1/100 yuan).
// Using int64 avoids binary floating-point precision drift.
type Cents int64

var (
	ErrInvalidAmount  = errors.New("invalid monetary amount")
	ErrNonPositive    = errors.New("amount must be greater than zero")
	ErrAmountOverflow = errors.New("monetary amount overflow")
)

// ParsePositiveYuan parses a decimal yuan string (e.g. "10", "10.5", "10.50")
// directly into integer Cents without using float64.
func ParsePositiveYuan(raw string) (Cents, error) {
	s := strings.TrimSpace(raw)
	if s == "" {
		return 0, fmt.Errorf("%w: empty string", ErrInvalidAmount)
	}
	if strings.HasPrefix(s, "-") {
		return 0, fmt.Errorf("%w: negative value %q", ErrNonPositive, raw)
	}
	if strings.HasPrefix(s, "+") {
		return 0, fmt.Errorf("%w: unexpected sign in %q", ErrInvalidAmount, raw)
	}

	parts := strings.Split(s, ".")
	if len(parts) > 2 {
		return 0, fmt.Errorf("%w: multiple decimal points in %q", ErrInvalidAmount, raw)
	}

	wholeStr := parts[0]
	if wholeStr == "" || !allDigits(wholeStr) {
		return 0, fmt.Errorf("%w: invalid integer part in %q", ErrInvalidAmount, raw)
	}

	var fracCents int64
	if len(parts) == 2 {
		fracStr := parts[1]
		if fracStr == "" || len(fracStr) > 2 || !allDigits(fracStr) {
			return 0, fmt.Errorf("%w: fractional part must have 1 or 2 digits in %q", ErrInvalidAmount, raw)
		}
		if len(fracStr) == 1 {
			fracStr += "0"
		}
		v, err := strconv.ParseInt(fracStr, 10, 64)
		if err != nil {
			return 0, fmt.Errorf("%w: %v", ErrInvalidAmount, err)
		}
		fracCents = v
	}

	whole, err := strconv.ParseInt(wholeStr, 10, 64)
	if err != nil {
		return 0, fmt.Errorf("%w: %v", ErrAmountOverflow, err)
	}
	if whole > (math.MaxInt64-fracCents)/100 {
		return 0, ErrAmountOverflow
	}

	total := Cents(whole*100 + fracCents)
	if total <= 0 {
		return 0, ErrNonPositive
	}
	return total, nil
}

// Add safely sums two Cents values, returning an error on int64 overflow.
func Add(a, b Cents) (Cents, error) {
	if b > 0 && a > Cents(math.MaxInt64)-b {
		return 0, ErrAmountOverflow
	}
	if b < 0 && a < Cents(math.MinInt64)-b {
		return 0, ErrAmountOverflow
	}
	return a + b, nil
}

// FormatYuan formats integer Cents as a fixed 2-decimal yuan string (e.g. "10.50").
func FormatYuan(c Cents) string {
	sign := ""
	v := int64(c)
	if v < 0 {
		sign = "-"
		if v == math.MinInt64 {
			return "-92233720368547758.08"
		}
		v = -v
	}
	return fmt.Sprintf("%s%d.%02d", sign, v/100, v%100)
}

func allDigits(s string) bool {
	for i := 0; i < len(s); i++ {
		if s[i] < '0' || s[i] > '9' {
			return false
		}
	}
	return true
}
