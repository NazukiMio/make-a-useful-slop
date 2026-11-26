package store

import (
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"sync"
	"time"

	"subdesk/internal/sub"
)

const (
	dataFileName = "subscriptions.json"
	tmpFileName  = "subscriptions.json.tmp"
)

type Store struct {
	mu      sync.RWMutex
	dataDir string
}

func New(dataDir string) (*Store, error) {
	if err := os.MkdirAll(dataDir, 0o700); err != nil {
		return nil, fmt.Errorf("create data dir: %w", err)
	}
	return &Store{dataDir: dataDir}, nil
}

func (s *Store) List() ([]sub.Subscription, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	return s.loadLocked()
}

func (s *Store) Add(item sub.Subscription) error {
	s.mu.Lock()
	defer s.mu.Unlock()

	items, err := s.loadLocked()
	if err != nil {
		return err
	}
	items = append([]sub.Subscription{item}, items...)
	return s.saveLocked(items)
}

func (s *Store) Cancel(id string, now time.Time) error {
	s.mu.Lock()
	defer s.mu.Unlock()

	items, err := s.loadLocked()
	if err != nil {
		return err
	}
	found := false
	for i := range items {
		if items[i].ID == id {
			found = true
			if items[i].Status != sub.StatusCanceled {
				t := now.UTC()
				items[i].Status = sub.StatusCanceled
				items[i].CanceledAt = &t
			}
			break
		}
	}
	if !found {
		return sub.ErrNotFound
	}
	return s.saveLocked(items)
}

func (s *Store) UpdateRenewDate(id, renewDate string) error {
	normalized, err := sub.NormalizeDate(renewDate)
	if err != nil {
		return err
	}

	s.mu.Lock()
	defer s.mu.Unlock()

	items, err := s.loadLocked()
	if err != nil {
		return err
	}
	found := false
	for i := range items {
		if items[i].ID == id {
			found = true
			if items[i].Status == sub.StatusCanceled {
				return sub.ErrAlreadyCanceled
			}
			items[i].RenewDate = normalized
			break
		}
	}
	if !found {
		return sub.ErrNotFound
	}
	return s.saveLocked(items)
}

func (s *Store) loadLocked() ([]sub.Subscription, error) {
	root, err := os.OpenRoot(s.dataDir)
	if err != nil {
		return nil, fmt.Errorf("open data root: %w", err)
	}
	defer func() { _ = root.Close() }()

	f, err := root.Open(dataFileName)
	if err != nil {
		if errors.Is(err, os.ErrNotExist) {
			return []sub.Subscription{}, nil
		}
		return nil, fmt.Errorf("open subscriptions file: %w", err)
	}
	defer func() { _ = f.Close() }()

	raw, err := io.ReadAll(f)
	if err != nil {
		return nil, fmt.Errorf("read subscriptions file: %w", err)
	}
	if len(raw) == 0 {
		return []sub.Subscription{}, nil
	}

	var items []sub.Subscription
	if err := json.Unmarshal(raw, &items); err != nil {
		return nil, fmt.Errorf("decode subscriptions: %w", err)
	}
	return items, nil
}

func (s *Store) saveLocked(items []sub.Subscription) error {
	payload, err := json.MarshalIndent(items, "", "  ")
	if err != nil {
		return fmt.Errorf("encode subscriptions: %w", err)
	}
	payload = append(payload, '\n')

	root, err := os.OpenRoot(s.dataDir)
	if err != nil {
		return fmt.Errorf("open data root: %w", err)
	}
	defer func() { _ = root.Close() }()

	f, err := root.OpenFile(tmpFileName, os.O_CREATE|os.O_WRONLY|os.O_TRUNC, 0o600)
	if err != nil {
		return fmt.Errorf("open temp file: %w", err)
	}
	if _, err := f.Write(payload); err != nil {
		_ = f.Close()
		return fmt.Errorf("write temp file: %w", err)
	}
	if err := f.Sync(); err != nil {
		_ = f.Close()
		return fmt.Errorf("sync temp file: %w", err)
	}
	if err := f.Close(); err != nil {
		return fmt.Errorf("close temp file: %w", err)
	}
	if err := root.Rename(tmpFileName, dataFileName); err != nil {
		return fmt.Errorf("rename subscriptions file: %w", err)
	}
	return nil
}
