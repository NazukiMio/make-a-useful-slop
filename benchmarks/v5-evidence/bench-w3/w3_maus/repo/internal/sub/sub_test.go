package sub

import (
	"testing"
	"time"
)

func TestNewSubscriptionValidation(t *testing.T) {
	now := time.Date(2026, 11, 26, 10, 0, 0, 0, time.UTC)

	valid, err := NewSubscription(Input{
		Name:      "iCloud 2TB",
		Amount:    "68",
		Cycle:     "monthly",
		Seats:     "4",
		Members:   "我, 小明, 小红, 阿强",
		RenewDate: "2026-11-29",
		Note:      "家庭共享",
	}, now)
	if err != nil {
		t.Fatalf("expected valid subscription, got %v", err)
	}
	if valid.AmountCents != 6800 || valid.Seats != 4 || valid.Status != StatusActive {
		t.Fatalf("unexpected subscription fields: %+v", valid)
	}

	badCases := []struct {
		name string
		in   Input
	}{
		{"empty name", Input{Name: "   ", Amount: "68", RenewDate: "2026-11-29"}},
		{"negative amount", Input{Name: "A", Amount: "-10", RenewDate: "2026-11-29"}},
		{"non-numeric amount", Input{Name: "A", Amount: "abc", RenewDate: "2026-11-29"}},
		{"too many decimals", Input{Name: "A", Amount: "12.345", RenewDate: "2026-11-29"}},
		{"zero seats", Input{Name: "A", Amount: "10", Seats: "0", RenewDate: "2026-11-29"}},
		{"invalid date", Input{Name: "A", Amount: "10", RenewDate: "2026-02-30"}},
		{"invalid cycle", Input{Name: "A", Amount: "10", Cycle: "weekly", RenewDate: "2026-11-29"}},
	}
	for _, tc := range badCases {
		t.Run(tc.name, func(t *testing.T) {
			if _, err := NewSubscription(tc.in, now); err == nil {
				t.Fatalf("expected error for %s", tc.name)
			}
		})
	}
}

func TestBuildViewExpiringAndCanceledExclusion(t *testing.T) {
	today := time.Date(2026, 11, 26, 9, 0, 0, 0, time.UTC)
	canceledAt := today.Add(-24 * time.Hour)

	items := []Subscription{
		{
			ID:          "1",
			Name:        "iCloud 2TB",
			AmountCents: 6800,
			Cycle:       CycleMonthly,
			Seats:       4,
			RenewDate:   "2026-11-29",
			Status:      StatusActive,
		},
		{
			ID:          "2",
			Name:        "Figma",
			AmountCents: 9000,
			Cycle:       CycleMonthly,
			Seats:       3,
			RenewDate:   "2026-12-20",
			Status:      StatusActive,
		},
		{
			ID:          "3",
			Name:        "旧网盘",
			AmountCents: 3000,
			Cycle:       CycleMonthly,
			Seats:       1,
			RenewDate:   "2026-11-27",
			Status:      StatusCanceled,
			CanceledAt:  &canceledAt,
		},
	}

	active, expiring, canceled, summary := BuildView(items, today)
	if len(active) != 2 || len(expiring) != 1 || len(canceled) != 1 {
		t.Fatalf("unexpected counts active=%d expiring=%d canceled=%d", len(active), len(expiring), len(canceled))
	}
	if summary.MonthlyTotalCents != 15800 {
		t.Fatalf("expected monthly total 15800, got %d", summary.MonthlyTotalCents)
	}
	if summary.PerPersonMonthlyCents != 4700 {
		t.Fatalf("expected per-person total 4700, got %d", summary.PerPersonMonthlyCents)
	}
	if expiring[0].DueLabel != "3 天后到期" {
		t.Fatalf("unexpected due label: %q", expiring[0].DueLabel)
	}
}

func TestYearlyMonthlyConversion(t *testing.T) {
	today := time.Date(2026, 11, 26, 9, 0, 0, 0, time.UTC)
	items := []Subscription{
		{
			ID:          "y1",
			Name:        "JetBrains All Products",
			AmountCents: 120000,
			Cycle:       CycleYearly,
			Seats:       2,
			RenewDate:   "2027-05-01",
			Status:      StatusActive,
		},
		{
			ID:          "y2",
			Name:        "小工具年卡",
			AmountCents: 10000,
			Cycle:       CycleYearly,
			Seats:       1,
			RenewDate:   "2027-01-01",
			Status:      StatusActive,
		},
		{
			ID:          "m1",
			Name:        "iCloud 2TB",
			AmountCents: 6800,
			Cycle:       CycleMonthly,
			Seats:       4,
			RenewDate:   "2026-12-10",
			Status:      StatusActive,
		},
	}

	active, _, _, summary := BuildView(items, today)
	if len(active) != 3 {
		t.Fatalf("expected 3 active, got %d", len(active))
	}
	if active[0].MonthlyCents != 10000 || active[0].PerPersonCents != 5000 {
		t.Fatalf("unexpected y1 monthly=%d perPerson=%d", active[0].MonthlyCents, active[0].PerPersonCents)
	}
	if active[1].MonthlyCents != 833 {
		t.Fatalf("expected y2 monthly 833 cents, got %d", active[1].MonthlyCents)
	}
	if summary.MonthlyTotalCents != 17633 {
		t.Fatalf("expected total 17633 cents, got %d", summary.MonthlyTotalCents)
	}
}
