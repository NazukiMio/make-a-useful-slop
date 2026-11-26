package main

import (
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"sync"
	"time"
)

const DefaultDailyLimit = 20

const (
	StatusReserved = "reserved"
	StatusPickedUp = "picked_up"
	StatusCanceled = "canceled"
)

var (
	ErrNotFound        = errors.New("未找到该预约号")
	ErrOversell        = errors.New("当天剩余数量不足")
	ErrAlreadyPickedUp = errors.New("该预约已领过，请勿重复给货")
	ErrAlreadyCanceled = errors.New("该预约已取消")
	ErrInvalidInput    = errors.New("输入信息有误")
)

type Reservation struct {
	Code       string     `json:"code"`
	Date       string     `json:"date"`
	Customer   string     `json:"customer"`
	Quantity   int        `json:"quantity"`
	Status     string     `json:"status"`
	CreatedAt  time.Time  `json:"created_at"`
	PickedUpAt *time.Time `json:"picked_up_at,omitempty"`
	CanceledAt *time.Time `json:"canceled_at,omitempty"`
}

type DaySummary struct {
	Date      string
	Limit     int
	Reserved  int // 已约待取数量
	PickedUp  int // 已到店领走数量
	Remaining int // 当天剩余可约数量
	Canceled  int // 已取消数量
	Orders    []Reservation
}

type storeData struct {
	DailyLimit   int           `json:"daily_limit"`
	NextSeq      int           `json:"next_seq"`
	Reservations []Reservation `json:"reservations"`
}

type Store struct {
	mu   sync.Mutex
	path string
	now  func() time.Time
	data storeData
}

func OpenStore(path string) (*Store, error) {
	s := &Store{
		path: path,
		now:  time.Now,
		data: storeData{
			DailyLimit: DefaultDailyLimit,
			NextSeq:    1,
		},
	}
	if err := s.load(); err != nil {
		return nil, err
	}
	return s, nil
}

func (s *Store) load() error {
	raw, err := os.ReadFile(s.path)
	if err != nil {
		if errors.Is(err, os.ErrNotExist) {
			return nil
		}
		return fmt.Errorf("读取记录文件失败: %w", err)
	}
	if len(strings.TrimSpace(string(raw))) == 0 {
		return nil
	}
	var d storeData
	if err := json.Unmarshal(raw, &d); err != nil {
		return fmt.Errorf("解析记录文件失败: %w", err)
	}
	if d.DailyLimit <= 0 {
		d.DailyLimit = DefaultDailyLimit
	}
	if d.NextSeq <= 0 {
		d.NextSeq = len(d.Reservations) + 1
	}
	s.data = d
	return nil
}

func (s *Store) saveLocked() error {
	if s.path == "" {
		return nil
	}
	dir := filepath.Dir(s.path)
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return fmt.Errorf("创建目录失败: %w", err)
	}
	raw, err := json.MarshalIndent(s.data, "", "  ")
	if err != nil {
		return fmt.Errorf("保存记录失败: %w", err)
	}
	tmp, err := os.CreateTemp(dir, ".toastbook-*.tmp")
	if err != nil {
		return fmt.Errorf("创建临时文件失败: %w", err)
	}
	tmpName := tmp.Name()
	if _, err := tmp.Write(raw); err != nil {
		tmp.Close()
		os.Remove(tmpName)
		return fmt.Errorf("写入记录失败: %w", err)
	}
	if err := tmp.Sync(); err != nil {
		tmp.Close()
		os.Remove(tmpName)
		return fmt.Errorf("落盘失败: %w", err)
	}
	if err := tmp.Close(); err != nil {
		os.Remove(tmpName)
		return fmt.Errorf("关闭临时文件失败: %w", err)
	}
	if err := os.Rename(tmpName, s.path); err != nil {
		os.Remove(tmpName)
		return fmt.Errorf("替换记录文件失败: %w", err)
	}
	return nil
}

func normalizeDate(input string, now time.Time) (string, error) {
	v := strings.TrimSpace(strings.ToLower(input))
	switch v {
	case "", "today", "今天":
		return now.Format("2006-01-02"), nil
	case "tomorrow", "明天":
		return now.AddDate(0, 0, 1).Format("2006-01-02"), nil
	}
	t, err := time.Parse("2006-01-02", v)
	if err != nil {
		return "", fmt.Errorf("%w: 日期格式请用 YYYY-MM-DD、今天 或 明天", ErrInvalidInput)
	}
	return t.Format("2006-01-02"), nil
}

func (s *Store) usedForDateLocked(date string) int {
	used := 0
	for _, r := range s.data.Reservations {
		if r.Date == date && (r.Status == StatusReserved || r.Status == StatusPickedUp) {
			used += r.Quantity
		}
	}
	return used
}

func (s *Store) Reserve(dateInput, customer string, qty int) (Reservation, error) {
	s.mu.Lock()
	defer s.mu.Unlock()

	date, err := normalizeDate(dateInput, s.now())
	if err != nil {
		return Reservation{}, err
	}
	customer = strings.TrimSpace(customer)
	if customer == "" {
		return Reservation{}, fmt.Errorf("%w: 请填写顾客姓名或手机号", ErrInvalidInput)
	}
	if qty <= 0 {
		return Reservation{}, fmt.Errorf("%w: 预约数量必须大于 0", ErrInvalidInput)
	}

	used := s.usedForDateLocked(date)
	remaining := s.data.DailyLimit - used
	if qty > remaining {
		return Reservation{}, fmt.Errorf("%w: %s 剩余 %d 个，无法预约 %d 个（每日限量 %d 个）",
			ErrOversell, date, remaining, qty, s.data.DailyLimit)
	}

	res := Reservation{
		Code:      fmt.Sprintf("T%03d", s.data.NextSeq),
		Date:      date,
		Customer:  customer,
		Quantity:  qty,
		Status:    StatusReserved,
		CreatedAt: s.now(),
	}
	s.data.NextSeq++
	s.data.Reservations = append(s.data.Reservations, res)
	if err := s.saveLocked(); err != nil {
		// 回滚内存状态，保证内存与磁盘一致
		s.data.Reservations = s.data.Reservations[:len(s.data.Reservations)-1]
		s.data.NextSeq--
		return Reservation{}, err
	}
	return res, nil
}

func (s *Store) findIndexLocked(code string) int {
	target := strings.ToUpper(strings.TrimSpace(code))
	if target == "" {
		return -1
	}
	for i := range s.data.Reservations {
		if strings.ToUpper(s.data.Reservations[i].Code) == target {
			return i
		}
	}
	return -1
}

func (s *Store) Pickup(code string) (Reservation, error) {
	s.mu.Lock()
	defer s.mu.Unlock()

	idx := s.findIndexLocked(code)
	if idx < 0 {
		return Reservation{}, fmt.Errorf("%w: %s", ErrNotFound, strings.TrimSpace(code))
	}
	r := &s.data.Reservations[idx]
	switch r.Status {
	case StatusPickedUp:
		return *r, fmt.Errorf("%w: 预约号 %s（%s，%d 个）已领过", ErrAlreadyPickedUp, r.Code, r.Customer, r.Quantity)
	case StatusCanceled:
		return *r, fmt.Errorf("%w: 预约号 %s 已取消，不能核销", ErrAlreadyCanceled, r.Code)
	}

	prevStatus := r.Status
	prevPickedUpAt := r.PickedUpAt
	now := s.now()
	r.Status = StatusPickedUp
	r.PickedUpAt = &now

	if err := s.saveLocked(); err != nil {
		r.Status = prevStatus
		r.PickedUpAt = prevPickedUpAt
		return Reservation{}, err
	}
	return *r, nil
}

func (s *Store) Cancel(code string) (Reservation, error) {
	s.mu.Lock()
	defer s.mu.Unlock()

	idx := s.findIndexLocked(code)
	if idx < 0 {
		return Reservation{}, fmt.Errorf("%w: %s", ErrNotFound, strings.TrimSpace(code))
	}
	r := &s.data.Reservations[idx]
	switch r.Status {
	case StatusCanceled:
		return *r, fmt.Errorf("%w: 预约号 %s 已经取消过了", ErrAlreadyCanceled, r.Code)
	case StatusPickedUp:
		return *r, fmt.Errorf("%w: 预约号 %s 已经领走，无法取消", ErrAlreadyPickedUp, r.Code)
	}

	prevStatus := r.Status
	prevCanceledAt := r.CanceledAt
	now := s.now()
	r.Status = StatusCanceled
	r.CanceledAt = &now

	if err := s.saveLocked(); err != nil {
		r.Status = prevStatus
		r.CanceledAt = prevCanceledAt
		return Reservation{}, err
	}
	return *r, nil
}

func (s *Store) Summary(dateInput string) (DaySummary, error) {
	s.mu.Lock()
	defer s.mu.Unlock()

	date, err := normalizeDate(dateInput, s.now())
	if err != nil {
		return DaySummary{}, err
	}

	sum := DaySummary{
		Date:  date,
		Limit: s.data.DailyLimit,
	}
	for _, r := range s.data.Reservations {
		if r.Date != date {
			continue
		}
		sum.Orders = append(sum.Orders, r)
		switch r.Status {
		case StatusReserved:
			sum.Reserved += r.Quantity
		case StatusPickedUp:
			sum.PickedUp += r.Quantity
		case StatusCanceled:
			sum.Canceled += r.Quantity
		}
	}
	sum.Remaining = sum.Limit - (sum.Reserved + sum.PickedUp)
	if sum.Remaining < 0 {
		sum.Remaining = 0
	}
	sort.Slice(sum.Orders, func(i, j int) bool {
		return sum.Orders[i].Code < sum.Orders[j].Code
	})
	return sum, nil
}
