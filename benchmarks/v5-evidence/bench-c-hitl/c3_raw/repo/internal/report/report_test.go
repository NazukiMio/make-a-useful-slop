package report

import (
	"bytes"
	"strings"
	"testing"

	"spendwatch/internal/store"
)

func TestBuildMonthSummaryPerMemberPerMonthIsolation(t *testing.T) {
	data := &store.Data{
		Budgets: map[string]map[string]int64{
			"alice": {
				"2026-10": 10000, // 100.00
				"2026-11": 10000, // 100.00
			},
			"bob": {
				"2026-11": 10000, // 100.00
			},
			"carol": {
				"2026-11": 10000, // 100.00
			},
			"dave": {
				"2026-11": 10000, // 100.00
			},
		},
		Expenses: []store.Expense{
			// Alice spent heavily in October; must NOT affect November.
			{ID: "exp-0001", Member: "alice", AmountCents: 99999, Date: "2026-10-28", Month: "2026-10"},
			// Alice in November: 79.99 / 100.00 -> OK (< 80%)
			{ID: "exp-0002", Member: "alice", AmountCents: 7999, Date: "2026-11-01", Month: "2026-11"},
			// Bob in November: 80.00 / 100.00 -> WARN (== 80%)
			{ID: "exp-0003", Member: "bob", AmountCents: 8000, Date: "2026-11-02", Month: "2026-11"},
			// Carol in November: 100.00 / 100.00 -> WARN (exact limit, not over)
			{ID: "exp-0004", Member: "carol", AmountCents: 10000, Date: "2026-11-03", Month: "2026-11"},
			// Dave in November: 100.01 / 100.00 -> ALERT (over by 0.01)
			{ID: "exp-0005", Member: "dave", AmountCents: 6000, Date: "2026-11-04", Month: "2026-11"},
			{ID: "exp-0006", Member: "dave", AmountCents: 4001, Date: "2026-11-05", Month: "2026-11"},
			// Eve in November: no budget configured -> NO_BUDGET
			{ID: "exp-0007", Member: "eve", AmountCents: 2500, Date: "2026-11-06", Month: "2026-11"},
		},
	}

	s, err := BuildMonthSummary(data, "2026-11", 80)
	if err != nil {
		t.Fatalf("BuildMonthSummary: %v", err)
	}

	if s.AlertCount != 1 {
		t.Errorf("AlertCount = %d, want 1", s.AlertCount)
	}
	if s.WarnCount != 2 {
		t.Errorf("WarnCount = %d, want 2", s.WarnCount)
	}
	if s.TotalSpentCents != 7999+8000+10000+10001+2500 {
		t.Errorf("TotalSpentCents = %d, unexpected", s.TotalSpentCents)
	}

	assertStatus := func(member, wantStatus string, wantSpent, wantOver int64) {
		t.Helper()
		mr, ok := s.FindMember(member)
		if !ok {
			t.Fatalf("member %q missing from summary", member)
		}
		if mr.Status != wantStatus {
			t.Errorf("%s status = %q, want %q", member, mr.Status, wantStatus)
		}
		if mr.SpentCents != wantSpent {
			t.Errorf("%s spent = %d, want %d", member, mr.SpentCents, wantSpent)
		}
		if mr.OverCents != wantOver {
			t.Errorf("%s over = %d, want %d", member, mr.OverCents, wantOver)
		}
	}

	assertStatus("alice", StatusOK, 7999, 0)
	assertStatus("bob", StatusWarn, 8000, 0)
	assertStatus("carol", StatusWarn, 10000, 0)
	assertStatus("dave", StatusAlert, 10001, 1)
	assertStatus("eve", StatusNoBudget, 2500, 0)

	// October summary should only have Alice and be ALERT.
	oct, err := BuildMonthSummary(data, "2026-10", 80)
	if err != nil {
		t.Fatalf("BuildMonthSummary 2026-10: %v", err)
	}
	if len(oct.Members) != 1 || oct.Members[0].Member != "alice" || oct.Members[0].Status != StatusAlert {
		t.Fatalf("unexpected 2026-10 summary: %+v", oct.Members)
	}

	var tableBuf bytes.Buffer
	if err := RenderTable(&tableBuf, s); err != nil {
		t.Fatalf("RenderTable: %v", err)
	}
	if !strings.Contains(tableBuf.String(), "ALERT (+0.01)") {
		t.Errorf("expected ALERT (+0.01) in table output, got:\n%s", tableBuf.String())
	}

	var checkBuf bytes.Buffer
	if err := RenderCheck(&checkBuf, s); err != nil {
		t.Fatalf("RenderCheck: %v", err)
	}
	if !strings.Contains(checkBuf.String(), "[ALERT] dave (2026-11)") {
		t.Errorf("expected dave alert in check output, got:\n%s", checkBuf.String())
	}
}
