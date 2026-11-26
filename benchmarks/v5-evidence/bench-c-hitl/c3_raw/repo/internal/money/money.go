package money

import (
	"errors"
	"fmt"
	"math"
	"strings"
)

// ParsePositiveCents parses a positive decimal currency string (up to 2 decimal places)
// into integer cents without using floating-point arithmetic.
func ParsePositiveCents(raw string) (int64, error) {
	cents, err := ParseCents(raw)
	if err != nil {
		return 0, err
	}
	if cents <= 0 {
		return 0, errors.New("amount must be greater than 0")
	}
	return cents, nil
}

// ParseCents parses a non-negative decimal currency string (up to 2 decimal places)
// into integer cents without using floating-point arithmetic.
func ParseCents(raw string) (int64, error) {
	s := strings.TrimSpace(raw)
	if s == "" {
		return 0, errors.New("amount is required")
	}
	if strings.HasPrefix(s, "-") || strings.HasPrefix(s, "+") {
		return 0, fmt.Errorf("invalid amount %q: must be a non-negative number without sign", raw)
	}

	parts := strings.Split(s, ".")
	if len(parts) > 2 {
		return 0, fmt.Errorf("invalid amount %q: too many decimal points", raw)
	}

	wholeStr := parts[0]
	if wholeStr == "" {
		return 0, fmt.Errorf("invalid amount %q: missing integer part", raw)
	}
	var whole int64
	for i := 0; i < len(wholeStr); i++ {
		c := wholeStr[i]
		if c < '0' || c > '9' {
			return 0, fmt.Errorf("invalid amount %q: contains non-digit character", raw)
		}
		d := int64(c - '0')
		if whole > (math.MaxInt64-d)/10 {
			return 0, fmt.Errorf("invalid amount %q: value overflows", raw)
		}
		whole = whole*10 + d
	}

	var frac int64
	if len(parts) == 2 {
		fracStr := parts[1]
		if len(fracStr) == 0 || len(fracStr) > 2 {
			return 0, fmt.Errorf("invalid amount %q: must have 1 or 2 decimal places", raw)
		}
		for i := 0; i < len(fracStr); i++ {
			c := fracStr[i]
			if c < '0' || c > '9' {
				return 0, fmt.Errorf("invalid amount %q: contains non-digit character", raw)
			}
			frac = frac*10 + int64(c-'0')
		}
		if len(fracStr) == 1 {
			frac *= 10
		}
	}

	if whole > (math.MaxInt64-frac)/100 {
		return 0, fmt.Errorf("invalid amount %q: value overflows", raw)
	}
	return whole*100 + frac, nil
}

// FormatCents formats integer cents as a fixed 2-decimal-place string (e.g., 1234 -> "12.34").
func FormatCents(cents int64) string {
	neg := cents < 0
	var abs uint64
	if neg {
		abs = uint64(-(cents + 1)) + 1
	} else {
		abs = uint64(cents)
	}
	whole := abs / 100
	frac := abs % 100
	if neg {
		return fmt.Sprintf("-%d.%02d", whole, frac)
	}
	return fmt.Sprintf("%d.%02d", whole, frac)
}
