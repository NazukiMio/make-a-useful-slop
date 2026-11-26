package store

import (
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"time"
)

// Expense represents a single spending entry for a team member on a specific date.
type Expense struct {
	ID          string `json:"id"`
	Member      string `json:"member"`
	AmountCents int64  `json:"amount_cents"`
	Date        string `json:"date"`  // YYYY-MM-DD
	Month       string `json:"month"` // YYYY-MM
	Category    string `json:"category,omitempty"`
	Note        string `json:"note,omitempty"`
	CreatedAt   string `json:"created_at"`
}

// BudgetEntry is a flattened representation of a member's monthly budget.
type BudgetEntry struct {
	Member     string `json:"member"`
	Month      string `json:"month"`
	LimitCents int64  `json:"limit_cents"`
}

// Data holds all persisted budgets and expenses.
// Budgets are keyed by member -> month (YYYY-MM) -> limit in cents.
type Data struct {
	Version  int                         `json:"version"`
	NextSeq  int                         `json:"next_seq"`
	Budgets  map[string]map[string]int64 `json:"budgets"`
	Expenses []Expense                   `json:"expenses"`
}

// Store manages reading and writing SpendWatch data on disk.
type Store struct {
	path string
}

// New creates a Store backed by the given JSON file path.
func New(path string) *Store {
	return &Store{path: path}
}

// Path returns the backing file path.
func (s *Store) Path() string {
	return s.path
}

func newEmptyData() *Data {
	return &Data{
		Version:  1,
		NextSeq:  1,
		Budgets:  make(map[string]map[string]int64),
		Expenses: []Expense{},
	}
}

// Load reads data from disk. If the file does not exist yet, it returns an empty Data struct.
func (s *Store) Load() (*Data, error) {
	raw, err := os.ReadFile(s.path)
	if err != nil {
		if errors.Is(err, os.ErrNotExist) {
			return newEmptyData(), nil
		}
		return nil, fmt.Errorf("read data file: %w", err)
	}
	if len(strings.TrimSpace(string(raw))) == 0 {
		return newEmptyData(), nil
	}

	var d Data
	if err := json.Unmarshal(raw, &d); err != nil {
		return nil, fmt.Errorf("parse data file %s: %w", s.path, err)
	}
	if d.Budgets == nil {
		d.Budgets = make(map[string]map[string]int64)
	}
	if d.Expenses == nil {
		d.Expenses = []Expense{}
	}
	if d.NextSeq <= 0 {
		d.NextSeq = len(d.Expenses) + 1
	}
	return &d, nil
}

// Save atomically persists Data to disk using a temporary file and rename.
func (s *Store) Save(d *Data) error {
	dir := filepath.Dir(s.path)
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return fmt.Errorf("create data directory: %w", err)
	}

	payload, err := json.MarshalIndent(d, "", "  ")
	if err != nil {
		return fmt.Errorf("marshal data: %w", err)
	}
	payload = append(payload, '\n')

	tmp, err := os.CreateTemp(dir, ".spendwatch-*.tmp")
	if err != nil {
		return fmt.Errorf("create temp file: %w", err)
	}
	tmpPath := tmp.Name()
	cleanup := func() {
		_ = os.Remove(tmpPath)
	}

	if _, err := tmp.Write(payload); err != nil {
		_ = tmp.Close()
		cleanup()
		return fmt.Errorf("write temp file: %w", err)
	}
	if err := tmp.Sync(); err != nil {
		_ = tmp.Close()
		cleanup()
		return fmt.Errorf("sync temp file: %w", err)
	}
	if err := tmp.Close(); err != nil {
		cleanup()
		return fmt.Errorf("close temp file: %w", err)
	}
	if err := os.Rename(tmpPath, s.path); err != nil {
		cleanup()
		return fmt.Errorf("replace data file: %w", err)
	}
	return nil
}

// ValidateMember trims and validates a non-empty member name.
func ValidateMember(raw string) (string, error) {
	m := strings.TrimSpace(raw)
	if m == "" {
		return "", errors.New("member name is required")
	}
	return m, nil
}

// ValidateMonth validates a calendar month in strict YYYY-MM format.
func ValidateMonth(raw string) (string, error) {
	m := strings.TrimSpace(raw)
	if len(m) != 7 {
		return "", fmt.Errorf("invalid month %q: expected YYYY-MM", raw)
	}
	t, err := time.Parse("2006-01", m)
	if err != nil || t.Format("2006-01") != m {
		return "", fmt.Errorf("invalid month %q: expected YYYY-MM", raw)
	}
	return m, nil
}

// ValidateDate validates a date in strict YYYY-MM-DD format and returns (date, month).
func ValidateDate(raw string) (string, string, error) {
	d := strings.TrimSpace(raw)
	if len(d) != 10 {
		return "", "", fmt.Errorf("invalid date %q: expected YYYY-MM-DD", raw)
	}
	t, err := time.Parse("2006-01-02", d)
	if err != nil || t.Format("2006-01-02") != d {
		return "", "", fmt.Errorf("invalid date %q: expected YYYY-MM-DD", raw)
	}
	return d, d[:7], nil
}

// SetBudget sets or updates the monthly budget limit (in cents) for a specific member and month.
func (s *Store) SetBudget(member, month string, limitCents int64) (BudgetEntry, error) {
	m, err := ValidateMember(member)
	if err != nil {
		return BudgetEntry{}, err
	}
	mo, err := ValidateMonth(month)
	if err != nil {
		return BudgetEntry{}, err
	}
	if limitCents <= 0 {
		return BudgetEntry{}, errors.New("budget limit must be greater than 0")
	}

	d, err := s.Load()
	if err != nil {
		return BudgetEntry{}, err
	}
	if d.Budgets[m] == nil {
		d.Budgets[m] = make(map[string]int64)
	}
	d.Budgets[m][mo] = limitCents

	if err := s.Save(d); err != nil {
		return BudgetEntry{}, err
	}
	return BudgetEntry{Member: m, Month: mo, LimitCents: limitCents}, nil
}

// ListBudgets returns budgets sorted by month then member. If month is non-empty, filters to that month.
func (s *Store) ListBudgets(month string) ([]BudgetEntry, error) {
	var filterMonth string
	if strings.TrimSpace(month) != "" {
		mo, err := ValidateMonth(month)
		if err != nil {
			return nil, err
		}
		filterMonth = mo
	}

	d, err := s.Load()
	if err != nil {
		return nil, err
	}

	entries := make([]BudgetEntry, 0)
	for member, months := range d.Budgets {
		for mo, limit := range months {
			if filterMonth != "" && mo != filterMonth {
				continue
			}
			entries = append(entries, BudgetEntry{
				Member:     member,
				Month:      mo,
				LimitCents: limit,
			})
		}
	}
	sort.Slice(entries, func(i, j int) bool {
		if entries[i].Month != entries[j].Month {
			return entries[i].Month < entries[j].Month
		}
		return entries[i].Member < entries[j].Member
	})
	return entries, nil
}

// AddExpense appends a validated expense to the store.
func (s *Store) AddExpense(member string, amountCents int64, date, category, note string, now time.Time) (Expense, error) {
	m, err := ValidateMember(member)
	if err != nil {
		return Expense{}, err
	}
	if amountCents <= 0 {
		return Expense{}, errors.New("expense amount must be greater than 0")
	}
	validDate, mo, err := ValidateDate(date)
	if err != nil {
		return Expense{}, err
	}

	d, err := s.Load()
	if err != nil {
		return Expense{}, err
	}

	exp := Expense{
		ID:          fmt.Sprintf("exp-%04d", d.NextSeq),
		Member:      m,
		AmountCents: amountCents,
		Date:        validDate,
		Month:       mo,
		Category:    strings.TrimSpace(category),
		Note:        strings.TrimSpace(note),
		CreatedAt:   now.UTC().Format(time.RFC3339),
	}
	d.NextSeq++
	d.Expenses = append(d.Expenses, exp)

	if err := s.Save(d); err != nil {
		return Expense{}, err
	}
	return exp, nil
}

// ListExpenses returns expenses filtered by optional month and member, sorted by date then ID.
func (s *Store) ListExpenses(month, member string) ([]Expense, error) {
	var filterMonth string
	if strings.TrimSpace(month) != "" {
		mo, err := ValidateMonth(month)
		if err != nil {
			return nil, err
		}
		filterMonth = mo
	}
	filterMember := strings.TrimSpace(member)

	d, err := s.Load()
	if err != nil {
		return nil, err
	}

	out := make([]Expense, 0)
	for _, exp := range d.Expenses {
		if filterMonth != "" && exp.Month != filterMonth {
			continue
		}
		if filterMember != "" && exp.Member != filterMember {
			continue
		}
		out = append(out, exp)
	}
	sort.Slice(out, func(i, j int) bool {
		if out[i].Date != out[j].Date {
			return out[i].Date < out[j].Date
		}
		return out[i].ID < out[j].ID
	})
	return out, nil
}
