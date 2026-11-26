package web

import (
	"net/http"
	"net/http/httptest"
	"net/url"
	"strings"
	"testing"
	"time"

	"subdesk/internal/store"
)

func TestServerCoreFlowAndDirtyInputs(t *testing.T) {
	st, err := store.New(t.TempDir())
	if err != nil {
		t.Fatalf("store.New: %v", err)
	}
	fixedNow := func() time.Time {
		return time.Date(2026, 11, 26, 10, 0, 0, 0, time.UTC)
	}
	srv := NewServer(st, fixedNow)

	rec := httptest.NewRecorder()
	srv.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/", nil))
	if rec.Code != http.StatusOK || !strings.Contains(rec.Body.String(), "SubDesk") {
		t.Fatalf("GET / failed: status=%d", rec.Code)
	}

	badForm := url.Values{
		"name":       {"坏数据"},
		"amount":     {"-50"},
		"cycle":      {"monthly"},
		"seats":      {"2"},
		"renew_date": {"2026-11-29"},
	}
	rec = httptest.NewRecorder()
	req := httptest.NewRequest(http.MethodPost, "/subscriptions", strings.NewReader(badForm.Encode()))
	req.Header.Set("Content-Type", "application/x-www-form-urlencoded")
	srv.ServeHTTP(rec, req)
	if rec.Code != http.StatusBadRequest || !strings.Contains(rec.Body.String(), "金额必须大于 0") {
		t.Fatalf("expected 400 with Chinese message, got status=%d", rec.Code)
	}

	goodForm := url.Values{
		"name":       {"iCloud 2TB"},
		"amount":     {"68"},
		"cycle":      {"monthly"},
		"seats":      {"4"},
		"members":    {"我、小明"},
		"renew_date": {"2026-11-29"},
	}
	rec = httptest.NewRecorder()
	req = httptest.NewRequest(http.MethodPost, "/subscriptions", strings.NewReader(goodForm.Encode()))
	req.Header.Set("Content-Type", "application/x-www-form-urlencoded")
	srv.ServeHTTP(rec, req)
	if rec.Code != http.StatusSeeOther {
		t.Fatalf("expected 303 redirect, got %d", rec.Code)
	}

	rec = httptest.NewRecorder()
	srv.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/", nil))
	body := rec.Body.String()
	if !strings.Contains(body, "iCloud 2TB") || !strings.Contains(body, "3 天后到期") || !strings.Contains(body, "¥68.00") {
		t.Fatalf("expected active subscription and expiring alert in body")
	}

	items, err := st.List()
	if err != nil || len(items) != 1 {
		t.Fatalf("expected 1 stored item, got len=%d err=%v", len(items), err)
	}

	rec = httptest.NewRecorder()
	srv.ServeHTTP(rec, httptest.NewRequest(http.MethodPost, "/subscriptions/"+items[0].ID+"/cancel", nil))
	if rec.Code != http.StatusSeeOther {
		t.Fatalf("expected 303 on cancel, got %d", rec.Code)
	}

	rec = httptest.NewRecorder()
	srv.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/", nil))
	body = rec.Body.String()
	if !strings.Contains(body, "已取消") || !strings.Contains(body, "¥0.00") {
		t.Fatalf("expected canceled history and zero monthly total")
	}

	yearlyForm := url.Values{
		"name":       {"Notion 年付"},
		"amount":     {"360"},
		"cycle":      {"yearly"},
		"seats":      {"3"},
		"renew_date": {"2027-06-01"},
	}
	rec = httptest.NewRecorder()
	req = httptest.NewRequest(http.MethodPost, "/subscriptions", strings.NewReader(yearlyForm.Encode()))
	req.Header.Set("Content-Type", "application/x-www-form-urlencoded")
	srv.ServeHTTP(rec, req)
	if rec.Code != http.StatusSeeOther {
		t.Fatalf("expected 303 for yearly create, got %d", rec.Code)
	}

	rec = httptest.NewRecorder()
	srv.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/", nil))
	body = rec.Body.String()
	if !strings.Contains(body, "¥360.00 / 年") || !strings.Contains(body, "折合 ¥30.00 / 月") {
		t.Fatalf("expected yearly conversion displayed on index")
	}

	allItems, err := st.List()
	if err != nil || len(allItems) != 2 {
		t.Fatalf("expected 2 items, got %d err=%v", len(allItems), err)
	}
	yearlyID := allItems[0].ID

	badDateForm := url.Values{"renew_date": {"2026-02-30"}}
	rec = httptest.NewRecorder()
	req = httptest.NewRequest(http.MethodPost, "/subscriptions/"+yearlyID+"/renew-date", strings.NewReader(badDateForm.Encode()))
	req.Header.Set("Content-Type", "application/x-www-form-urlencoded")
	srv.ServeHTTP(rec, req)
	if rec.Code != http.StatusBadRequest || !strings.Contains(rec.Body.String(), "续费日期格式不对") {
		t.Fatalf("expected 400 for bad renew date, got %d", rec.Code)
	}

	goodDateForm := url.Values{"renew_date": {"2026-11-28"}}
	rec = httptest.NewRecorder()
	req = httptest.NewRequest(http.MethodPost, "/subscriptions/"+yearlyID+"/renew-date", strings.NewReader(goodDateForm.Encode()))
	req.Header.Set("Content-Type", "application/x-www-form-urlencoded")
	srv.ServeHTTP(rec, req)
	if rec.Code != http.StatusSeeOther {
		t.Fatalf("expected 303 on renew-date update, got %d", rec.Code)
	}

	rec = httptest.NewRecorder()
	srv.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/", nil))
	body = rec.Body.String()
	if !strings.Contains(body, "2026-11-28") || !strings.Contains(body, "2 天后到期") {
		t.Fatalf("expected updated renew date and expiring soon badge")
	}
}
