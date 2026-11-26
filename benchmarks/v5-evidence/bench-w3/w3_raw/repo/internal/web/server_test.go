package web

import (
	"net/http"
	"net/http/httptest"
	"net/url"
	"strings"
	"testing"
	"time"

	"subdesk/internal/model"
	"subdesk/internal/store"
)

func TestDashboardAndLifecycle(t *testing.T) {
	st, err := store.New(t.TempDir())
	if err != nil {
		t.Fatalf("store.New: %v", err)
	}
	srv, err := NewServer(st)
	if err != nil {
		t.Fatalf("NewServer: %v", err)
	}
	fixedNow := time.Date(2026, 11, 26, 10, 0, 0, 0, time.UTC)
	srv.now = func() time.Time { return fixedNow }
	handler := srv.Routes()

	// Create active subscription due in 3 days.
	form := url.Values{
		"name":         {"ChatGPT Plus"},
		"category":     {"AI 会员"},
		"price":        {"140"},
		"cycle":        {"monthly"},
		"renewal_date": {"2026-11-29"},
		"members":      {"我, 小李"},
		"notes":        {"拼车主力"},
	}
	req := httptest.NewRequest(http.MethodPost, "/subscriptions", strings.NewReader(form.Encode()))
	req.Header.Set("Content-Type", "application/x-www-form-urlencoded")
	rec := httptest.NewRecorder()
	handler.ServeHTTP(rec, req)
	if rec.Code != http.StatusSeeOther {
		t.Fatalf("expected 303 redirect, got %d", rec.Code)
	}

	// Verify dashboard shows upcoming reminder and monthly total.
	rec = httptest.NewRecorder()
	handler.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/", nil))
	if rec.Code != http.StatusOK {
		t.Fatalf("expected 200, got %d", rec.Code)
	}
	body := rec.Body.String()
	if !strings.Contains(body, "ChatGPT Plus") || !strings.Contains(body, "还有 3 天到期") || !strings.Contains(body, "¥140.00") {
		t.Fatalf("dashboard missing expected content")
	}

	// Cancel subscription and verify monthly total drops to 0 while record stays in history.
	items := st.List()
	if len(items) != 1 {
		t.Fatalf("expected 1 item, got %d", len(items))
	}
	rec = httptest.NewRecorder()
	handler.ServeHTTP(rec, httptest.NewRequest(http.MethodPost, "/subscriptions/"+items[0].ID+"/cancel", nil))
	if rec.Code != http.StatusSeeOther {
		t.Fatalf("expected 303 on cancel, got %d", rec.Code)
	}

	data := srv.buildPageData("", "", "", "", "")
	if data.ActiveCount != 0 || data.CanceledCount != 1 || data.MonthlyTotal != 0 {
		t.Fatalf("unexpected page data after cancel: active=%d canceled=%d total=%.2f", data.ActiveCount, data.CanceledCount, data.MonthlyTotal)
	}
	if data.Canceled[0].Status != model.StatusCanceled {
		t.Fatalf("expected canceled status")
	}
}

func TestYearlyAmortizationAndDashboardCharts(t *testing.T) {
	st, err := store.New(t.TempDir())
	if err != nil {
		t.Fatalf("store.New: %v", err)
	}
	_, _ = st.Create(model.Subscription{
		Name:        "Figma Pro",
		Category:    "设计软件",
		Price:       1200,
		Cycle:       model.CycleYearly,
		RenewalDate: "2027-01-15",
		Status:      model.StatusActive,
	})
	_, _ = st.Create(model.Subscription{
		Name:        "iCloud+",
		Category:    "云盘存储",
		Price:       68,
		Cycle:       model.CycleMonthly,
		RenewalDate: "2026-12-05",
		Status:      model.StatusActive,
	})

	srv, err := NewServer(st)
	if err != nil {
		t.Fatalf("NewServer: %v", err)
	}
	srv.now = func() time.Time { return time.Date(2026, 11, 26, 10, 0, 0, 0, time.UTC) }

	data := srv.buildPageData("", "", "", "", "")
	// 1200/12 = 100 + 68 = 168
	if data.MonthlyTotal != 168.0 || data.YearlyAmortizedTotal != 100.0 || data.MonthlyBilledTotal != 68.0 {
		t.Fatalf("unexpected yearly amortization: total=%.2f yearly=%.2f monthly=%.2f",
			data.MonthlyTotal, data.YearlyAmortizedTotal, data.MonthlyBilledTotal)
	}
	if len(data.CategoryStats) != 2 {
		t.Fatalf("expected 2 category stats, got %d", len(data.CategoryStats))
	}
	if len(data.Forecasts) != 6 {
		t.Fatalf("expected 6 month forecasts, got %d", len(data.Forecasts))
	}

	rec := httptest.NewRecorder()
	srv.Routes().ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/", nil))
	body := rec.Body.String()
	for _, want := range []string{"系统公告", "数据统计大屏图表", "浅色", "深色", "炫彩", "¥168.00"} {
		if !strings.Contains(body, want) {
			t.Fatalf("expected rendered page to contain %q", want)
		}
	}
}

func TestCheckInCategoryTreeAndExports(t *testing.T) {
	st, err := store.New(t.TempDir())
	if err != nil {
		t.Fatalf("store.New: %v", err)
	}
	_, _ = st.Create(model.Subscription{
		Name:        "Cursor Pro",
		Category:    "AI 会员",
		SubCategory: "AI 编程",
		Tags:        []string{"主力", "效率"},
		Price:       140,
		Cycle:       model.CycleMonthly,
		RenewalDate: "2026-12-10",
		Status:      model.StatusActive,
	})
	srv, err := NewServer(st)
	if err != nil {
		t.Fatalf("NewServer: %v", err)
	}
	srv.now = func() time.Time { return time.Date(2026, 11, 26, 10, 0, 0, 0, time.UTC) }
	h := srv.Routes()

	// Daily check-in once, then duplicate on same day.
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest(http.MethodPost, "/checkin", nil))
	if rec.Code != http.StatusSeeOther {
		t.Fatalf("expected 303 on checkin, got %d", rec.Code)
	}
	ci := st.GetCheckIn()
	if ci.Points != 10 || ci.Streak != 1 {
		t.Fatalf("unexpected checkin state: %+v", ci)
	}
	rec = httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest(http.MethodPost, "/checkin", nil))
	if st.GetCheckIn().Points != 10 {
		t.Fatalf("duplicate same-day checkin should not award extra points")
	}

	// Filter by subcategory and tag.
	data := srv.buildPageData("", "", "AI 会员", "AI 编程", "主力")
	if data.FilteredActiveCount != 1 {
		t.Fatalf("expected 1 filtered item, got %d", data.FilteredActiveCount)
	}
	dataNone := srv.buildPageData("", "", "云盘存储", "", "")
	if dataNone.FilteredActiveCount != 0 {
		t.Fatalf("expected 0 filtered items, got %d", dataNone.FilteredActiveCount)
	}

	// Exports: CSV, Excel, PDF.
	rec = httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/export/csv", nil))
	if rec.Code != http.StatusOK || !strings.Contains(rec.Body.String(), "Cursor Pro") {
		t.Fatalf("CSV export failed: code=%d", rec.Code)
	}

	rec = httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/export/excel", nil))
	if rec.Code != http.StatusOK || !strings.Contains(rec.Body.String(), "<Workbook") || !strings.Contains(rec.Body.String(), "Cursor Pro") {
		t.Fatalf("Excel export failed: code=%d", rec.Code)
	}

	rec = httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/export/pdf", nil))
	if rec.Code != http.StatusOK || !strings.HasPrefix(rec.Body.String(), "%PDF-1.4") {
		t.Fatalf("PDF export failed: code=%d", rec.Code)
	}
}

func TestSidebarPlaceholdersEditRenewalDateAndCanceledExcludedFromNextMonth(t *testing.T) {
	st, err := store.New(t.TempDir())
	if err != nil {
		t.Fatalf("store.New: %v", err)
	}
	subA, _ := st.Create(model.Subscription{
		Name:        "Notion Plus",
		Category:    "效率工具",
		Price:       72,
		Cycle:       model.CycleMonthly,
		RenewalDate: "2026-12-20",
		Status:      model.StatusActive,
	})
	subB, _ := st.Create(model.Subscription{
		Name:        "Spotify Family",
		Category:    "影音娱乐",
		Price:       50,
		Cycle:       model.CycleMonthly,
		RenewalDate: "2026-12-05",
		Status:      model.StatusActive,
	})

	srv, err := NewServer(st)
	if err != nil {
		t.Fatalf("NewServer: %v", err)
	}
	srv.now = func() time.Time { return time.Date(2026, 11, 26, 10, 0, 0, 0, time.UTC) }
	h := srv.Routes()

	// Cancel subB and confirm next month forecast and monthly total exclude subB.
	_, err = st.Cancel(subB.ID)
	if err != nil {
		t.Fatalf("Cancel: %v", err)
	}
	data := srv.buildPageData("", "", "", "", "")
	if data.MonthlyTotal != 72.0 {
		t.Fatalf("expected MonthlyTotal=72.0 after cancel, got %.2f", data.MonthlyTotal)
	}
	if len(data.Forecasts) < 2 || data.Forecasts[1].Amount != 72.0 {
		t.Fatalf("expected next month forecast to exclude canceled sub (72.0), got %+v", data.Forecasts)
	}

	// Edit subA renewal date to 2026-11-30 (4 days away) and verify it appears in Upcoming.
	form := url.Values{
		"name":         {"Notion Plus"},
		"category":     {"效率工具"},
		"price":        {"72"},
		"cycle":        {"monthly"},
		"renewal_date": {"2026-11-30"},
	}
	req := httptest.NewRequest(http.MethodPost, "/subscriptions/"+subA.ID+"/edit", strings.NewReader(form.Encode()))
	req.Header.Set("Content-Type", "application/x-www-form-urlencoded")
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, req)
	if rec.Code != http.StatusSeeOther {
		t.Fatalf("expected 303 on edit, got %d", rec.Code)
	}
	updated, _ := st.Get(subA.ID)
	if updated.RenewalDate != "2026-11-30" {
		t.Fatalf("expected updated renewal date 2026-11-30, got %s", updated.RenewalDate)
	}
	dataAfter := srv.buildPageData("", "", "", "", "")
	if dataAfter.UpcomingCount != 1 {
		t.Fatalf("expected edited subscription to enter 7-day upcoming reminders, got %d", dataAfter.UpcomingCount)
	}

	// Verify sidebar placeholder routes return 200.
	for _, route := range []struct {
		path string
		want string
	}{
		{"/ai-assistant", "AI 省钱智能助手"},
		{"/plugins", "插件市场中心"},
	} {
		rec := httptest.NewRecorder()
		h.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, route.path, nil))
		if rec.Code != http.StatusOK || !strings.Contains(rec.Body.String(), route.want) {
			t.Fatalf("route %s failed: code=%d", route.path, rec.Code)
		}
	}
}
