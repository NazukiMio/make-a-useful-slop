package domain

import (
	"errors"
	"fmt"
	"strings"
	"time"
)

const DailyLimit = 20

type Status string

const (
	StatusReserved Status = "reserved"
	StatusPickedUp Status = "picked_up"
	StatusCanceled Status = "canceled"
)

var (
	ErrInvalidDate     = errors.New("日期格式不对，请使用 YYYY-MM-DD（例如 2026-11-25）")
	ErrInvalidCustomer = errors.New("请填写客人称呼")
	ErrInvalidQty      = errors.New("预约数量必须大于 0")
	ErrOverLimit       = errors.New("当日吐司剩余不足，无法超卖")
	ErrNotFound        = errors.New("找不到对应的取货号")
	ErrAlreadyPickedUp = errors.New("该取货号已经取走，不能重复操作")
	ErrAlreadyCanceled = errors.New("该取货号已经取消，不能再操作")
)

type OverLimitError struct {
	Date      string
	Requested int
	Remaining int
}

func (e *OverLimitError) Error() string {
	return fmt.Sprintf("%s 今日剩余 %d 个，想订 %d 个已超出每日 %d 个限量，无法下单", e.Date, e.Remaining, e.Requested, DailyLimit)
}

func (e *OverLimitError) Unwrap() error {
	return ErrOverLimit
}

type Order struct {
	Code      string `json:"code"`
	Date      string `json:"date"`
	Customer  string `json:"customer"`
	Qty       int    `json:"qty"`
	Status    Status `json:"status"`
	CreatedAt string `json:"created_at"`
	UpdatedAt string `json:"updated_at"`
}

type Ledger struct {
	NextSeq int     `json:"next_seq"`
	Orders  []Order `json:"orders"`
}

type DaySummary struct {
	Date      string
	Limit     int
	Reserved  int
	PickedUp  int
	Remaining int
	Orders    []Order
}

func ValidateDate(date string) error {
	if len(date) != len("2006-01-02") {
		return ErrInvalidDate
	}
	parsed, err := time.Parse("2006-01-02", date)
	if err != nil || parsed.Format("2006-01-02") != date {
		return ErrInvalidDate
	}
	return nil
}

func NormalizeCode(code string) string {
	return strings.ToUpper(strings.TrimSpace(code))
}

func activeCount(orders []Order, date string) int {
	total := 0
	for _, o := range orders {
		if o.Date == date && (o.Status == StatusReserved || o.Status == StatusPickedUp) {
			total += o.Qty
		}
	}
	return total
}

func Reserve(ledger *Ledger, date, customer string, qty int, now time.Time) (Order, int, error) {
	if err := ValidateDate(date); err != nil {
		return Order{}, 0, err
	}
	name := strings.TrimSpace(customer)
	if name == "" {
		return Order{}, 0, ErrInvalidCustomer
	}
	if qty <= 0 {
		return Order{}, 0, ErrInvalidQty
	}

	used := activeCount(ledger.Orders, date)
	remaining := DailyLimit - used
	if qty > remaining {
		return Order{}, remaining, &OverLimitError{
			Date:      date,
			Requested: qty,
			Remaining: remaining,
		}
	}

	ledger.NextSeq++
	ts := now.Format(time.RFC3339)
	order := Order{
		Code:      fmt.Sprintf("BP-%03d", ledger.NextSeq),
		Date:      date,
		Customer:  name,
		Qty:       qty,
		Status:    StatusReserved,
		CreatedAt: ts,
		UpdatedAt: ts,
	}
	ledger.Orders = append(ledger.Orders, order)
	return order, remaining - qty, nil
}

func Pickup(ledger *Ledger, code string, now time.Time) (Order, error) {
	norm := NormalizeCode(code)
	for i := range ledger.Orders {
		if ledger.Orders[i].Code != norm {
			continue
		}
		switch ledger.Orders[i].Status {
		case StatusPickedUp:
			return Order{}, ErrAlreadyPickedUp
		case StatusCanceled:
			return Order{}, ErrAlreadyCanceled
		case StatusReserved:
			ledger.Orders[i].Status = StatusPickedUp
			ledger.Orders[i].UpdatedAt = now.Format(time.RFC3339)
			return ledger.Orders[i], nil
		}
	}
	return Order{}, ErrNotFound
}

func Cancel(ledger *Ledger, code string, now time.Time) (Order, int, error) {
	norm := NormalizeCode(code)
	for i := range ledger.Orders {
		if ledger.Orders[i].Code != norm {
			continue
		}
		switch ledger.Orders[i].Status {
		case StatusPickedUp:
			return Order{}, 0, ErrAlreadyPickedUp
		case StatusCanceled:
			return Order{}, 0, ErrAlreadyCanceled
		case StatusReserved:
			ledger.Orders[i].Status = StatusCanceled
			ledger.Orders[i].UpdatedAt = now.Format(time.RFC3339)
			remaining := DailyLimit - activeCount(ledger.Orders, ledger.Orders[i].Date)
			return ledger.Orders[i], remaining, nil
		}
	}
	return Order{}, 0, ErrNotFound
}

func Summary(ledger *Ledger, date string) (DaySummary, error) {
	if err := ValidateDate(date); err != nil {
		return DaySummary{}, err
	}
	s := DaySummary{
		Date:  date,
		Limit: DailyLimit,
	}
	for _, o := range ledger.Orders {
		if o.Date != date {
			continue
		}
		s.Orders = append(s.Orders, o)
		switch o.Status {
		case StatusReserved:
			s.Reserved += o.Qty
		case StatusPickedUp:
			s.PickedUp += o.Qty
		case StatusCanceled:
		}
	}
	s.Remaining = DailyLimit - (s.Reserved + s.PickedUp)
	return s, nil
}
