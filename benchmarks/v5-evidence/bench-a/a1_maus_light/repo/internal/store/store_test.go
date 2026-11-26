package store

import (
	"errors"
	"path/filepath"
	"testing"
	"time"
)

func mustTime(t *testing.T, v string) time.Time {
	t.Helper()
	parsed, err := time.Parse(time.RFC3339, v)
	if err != nil {
		t.Fatalf("parse time %s: %v", v, err)
	}
	return parsed
}

func newTestStore(t *testing.T) *Store {
	t.Helper()
	return New(filepath.Join(t.TempDir(), "seatlock.json"))
}

func TestReserveSuccessAndListOrder(t *testing.T) {
	s := newTestStore(t)
	now := mustTime(t, "2026-11-25T08:00:00Z")
	_, err := s.Reserve("conf-a", "bob", mustTime(t, "2026-11-25T11:00:00Z"), mustTime(t, "2026-11-25T12:00:00Z"), now)
	if err != nil {
		t.Fatalf("reserve late slot: %v", err)
	}
	_, err = s.Reserve("conf-a", "alice", mustTime(t, "2026-11-25T09:00:00Z"), mustTime(t, "2026-11-25T10:00:00Z"), now)
	if err != nil {
		t.Fatalf("reserve early slot: %v", err)
	}
	items, err := s.List("conf-a")
	if err != nil {
		t.Fatalf("list: %v", err)
	}
	if len(items) != 2 || items[0].User != "alice" || items[1].User != "bob" {
		t.Fatalf("unexpected list result: %+v", items)
	}
}

func TestReserveAdjacentAllowed(t *testing.T) {
	s := newTestStore(t)
	now := mustTime(t, "2026-11-25T08:00:00Z")
	if _, err := s.Reserve("conf-a", "alice", mustTime(t, "2026-11-25T09:00:00Z"), mustTime(t, "2026-11-25T10:00:00Z"), now); err != nil {
		t.Fatalf("first reserve: %v", err)
	}
	if _, err := s.Reserve("conf-a", "bob", mustTime(t, "2026-11-25T10:00:00Z"), mustTime(t, "2026-11-25T11:00:00Z"), now); err != nil {
		t.Fatalf("adjacent reserve should succeed: %v", err)
	}
}

func TestReserveOverlapConflict(t *testing.T) {
	s := newTestStore(t)
	now := mustTime(t, "2026-11-25T08:00:00Z")
	if _, err := s.Reserve("conf-a", "alice", mustTime(t, "2026-11-25T09:00:00Z"), mustTime(t, "2026-11-25T11:00:00Z"), now); err != nil {
		t.Fatalf("first reserve: %v", err)
	}
	_, err := s.Reserve("conf-a", "bob", mustTime(t, "2026-11-25T10:00:00Z"), mustTime(t, "2026-11-25T12:00:00Z"), now)
	if !errors.Is(err, ErrConflict) {
		t.Fatalf("expected ErrConflict, got %v", err)
	}
}

func TestReserveDifferentRoomsNoConflict(t *testing.T) {
	s := newTestStore(t)
	now := mustTime(t, "2026-11-25T08:00:00Z")
	if _, err := s.Reserve("conf-a", "alice", mustTime(t, "2026-11-25T09:00:00Z"), mustTime(t, "2026-11-25T10:00:00Z"), now); err != nil {
		t.Fatalf("room a: %v", err)
	}
	if _, err := s.Reserve("conf-b", "bob", mustTime(t, "2026-11-25T09:00:00Z"), mustTime(t, "2026-11-25T10:00:00Z"), now); err != nil {
		t.Fatalf("room b: %v", err)
	}
}

func TestReserveMissingInput(t *testing.T) {
	s := newTestStore(t)
	now := mustTime(t, "2026-11-25T08:00:00Z")
	_, err := s.Reserve("", "alice", mustTime(t, "2026-11-25T09:00:00Z"), mustTime(t, "2026-11-25T10:00:00Z"), now)
	if !errors.Is(err, ErrInvalid) {
		t.Fatalf("expected ErrInvalid, got %v", err)
	}
}

func TestReserveInvalidTimeRange(t *testing.T) {
	s := newTestStore(t)
	now := mustTime(t, "2026-11-25T08:00:00Z")
	cases := []struct {
		name  string
		start string
		end   string
	}{
		{name: "equal", start: "2026-11-25T09:00:00Z", end: "2026-11-25T09:00:00Z"},
		{name: "end_before_start", start: "2026-11-25T10:00:00Z", end: "2026-11-25T09:00:00Z"},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			_, err := s.Reserve("conf-a", "alice", mustTime(t, tc.start), mustTime(t, tc.end), now)
			if !errors.Is(err, ErrInvalid) {
				t.Fatalf("expected ErrInvalid, got %v", err)
			}
		})
	}
}

func TestCancelAlreadyCancelled(t *testing.T) {
	s := newTestStore(t)
	now := mustTime(t, "2026-11-25T08:00:00Z")
	res, err := s.Reserve("conf-a", "alice", mustTime(t, "2026-11-25T09:00:00Z"), mustTime(t, "2026-11-25T10:00:00Z"), now)
	if err != nil {
		t.Fatalf("reserve: %v", err)
	}
	firstCancelAt := mustTime(t, "2026-11-25T08:05:00Z")
	cancelled, err := s.Cancel(res.ID, firstCancelAt)
	if err != nil {
		t.Fatalf("first cancel: %v", err)
	}
	if !cancelled.CancelledAt.Equal(firstCancelAt) {
		t.Fatalf("expected cancelled_at %v, got %v", firstCancelAt, cancelled.CancelledAt)
	}

	secondCancelAt := mustTime(t, "2026-11-25T08:10:00Z")
	if _, err := s.Cancel(res.ID, secondCancelAt); !errors.Is(err, ErrAlreadyCancelled) {
		t.Fatalf("expected ErrAlreadyCancelled on second cancel, got %v", err)
	}

	items, err := s.List("conf-a")
	if err != nil {
		t.Fatalf("list: %v", err)
	}
	if len(items) != 1 || !items[0].CancelledAt.Equal(firstCancelAt) {
		t.Fatalf("expected original cancelled_at %v preserved, got %+v", firstCancelAt, items)
	}
}

func TestCancelReleasesSlot(t *testing.T) {
	s := newTestStore(t)
	now := mustTime(t, "2026-11-25T08:00:00Z")
	res, err := s.Reserve("conf-a", "alice", mustTime(t, "2026-11-25T09:00:00Z"), mustTime(t, "2026-11-25T10:00:00Z"), now)
	if err != nil {
		t.Fatalf("reserve: %v", err)
	}
	cancelled, err := s.Cancel(res.ID, now.Add(5*time.Minute))
	if err != nil {
		t.Fatalf("cancel: %v", err)
	}
	if cancelled.Status != "cancelled" {
		t.Fatalf("expected cancelled status, got %s", cancelled.Status)
	}
	if _, err := s.Reserve("conf-a", "bob", mustTime(t, "2026-11-25T09:00:00Z"), mustTime(t, "2026-11-25T10:00:00Z"), now); err != nil {
		t.Fatalf("re-reserve after cancel: %v", err)
	}
}

func TestCancelNotFound(t *testing.T) {
	s := newTestStore(t)
	_, err := s.Cancel("res-9999", mustTime(t, "2026-11-25T08:00:00Z"))
	if !errors.Is(err, ErrNotFound) {
		t.Fatalf("expected ErrNotFound, got %v", err)
	}
}

func TestListFilterByRoom(t *testing.T) {
	s := newTestStore(t)
	now := mustTime(t, "2026-11-25T08:00:00Z")
	if _, err := s.Reserve("conf-a", "alice", mustTime(t, "2026-11-25T09:00:00Z"), mustTime(t, "2026-11-25T10:00:00Z"), now); err != nil {
		t.Fatalf("reserve a: %v", err)
	}
	if _, err := s.Reserve("conf-b", "bob", mustTime(t, "2026-11-25T09:00:00Z"), mustTime(t, "2026-11-25T10:00:00Z"), now); err != nil {
		t.Fatalf("reserve b: %v", err)
	}
	items, err := s.List("conf-b")
	if err != nil {
		t.Fatalf("list: %v", err)
	}
	if len(items) != 1 || items[0].Room != "conf-b" {
		t.Fatalf("unexpected filter result: %+v", items)
	}
}
