package sub

import (
	"crypto/rand"
	"encoding/hex"
	"errors"
	"fmt"
	"math"
	"strconv"
	"strings"
	"time"
)

type Cycle string

const (
	CycleMonthly Cycle = "monthly"
	CycleYearly  Cycle = "yearly"
)

type Status string

const (
	StatusActive   Status = "active"
	StatusCanceled Status = "canceled"
)

type Subscription struct {
	ID          string     `json:"id"`
	Name        string     `json:"name"`
	AmountCents int64      `json:"amount_cents"`
	Cycle       Cycle      `json:"cycle"`
	Seats       int        `json:"seats"`
	Members     string     `json:"members"`
	RenewDate   string     `json:"renew_date"`
	Note        string     `json:"note"`
	Status      Status     `json:"status"`
	CreatedAt   time.Time  `json:"created_at"`
	CanceledAt  *time.Time `json:"canceled_at,omitempty"`
}

type Input struct {
	Name      string
	Amount    string
	Cycle     string
	Seats     string
	Members   string
	RenewDate string
	Note      string
}

type Summary struct {
	ActiveCount          int
	CanceledCount        int
	ExpiringSoonCount    int
	MonthlyTotalCents    int64
	PerPersonMonthlyCents int64
}

type ViewItem struct {
	Subscription
	MonthlyCents   int64
	PerPersonCents int64
	DaysUntilRenew int
	ExpiringSoon   bool
	Overdue        bool
	DueLabel       string
}

var (
	ErrNotFound        = errors.New("未找到该订阅记录")
	ErrAlreadyCanceled = errors.New("已取消的订阅不支持修改续费日期")
)

func NewSubscription(in Input, now time.Time) (Subscription, error) {
	name := strings.TrimSpace(in.Name)
	if name == "" {
		return Subscription{}, errors.New("请填写订阅名称，例如「iCloud 2TB」或「ChatGPT Plus」")
	}
	if len([]rune(name)) > 60 {
		return Subscription{}, errors.New("订阅名称太长了，请控制在 60 个字以内")
	}

	cents, err := ParseAmountCents(in.Amount)
	if err != nil {
		return Subscription{}, err
	}

	cycle, err := ParseCycle(in.Cycle)
	if err != nil {
		return Subscription{}, err
	}

	seats, err := ParseSeats(in.Seats)
	if err != nil {
		return Subscription{}, err
	}

	renewDate, err := NormalizeDate(in.RenewDate)
	if err != nil {
		return Subscription{}, err
	}

	id, err := newID()
	if err != nil {
		return Subscription{}, fmt.Errorf("生成订阅编号失败: %w", err)
	}

	return Subscription{
		ID:          id,
		Name:        name,
		AmountCents: cents,
		Cycle:       cycle,
		Seats:       seats,
		Members:     strings.TrimSpace(in.Members),
		RenewDate:   renewDate,
		Note:        strings.TrimSpace(in.Note),
		Status:      StatusActive,
		CreatedAt:   now.UTC(),
	}, nil
}

func ParseAmountCents(raw string) (int64, error) {
	s := strings.TrimSpace(raw)
	s = strings.TrimPrefix(s, "¥")
	s = strings.TrimPrefix(s, "￥")
	s = strings.TrimSpace(s)
	if s == "" {
		return 0, errors.New("请填写订阅金额，例如 68 或 19.9")
	}
	val, err := strconv.ParseFloat(s, 64)
	if err != nil || math.IsNaN(val) || math.IsInf(val, 0) {
		return 0, errors.New("金额格式不对，请填写数字（例如 68 或 19.9）")
	}
	if val <= 0 {
		return 0, errors.New("金额必须大于 0")
	}
	if val > 1000000 {
		return 0, errors.New("金额过大，请确认是否多输了零（上限 1,000,000）")
	}
	if parts := strings.Split(s, "."); len(parts) == 2 && len(parts[1]) > 2 {
		return 0, errors.New("金额最多保留两位小数，例如 19.99")
	}
	cents := int64(math.Round(val * 100))
	if cents <= 0 {
		return 0, errors.New("金额必须大于 0")
	}
	return cents, nil
}

func ParseCycle(raw string) (Cycle, error) {
	s := strings.TrimSpace(strings.ToLower(raw))
	switch s {
	case "", string(CycleMonthly):
		return CycleMonthly, nil
	case string(CycleYearly):
		return CycleYearly, nil
	default:
		return "", errors.New("计费周期无效，请选择「月付」或「年付」")
	}
}

func ParseSeats(raw string) (int, error) {
	s := strings.TrimSpace(raw)
	if s == "" {
		return 1, nil
	}
	n, err := strconv.Atoi(s)
	if err != nil || n < 1 || n > 100 {
		return 0, errors.New("拼车人数请填写 1 到 100 之间的整数")
	}
	return n, nil
}

func NormalizeDate(raw string) (string, error) {
	s := strings.TrimSpace(raw)
	if s == "" {
		return "", errors.New("请选择下次续费日期（格式 YYYY-MM-DD）")
	}
	t, err := time.Parse("2006-01-02", s)
	if err != nil {
		return "", errors.New("续费日期格式不对或日期不存在，请使用 YYYY-MM-DD（例如 2026-12-01）")
	}
	return t.Format("2006-01-02"), nil
}

func (s Subscription) IsYearly() bool {
	return s.Cycle == CycleYearly
}

func (s Subscription) MonthlyCents() int64 {
	if s.Cycle == CycleYearly {
		return int64(math.Round(float64(s.AmountCents) / 12.0))
	}
	return s.AmountCents
}

func (s Subscription) PerPersonMonthlyCents() int64 {
	seats := s.Seats
	if seats < 1 {
		seats = 1
	}
	return int64(math.Round(float64(s.MonthlyCents()) / float64(seats)))
}

func FormatYuan(cents int64) string {
	neg := ""
	if cents < 0 {
		neg = "-"
		cents = -cents
	}
	return fmt.Sprintf("%s¥%d.%02d", neg, cents/100, cents%100)
}

func BuildView(items []Subscription, today time.Time) (active []ViewItem, expiring []ViewItem, canceled []ViewItem, summary Summary) {
	dayStart := time.Date(today.Year(), today.Month(), today.Day(), 0, 0, 0, 0, time.UTC)

	for _, item := range items {
		monthly := item.MonthlyCents()
		perPerson := item.PerPersonMonthlyCents()
		v := ViewItem{
			Subscription:   item,
			MonthlyCents:   monthly,
			PerPersonCents: perPerson,
		}

		if item.Status == StatusCanceled {
			summary.CanceledCount++
			canceled = append(canceled, v)
			continue
		}

		summary.ActiveCount++
		summary.MonthlyTotalCents += monthly
		summary.PerPersonMonthlyCents += perPerson

		if renew, err := time.Parse("2006-01-02", item.RenewDate); err == nil {
			days := int(renew.Sub(dayStart).Hours() / 24)
			v.DaysUntilRenew = days
			switch {
			case days < 0:
				v.Overdue = true
				v.ExpiringSoon = true
				v.DueLabel = fmt.Sprintf("已逾期 %d 天", -days)
			case days == 0:
				v.ExpiringSoon = true
				v.DueLabel = "今天到期"
			case days <= 7:
				v.ExpiringSoon = true
				v.DueLabel = fmt.Sprintf("%d 天后到期", days)
			default:
				v.DueLabel = fmt.Sprintf("%d 天后续费", days)
			}
		}

		if v.ExpiringSoon {
			summary.ExpiringSoonCount++
			expiring = append(expiring, v)
		}
		active = append(active, v)
	}
	return active, expiring, canceled, summary
}

func newID() (string, error) {
	var b [8]byte
	if _, err := rand.Read(b[:]); err != nil {
		return "", err
	}
	return hex.EncodeToString(b[:]), nil
}
