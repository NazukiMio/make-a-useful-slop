package money

import (
	"errors"
	"testing"
)

func TestParseYuanToCents(t *testing.T) {
	cases := []struct {
		in      string
		want    int64
		wantErr error
	}{
		{in: "0.01", want: 1},
		{in: "0.1", want: 10},
		{in: "0.10", want: 10},
		{in: "0.20", want: 20},
		{in: "12.50", want: 1250},
		{in: "100", want: 10000},
		{in: "99999999.99", want: 9999999999},
		{in: "0", wantErr: ErrNonPositive},
		{in: "0.00", wantErr: ErrNonPositive},
		{in: "-1.00", wantErr: ErrInvalidAmount},
		{in: "+1.00", wantErr: ErrInvalidAmount},
		{in: "1.234", wantErr: ErrInvalidAmount},
		{in: "1.", wantErr: ErrInvalidAmount},
		{in: ".50", wantErr: ErrInvalidAmount},
		{in: "abc", wantErr: ErrInvalidAmount},
		{in: "92233720368547758.08", wantErr: ErrAmountOverflow},
	}

	for _, tc := range cases {
		got, err := ParseYuanToCents(tc.in)
		if tc.wantErr != nil {
			if !errors.Is(err, tc.wantErr) {
				t.Fatalf("ParseYuanToCents(%q) err = %v, want %v", tc.in, err, tc.wantErr)
			}
			continue
		}
		if err != nil {
			t.Fatalf("ParseYuanToCents(%q) unexpected err: %v", tc.in, err)
		}
		if got != tc.want {
			t.Fatalf("ParseYuanToCents(%q) = %d, want %d", tc.in, got, tc.want)
		}
	}
}

func TestAddCentsPrecisionAndOverflow(t *testing.T) {
	a, err := ParseYuanToCents("0.10")
	if err != nil {
		t.Fatal(err)
	}
	b, err := ParseYuanToCents("0.20")
	if err != nil {
		t.Fatal(err)
	}
	sum, err := AddCents(a, b)
	if err != nil {
		t.Fatal(err)
	}
	if sum != 30 || FormatCents(sum) != "0.30" {
		t.Fatalf("got %d (%s), want 30 (0.30)", sum, FormatCents(sum))
	}

	if _, err := AddCents(maxInt64, 1); !errors.Is(err, ErrAmountOverflow) {
		t.Fatalf("expected overflow error, got %v", err)
	}

	raw := "tok:sample.val/a+b="
	_, err = ParseYuanToCents(raw)
	if !errors.Is(err, ErrInvalidAmount) {
		t.Fatalf("expected ErrInvalidAmount, got %v", err)
	}
	if err != nil && err.Error() != ErrInvalidAmount.Error() {
		t.Fatalf("error echoed raw input: %v", err)
	}
}
