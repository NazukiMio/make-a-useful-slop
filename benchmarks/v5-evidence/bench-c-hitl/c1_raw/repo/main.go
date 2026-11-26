package main

import (
	"flag"
	"fmt"
	"io"
	"os"
	"strings"
)

func main() {
	os.Exit(run(os.Args[1:], os.Stdout, os.Stderr))
}

func defaultDataPath() string {
	if p := strings.TrimSpace(os.Getenv("TOASTBOOK_DATA")); p != "" {
		return p
	}
	return "toastbook.data"
}

func statusLabel(status string) string {
	switch status {
	case StatusReserved:
		return "待取货"
	case StatusPickedUp:
		return "已领走"
	case StatusCanceled:
		return "已取消"
	default:
		return status
	}
}

func printUsage(w io.Writer) {
	fmt.Fprintln(w, "每日限量吐司预约与核销工具（每日限量 20 个）")
	fmt.Fprintln(w, "")
	fmt.Fprintln(w, "常用操作：")
	fmt.Fprintln(w, "  reserve  登记预约   例: toastbook reserve -name 张三 -qty 2 -date 今天")
	fmt.Fprintln(w, "  pickup   到店核销   例: toastbook pickup -code T001")
	fmt.Fprintln(w, "  cancel   取消预约   例: toastbook cancel -code T001")
	fmt.Fprintln(w, "  summary  当日汇总   例: toastbook summary -date 今天")
}

func run(args []string, stdout, stderr io.Writer) int {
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
		return runReserve(rest, stdout, stderr)
	case "pickup":
		return runPickup(rest, stdout, stderr)
	case "cancel":
		return runCancel(rest, stdout, stderr)
	case "summary":
		return runSummary(rest, stdout, stderr)
	default:
		fmt.Fprintf(stderr, "不支持的操作：%s\n", cmd)
		printUsage(stderr)
		return 1
	}
}

func runReserve(args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("reserve", flag.ContinueOnError)
	fs.SetOutput(stderr)
	dataPath := fs.String("data", defaultDataPath(), "记录文件路径")
	date := fs.String("date", "今天", "日期（今天 / 明天 / YYYY-MM-DD）")
	name := fs.String("name", "", "顾客姓名或手机号")
	qty := fs.Int("qty", 1, "预约数量")
	if err := fs.Parse(args); err != nil {
		return 1
	}

	store, err := OpenStore(*dataPath)
	if err != nil {
		fmt.Fprintf(stderr, "打开记录失败：%v\n", err)
		return 1
	}
	res, err := store.Reserve(*date, *name, *qty)
	if err != nil {
		fmt.Fprintf(stderr, "预约失败：%v\n", err)
		return 1
	}
	sum, _ := store.Summary(res.Date)
	fmt.Fprintf(stdout, "预约成功！预约号：%s | 日期：%s | 顾客：%s | 数量：%d 个 | 当日剩余：%d 个\n",
		res.Code, res.Date, res.Customer, res.Quantity, sum.Remaining)
	return 0
}

func runPickup(args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("pickup", flag.ContinueOnError)
	fs.SetOutput(stderr)
	dataPath := fs.String("data", defaultDataPath(), "记录文件路径")
	code := fs.String("code", "", "预约号")
	if err := fs.Parse(args); err != nil {
		return 1
	}
	c := strings.TrimSpace(*code)
	if c == "" && fs.NArg() > 0 {
		c = fs.Arg(0)
	}
	if c == "" {
		fmt.Fprintln(stderr, "核销失败：请提供预约号（例如 -code T001）")
		return 1
	}

	store, err := OpenStore(*dataPath)
	if err != nil {
		fmt.Fprintf(stderr, "打开记录失败：%v\n", err)
		return 1
	}
	res, err := store.Pickup(c)
	if err != nil {
		fmt.Fprintf(stderr, "核销失败：%v\n", err)
		return 1
	}
	fmt.Fprintf(stdout, "核销成功！预约号：%s | 顾客：%s | 已领取：%d 个\n",
		res.Code, res.Customer, res.Quantity)
	return 0
}

func runCancel(args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("cancel", flag.ContinueOnError)
	fs.SetOutput(stderr)
	dataPath := fs.String("data", defaultDataPath(), "记录文件路径")
	code := fs.String("code", "", "预约号")
	if err := fs.Parse(args); err != nil {
		return 1
	}
	c := strings.TrimSpace(*code)
	if c == "" && fs.NArg() > 0 {
		c = fs.Arg(0)
	}
	if c == "" {
		fmt.Fprintln(stderr, "取消失败：请提供预约号（例如 -code T001）")
		return 1
	}

	store, err := OpenStore(*dataPath)
	if err != nil {
		fmt.Fprintf(stderr, "打开记录失败：%v\n", err)
		return 1
	}
	res, err := store.Cancel(c)
	if err != nil {
		fmt.Fprintf(stderr, "取消失败：%v\n", err)
		return 1
	}
	sum, _ := store.Summary(res.Date)
	fmt.Fprintf(stdout, "取消成功！预约号：%s（%s，%d 个）名额已退回，%s 剩余可约：%d 个\n",
		res.Code, res.Customer, res.Quantity, res.Date, sum.Remaining)
	return 0
}

func runSummary(args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("summary", flag.ContinueOnError)
	fs.SetOutput(stderr)
	dataPath := fs.String("data", defaultDataPath(), "记录文件路径")
	date := fs.String("date", "今天", "日期（今天 / 明天 / YYYY-MM-DD）")
	if err := fs.Parse(args); err != nil {
		return 1
	}

	store, err := OpenStore(*dataPath)
	if err != nil {
		fmt.Fprintf(stderr, "打开记录失败：%v\n", err)
		return 1
	}
	sum, err := store.Summary(*date)
	if err != nil {
		fmt.Fprintf(stderr, "查询失败：%v\n", err)
		return 1
	}

	fmt.Fprintf(stdout, "【%s 吐司预约汇总】\n", sum.Date)
	fmt.Fprintf(stdout, "每日限量：%d 个 | 剩余可约：%d 个 | 已约待取：%d 个 | 已领走：%d 个\n",
		sum.Limit, sum.Remaining, sum.Reserved, sum.PickedUp)
	if len(sum.Orders) == 0 {
		fmt.Fprintln(stdout, "暂无预约记录。")
		return 0
	}
	fmt.Fprintln(stdout, "明细：")
	for _, o := range sum.Orders {
		fmt.Fprintf(stdout, "  %s | %-10s | %2d 个 | %s\n", o.Code, o.Customer, o.Quantity, statusLabel(o.Status))
	}
	return 0
}
