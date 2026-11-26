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
		{
			name:  "end equals start",
			start: "2026-11-25T10:00:00Z",
			end:   "2026-11-25T10:00:00Z",
		},
		{
			name:  "end before start",
			start: "2026-11-25T11:00:00Z",
			end:   "2026-11-25T10:00:00Z",
		},
		{
			name:  "end equals start across timezones",
			start: "2026-11-25T10:00:00Z",
			end:   "2026-11-25T11:00:00+01:00",
		},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			_, err := s.Reserve("conf-a", "alice", mustTime(t, tc.start), mustTime(t, tc.end), now)
			if !errors.Is(err, ErrInvalid) {
				t.Fatalf("expected ErrInvalid, got %v", err)
			}
		})
	}

	items, err := s.List("")
	if err != nil {
		t.Fatalf("list: %v", err)
	}
	if len(items) != 0 {
		t.Fatalf("expected no reservations persisted, got %+v", items)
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

func TestCancelAlreadyCancelledPreservesTimestamp(t *testing.T) {
	s := newTestStore(t)
	now := mustTime(t, "2026-11-25T08:00:00Z")
	res, err := s.Reserve("conf-a", "alice", mustTime(t, "2026-11-25T09:00:00Z"), mustTime(t, "2026-11-25T10:00:00Z"), now)
	if err != nil {
		t.Fatalf("reserve: %v", err)
	}

	firstCancelTime := now.Add(5 * time.Minute)
	cancelled, err := s.Cancel(res.ID, firstCancelTime)
	if err != nil {
		t.Fatalf("first cancel: %v", err)
	}
	if !cancelled.CancelledAt.Equal(firstCancelTime.UTC()) {
		t.Fatalf("expected cancelled_at %v, got %v", firstCancelTime.UTC(), cancelled.CancelledAt)
	}

	secondCancelTime := now.Add(15 * time.Minute)
	_, err = s.Cancel(res.ID, secondCancelTime)
	if !errors.Is(err, ErrAlreadyCancelled) {
		t.Fatalf("expected ErrAlreadyCancelled, got %v", err)
	}

	items, err := s.List("conf-a")
	if err != nil {
		t.Fatalf("list: %v", err)
	}
	if len(items) != 1 {
		t.Fatalf("expected 1 reservation, got %d", len(items))
	}
	if items[0].Status != "cancelled" {
		t.Fatalf("expected status cancelled, got %s", items[0].Status)
	}
	if !items[0].CancelledAt.Equal(firstCancelTime.UTC()) {
		t.Fatalf("expected original cancelled_at %v to be preserved, got %v", firstCancelTime.UTC(), items[0].CancelledAt)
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
