package money

import (
	"errors"
	"math"
	"testing"
)

func TestParsePositiveYuan(t *testing.T) {
	tests := []struct {
		name    string
		input   string
		want    Cents
		wantErr error
	}{
		{name: "whole yuan", input: "10", want: 1000},
		{name: "one decimal", input: "10.5", want: 1050},
		{name: "two decimals", input: "19.99", want: 1999},
		{name: "one cent", input: "0.01", want: 1},
		{name: "trimmed spaces", input: "  0.30 ", want: 30},
		{name: "large valid", input: "99999999.99", want: 9999999999},
		{name: "zero", input: "0", wantErr: ErrNonPositive},
		{name: "zero decimal", input: "0.00", wantErr: ErrNonPositive},
		{name: "negative", input: "-5.00", wantErr: ErrNonPositive},
		{name: "too many decimals", input: "1.234", wantErr: ErrInvalidAmount},
		{name: "trailing dot", input: "1.", wantErr: ErrInvalidAmount},
		{name: "leading dot", input: ".50", wantErr: ErrInvalidAmount},
		{name: "scientific notation", input: "1e2", wantErr: ErrInvalidAmount},
		{name: "plus sign", input: "+10", wantErr: ErrInvalidAmount},
		{name: "empty", input: "", wantErr: ErrInvalidAmount},
		{name: "overflow", input: "99999999999999999999", wantErr: ErrAmountOverflow},
	}

	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			got, err := ParsePositiveYuan(tc.input)
			if tc.wantErr != nil {
				if !errors.Is(err, tc.wantErr) {
					t.Fatalf("ParsePositiveYuan(%q) error = %v, want %v", tc.input, err, tc.wantErr)
				}
				return
			}
			if err != nil {
				t.Fatalf("ParsePositiveYuan(%q) unexpected error: %v", tc.input, err)
			}
			if got != tc.want {
				t.Fatalf("ParsePositiveYuan(%q) = %d, want %d", tc.input, got, tc.want)
			}
		})
	}
}

func TestExactArithmeticNoFloatDrift(t *testing.T) {
	a, err := ParsePositiveYuan("0.10")
	if err != nil {
		t.Fatal(err)
	}
	b, err := ParsePositiveYuan("0.20")
	if err != nil {
		t.Fatal(err)
	}
	sum, err := Add(a, b)
	if err != nil {
		t.Fatal(err)
	}
	if FormatYuan(sum) != "0.30" {
		t.Fatalf("0.10 + 0.20 = %s, want 0.30", FormatYuan(sum))
	}
}

func TestAddOverflow(t *testing.T) {
	if _, err := Add(Cents(math.MaxInt64), 1); !errors.Is(err, ErrAmountOverflow) {
		t.Fatalf("expected ErrAmountOverflow, got %v", err)
	}
}

func TestFormatYuan(t *testing.T) {
	if got := FormatYuan(0); got != "0.00" {
		t.Fatalf("got %q, want 0.00", got)
	}
	if got := FormatYuan(5); got != "0.05" {
		t.Fatalf("got %q, want 0.05", got)
	}
	if got := FormatYuan(12345); got != "123.45" {
		t.Fatalf("got %q, want 123.45", got)
	}
	if got := FormatYuan(-105); got != "-1.05" {
		t.Fatalf("got %q, want -1.05", got)
	}
}
