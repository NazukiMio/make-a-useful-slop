package money

import (
	"errors"
	"fmt"
	"strconv"
	"strings"
)

const (
	maxInt64       = int64(^uint64(0) >> 1)
	centsPerYuan   = int64(100)
	maxWholeYuan   = maxInt64 / centsPerYuan
	maxDecimalPart = 2
)

var (
	ErrInvalidAmount  = errors.New("invalid amount")
	ErrNonPositive    = errors.New("amount must be greater than zero")
	ErrAmountOverflow = errors.New("amount overflows int64 cents")
)

func ParseYuanToCents(raw string) (int64, error) {
	s := strings.TrimSpace(raw)
	if s == "" || strings.HasPrefix(s, "+") || strings.HasPrefix(s, "-") {
		return 0, ErrInvalidAmount
	}

	parts := strings.Split(s, ".")
	if len(parts) > 2 {
		return 0, ErrInvalidAmount
	}

	wholeStr := parts[0]
	if wholeStr == "" || !isASCIIOnlyDigits(wholeStr) {
		return 0, ErrInvalidAmount
	}

	whole, err := strconv.ParseInt(wholeStr, 10, 64)
	if err != nil || whole > maxWholeYuan {
		return 0, ErrAmountOverflow
	}

	var frac int64
	if len(parts) == 2 {
		fracStr := parts[1]
		if fracStr == "" || len(fracStr) > maxDecimalPart || !isASCIIOnlyDigits(fracStr) {
			return 0, ErrInvalidAmount
		}
		if len(fracStr) == 1 {
			fracStr += "0"
		}
		frac, err = strconv.ParseInt(fracStr, 10, 64)
		if err != nil {
			return 0, ErrInvalidAmount
		}
	}

	if whole == maxWholeYuan && frac > maxInt64%centsPerYuan {
		return 0, ErrAmountOverflow
	}

	cents := whole*centsPerYuan + frac
	if cents <= 0 {
		return 0, ErrNonPositive
	}
	return cents, nil
}

func AddCents(a, b int64) (int64, error) {
	if a < 0 || b < 0 {
		return 0, ErrInvalidAmount
	}
	if a > maxInt64-b {
		return 0, ErrAmountOverflow
	}
	return a + b, nil
}

func FormatCents(cents int64) string {
	sign := ""
	whole := cents / centsPerYuan
	rem := cents % centsPerYuan
	if cents < 0 {
		sign = "-"
		whole = -whole
		rem = -rem
	}
	return fmt.Sprintf("%s%d.%02d", sign, whole, rem)
}

func isASCIIOnlyDigits(s string) bool {
	for i := 0; i < len(s); i++ {
		if s[i] < '0' || s[i] > '9' {
			return false
		}
	}
	return true
}
