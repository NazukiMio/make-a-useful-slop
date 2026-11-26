package domain

import (
	"errors"
	"fmt"
	"math"
	"sort"
	"strings"
)

var ErrEmptyMember = errors.New("member name must not be empty")

type BudgetEntry struct {
	Member     string `json:"member"`
	Month      string `json:"month"`
	LimitCents int64  `json:"limit_cents"`
}

type Expense struct {
	Member      string `json:"member"`
	Month       string `json:"month"`
	AmountCents int64  `json:"amount_cents"`
	Note        string `json:"note,omitempty"`
}

type Ledger struct {
	Budgets  []BudgetEntry `json:"budgets"`
	Expenses []Expense     `json:"expenses"`
}

type Summary struct {
	Member     string
	Month      string
	LimitCents int64
	HasBudget  bool
	SpentCents int64
	OverCents  int64
	Exceeded   bool
}

type scopeKey struct {
	member string
	month  string
}

func ValidateMember(raw string) (string, error) {
	s := strings.TrimSpace(raw)
	if s == "" {
		return "", ErrEmptyMember
	}
	return s, nil
}

func (l *Ledger) SetBudget(member, month string, limitCents int64) (Summary, error) {
	m, err := ValidateMember(member)
	if err != nil {
		return Summary{}, err
	}
	mo, err := ParseMonth(month)
	if err != nil {
		return Summary{}, err
	}
	if limitCents <= 0 {
		return Summary{}, ErrNonPositiveAmount
	}

	updated := false
	for i := range l.Budgets {
		if l.Budgets[i].Member == m && l.Budgets[i].Month == mo {
			l.Budgets[i].LimitCents = limitCents
			updated = true
			break
		}
	}
	if !updated {
		l.Budgets = append(l.Budgets, BudgetEntry{
			Member:     m,
			Month:      mo,
			LimitCents: limitCents,
		})
	}
	sort.Slice(l.Budgets, func(i, j int) bool {
		if l.Budgets[i].Member != l.Budgets[j].Member {
			return l.Budgets[i].Member < l.Budgets[j].Member
		}
		return l.Budgets[i].Month < l.Budgets[j].Month
	})

	return l.EvaluateOne(m, mo), nil
}

func (l *Ledger) AddExpense(member, month string, amountCents int64, note string) (Summary, error) {
	m, err := ValidateMember(member)
	if err != nil {
		return Summary{}, err
	}
	mo, err := ParseMonth(month)
	if err != nil {
		return Summary{}, err
	}
	if amountCents <= 0 {
		return Summary{}, ErrNonPositiveAmount
	}

	current := l.EvaluateOne(m, mo)
	if current.SpentCents > math.MaxInt64-amountCents {
		return Summary{}, ErrAmountOverflow
	}

	l.Expenses = append(l.Expenses, Expense{
		Member:      m,
		Month:       mo,
		AmountCents: amountCents,
		Note:        strings.TrimSpace(note),
	})
	return l.EvaluateOne(m, mo), nil
}

func (l *Ledger) EvaluateOne(member, month string) Summary {
	s := Summary{
		Member: member,
		Month:  month,
	}
	for _, b := range l.Budgets {
		if b.Member == member && b.Month == month {
			s.HasBudget = true
			s.LimitCents = b.LimitCents
			break
		}
	}
	for _, e := range l.Expenses {
		if e.Member == member && e.Month == month {
			s.SpentCents += e.AmountCents
		}
	}
	if s.HasBudget && s.SpentCents > s.LimitCents {
		s.Exceeded = true
		s.OverCents = s.SpentCents - s.LimitCents
	}
	return s
}

func (l *Ledger) Summaries(filterMember, filterMonth string, alertsOnly bool) []Summary {
	keys := make(map[scopeKey]struct{})
	for _, b := range l.Budgets {
		keys[scopeKey{member: b.Member, month: b.Month}] = struct{}{}
	}
	for _, e := range l.Expenses {
		keys[scopeKey{member: e.Member, month: e.Month}] = struct{}{}
	}

	ordered := make([]scopeKey, 0, len(keys))
	for k := range keys {
		if filterMember != "" && k.member != filterMember {
			continue
		}
		if filterMonth != "" && k.month != filterMonth {
			continue
		}
		ordered = append(ordered, k)
	}
	sort.Slice(ordered, func(i, j int) bool {
		if ordered[i].member != ordered[j].member {
			return ordered[i].member < ordered[j].member
		}
		return ordered[i].month < ordered[j].month
	})

	out := make([]Summary, 0, len(ordered))
	for _, k := range ordered {
		s := l.EvaluateOne(k.member, k.month)
		if alertsOnly && !s.Exceeded {
			continue
		}
		out = append(out, s)
	}
	return out
}

func FormatAlert(s Summary) string {
	return fmt.Sprintf(
		"ALERT: %s %s 额度=%s 累计=%s 超出=%s",
		s.Member,
		s.Month,
		FormatCents(s.LimitCents),
		FormatCents(s.SpentCents),
		FormatCents(s.OverCents),
	)
}
