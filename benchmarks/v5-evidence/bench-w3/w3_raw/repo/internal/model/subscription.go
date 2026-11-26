package model

import (
	"math"
	"strings"
	"time"
)

type BillingCycle string

const (
	CycleMonthly BillingCycle = "monthly"
	CycleYearly  BillingCycle = "yearly"
)

type Status string

const (
	StatusActive   Status = "active"
	StatusCanceled Status = "canceled"
)

type Subscription struct {
	ID          string       `json:"id"`
	Name        string       `json:"name"`
	Category    string       `json:"category"`
	SubCategory string       `json:"sub_category,omitempty"`
	Tags        []string     `json:"tags,omitempty"`
	Price       float64      `json:"price"`
	Cycle       BillingCycle `json:"cycle"`
	RenewalDate string       `json:"renewal_date"` // YYYY-MM-DD
	Members     []string     `json:"members"`
	Notes       string       `json:"notes"`
	Status      Status       `json:"status"`
	CreatedAt   time.Time    `json:"created_at"`
	UpdatedAt   time.Time    `json:"updated_at"`
	CanceledAt  *time.Time   `json:"canceled_at,omitempty"`
}

type CheckInRecord struct {
	Date   string `json:"date"`
	Points int    `json:"points"`
}

type CheckInState struct {
	Points    int             `json:"points"`
	Streak    int             `json:"streak"`
	TotalDays int             `json:"total_days"`
	LastDate  string          `json:"last_date"`
	History   []CheckInRecord `json:"history,omitempty"`
}

type CategoryGroup struct {
	Name        string
	SubChildren []string
}

var DefaultCategoryTree = []CategoryGroup{
	{Name: "云盘存储", SubChildren: []string{"个人网盘", "团队空间", "照片备份"}},
	{Name: "AI 会员", SubChildren: []string{"对话大模型", "AI 编程", "AI 绘图"}},
	{Name: "设计软件", SubChildren: []string{"UI 设计", "平面修图", "视频剪辑"}},
	{Name: "效率工具", SubChildren: []string{"笔记知识库", "任务协作", "密码管理"}},
	{Name: "影音娱乐", SubChildren: []string{"音乐会员", "流媒体视频", "阅读听书"}},
	{Name: "开发服务", SubChildren: []string{"云服务器", "域名证书", "代码托管"}},
	{Name: "其他", SubChildren: []string{"通用服务"}},
}

// MonthlyCost returns the subscription's monthly cost.
// Active monthly subscriptions return Price; yearly subscriptions return Price / 12.
func (s Subscription) MonthlyCost() float64 {
	if s.Cycle == CycleYearly {
		return math.Round((s.Price/12.0)*100) / 100
	}
	return math.Round(s.Price*100) / 100
}

// MemberCount returns the number of people sharing the subscription (at least 1).
func (s Subscription) MemberCount() int {
	if len(s.Members) == 0 {
		return 1
	}
	return len(s.Members)
}

// PerPersonMonthlyCost returns the monthly cost split evenly among members.
func (s Subscription) PerPersonMonthlyCost() float64 {
	return math.Round((s.MonthlyCost()/float64(s.MemberCount()))*100) / 100
}

// MembersText returns members joined by comma for display and editing.
func (s Subscription) MembersText() string {
	return strings.Join(s.Members, ", ")
}

// TagsText returns tags joined by comma for display and editing.
func (s Subscription) TagsText() string {
	return strings.Join(s.Tags, ", ")
}

// HasTag reports whether the subscription contains tag (case-insensitive).
func (s Subscription) HasTag(tag string) bool {
	target := strings.TrimSpace(tag)
	for _, t := range s.Tags {
		if strings.EqualFold(strings.TrimSpace(t), target) {
			return true
		}
	}
	return false
}

// DaysUntilRenewal returns the number of calendar days from now (local date) until RenewalDate.
// Returns (days, true) if RenewalDate is valid YYYY-MM-DD, otherwise (0, false).
func (s Subscription) DaysUntilRenewal(now time.Time) (int, bool) {
	t, err := time.Parse("2006-01-02", s.RenewalDate)
	if err != nil {
		return 0, false
	}
	today := time.Date(now.Year(), now.Month(), now.Day(), 0, 0, 0, 0, time.UTC)
	target := time.Date(t.Year(), t.Month(), t.Day(), 0, 0, 0, 0, time.UTC)
	days := int(target.Sub(today).Hours() / 24)
	return days, true
}

// IsDueWithinDays reports whether an active subscription renews within [0, maxDays] days (or is already overdue).
func (s Subscription) IsDueWithinDays(now time.Time, maxDays int) bool {
	if s.Status != StatusActive {
		return false
	}
	days, ok := s.DaysUntilRenewal(now)
	if !ok {
		return false
	}
	return days <= maxDays
}

// ParseList splits a comma/Chinese-comma/space separated list into trimmed unique tokens.
func ParseList(raw string) []string {
	replacer := strings.NewReplacer("，", ",", "、", ",", "\n", ",", "#", "")
	parts := strings.Split(replacer.Replace(raw), ",")
	var result []string
	seen := make(map[string]bool)
	for _, p := range parts {
		name := strings.TrimSpace(p)
		if name != "" && !seen[name] {
			seen[name] = true
			result = append(result, name)
		}
	}
	return result
}

// ParseMembers splits a comma/Chinese-comma separated member list into trimmed unique names.
func ParseMembers(raw string) []string {
	return ParseList(raw)
}
