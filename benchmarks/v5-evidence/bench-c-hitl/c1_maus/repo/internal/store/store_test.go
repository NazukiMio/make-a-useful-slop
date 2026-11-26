package store

import (
	"errors"
	"path/filepath"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"breadpick/internal/domain"
)

func TestPersistenceAcrossReload(t *testing.T) {
	path := filepath.Join(t.TempDir(), "breadpick.json")
	s1, err := New(path)
	if err != nil {
		t.Fatalf("new store: %v", err)
	}
	now := time.Date(2026, 11, 25, 10, 0, 0, 0, time.UTC)

	err = s1.Update(func(l *domain.Ledger) error {
		_, _, rErr := domain.Reserve(l, "2026-11-25", "王阿姨", 2, now)
		return rErr
	})
	if err != nil {
		t.Fatalf("update failed: %v", err)
	}

	s2, err := New(path)
	if err != nil {
		t.Fatalf("reload store: %v", err)
	}
	ledger, err := s2.Load()
	if err != nil {
		t.Fatalf("load failed: %v", err)
	}
	if len(ledger.Orders) != 1 || ledger.Orders[0].Code != "BP-001" || ledger.Orders[0].Qty != 2 {
		t.Fatalf("unexpected persisted orders: %+v", ledger.Orders)
	}
}

func TestConcurrentReservePreventsOversell(t *testing.T) {
	path := filepath.Join(t.TempDir(), "concurrent.json")
	now := time.Date(2026, 11, 25, 10, 0, 0, 0, time.UTC)

	const workers = 30
	var okCount atomic.Int32
	var overCount atomic.Int32
	var otherErr atomic.Int32

	var wg sync.WaitGroup
	wg.Add(workers)
	for range workers {
		go func() {
			defer wg.Done()
			s, err := New(path)
			if err != nil {
				otherErr.Add(1)
				return
			}
			err = s.Update(func(l *domain.Ledger) error {
				_, _, rErr := domain.Reserve(l, "2026-11-25", "客人", 1, now)
				return rErr
			})
			switch {
			case err == nil:
				okCount.Add(1)
			case errors.Is(err, domain.ErrOverLimit):
				overCount.Add(1)
			default:
				t.Errorf("unexpected error: %v", err)
				otherErr.Add(1)
			}
		}()
	}
	wg.Wait()

	if otherErr.Load() != 0 {
		t.Fatalf("unexpected non-overlimit errors: %d", otherErr.Load())
	}
	if okCount.Load() != domain.DailyLimit || overCount.Load() != workers-domain.DailyLimit {
		t.Fatalf("got ok=%d over=%d, want ok=%d over=%d", okCount.Load(), overCount.Load(), domain.DailyLimit, workers-domain.DailyLimit)
	}

	s, err := New(path)
	if err != nil {
		t.Fatalf("new store: %v", err)
	}
	l, err := s.Load()
	if err != nil {
		t.Fatalf("load: %v", err)
	}
	summary, err := domain.Summary(l, "2026-11-25")
	if err != nil {
		t.Fatalf("summary: %v", err)
	}
	if summary.Reserved != domain.DailyLimit || summary.Remaining != 0 {
		t.Fatalf("unexpected final summary: %+v", summary)
	}
}
