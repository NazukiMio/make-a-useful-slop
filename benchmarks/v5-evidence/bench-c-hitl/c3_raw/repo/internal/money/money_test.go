package money

import "testing"

func TestParsePositiveCents(t *testing.T) {
	valid := []struct {
		in   string
		want int64
	}{
		{"1", 100},
		{"1000", 100000},
		{"0.01", 1},
		{"0.1", 10},
		{"19.9", 1990},
		{"19.95", 1995},
		{" 42.50 ", 4250},
		{"000.50", 50},
	}
	for _, tc := range valid {
		got, err := ParsePositiveCents(tc.in)
		if err != nil {
			t.Fatalf("ParsePositiveCents(%q) unexpected error: %v", tc.in, err)
		}
		if got != tc.want {
			t.Errorf("ParsePositiveCents(%q) = %d, want %d", tc.in, got, tc.want)
		}
	}

	invalid := []string{
		"",
		"   ",
		"0",
		"0.00",
		"-10",
		"+10",
		".50",
		"10.",
		"10.123",
		"10.1.2",
		"abc",
		"12a.34",
		"999999999999999999999",
	}
	for _, in := range invalid {
		if got, err := ParsePositiveCents(in); err == nil {
			t.Errorf("ParsePositiveCents(%q) = %d, want error", in, got)
		}
	}
}

func TestFormatCents(t *testing.T) {
	cases := []struct {
		in   int64
		want string
	}{
		{0, "0.00"},
		{1, "0.01"},
		{10, "0.10"},
		{1995, "19.95"},
		{100000, "1000.00"},
		{-1, "-0.01"},
		{-25050, "-250.50"},
	}
	for _, tc := range cases {
		if got := FormatCents(tc.in); got != tc.want {
			t.Errorf("FormatCents(%d) = %q, want %q", tc.in, got, tc.want)
		}
	}
}
