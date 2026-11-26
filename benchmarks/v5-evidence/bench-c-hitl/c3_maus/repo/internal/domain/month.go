package domain

import (
	"errors"
	"strings"
)

var ErrInvalidMonth = errors.New("month must be in YYYY-MM format (01..12)")

func ParseMonth(raw string) (string, error) {
	s := strings.TrimSpace(raw)
	if len(s) != 7 || s[4] != '-' {
		return "", ErrInvalidMonth
	}
	for i := 0; i < 7; i++ {
		if i == 4 {
			continue
		}
		if s[i] < '0' || s[i] > '9' {
			return "", ErrInvalidMonth
		}
	}
	year := int(s[0]-'0')*1000 + int(s[1]-'0')*100 + int(s[2]-'0')*10 + int(s[3]-'0')
	month := int(s[5]-'0')*10 + int(s[6]-'0')
	if year < 1 || month < 1 || month > 12 {
		return "", ErrInvalidMonth
	}
	return s, nil
}
