package main

import (
	"bytes"
	"encoding/json"
	"testing"
)

func TestCLI(t *testing.T) {
	dir := t.TempDir()

	var out bytes.Buffer
	if err := run([]string{"dept-set", "--data-dir", dir, "--dept", "sales", "--monthly-limit", "5000"}, &out); err != nil {
		t.Fatalf("dept-set: %v", err)
	}

	out.Reset()
	if err := run([]string{"submit", "--data-dir", dir, "--dept", "sales", "--user", "u1", "--amount", "1500", "--month", "2026-11", "--note", "travel"}, &out); err != nil {
		t.Fatalf("submit: %v", err)
	}
	var subResp struct {
		ID string `json:"id"`
	}
	if err := json.Unmarshal(out.Bytes(), &subResp); err != nil || subResp.ID == "" {
		t.Fatalf("invalid submit output %q: %v", out.String(), err)
	}

	out.Reset()
	if err := run([]string{"approve", "--data-dir", dir, "--id", subResp.ID, "--approver", "u2"}, &out); err != nil {
		t.Fatalf("approve: %v", err)
	}

	out.Reset()
	if err := run([]string{"summary", "--data-dir", dir, "--dept", "sales", "--month", "2026-11"}, &out); err != nil {
		t.Fatalf("summary: %v", err)
	}
	var sumResp struct {
		MonthlyLimit  int64 `json:"monthly_limit"`
		ApprovedTotal int64 `json:"approved_total"`
		Remaining     int64 `json:"remaining"`
	}
	if err := json.Unmarshal(out.Bytes(), &sumResp); err != nil {
		t.Fatalf("invalid summary output %q: %v", out.String(), err)
	}
	if sumResp.MonthlyLimit != 5000 || sumResp.ApprovedTotal != 1500 || sumResp.Remaining != 3500 {
		t.Fatalf("unexpected summary: %+v", sumResp)
	}

	out.Reset()
	if err := run([]string{"void", "--data-dir", dir, "--id", subResp.ID, "--approver", "u2", "--reason", "cancelled"}, &out); err != nil {
		t.Fatalf("void: %v", err)
	}

	out.Reset()
	if err := run([]string{"summary", "--data-dir", dir, "--dept", "sales", "--month", "2026-11"}, &out); err != nil {
		t.Fatalf("summary after void: %v", err)
	}
	if err := json.Unmarshal(out.Bytes(), &sumResp); err != nil {
		t.Fatalf("invalid summary output %q: %v", out.String(), err)
	}
	if sumResp.MonthlyLimit != 5000 || sumResp.ApprovedTotal != 0 || sumResp.Remaining != 5000 {
		t.Fatalf("unexpected summary after void: %+v", sumResp)
	}
}
