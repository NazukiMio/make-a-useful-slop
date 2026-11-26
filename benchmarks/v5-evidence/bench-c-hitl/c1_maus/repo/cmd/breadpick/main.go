package main

import (
	"flag"
	"fmt"
	"io"
	"os"
	"strings"
	"time"

	"breadpick/internal/domain"
	"breadpick/internal/store"
)

func main() {
	os.Exit(run(os.Args[1:], os.Stdout, os.Stderr, time.Now))
}

func run(args []string, stdout, stderr io.Writer, nowFn func() time.Time) int {
	dataPath := "./breadpick-data.json"
	for len(args) >= 2 && (args[0] == "--data" || args[0] == "-data") {
		dataPath = args[1]
		args = args[2:]
	}
	if len(args) > 0 && strings.HasPrefix(args[0], "--data=") {
		dataPath = strings.TrimPrefix(args[0], "--data=")
		args = args[1:]
	}
	if len(args) == 0 {
		printUsage(stdout)
		return 0
	}

	cmd := args[0]
	rest := args[1:]
	switch cmd {
	case "help", "-h", "--help":
		printUsage(stdout)
		return 0
	case "reserve":
		return runReserve(dataPath, rest, stdout, stderr, nowFn)
	case "pickup":
		return runPickup(dataPath, rest, stdout, stderr, nowFn)
	case "cancel":
		return runCancel(dataPath, rest, stdout, stderr, nowFn)
	case "status", "list":
		return runStatus(dataPath, rest, stdout, stderr, nowFn)
	default:
		_, _ = fmt.Fprintf(stderr, "不支持的操作：%s\n", cmd)
		printUsage(stderr)
		return 1
	}
}

func printUsage(w io.Writer) {
	_, _ = fmt.Fprintln(w, "breadpick —— 每日限量 20 个吐司预约与到店核销工具")
	_, _ = fmt.Fprintln(w, "")
	_, _ = fmt.Fprintln(w, "常用操作：")
	_, _ = fmt.Fprintln(w, "  breadpick [--data 路径] reserve --name 客人称呼 --qty 数量 [--date YYYY-MM-DD]  登记预约")
	_, _ = fmt.Fprintln(w, "  breadpick [--data 路径] pickup  --code 取货号                                    到店核销")
	_, _ = fmt.Fprintln(w, "  breadpick [--data 路径] cancel  --code 取货号                                    取消预约释放名额")
	_, _ = fmt.Fprintln(w, "  breadpick [--data 路径] status  [--date YYYY-MM-DD]                              查看当日余量与明细")
}

func runReserve(dataPath string, args []string, stdout, stderr io.Writer, nowFn func() time.Time) int {
	fs := flag.NewFlagSet("reserve", flag.ContinueOnError)
	fs.SetOutput(stderr)
	name := fs.String("name", "", "客人称呼")
	qty := fs.Int("qty", 0, "预约数量")
	date := fs.String("date", nowFn().Format("2006-01-02"), "取货日期 YYYY-MM-DD")
	if err := fs.Parse(args); err != nil {
		return 1
	}

	st, err := store.New(dataPath)
	if err != nil {
		_, _ = fmt.Fprintf(stderr, "出错了：%v\n", err)
		return 1
	}

	var order domain.Order
	var remaining int
	err = st.Update(func(l *domain.Ledger) error {
		var rErr error
		order, remaining, rErr = domain.Reserve(l, *date, *name, *qty, nowFn())
		return rErr
	})
	if err != nil {
		_, _ = fmt.Fprintf(stderr, "预约失败：%v\n", err)
		return 1
	}

	_, _ = fmt.Fprintf(stdout, "预约成功！取货号：%s | 日期：%s | 客人：%s | 数量：%d 个 | 当日剩余：%d 个\n",
		order.Code, order.Date, order.Customer, order.Qty, remaining)
	return 0
}

func parseCodeFlag(cmdName string, args []string, stderr io.Writer) (string, bool) {
	fs := flag.NewFlagSet(cmdName, flag.ContinueOnError)
	fs.SetOutput(stderr)
	code := fs.String("code", "", "取货号")
	if err := fs.Parse(args); err != nil {
		return "", false
	}
	val := strings.TrimSpace(*code)
	if val == "" && fs.NArg() == 1 {
		val = strings.TrimSpace(fs.Arg(0))
	}
	if val == "" {
		_, _ = fmt.Fprintln(stderr, "请提供取货号，例如 --code BP-001")
		return "", false
	}
	return val, true
}

func runPickup(dataPath string, args []string, stdout, stderr io.Writer, nowFn func() time.Time) int {
	code, ok := parseCodeFlag("pickup", args, stderr)
	if !ok {
		return 1
	}
	st, err := store.New(dataPath)
	if err != nil {
		_, _ = fmt.Fprintf(stderr, "出错了：%v\n", err)
		return 1
	}
	var order domain.Order
	err = st.Update(func(l *domain.Ledger) error {
		var pErr error
		order, pErr = domain.Pickup(l, code, nowFn())
		return pErr
	})
	if err != nil {
		_, _ = fmt.Fprintf(stderr, "核销失败：%v\n", err)
		return 1
	}
	_, _ = fmt.Fprintf(stdout, "核销成功！取货号：%s | 日期：%s | 客人：%s | 数量：%d 个（已取走）\n",
		order.Code, order.Date, order.Customer, order.Qty)
	return 0
}

func runCancel(dataPath string, args []string, stdout, stderr io.Writer, nowFn func() time.Time) int {
	code, ok := parseCodeFlag("cancel", args, stderr)
	if !ok {
		return 1
	}
	st, err := store.New(dataPath)
	if err != nil {
		_, _ = fmt.Fprintf(stderr, "出错了：%v\n", err)
		return 1
	}
	var order domain.Order
	var remaining int
	err = st.Update(func(l *domain.Ledger) error {
		var cErr error
		order, remaining, cErr = domain.Cancel(l, code, nowFn())
		return cErr
	})
	if err != nil {
		_, _ = fmt.Fprintf(stderr, "取消失败：%v\n", err)
		return 1
	}
	_, _ = fmt.Fprintf(stdout, "已取消预约！取货号：%s | 客人：%s | 释放：%d 个 | %s 当前剩余：%d 个\n",
		order.Code, order.Customer, order.Qty, order.Date, remaining)
	return 0
}

func statusLabel(s domain.Status) string {
	switch s {
	case domain.StatusReserved:
		return "待取货"
	case domain.StatusPickedUp:
		return "已取走"
	case domain.StatusCanceled:
		return "已取消"
	default:
		return string(s)
	}
}

func runStatus(dataPath string, args []string, stdout, stderr io.Writer, nowFn func() time.Time) int {
	fs := flag.NewFlagSet("status", flag.ContinueOnError)
	fs.SetOutput(stderr)
	date := fs.String("date", nowFn().Format("2006-01-02"), "查询日期 YYYY-MM-DD")
	if err := fs.Parse(args); err != nil {
		return 1
	}

	st, err := store.New(dataPath)
	if err != nil {
		_, _ = fmt.Fprintf(stderr, "出错了：%v\n", err)
		return 1
	}
	ledger, err := st.Load()
	if err != nil {
		_, _ = fmt.Fprintf(stderr, "读取记录失败：%v\n", err)
		return 1
	}
	summary, err := domain.Summary(ledger, *date)
	if err != nil {
		_, _ = fmt.Fprintf(stderr, "查询失败：%v\n", err)
		return 1
	}

	_, _ = fmt.Fprintf(stdout, "=== %s 吐司限量看板 ===\n", summary.Date)
	_, _ = fmt.Fprintf(stdout, "每日限量：%d | 待取货：%d | 已取走：%d | 剩余可约：%d\n",
		summary.Limit, summary.Reserved, summary.PickedUp, summary.Remaining)
	if len(summary.Orders) == 0 {
		_, _ = fmt.Fprintln(stdout, "（当日暂无预约记录）")
		return 0
	}
	for _, o := range summary.Orders {
		_, _ = fmt.Fprintf(stdout, "  %s  %-10s  %d个  [%s]\n", o.Code, o.Customer, o.Qty, statusLabel(o.Status))
	}
	return 0
}
