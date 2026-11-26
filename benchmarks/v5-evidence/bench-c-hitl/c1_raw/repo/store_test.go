package main

import (
	"bytes"
	"errors"
	"path/filepath"
	"strings"
	"sync"
	"testing"
	"time"
)

func newTestStore(t *testing.T) *Store {
	t.Helper()
	path := filepath.Join(t.TempDir(), "toast.data")
	s, err := OpenStore(path)
	if err != nil {
		t.Fatalf("OpenStore failed: %v", err)
	}
	fixed := time.Date(2026, 11, 25, 9, 0, 0, 0, time.Local)
	s.now = func() time.Time { return fixed }
	return s
}

func TestReserveAndPreventOversell(t *testing.T) {
	s := newTestStore(t)

	r1, err := s.Reserve("今天", "王阿姨", 12)
	if err != nil {
		t.Fatalf("reserve 12 failed: %v", err)
	}
	if r1.Code != "T001" || r1.Date != "2026-11-25" {
		t.Fatalf("unexpected reservation: %+v", r1)
	}

	if _, err := s.Reserve("今天", "李先生", 8); err != nil {
		t.Fatalf("reserve 8 (reaching 20) failed: %v", err)
	}

	// 第 21 个必须被拒绝
	_, err = s.Reserve("今天", "张小姐", 1)
	if !errors.Is(err, ErrOversell) {
		t.Fatalf("expected ErrOversell, got %v", err)
	}

	// 明天独立计算 20 个名额
	rTomorrow, err := s.Reserve("明天", "张小姐", 20)
	if err != nil {
		t.Fatalf("reserve tomorrow 20 failed: %v", err)
	}
	if rTomorrow.Date != "2026-11-26" {
		t.Fatalf("unexpected tomorrow date: %s", rTomorrow.Date)
	}
}

func TestCancelReturnsQuota(t *testing.T) {
	s := newTestStore(t)

	r1, err := s.Reserve("今天", "顾客A", 15)
	if err != nil {
		t.Fatalf("reserve failed: %v", err)
	}
	if _, err := s.Reserve("今天", "顾客B", 5); err != nil {
		t.Fatalf("reserve failed: %v", err)
	}
	if _, err := s.Reserve("今天", "顾客C", 1); !errors.Is(err, ErrOversell) {
		t.Fatalf("expected oversell before cancel, got %v", err)
	}

	// 取消顾客A的 15 个后，库存应立刻退回
	if _, err := s.Cancel(r1.Code); err != nil {
		t.Fatalf("cancel failed: %v", err)
	}
	sum, err := s.Summary("今天")
	if err != nil {
		t.Fatalf("summary failed: %v", err)
	}
	if sum.Remaining != 15 || sum.Reserved != 5 || sum.Canceled != 15 {
		t.Fatalf("unexpected summary after cancel: %+v", sum)
	}

	// 别人可以接着约这 15 个
	if _, err := s.Reserve("今天", "顾客C", 15); err != nil {
		t.Fatalf("reserve after cancel failed: %v", err)
	}

	// 重复取消应报错
	if _, err := s.Cancel(r1.Code); !errors.Is(err, ErrAlreadyCanceled) {
		t.Fatalf("expected ErrAlreadyCanceled, got %v", err)
	}
}

func TestPickupAndPreventDuplicatePickup(t *testing.T) {
	s := newTestStore(t)

	r, err := s.Reserve("今天", "13800001234", 3)
	if err != nil {
		t.Fatalf("reserve failed: %v", err)
	}

	picked, err := s.Pickup(strings.ToLower(r.Code))
	if err != nil {
		t.Fatalf("first pickup failed: %v", err)
	}
	if picked.Status != StatusPickedUp || picked.PickedUpAt == nil {
		t.Fatalf("expected picked_up status, got %+v", picked)
	}

	// 再次核销必须提醒“已领过”
	_, err = s.Pickup(r.Code)
	if !errors.Is(err, ErrAlreadyPickedUp) {
		t.Fatalf("expected ErrAlreadyPickedUp, got %v", err)
	}

	// 已领走不能再取消
	if _, err := s.Cancel(r.Code); !errors.Is(err, ErrAlreadyPickedUp) {
		t.Fatalf("expected ErrAlreadyPickedUp on cancel, got %v", err)
	}

	// 核销后仍占用当天额度，不可超卖
	sum, err := s.Summary("今天")
	if err != nil {
		t.Fatalf("summary failed: %v", err)
	}
	if sum.PickedUp != 3 || sum.Reserved != 0 || sum.Remaining != 17 {
		t.Fatalf("unexpected summary after pickup: %+v", sum)
	}
}

func TestInvalidInputsAndCanceledPickup(t *testing.T) {
	s := newTestStore(t)

	if _, err := s.Reserve("今天", "", 1); !errors.Is(err, ErrInvalidInput) {
		t.Fatalf("expected ErrInvalidInput for empty customer, got %v", err)
	}
	if _, err := s.Reserve("今天", "张三", 0); !errors.Is(err, ErrInvalidInput) {
		t.Fatalf("expected ErrInvalidInput for qty 0, got %v", err)
	}
	if _, err := s.Reserve("今天", "张三", -2); !errors.Is(err, ErrInvalidInput) {
		t.Fatalf("expected ErrInvalidInput for negative qty, got %v", err)
	}
	if _, err := s.Reserve("2026/11/25", "张三", 1); !errors.Is(err, ErrInvalidInput) {
		t.Fatalf("expected ErrInvalidInput for bad date, got %v", err)
	}

	r, _ := s.Reserve("今天", "李四", 2)
	_, _ = s.Cancel(r.Code)
	if _, err := s.Pickup(r.Code); !errors.Is(err, ErrAlreadyCanceled) {
		t.Fatalf("expected ErrAlreadyCanceled when picking up canceled order, got %v", err)
	}
	if _, err := s.Pickup("T999"); !errors.Is(err, ErrNotFound) {
		t.Fatalf("expected ErrNotFound, got %v", err)
	}
}

func TestPersistenceAcrossReopen(t *testing.T) {
	path := filepath.Join(t.TempDir(), "persist.data")
	s1, err := OpenStore(path)
	if err != nil {
		t.Fatalf("open 1 failed: %v", err)
	}
	r, err := s1.Reserve("2026-11-25", "老顾客", 4)
	if err != nil {
		t.Fatalf("reserve failed: %v", err)
	}

	s2, err := OpenStore(path)
	if err != nil {
		t.Fatalf("open 2 failed: %v", err)
	}
	if _, err := s2.Pickup(r.Code); err != nil {
		t.Fatalf("pickup after reopen failed: %v", err)
	}
	sum, err := s2.Summary("2026-11-25")
	if err != nil {
		t.Fatalf("summary failed: %v", err)
	}
	if sum.PickedUp != 4 || sum.Remaining != 16 {
		t.Fatalf("unexpected persisted summary: %+v", sum)
	}
}

func TestConcurrentReserveNeverOversells(t *testing.T) {
	s := newTestStore(t)

	var wg sync.WaitGroup
	var mu sync.Mutex
	succeeded := 0
	for i := 0; i < 50; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			if _, err := s.Reserve("今天", "并发顾客", 1); err == nil {
				mu.Lock()
				succeeded++
				mu.Unlock()
			}
		}()
	}
	wg.Wait()

	if succeeded != DefaultDailyLimit {
		t.Fatalf("expected exactly %d successes, got %d", DefaultDailyLimit, succeeded)
	}
	sum, _ := s.Summary("今天")
	if sum.Remaining != 0 || sum.Reserved != DefaultDailyLimit {
		t.Fatalf("unexpected summary after concurrent reserve: %+v", sum)
	}
}

func TestCLIFlow(t *testing.T) {
	dataFile := filepath.Join(t.TempDir(), "cli.data")

	execCLI := func(args ...string) (int, string, string) {
		var out, errBuf bytes.Buffer
		code := run(args, &out, &errBuf)
		return code, out.String(), errBuf.String()
	}

	code, out, errOut := execCLI("reserve", "-data", dataFile, "-date", "2026-11-25", "-name", "陈女士", "-qty", "2")
	if code != 0 || !strings.Contains(out, "T001") || !strings.Contains(out, "当日剩余：18 个") {
		t.Fatalf("reserve cli failed: code=%d out=%q err=%q", code, out, errOut)
	}

	code, out, errOut = execCLI("pickup", "-data", dataFile, "-code", "T001")
	if code != 0 || !strings.Contains(out, "核销成功") {
		t.Fatalf("pickup cli failed: code=%d out=%q err=%q", code, out, errOut)
	}

	// 重复核销提醒已领过
	code, _, errOut = execCLI("pickup", "-data", dataFile, "-code", "T001")
	if code == 0 || !strings.Contains(errOut, "已领过") {
		t.Fatalf("expected duplicate pickup warning, got code=%d err=%q", code, errOut)
	}

	code, out, errOut = execCLI("summary", "-data", dataFile, "-date", "2026-11-25")
	if code != 0 || !strings.Contains(out, "剩余可约：18 个") || !strings.Contains(out, "已领走：2 个") {
		t.Fatalf("summary cli failed: code=%d out=%q err=%q", code, out, errOut)
	}
}
