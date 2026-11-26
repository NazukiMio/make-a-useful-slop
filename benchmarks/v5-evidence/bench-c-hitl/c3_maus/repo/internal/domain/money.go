package domain

import (
	"errors"
	"fmt"
	"math"
	"strings"
)

var (
	ErrInvalidAmount     = errors.New("invalid amount format")
	ErrNonPositiveAmount = errors.New("amount must be greater than 0")
	ErrAmountOverflow    = errors.New("amount exceeds maximum supported value")
)

func ParsePositiveCents(raw string) (int64, error) {
	s := strings.TrimSpace(raw)
	if s == "" {
		return 0, ErrInvalidAmount
	}
	if strings.HasPrefix(s, "-") {
		return 0, ErrNonPositiveAmount
	}
	if strings.HasPrefix(s, "+") {
		return 0, ErrInvalidAmount
	}

	wholePart := s
	fracPart := ""
	if idx := strings.IndexByte(s, '.'); idx >= 0 {
		wholePart = s[:idx]
		fracPart = s[idx+1:]
		if strings.ContainsRune(fracPart, '.') || len(fracPart) == 0 || len(fracPart) > 2 {
			return 0, ErrInvalidAmount
		}
	}
	if len(wholePart) == 0 {
		return 0, ErrInvalidAmount
	}

	var whole int64
	for i := 0; i < len(wholePart); i++ {
		ch := wholePart[i]
		if ch < '0' || ch > '9' {
			return 0, ErrInvalidAmount
		}
		digit := int64(ch - '0')
		if whole > (math.MaxInt64/100-digit)/10 {
			return 0, ErrAmountOverflow
		}
		whole = whole*10 + digit
	}

	var frac int64
	for i := 0; i < len(fracPart); i++ {
		ch := fracPart[i]
		if ch < '0' || ch > '9' {
			return 0, ErrInvalidAmount
		}
		frac = frac*10 + int64(ch-'0')
	}
	if len(fracPart) == 1 {
		frac *= 10
	}

	if whole > (math.MaxInt64-frac)/100 {
		return 0, ErrAmountOverflow
	}
	total := whole*100 + frac
	if total <= 0 {
		return 0, ErrNonPositiveAmount
	}
	return total, nil
}

func FormatCents(cents int64) string {
	sign := ""
	v := cents
	if v < 0 {
		sign = "-"
		v = -v
	}
	return fmt.Sprintf("%s%d.%02d", sign, v/100, v%100)
}
