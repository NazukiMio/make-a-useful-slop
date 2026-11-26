package store

import (
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"sync"
	"time"

	"subdesk/internal/model"
)

var ErrNotFound = errors.New("subscription not found")

type Store struct {
	mu          sync.RWMutex
	filePath    string
	checkinPath string
	items       []model.Subscription
	checkin     model.CheckInState
}

func New(dataDir string) (*Store, error) {
	if err := os.MkdirAll(dataDir, 0o755); err != nil {
		return nil, fmt.Errorf("create data dir: %w", err)
	}
	s := &Store{
		filePath:    filepath.Join(dataDir, "subscriptions.json"),
		checkinPath: filepath.Join(dataDir, "checkin.json"),
	}
	if err := s.load(); err != nil {
		return nil, err
	}
	if err := s.loadCheckIn(); err != nil {
		return nil, err
	}
	return s, nil
}

func (s *Store) load() error {
	data, err := os.ReadFile(s.filePath)
	if err != nil {
		if errors.Is(err, os.ErrNotExist) {
			s.items = []model.Subscription{}
			return nil
		}
		return fmt.Errorf("read store file: %w", err)
	}
	if len(data) == 0 {
		s.items = []model.Subscription{}
		return nil
	}
	var items []model.Subscription
	if err := json.Unmarshal(data, &items); err != nil {
		return fmt.Errorf("decode store file: %w", err)
	}
	s.items = items
	return nil
}

func (s *Store) loadCheckIn() error {
	data, err := os.ReadFile(s.checkinPath)
	if err != nil {
		if errors.Is(err, os.ErrNotExist) {
			s.checkin = model.CheckInState{}
			return nil
		}
		return fmt.Errorf("read checkin file: %w", err)
	}
	if len(data) == 0 {
		s.checkin = model.CheckInState{}
		return nil
	}
	var st model.CheckInState
	if err := json.Unmarshal(data, &st); err != nil {
		return fmt.Errorf("decode checkin file: %w", err)
	}
	s.checkin = st
	return nil
}

func writeJSONAtomic(path string, v any) error {
	data, err := json.MarshalIndent(v, "", "  ")
	if err != nil {
		return fmt.Errorf("encode json: %w", err)
	}
	tmpPath := path + ".tmp"
	if err := os.WriteFile(tmpPath, data, 0o644); err != nil {
		return fmt.Errorf("write temp file: %w", err)
	}
	if err := os.Rename(tmpPath, path); err != nil {
		return fmt.Errorf("rename file: %w", err)
	}
	return nil
}

func (s *Store) saveLocked() error {
	return writeJSONAtomic(s.filePath, s.items)
}

func (s *Store) saveCheckInLocked() error {
	return writeJSONAtomic(s.checkinPath, s.checkin)
}

func (s *Store) List() []model.Subscription {
	s.mu.RLock()
	defer s.mu.RUnlock()

	out := make([]model.Subscription, len(s.items))
	copy(out, s.items)
	sort.Slice(out, func(i, j int) bool {
		if out[i].Status != out[j].Status {
			return out[i].Status == model.StatusActive
		}
		if out[i].RenewalDate != out[j].RenewalDate {
			return out[i].RenewalDate < out[j].RenewalDate
		}
		return out[i].CreatedAt.After(out[j].CreatedAt)
	})
	return out
}

func (s *Store) Get(id string) (model.Subscription, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()

	for _, item := range s.items {
		if item.ID == id {
			return item, nil
		}
	}
	return model.Subscription{}, ErrNotFound
}

func (s *Store) Create(sub model.Subscription) (model.Subscription, error) {
	s.mu.Lock()
	defer s.mu.Unlock()

	now := time.Now()
	if sub.ID == "" {
		sub.ID = newID()
	}
	if sub.Status == "" {
		sub.Status = model.StatusActive
	}
	if sub.Cycle == "" {
		sub.Cycle = model.CycleMonthly
	}
	if sub.Category == "" {
		sub.Category = "其他"
	}
	sub.CreatedAt = now
	sub.UpdatedAt = now

	s.items = append(s.items, sub)
	if err := s.saveLocked(); err != nil {
		s.items = s.items[:len(s.items)-1]
		return model.Subscription{}, err
	}
	return sub, nil
}

func (s *Store) Update(id string, updateFn func(*model.Subscription)) (model.Subscription, error) {
	s.mu.Lock()
	defer s.mu.Unlock()

	for i := range s.items {
		if s.items[i].ID == id {
			orig := s.items[i]
			updateFn(&s.items[i])
			s.items[i].UpdatedAt = time.Now()
			if err := s.saveLocked(); err != nil {
				s.items[i] = orig
				return model.Subscription{}, err
			}
			return s.items[i], nil
		}
	}
	return model.Subscription{}, ErrNotFound
}

func (s *Store) Cancel(id string) (model.Subscription, error) {
	now := time.Now()
	return s.Update(id, func(sub *model.Subscription) {
		sub.Status = model.StatusCanceled
		sub.CanceledAt = &now
	})
}

func (s *Store) Restore(id string) (model.Subscription, error) {
	return s.Update(id, func(sub *model.Subscription) {
		sub.Status = model.StatusActive
		sub.CanceledAt = nil
	})
}

func (s *Store) GetCheckIn() model.CheckInState {
	s.mu.RLock()
	defer s.mu.RUnlock()
	cp := s.checkin
	if len(s.checkin.History) > 0 {
		cp.History = make([]model.CheckInRecord, len(s.checkin.History))
		copy(cp.History, s.checkin.History)
	}
	return cp
}

// CheckIn records today's check-in and awards points.
// Returns (state, earnedPoints, alreadyCheckedIn, error).
func (s *Store) CheckIn(now time.Time) (model.CheckInState, int, bool, error) {
	s.mu.Lock()
	defer s.mu.Unlock()

	today := now.Format("2006-01-02")
	if s.checkin.LastDate == today {
		return s.checkin, 0, true, nil
	}

	yesterday := now.AddDate(0, 0, -1).Format("2006-01-02")
	orig := s.checkin

	if s.checkin.LastDate == yesterday {
		s.checkin.Streak++
	} else {
		s.checkin.Streak = 1
	}

	bonus := (s.checkin.Streak - 1) * 2
	if bonus > 20 {
		bonus = 20
	}
	earned := 10 + bonus
	s.checkin.Points += earned
	s.checkin.TotalDays++
	s.checkin.LastDate = today
	s.checkin.History = append([]model.CheckInRecord{{Date: today, Points: earned}}, s.checkin.History...)
	if len(s.checkin.History) > 30 {
		s.checkin.History = s.checkin.History[:30]
	}

	if err := s.saveCheckInLocked(); err != nil {
		s.checkin = orig
		return model.CheckInState{}, 0, false, err
	}
	return s.checkin, earned, false, nil
}

func newID() string {
	b := make([]byte, 8)
	if _, err := rand.Read(b); err != nil {
		return fmt.Sprintf("sub-%d", time.Now().UnixNano())
	}
	return hex.EncodeToString(b)
}
