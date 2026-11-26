package web

import (
	"bytes"
	"errors"
	"net/http"
	"time"

	"subdesk/internal/store"
	"subdesk/internal/sub"
)

type Server struct {
	store *store.Store
	now   func() time.Time
	mux   *http.ServeMux
}

type pageData struct {
	Active   []sub.ViewItem
	Expiring []sub.ViewItem
	Canceled []sub.ViewItem
	Summary  sub.Summary
	Form     sub.Input
	Error    string
	Notice   string
}

func NewServer(st *store.Store, now func() time.Time) *Server {
	if now == nil {
		now = time.Now
	}
	s := &Server{
		store: st,
		now:   now,
		mux:   http.NewServeMux(),
	}
	s.mux.HandleFunc("GET /{$}", s.handleIndex)
	s.mux.HandleFunc("POST /subscriptions", s.handleCreate)
	s.mux.HandleFunc("POST /subscriptions/{id}/renew-date", s.handleUpdateRenewDate)
	s.mux.HandleFunc("POST /subscriptions/{id}/cancel", s.handleCancel)
	return s
}

func (s *Server) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	s.mux.ServeHTTP(w, r)
}

func (s *Server) handleIndex(w http.ResponseWriter, r *http.Request) {
	notice := ""
	switch r.URL.Query().Get("msg") {
	case "added":
		notice = "已保存新订阅，本月总支出已更新。"
	case "updated":
		notice = "已更新下次续费日期，到期提醒已同步刷新。"
	case "canceled":
		notice = "已取消该订阅，记录已移至下方历史区，不再计入本月总支出。"
	}
	s.renderPage(w, http.StatusOK, s.defaultForm(), "", notice)
}

func (s *Server) handleCreate(w http.ResponseWriter, r *http.Request) {
	if err := r.ParseForm(); err != nil {
		s.renderPage(w, http.StatusBadRequest, s.defaultForm(), "无法读取提交的表单内容，请刷新页面后重试。", "")
		return
	}
	in := sub.Input{
		Name:      r.FormValue("name"),
		Amount:    r.FormValue("amount"),
		Cycle:     r.FormValue("cycle"),
		Seats:     r.FormValue("seats"),
		Members:   r.FormValue("members"),
		RenewDate: r.FormValue("renew_date"),
		Note:      r.FormValue("note"),
	}
	item, err := sub.NewSubscription(in, s.now())
	if err != nil {
		s.renderPage(w, http.StatusBadRequest, in, err.Error(), "")
		return
	}
	if err := s.store.Add(item); err != nil {
		s.renderPage(w, http.StatusInternalServerError, in, "保存数据失败，请检查数据目录权限后重试。", "")
		return
	}
	http.Redirect(w, r, "/?msg=added", http.StatusSeeOther)
}

func (s *Server) handleUpdateRenewDate(w http.ResponseWriter, r *http.Request) {
	if err := r.ParseForm(); err != nil {
		s.renderPage(w, http.StatusBadRequest, s.defaultForm(), "无法读取提交的日期，请刷新页面后重试。", "")
		return
	}
	id := r.PathValue("id")
	renewDate, err := sub.NormalizeDate(r.FormValue("renew_date"))
	if err != nil {
		s.renderPage(w, http.StatusBadRequest, s.defaultForm(), err.Error(), "")
		return
	}
	if err := s.store.UpdateRenewDate(id, renewDate); err != nil {
		switch {
		case errors.Is(err, sub.ErrNotFound):
			s.renderPage(w, http.StatusNotFound, s.defaultForm(), "未找到该订阅记录，无法修改续费日期。", "")
		case errors.Is(err, sub.ErrAlreadyCanceled):
			s.renderPage(w, http.StatusBadRequest, s.defaultForm(), err.Error(), "")
		default:
			s.renderPage(w, http.StatusInternalServerError, s.defaultForm(), "更新续费日期失败，请稍后重试。", "")
		}
		return
	}
	http.Redirect(w, r, "/?msg=updated", http.StatusSeeOther)
}

func (s *Server) handleCancel(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	if err := s.store.Cancel(id, s.now()); err != nil {
		if errors.Is(err, sub.ErrNotFound) {
			s.renderPage(w, http.StatusNotFound, s.defaultForm(), "未找到该订阅记录，可能已被移除。", "")
			return
		}
		s.renderPage(w, http.StatusInternalServerError, s.defaultForm(), "取消订阅失败，请稍后重试。", "")
		return
	}
	http.Redirect(w, r, "/?msg=canceled", http.StatusSeeOther)
}

func (s *Server) defaultForm() sub.Input {
	return sub.Input{
		Cycle:     string(sub.CycleMonthly),
		Seats:     "1",
		RenewDate: s.now().AddDate(0, 0, 30).Format("2006-01-02"),
	}
}

func (s *Server) renderPage(w http.ResponseWriter, status int, form sub.Input, errMsg, notice string) {
	items, err := s.store.List()
	if err != nil {
		http.Error(w, "读取订阅数据失败，请检查本地存储文件。", http.StatusInternalServerError)
		return
	}
	active, expiring, canceled, summary := sub.BuildView(items, s.now())

	var buf bytes.Buffer
	err = indexTemplate.Execute(&buf, pageData{
		Active:   active,
		Expiring: expiring,
		Canceled: canceled,
		Summary:  summary,
		Form:     form,
		Error:    errMsg,
		Notice:   notice,
	})
	if err != nil {
		http.Error(w, "页面渲染失败，请稍后重试。", http.StatusInternalServerError)
		return
	}

	w.Header().Set("Content-Type", "text/html; charset=utf-8")
	w.WriteHeader(status)
	_, _ = w.Write(buf.Bytes())
}
