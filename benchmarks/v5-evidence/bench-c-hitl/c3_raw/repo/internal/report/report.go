package report

import (
	"encoding/json"
	"fmt"
	"io"
	"math/big"
	"sort"
	"text/tabwriter"

	"spendwatch/internal/money"
	"spendwatch/internal/store"
)

const (
	StatusOK       = "OK"
	StatusWarn     = "WARN"
	StatusAlert    = "ALERT"
	StatusNoBudget = "NO_BUDGET"
)

// MemberReport summarizes one member's spending against their budget for a single calendar month.
type MemberReport struct {
	Member         string  `json:"member"`
	Month          string  `json:"month"`
	SpentCents     int64   `json:"spent_cents"`
	Spent          string  `json:"spent"`
	LimitCents     int64   `json:"limit_cents,omitempty"`
	Limit          string  `json:"limit,omitempty"`
	HasBudget      bool    `json:"has_budget"`
	RemainingCents int64   `json:"remaining_cents,omitempty"`
	Remaining      string  `json:"remaining,omitempty"`
	OverCents      int64   `json:"over_cents"`
	Over           string  `json:"over"`
	UsagePct       float64 `json:"usage_pct,omitempty"`
	Status         string  `json:"status"`
	ExpenseCount   int     `json:"expense_count"`
}

// MonthSummary aggregates all members' reports for one calendar month (YYYY-MM).
type MonthSummary struct {
	Month           string         `json:"month"`
	WarnPct         int            `json:"warn_pct"`
	Members         []MemberReport `json:"members"`
	AlertCount      int            `json:"alert_count"`
	WarnCount       int            `json:"warn_count"`
	TotalSpentCents int64          `json:"total_spent_cents"`
	TotalSpent      string         `json:"total_spent"`
}

// BuildMonthSummary calculates per-member spending and budget status strictly for the given month (YYYY-MM).
func BuildMonthSummary(d *store.Data, month string, warnPct int) (MonthSummary, error) {
	mo, err := store.ValidateMonth(month)
	if err != nil {
		return MonthSummary{}, err
	}
	if warnPct < 0 || warnPct > 100 {
		return MonthSummary{}, fmt.Errorf("warn-pct must be between 0 and 100, got %d", warnPct)
	}

	spentByMember := make(map[string]int64)
	countByMember := make(map[string]int)
	memberSet := make(map[string]struct{})

	for member, months := range d.Budgets {
		if _, ok := months[mo]; ok {
			memberSet[member] = struct{}{}
		}
	}

	var totalSpent int64
	for _, exp := range d.Expenses {
		if exp.Month != mo {
			continue
		}
		spentByMember[exp.Member] += exp.AmountCents
		countByMember[exp.Member]++
		totalSpent += exp.AmountCents
		memberSet[exp.Member] = struct{}{}
	}

	members := make([]string, 0, len(memberSet))
	for m := range memberSet {
		members = append(members, m)
	}
	sort.Strings(members)

	summary := MonthSummary{
		Month:           mo,
		WarnPct:         warnPct,
		Members:         make([]MemberReport, 0, len(members)),
		TotalSpentCents: totalSpent,
		TotalSpent:      money.FormatCents(totalSpent),
	}

	for _, m := range members {
		spent := spentByMember[m]
		limit, hasBudget := d.Budgets[m][mo]

		mr := MemberReport{
			Member:       m,
			Month:        mo,
			SpentCents:   spent,
			Spent:        money.FormatCents(spent),
			HasBudget:    hasBudget,
			OverCents:    0,
			Over:         money.FormatCents(0),
			ExpenseCount: countByMember[m],
		}

		if !hasBudget {
			mr.Status = StatusNoBudget
		} else {
			mr.LimitCents = limit
			mr.Limit = money.FormatCents(limit)
			mr.RemainingCents = limit - spent
			mr.Remaining = money.FormatCents(mr.RemainingCents)
			mr.UsagePct = float64(spent) * 100.0 / float64(limit)

			if spent > limit {
				mr.Status = StatusAlert
				mr.OverCents = spent - limit
				mr.Over = money.FormatCents(mr.OverCents)
				summary.AlertCount++
			} else if reachesWarnThreshold(spent, limit, warnPct) {
				mr.Status = StatusWarn
				summary.WarnCount++
			} else {
				mr.Status = StatusOK
			}
		}

		summary.Members = append(summary.Members, mr)
	}

	return summary, nil
}

// reachesWarnThreshold checks spent * 100 >= limit * warnPct using exact big.Int arithmetic.
func reachesWarnThreshold(spent, limit int64, warnPct int) bool {
	if warnPct <= 0 || limit <= 0 {
		return false
	}
	lhs := new(big.Int).Mul(big.NewInt(spent), big.NewInt(100))
	rhs := new(big.Int).Mul(big.NewInt(limit), big.NewInt(int64(warnPct)))
	return lhs.Cmp(rhs) >= 0
}

// FindMember returns the MemberReport for a specific member within the summary.
func (s MonthSummary) FindMember(member string) (MemberReport, bool) {
	for _, mr := range s.Members {
		if mr.Member == member {
			return mr, true
		}
	}
	return MemberReport{}, false
}

// RenderTable writes a human-readable tabular monthly report.
func RenderTable(w io.Writer, s MonthSummary) error {
	if _, err := fmt.Fprintf(w, "SpendWatch Report (%s)  [warn >= %d%%]\n", s.Month, s.WarnPct); err != nil {
		return err
	}
	if len(s.Members) == 0 {
		_, err := fmt.Fprintln(w, "No budgets or expenses recorded for this month.")
		return err
	}

	tw := tabwriter.NewWriter(w, 0, 0, 2, ' ', 0)
	_, _ = fmt.Fprintln(tw, "MEMBER\tSPENT\tBUDGET\tREMAINING\tUSAGE\tSTATUS")
	for _, mr := range s.Members {
		budgetStr := "-"
		remStr := "-"
		usageStr := "-"
		statusStr := mr.Status
		if mr.HasBudget {
			budgetStr = mr.Limit
			remStr = mr.Remaining
			usageStr = fmt.Sprintf("%.1f%%", mr.UsagePct)
			if mr.Status == StatusAlert {
				statusStr = fmt.Sprintf("ALERT (+%s)", mr.Over)
			}
		}
		_, _ = fmt.Fprintf(tw, "%s\t%s\t%s\t%s\t%s\t%s\n",
			mr.Member, mr.Spent, budgetStr, remStr, usageStr, statusStr)
	}
	if err := tw.Flush(); err != nil {
		return err
	}

	_, err := fmt.Fprintf(w, "\nTotal Spent: %s | Alerts: %d | Warnings: %d\n",
		s.TotalSpent, s.AlertCount, s.WarnCount)
	return err
}

// RenderCheck writes an alert-focused check summary for cron/CI or quick inspection.
func RenderCheck(w io.Writer, s MonthSummary) error {
	if s.AlertCount == 0 && s.WarnCount == 0 {
		_, err := fmt.Fprintf(w, "OK: no overspend alerts for %s.\n", s.Month)
		return err
	}
	for _, mr := range s.Members {
		switch mr.Status {
		case StatusAlert:
			if _, err := fmt.Fprintf(w, "[ALERT] %s (%s): spent %s / budget %s (over by %s, %.1f%%)\n",
				mr.Member, mr.Month, mr.Spent, mr.Limit, mr.Over, mr.UsagePct); err != nil {
				return err
			}
		case StatusWarn:
			if _, err := fmt.Fprintf(w, "[WARN]  %s (%s): spent %s / budget %s (remaining %s, %.1f%%)\n",
				mr.Member, mr.Month, mr.Spent, mr.Limit, mr.Remaining, mr.UsagePct); err != nil {
				return err
			}
		}
	}
	if s.AlertCount == 0 {
		_, err := fmt.Fprintf(w, "OK: no overspend alerts for %s (%d warning(s)).\n", s.Month, s.WarnCount)
		return err
	}
	_, err := fmt.Fprintf(w, "FAIL: %d member(s) exceeded monthly budget in %s.\n", s.AlertCount, s.Month)
	return err
}

// RenderJSON writes any value as indented JSON.
func RenderJSON(w io.Writer, v any) error {
	enc := json.NewEncoder(w)
	enc.SetIndent("", "  ")
	return enc.Encode(v)
}
