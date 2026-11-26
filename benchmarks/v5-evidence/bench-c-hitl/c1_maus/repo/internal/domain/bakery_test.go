package domain

import (
	"errors"
	"testing"
	"time"
)

func TestReservePickupCancelFlow(t *testing.T) {
	now := time.Date(2026, 11, 25, 9, 0, 0, 0, time.UTC)
	ledger := &Ledger{}

	o1, rem, err := Reserve(ledger, "2026-11-25", "王阿姨", 2, now)
	if err != nil {
		t.Fatalf("unexpected reserve error: %v", err)
	}
	if o1.Code != "BP-001" || rem != 18 {
		t.Fatalf("got code=%s rem=%d, want BP-001 rem=18", o1.Code, rem)
	}

	picked, err := Pickup(ledger, "bp-001", now.Add(time.Hour))
	if err != nil {
		t.Fatalf("unexpected pickup error: %v", err)
	}
	if picked.Status != StatusPickedUp {
		t.Fatalf("got status %s, want picked_up", picked.Status)
	}

	if _, err := Pickup(ledger, "BP-001", now.Add(2*time.Hour)); !errors.Is(err, ErrAlreadyPickedUp) {
		t.Fatalf("expected ErrAlreadyPickedUp, got %v", err)
	}
	if _, _, err := Cancel(ledger, "BP-001", now.Add(2*time.Hour)); !errors.Is(err, ErrAlreadyPickedUp) {
		t.Fatalf("expected ErrAlreadyPickedUp on cancel, got %v", err)
	}

	o2, rem, err := Reserve(ledger, "2026-11-25", "李叔", 3, now)
	if err != nil || rem != 15 {
		t.Fatalf("second reserve failed: err=%v rem=%d", err, rem)
	}
	canceled, rem, err := Cancel(ledger, o2.Code, now.Add(time.Minute))
	if err != nil || canceled.Status != StatusCanceled || rem != 18 {
		t.Fatalf("cancel failed: err=%v status=%s rem=%d", err, canceled.Status, rem)
	}
	if _, err := Pickup(ledger, o2.Code, now.Add(2*time.Minute)); !errors.Is(err, ErrAlreadyCanceled) {
		t.Fatalf("expected ErrAlreadyCanceled on pickup, got %v", err)
	}
	if _, _, err := Cancel(ledger, o2.Code, now.Add(2*time.Minute)); !errors.Is(err, ErrAlreadyCanceled) {
		t.Fatalf("expected ErrAlreadyCanceled on double cancel, got %v", err)
	}
}

func TestReserveBoundariesAndDateIsolation(t *testing.T) {
	now := time.Date(2026, 11, 25, 9, 0, 0, 0, time.UTC)
	ledger := &Ledger{}

	if _, _, err := Reserve(ledger, "2026-11-25", " ", 1, now); !errors.Is(err, ErrInvalidCustomer) {
		t.Fatalf("expected ErrInvalidCustomer, got %v", err)
	}
	if _, _, err := Reserve(ledger, "2026/11/25", "张三", 1, now); !errors.Is(err, ErrInvalidDate) {
		t.Fatalf("expected ErrInvalidDate, got %v", err)
	}
	if _, _, err := Reserve(ledger, "2026-11-25", "张三", 0, now); !errors.Is(err, ErrInvalidQty) {
		t.Fatalf("expected ErrInvalidQty for 0, got %v", err)
	}
	if _, _, err := Reserve(ledger, "2026-11-25", "张三", -2, now); !errors.Is(err, ErrInvalidQty) {
		t.Fatalf("expected ErrInvalidQty for -2, got %v", err)
	}

	if _, rem, err := Reserve(ledger, "2026-11-25", "大单客", 19, now); err != nil || rem != 1 {
		t.Fatalf("reserve 19 failed: err=%v rem=%d", err, rem)
	}
	if _, rem, err := Reserve(ledger, "2026-11-25", "超卖客", 2, now); !errors.Is(err, ErrOverLimit) || rem != 1 {
		t.Fatalf("expected ErrOverLimit rem=1, got err=%v rem=%d", err, rem)
	}
	if _, rem, err := Reserve(ledger, "2026-11-26", "次日客", 20, now); err != nil || rem != 0 {
		t.Fatalf("next day reserve should be independent: err=%v rem=%d", err, rem)
	}

	s, err := Summary(ledger, "2026-11-25")
	if err != nil {
		t.Fatalf("summary error: %v", err)
	}
	if s.Reserved != 19 || s.PickedUp != 0 || s.Remaining != 1 {
		t.Fatalf("unexpected summary: %+v", s)
	}
}

func TestNotFoundErrors(t *testing.T) {
	now := time.Date(2026, 11, 25, 9, 0, 0, 0, time.UTC)
	ledger := &Ledger{}

	if _, err := Pickup(ledger, "BP-999", now); !errors.Is(err, ErrNotFound) {
		t.Fatalf("expected ErrNotFound, got %v", err)
	}
	if _, _, err := Cancel(ledger, "BP-999", now); !errors.Is(err, ErrNotFound) {
		t.Fatalf("expected ErrNotFound, got %v", err)
	}
}
