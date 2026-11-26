package web

import (
	"embed"
	"encoding/json"
	"fmt"
	"html/template"
	"math"
	"net/http"
	"sort"
	"strconv"
	"strings"
	"time"

	"subdesk/internal/model"
	"subdesk/internal/store"
)

//go:embed templates/*.html
var templateFS embed.FS

type Server struct {
	store *store.Store
	tmpl  *template.Template
	now   func() time.Time
}

type SubscriptionView struct {
	model.Subscription
	MonthlyCost      float64
	PerPersonMonthly float64
	MemberCount      int
	MembersText      string
	TagsText         string
	DaysLeft         int
	HasDaysLeft      bool
	IsDueSoon        bool
	IsOverdue        bool
	IsYearly         bool
	CycleLabel       string
	CanceledAtText   string
}

type CategoryStat struct {
	Name    string
	Amount  float64
	Percent float64
	Count   int
	Color   string
}

type MonthForecast struct {
	Label      string
	Amount     float64
	BarPercent float64
	Count      int
}

type SubCategoryNode struct {
	Name   string
	Count  int
	Amount float64
}

type CategoryTreeNode struct {
	Name     string
	Count    int
	Amount   float64
	Children []SubCategoryNode
}

type TagCount struct {
	Name  string
	Count int
}

type PageData struct {
	Active               []SubscriptionView
	Upcoming             []SubscriptionView
	Canceled             []SubscriptionView
	MonthlyTotal         float64
	YearlyAmortizedTotal float64
	MonthlyBilledTotal   float64
	YearlyCount          int
	AnnualizedTotal      float64
	MyShareTotal         float64
	ActiveCount          int
	FilteredActiveCount  int
	UpcomingCount        int
	CanceledCount        int
	CategoryStats        []CategoryStat
	Forecasts            []MonthForecast
	Announcements        []string
	CategoryTree         []CategoryTreeNode
	AllTags              []TagCount
	FilterCategory       string
	FilterSubCategory    string
	FilterTag            string
	CheckIn              model.CheckInState
	CheckedInToday       bool
	Today                string
	DefaultNextDate      string
	Flash                string
	Error                string
	CategoryGroups       []model.CategoryGroup
}

var chartPalette = []string{
	"#3b82f6", "#8b5cf6", "#ec4899", "#f59e0b", "#10b981", "#06b6d4", "#6366f1",
}

func NewServer(st *store.Store) (*Server, error) {
	funcs := template.FuncMap{
		"money": func(v float64) string {
			return fmt.Sprintf("¥%.2f", v)
		},
		"pct": func(v float64) string {
			return fmt.Sprintf("%.1f%%", v)
		},
		"abs": func(v int) int {
			if v < 0 {
				return -v
			}
			return v
		},
	}
	tmpl, err := template.New("index.html").Funcs(funcs).ParseFS(templateFS, "templates/*.html")
	if err != nil {
		return nil, fmt.Errorf("parse templates: %w", err)
	}
	return &Server{
		store: st,
		tmpl:  tmpl,
		now:   time.Now,
	}, nil
}

func (s *Server) Routes() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /", s.handleIndex)
	mux.HandleFunc("GET /ai-assistant", s.handleAIAssistant)
	mux.HandleFunc("GET /plugins", s.handlePlugins)
	mux.HandleFunc("POST /subscriptions", s.handleCreate)
	mux.HandleFunc("POST /subscriptions/{id}/edit", s.handleEdit)
	mux.HandleFunc("POST /subscriptions/{id}/cancel", s.handleCancel)
	mux.HandleFunc("POST /subscriptions/{id}/restore", s.handleRestore)
	mux.HandleFunc("POST /checkin", s.handleCheckIn)
	mux.HandleFunc("GET /export/csv", s.handleExportCSV)
	mux.HandleFunc("GET /export/excel", s.handleExportExcel)
	mux.HandleFunc("GET /export/pdf", s.handleExportPDF)
	mux.HandleFunc("GET /api/subscriptions", s.handleAPIList)
	return mux
}

type PlaceholderCard struct {
	Title string
	Desc  string
}

type PlaceholderPageData struct {
	NavKey   string
	Icon     string
	Title    string
	Badge    string
	Subtitle string
	Cards    []PlaceholderCard
}

func (s *Server) handleAIAssistant(w http.ResponseWriter, r *http.Request) {
	data := PlaceholderPageData{
		NavKey:   "ai",
		Icon:     "🤖",
		Title:    "AI 省钱智能助手",
		Badge:    "功能占位 · 即将接入",
		Subtitle: "未来将基于你的订阅账单，自动分析低频会员、给出拼车与年付省钱方案。",
		Cards: []PlaceholderCard{
			{Title: "重复订阅体检", Desc: "自动识别功能重叠的云盘、AI 工具与影音会员，提示可退订项。"},
			{Title: "年付 / 拼车省钱测算", Desc: "对比月付与年付折扣，测算多人拼车可节省的年度开支。"},
			{Title: "智能续费时机提醒", Desc: "结合大促节点与到期日，提前给出续费或切换套餐建议。"},
		},
	}
	w.Header().Set("Content-Type", "text/html; charset=utf-8")
	if err := s.tmpl.ExecuteTemplate(w, "placeholder.html", data); err != nil {
		http.Error(w, "render error: "+err.Error(), http.StatusInternalServerError)
	}
}

func (s *Server) handlePlugins(w http.ResponseWriter, r *http.Request) {
	data := PlaceholderPageData{
		NavKey:   "plugins",
		Icon:     "🧩",
		Title:    "插件市场中心",
		Badge:    "功能占位 · 生态扩展",
		Subtitle: "预留插件扩展入口，后续可按需接入消息通知、账单同步和团队协作插件。",
		Cards: []PlaceholderCard{
			{Title: "微信 / 飞书 / 钉钉推送", Desc: "续费前 7 天自动往拼车群发送提醒消息与 AA 分摊明细。"},
			{Title: "邮箱账单自动导入", Desc: "自动识别 Apple / Google / Stripe 续费回执邮件同步入账。"},
			{Title: "多币种汇率插件", Desc: "支持美元、港币、日元等外币订阅按实时汇率折算人民币。"},
		},
	}
	w.Header().Set("Content-Type", "text/html; charset=utf-8")
	if err := s.tmpl.ExecuteTemplate(w, "placeholder.html", data); err != nil {
		http.Error(w, "render error: "+err.Error(), http.StatusInternalServerError)
	}
}

func (s *Server) buildPageData(flash, errMsg, filterCat, filterSub, filterTag string) PageData {
	now := s.now()
	all := s.store.List()

	var allActive, filteredActive, upcoming, canceled []SubscriptionView
	var monthlyTotal, myShareTotal, yearlyAmortizedTotal, monthlyBilledTotal float64
	var yearlyCount int

	catAmount := make(map[string]float64)
	catCount := make(map[string]int)
	subCatAmount := make(map[string]map[string]float64)
	subCatCount := make(map[string]map[string]int)
	tagCount := make(map[string]int)

	for _, item := range all {
		days, ok := item.DaysUntilRenewal(now)
		view := SubscriptionView{
			Subscription:     item,
			MonthlyCost:      item.MonthlyCost(),
			PerPersonMonthly: item.PerPersonMonthlyCost(),
			MemberCount:      item.MemberCount(),
			MembersText:      item.MembersText(),
			TagsText:         item.TagsText(),
			DaysLeft:         days,
			HasDaysLeft:      ok,
			IsDueSoon:        item.Status == model.StatusActive && ok && days >= 0 && days <= 7,
			IsOverdue:        item.Status == model.StatusActive && ok && days < 0,
			IsYearly:         item.Cycle == model.CycleYearly,
			CycleLabel:       cycleLabel(item.Cycle),
		}
		if item.CanceledAt != nil {
			view.CanceledAtText = item.CanceledAt.Format("2006-01-02 15:04")
		}

		if item.Status == model.StatusCanceled {
			canceled = append(canceled, view)
		} else {
			allActive = append(allActive, view)
			monthlyTotal += view.MonthlyCost
			myShareTotal += view.PerPersonMonthly
			if item.Cycle == model.CycleYearly {
				yearlyAmortizedTotal += view.MonthlyCost
				yearlyCount++
			} else {
				monthlyBilledTotal += view.MonthlyCost
			}
			cat := item.Category
			if cat == "" {
				cat = "其他"
			}
			subCat := item.SubCategory
			if subCat == "" {
				subCat = "未细分"
			}
			catAmount[cat] += view.MonthlyCost
			catCount[cat]++
			if subCatAmount[cat] == nil {
				subCatAmount[cat] = make(map[string]float64)
				subCatCount[cat] = make(map[string]int)
			}
			subCatAmount[cat][subCat] += view.MonthlyCost
			subCatCount[cat][subCat]++
			for _, t := range item.Tags {
				tagCount[t]++
			}
			if view.IsDueSoon || view.IsOverdue {
				upcoming = append(upcoming, view)
			}

			// Apply optional tree/tag filter for displayed table
			match := true
			if filterCat != "" && cat != filterCat {
				match = false
			}
			if filterSub != "" && subCat != filterSub {
				match = false
			}
			if filterTag != "" && !item.HasTag(filterTag) {
				match = false
			}
			if match {
				filteredActive = append(filteredActive, view)
			}
		}
	}

	monthlyTotal = round2(monthlyTotal)
	yearlyAmortizedTotal = round2(yearlyAmortizedTotal)
	monthlyBilledTotal = round2(monthlyBilledTotal)
	myShareTotal = round2(myShareTotal)

	// Build category breakdown stats sorted by amount descending.
	var catStats []CategoryStat
	for name, amt := range catAmount {
		p := 0.0
		if monthlyTotal > 0 {
			p = (amt / monthlyTotal) * 100
		}
		catStats = append(catStats, CategoryStat{
			Name:    name,
			Amount:  round2(amt),
			Percent: math.Round(p*10) / 10,
			Count:   catCount[name],
		})
	}
	sort.Slice(catStats, func(i, j int) bool {
		if catStats[i].Amount != catStats[j].Amount {
			return catStats[i].Amount > catStats[j].Amount
		}
		return catStats[i].Name < catStats[j].Name
	})
	for i := range catStats {
		catStats[i].Color = chartPalette[i%len(chartPalette)]
	}

	// Build multi-level category tree.
	tree := buildCategoryTree(catCount, catAmount, subCatCount, subCatAmount)

	// Build tag cloud list.
	var allTags []TagCount
	for name, cnt := range tagCount {
		allTags = append(allTags, TagCount{Name: name, Count: cnt})
	}
	sort.Slice(allTags, func(i, j int) bool {
		if allTags[i].Count != allTags[j].Count {
			return allTags[i].Count > allTags[j].Count
		}
		return allTags[i].Name < allTags[j].Name
	})

	checkin := s.store.GetCheckIn()
	todayStr := now.Format("2006-01-02")
	checkedInToday := checkin.LastDate == todayStr

	forecasts := buildSixMonthForecast(now, allActive)
	announcements := buildAnnouncements(monthlyTotal, yearlyCount, yearlyAmortizedTotal, upcoming, len(allActive), checkin)

	return PageData{
		Active:               filteredActive,
		Upcoming:             upcoming,
		Canceled:             canceled,
		MonthlyTotal:         monthlyTotal,
		YearlyAmortizedTotal: yearlyAmortizedTotal,
		MonthlyBilledTotal:   monthlyBilledTotal,
		YearlyCount:          yearlyCount,
		AnnualizedTotal:      round2(monthlyTotal * 12),
		MyShareTotal:         myShareTotal,
		ActiveCount:          len(allActive),
		FilteredActiveCount:  len(filteredActive),
		UpcomingCount:        len(upcoming),
		CanceledCount:        len(canceled),
		CategoryStats:        catStats,
		Forecasts:            forecasts,
		Announcements:        announcements,
		CategoryTree:         tree,
		AllTags:              allTags,
		FilterCategory:       filterCat,
		FilterSubCategory:    filterSub,
		FilterTag:            filterTag,
		CheckIn:              checkin,
		CheckedInToday:       checkedInToday,
		Today:                todayStr,
		DefaultNextDate:      now.AddDate(0, 1, 0).Format("2006-01-02"),
		Flash:                flash,
		Error:                errMsg,
		CategoryGroups:       model.DefaultCategoryTree,
	}
}

func buildCategoryTree(
	catCount map[string]int,
	catAmount map[string]float64,
	subCatCount map[string]map[string]int,
	subCatAmount map[string]map[string]float64,
) []CategoryTreeNode {
	seenCats := make(map[string]bool)
	var nodes []CategoryTreeNode

	addNode := func(cat string, defaultSubs []string) {
		seenCats[cat] = true
		node := CategoryTreeNode{
			Name:   cat,
			Count:  catCount[cat],
			Amount: round2(catAmount[cat]),
		}
		seenSubs := make(map[string]bool)
		for _, sub := range defaultSubs {
			seenSubs[sub] = true
			node.Children = append(node.Children, SubCategoryNode{
				Name:   sub,
				Count:  subCatCount[cat][sub],
				Amount: round2(subCatAmount[cat][sub]),
			})
		}
		for sub, cnt := range subCatCount[cat] {
			if !seenSubs[sub] {
				node.Children = append(node.Children, SubCategoryNode{
					Name:   sub,
					Count:  cnt,
					Amount: round2(subCatAmount[cat][sub]),
				})
			}
		}
		nodes = append(nodes, node)
	}

	for _, grp := range model.DefaultCategoryTree {
		addNode(grp.Name, grp.SubChildren)
	}
	for cat := range catCount {
		if !seenCats[cat] {
			addNode(cat, nil)
		}
	}
	return nodes
}

func buildSixMonthForecast(now time.Time, active []SubscriptionView) []MonthForecast {
	baseMonth := time.Date(now.Year(), now.Month(), 1, 0, 0, 0, 0, time.UTC)
	out := make([]MonthForecast, 6)
	maxAmt := 0.0

	for i := 0; i < 6; i++ {
		m := baseMonth.AddDate(0, i, 0)
		label := m.Format("2006-01")
		var sum float64
		var count int
		for _, sub := range active {
			if sub.Cycle == model.CycleMonthly {
				sum += sub.Price
				count++
			} else if sub.Cycle == model.CycleYearly {
				if t, err := time.Parse("2006-01-02", sub.RenewalDate); err == nil {
					if t.Month() == m.Month() {
						sum += sub.Price
						count++
					}
				}
			}
		}
		sum = round2(sum)
		if sum > maxAmt {
			maxAmt = sum
		}
		out[i] = MonthForecast{
			Label:  label,
			Amount: sum,
			Count:  count,
		}
	}

	for i := range out {
		if maxAmt > 0 {
			out[i].BarPercent = math.Round((out[i].Amount/maxAmt)*1000) / 10
		}
	}
	return out
}

func buildAnnouncements(monthlyTotal float64, yearlyCount int, yearlyAmortized float64, upcoming []SubscriptionView, activeCount int, checkin model.CheckInState) []string {
	var msgs []string
	if len(upcoming) > 0 {
		names := make([]string, 0, len(upcoming))
		for _, u := range upcoming {
			names = append(names, u.Name)
		}
		msgs = append(msgs, fmt.Sprintf("⚠️ 续费预警：未来 7 天内有 %d 项订阅即将到期（%s），请及时核对拼车续费！", len(upcoming), strings.Join(names, "、")))
	} else {
		msgs = append(msgs, "✅ 未来 7 天内暂无临期订阅，当前续费状态健康。")
	}
	msgs = append(msgs, fmt.Sprintf("📊 数据大屏已更新：当前 %d 项生效订阅，折合月度总成本 ¥%.2f（其中 %d 项年付已自动按 ÷12 折算 ¥%.2f/月）。", activeCount, monthlyTotal, yearlyCount, yearlyAmortized))
	msgs = append(msgs, fmt.Sprintf("🎁 每日签到积分：当前累计 %d 积分（连续签到 %d 天），记得每天打卡领积分！", checkin.Points, checkin.Streak))
	msgs = append(msgs, "📥 一键导出全家桶已上线：支持导出 PDF / Excel / CSV 发群里汇报！")
	return msgs
}

func round2(v float64) float64 {
	return math.Round(v*100) / 100
}

func cycleLabel(c model.BillingCycle) string {
	if c == model.CycleYearly {
		return "年付"
	}
	return "月付"
}

func (s *Server) handleIndex(w http.ResponseWriter, r *http.Request) {
	if r.URL.Path != "/" {
		http.NotFound(w, r)
		return
	}
	q := r.URL.Query()
	data := s.buildPageData(q.Get("msg"), q.Get("err"), q.Get("category"), q.Get("sub"), q.Get("tag"))
	w.Header().Set("Content-Type", "text/html; charset=utf-8")
	if err := s.tmpl.ExecuteTemplate(w, "index.html", data); err != nil {
		http.Error(w, "render error: "+err.Error(), http.StatusInternalServerError)
	}
}

func (s *Server) handleCheckIn(w http.ResponseWriter, r *http.Request) {
	st, earned, already, err := s.store.CheckIn(s.now())
	if err != nil {
		http.Redirect(w, r, "/?err=签到失败，请稍后重试", http.StatusSeeOther)
		return
	}
	if already {
		http.Redirect(w, r, fmt.Sprintf("/?msg=今日已签到！当前积分 %d（连续 %d 天）", st.Points, st.Streak), http.StatusSeeOther)
		return
	}
	http.Redirect(w, r, fmt.Sprintf("/?msg=签到成功！+%d 积分，已连续签到 %d 天，总积分 %d", earned, st.Streak, st.Points), http.StatusSeeOther)
}

func (s *Server) handleCreate(w http.ResponseWriter, r *http.Request) {
	if err := r.ParseForm(); err != nil {
		http.Redirect(w, r, "/?err=表单解析失败", http.StatusSeeOther)
		return
	}

	name := strings.TrimSpace(r.FormValue("name"))
	category := strings.TrimSpace(r.FormValue("category"))
	subCategory := strings.TrimSpace(r.FormValue("sub_category"))
	tagsRaw := r.FormValue("tags")
	priceStr := strings.TrimSpace(r.FormValue("price"))
	cycleStr := strings.TrimSpace(r.FormValue("cycle"))
	renewalDate := strings.TrimSpace(r.FormValue("renewal_date"))
	membersRaw := r.FormValue("members")
	notes := strings.TrimSpace(r.FormValue("notes"))

	if name == "" {
		http.Redirect(w, r, "/?err=请填写订阅名称", http.StatusSeeOther)
		return
	}
	price, err := strconv.ParseFloat(priceStr, 64)
	if err != nil || price < 0 {
		http.Redirect(w, r, "/?err=请输入有效的价格", http.StatusSeeOther)
		return
	}
	if _, err := time.Parse("2006-01-02", renewalDate); err != nil {
		http.Redirect(w, r, "/?err=请选择有效的续费日期", http.StatusSeeOther)
		return
	}

	cycle := model.CycleMonthly
	if cycleStr == string(model.CycleYearly) {
		cycle = model.CycleYearly
	}

	sub := model.Subscription{
		Name:        name,
		Category:    category,
		SubCategory: subCategory,
		Tags:        model.ParseList(tagsRaw),
		Price:       round2(price),
		Cycle:       cycle,
		RenewalDate: renewalDate,
		Members:     model.ParseMembers(membersRaw),
		Notes:       notes,
		Status:      model.StatusActive,
	}

	if _, err := s.store.Create(sub); err != nil {
		http.Redirect(w, r, "/?err=保存失败", http.StatusSeeOther)
		return
	}
	http.Redirect(w, r, "/?msg=已添加订阅："+name, http.StatusSeeOther)
}

func (s *Server) handleEdit(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	if err := r.ParseForm(); err != nil {
		http.Redirect(w, r, "/?err=表单解析失败", http.StatusSeeOther)
		return
	}

	name := strings.TrimSpace(r.FormValue("name"))
	category := strings.TrimSpace(r.FormValue("category"))
	subCategory := strings.TrimSpace(r.FormValue("sub_category"))
	tagsRaw := r.FormValue("tags")
	priceStr := strings.TrimSpace(r.FormValue("price"))
	cycleStr := strings.TrimSpace(r.FormValue("cycle"))
	renewalDate := strings.TrimSpace(r.FormValue("renewal_date"))
	membersRaw := r.FormValue("members")
	notes := strings.TrimSpace(r.FormValue("notes"))

	if name == "" {
		http.Redirect(w, r, "/?err=订阅名称不能为空", http.StatusSeeOther)
		return
	}
	price, err := strconv.ParseFloat(priceStr, 64)
	if err != nil || price < 0 {
		http.Redirect(w, r, "/?err=请输入有效的价格", http.StatusSeeOther)
		return
	}
	if _, err := time.Parse("2006-01-02", renewalDate); err != nil {
		http.Redirect(w, r, "/?err=请选择有效的续费日期", http.StatusSeeOther)
		return
	}

	cycle := model.CycleMonthly
	if cycleStr == string(model.CycleYearly) {
		cycle = model.CycleYearly
	}

	_, err = s.store.Update(id, func(sub *model.Subscription) {
		sub.Name = name
		sub.Category = category
		sub.SubCategory = subCategory
		sub.Tags = model.ParseList(tagsRaw)
		sub.Price = round2(price)
		sub.Cycle = cycle
		sub.RenewalDate = renewalDate
		sub.Members = model.ParseMembers(membersRaw)
		sub.Notes = notes
	})
	if err != nil {
		http.Redirect(w, r, "/?err=更新失败，订阅不存在", http.StatusSeeOther)
		return
	}
	http.Redirect(w, r, "/?msg=已更新订阅："+name, http.StatusSeeOther)
}

func (s *Server) handleCancel(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	sub, err := s.store.Cancel(id)
	if err != nil {
		http.Redirect(w, r, "/?err=取消失败，订阅不存在", http.StatusSeeOther)
		return
	}
	http.Redirect(w, r, "/?msg=已取消订阅（历史记录已保留）："+sub.Name, http.StatusSeeOther)
}

func (s *Server) handleRestore(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	sub, err := s.store.Restore(id)
	if err != nil {
		http.Redirect(w, r, "/?err=恢复失败，订阅不存在", http.StatusSeeOther)
		return
	}
	http.Redirect(w, r, "/?msg=已恢复订阅："+sub.Name, http.StatusSeeOther)
}

func (s *Server) handleAPIList(w http.ResponseWriter, r *http.Request) {
	items := s.store.List()
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	_ = json.NewEncoder(w).Encode(items)
}
