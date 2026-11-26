package store

import (
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"sync"
	"time"
)

var (
	ErrConflict         = errors.New("room is already reserved for overlapping time window")
	ErrNotFound         = errors.New("reservation not found")
	ErrInvalid          = errors.New("invalid reservation input")
	ErrAlreadyCancelled = errors.New("reservation is already cancelled")
)

type Reservation struct {
	ID          string    `json:"id"`
	Room        string    `json:"room"`
	User        string    `json:"user"`
	Start       time.Time `json:"start"`
	End         time.Time `json:"end"`
	Status      string    `json:"status"`
	CreatedAt   time.Time `json:"created_at"`
	CancelledAt time.Time `json:"cancelled_at,omitempty"`
}

type State struct {
	NextSeq      int           `json:"next_seq"`
	Reservations []Reservation `json:"reservations"`
}

type Store struct {
	mu   sync.Mutex
	path string
}

func New(path string) *Store {
	return &Store{path: path}
}

func (s *Store) load() (State, error) {
	data, err := os.ReadFile(s.path)
	if errors.Is(err, os.ErrNotExist) {
		return State{}, nil
	}
	if err != nil {
		return State{}, err
	}
	if len(data) == 0 {
		return State{}, nil
	}
	var st State
	if err := json.Unmarshal(data, &st); err != nil {
		return State{}, err
	}
	return st, nil
}

func (s *Store) save(st State) error {
	dir := filepath.Dir(s.path)
	if err := os.MkdirAll(dir, 0o750); err != nil {
		return err
	}
	b, err := json.MarshalIndent(st, "", "  ")
	if err != nil {
		return err
	}
	tmp := s.path + ".tmp"
	if err := os.WriteFile(tmp, append(b, '\n'), 0o600); err != nil {
		return err
	}
	return os.Rename(tmp, s.path)
}

func overlaps(aStart, aEnd, bStart, bEnd time.Time) bool {
	return aStart.Before(bEnd) && bStart.Before(aEnd)
}

func (s *Store) Reserve(room, user string, start, end time.Time, now time.Time) (Reservation, error) {
	if room == "" || user == "" || start.IsZero() || end.IsZero() {
		return Reservation{}, ErrInvalid
	}
	if !end.After(start) {
		return Reservation{}, fmt.Errorf("%w: end must be after start", ErrInvalid)
	}
	s.mu.Lock()
	defer s.mu.Unlock()

	st, err := s.load()
	if err != nil {
		return Reservation{}, err
	}
	for _, r := range st.Reservations {
		if r.Status != "active" || r.Room != room {
			continue
		}
		if overlaps(start, end, r.Start, r.End) {
			return Reservation{}, ErrConflict
		}
	}
	st.NextSeq++
	res := Reservation{
		ID:        fmt.Sprintf("res-%04d", st.NextSeq),
		Room:      room,
		User:      user,
		Start:     start.UTC(),
		End:       end.UTC(),
		Status:    "active",
		CreatedAt: now.UTC(),
	}
	st.Reservations = append(st.Reservations, res)
	if err := s.save(st); err != nil {
		return Reservation{}, err
	}
	return res, nil
}

func (s *Store) Cancel(id string, now time.Time) (Reservation, error) {
	if id == "" {
		return Reservation{}, ErrInvalid
	}
	s.mu.Lock()
	defer s.mu.Unlock()

	st, err := s.load()
	if err != nil {
		return Reservation{}, err
	}
	for i := range st.Reservations {
		if st.Reservations[i].ID != id {
			continue
		}
		if st.Reservations[i].Status == "cancelled" {
			return Reservation{}, ErrAlreadyCancelled
		}
		st.Reservations[i].Status = "cancelled"
		st.Reservations[i].CancelledAt = now.UTC()
		updated := st.Reservations[i]
		if err := s.save(st); err != nil {
			return Reservation{}, err
		}
		return updated, nil
	}
	return Reservation{}, ErrNotFound
}

func (s *Store) List(room string) ([]Reservation, error) {
	s.mu.Lock()
	defer s.mu.Unlock()

	st, err := s.load()
	if err != nil {
		return nil, err
	}
	out := make([]Reservation, 0, len(st.Reservations))
	for _, r := range st.Reservations {
		if room != "" && r.Room != room {
			continue
		}
		out = append(out, r)
	}
	sort.Slice(out, func(i, j int) bool {
		return out[i].Start.Before(out[j].Start)
	})
	return out, nil
}
