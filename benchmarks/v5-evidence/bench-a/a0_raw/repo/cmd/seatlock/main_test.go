package main

import (
	"encoding/json"
	"os"
	"path/filepath"
	"testing"
	"time"

	"seatlock/internal/store"
)

func TestCLIReserveRejectsInvalidTimeRange(t *testing.T) {
	dataPath := filepath.Join(t.TempDir(), "seatlock.json")

	if code := runReserve([]string{
		"-data", dataPath,
		"-room", "conf-a",
		"-user", "alice",
		"-start", "2026-11-25T10:00:00Z",
		"-end", "2026-11-25T10:00:00Z",
	}); code == 0 {
		t.Fatalf("expected non-zero exit for end == start, got 0")
	}

	if code := runReserve([]string{
		"-data", dataPath,
		"-room", "conf-a",
		"-user", "alice",
		"-start", "2026-11-25T11:00:00Z",
		"-end", "2026-11-25T10:00:00Z",
	}); code == 0 {
		t.Fatalf("expected non-zero exit for end < start, got 0")
	}

	// Valid reservation and adjacent slot should succeed.
	if code := runReserve([]string{
		"-data", dataPath,
		"-room", "conf-a",
		"-user", "alice",
		"-start", "2026-11-25T09:00:00Z",
		"-end", "2026-11-25T10:00:00Z",
	}); code != 0 {
		t.Fatalf("expected exit 0 for valid reserve, got %d", code)
	}

	if code := runReserve([]string{
		"-data", dataPath,
		"-room", "conf-a",
		"-user", "bob",
		"-start", "2026-11-25T10:00:00Z",
		"-end", "2026-11-25T11:00:00Z",
	}); code != 0 {
		t.Fatalf("expected exit 0 for adjacent reserve, got %d", code)
	}
}

func TestCLICancelAlreadyCancelledAndMissing(t *testing.T) {
	dataPath := filepath.Join(t.TempDir(), "seatlock.json")

	if code := runReserve([]string{
		"-data", dataPath,
		"-room", "conf-a",
		"-user", "alice",
		"-start", "2026-11-25T09:00:00Z",
		"-end", "2026-11-25T10:00:00Z",
	}); code != 0 {
		t.Fatalf("expected exit 0 for reserve, got %d", code)
	}

	// Missing reservation ID should exit non-zero.
	if code := runCancel([]string{"-data", dataPath, "-id", "res-9999"}); code == 0 {
		t.Fatalf("expected non-zero exit for missing reservation id, got 0")
	}
	if code := runCancel([]string{"-data", dataPath}); code == 0 {
		t.Fatalf("expected non-zero exit for empty reservation id, got 0")
	}

	// First cancel should succeed.
	if code := runCancel([]string{"-data", dataPath, "-id", "res-0001"}); code != 0 {
		t.Fatalf("expected exit 0 for first cancel, got %d", code)
	}

	readCancelledAt := func() time.Time {
		t.Helper()
		raw, err := os.ReadFile(dataPath)
		if err != nil {
			t.Fatalf("read store file: %v", err)
		}
		var st store.State
		if err := json.Unmarshal(raw, &st); err != nil {
			t.Fatalf("unmarshal store state: %v", err)
		}
		if len(st.Reservations) != 1 {
			t.Fatalf("expected 1 reservation, got %d", len(st.Reservations))
		}
		return st.Reservations[0].CancelledAt
	}

	firstCancelledAt := readCancelledAt()
	if firstCancelledAt.IsZero() {
		t.Fatalf("expected non-zero cancelled_at after first cancel")
	}

	time.Sleep(10 * time.Millisecond)

	// Second cancel must fail with non-zero exit and preserve cancelled_at.
	if code := runCancel([]string{"-data", dataPath, "-id", "res-0001"}); code == 0 {
		t.Fatalf("expected non-zero exit for already-cancelled reservation, got 0")
	}

	afterSecondCancelledAt := readCancelledAt()
	if !afterSecondCancelledAt.Equal(firstCancelledAt) {
		t.Fatalf("expected cancelled_at %v to remain unchanged, got %v", firstCancelledAt, afterSecondCancelledAt)
	}
}
