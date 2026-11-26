package cli

import (
	"errors"
	"flag"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"
	"text/tabwriter"
	"time"

	"spendwatch/internal/money"
	"spendwatch/internal/report"
	"spendwatch/internal/store"
)

const (
	ExitOK    = 0
	ExitError = 1
	ExitAlert = 2
)

// App holds runtime dependencies for the CLI.
type App struct {
	Stdout io.Writer
	Stderr io.Writer
	Now    func() time.Time
	Getenv func(string) string
}

// NewApp returns an App configured with standard OS streams and clock.
func NewApp() *App {
	return &App{
		Stdout: os.Stdout,
		Stderr: os.Stderr,
		Now:    time.Now,
		Getenv: os.Getenv,
	}
}

func (a *App) defaultDBPath() string {
	if env := strings.TrimSpace(a.Getenv("SPENDWATCH_DB")); env != "" {
		return env
	}
	home, err := os.UserHomeDir()
	if err != nil || home == "" {
		return "spendwatch.json"
	}
	return filepath.Join(home, ".spendwatch", "data.json")
}

// Run parses arguments, executes the requested subcommand, and returns an exit code.
func (a *App) Run(args []string) int {
	dbPath := a.defaultDBPath()

	// Allow optional global --db / -db before the subcommand.
	for len(args) > 0 {
		if args[0] == "--db" || args[0] == "-db" {
			if len(args) < 2 {
				fmt.Fprintln(a.Stderr, "error: --db requires a file path")
				return ExitError
			}
			dbPath = args[1]
			args = args[2:]
			continue
		}
		if strings.HasPrefix(args[0], "--db=") {
			dbPath = strings.TrimPrefix(args[0], "--db=")
			args = args[1:]
			continue
		}
		if strings.HasPrefix(args[0], "-db=") {
			dbPath = strings.TrimPrefix(args[0], "-db=")
			args = args[1:]
			continue
		}
		break
	}

	if len(args) == 0 {
		a.printUsage()
		return ExitOK
	}

	switch args[0] {
	case "help", "-h", "--help":
		a.printUsage()
		return ExitOK
	case "budget":
		return a.runBudget(dbPath, args[1:])
	case "add":
		return a.runAdd(dbPath, args[1:])
	case "list":
		return a.runList(dbPath, args[1:])
	case "report":
		return a.runReport(dbPath, args[1:])
	case "check":
		return a.runCheck(dbPath, args[1:])
	default:
		fmt.Fprintf(a.Stderr, "error: unknown command %q\n\n", args[0])
		a.printUsage()
		return ExitError
	}
}

func (a *App) printUsage() {
	fmt.Fprint(a.Stdout, `spendwatch - per-member monthly team spend tracker & overspend alerter

Usage:
  spendwatch [--db <path>] <command> [flags]

Commands:
  budget set   Set a member's monthly budget (YYYY-MM, default: current month)
  budget list  List configured monthly budgets
  add          Record an expense (prints immediate warning/alert if near/over budget)
  list         List recorded expenses
  report       Show monthly spend summary per member (table or --json)
  check        Check for overspend alerts (exits 2 if any member exceeded budget)
  help         Show this help message

Environment:
  SPENDWATCH_DB  Override default database file path (~/.spendwatch/data.json)
`)
}

func (a *App) runBudget(defaultDB string, args []string) int {
	if len(args) == 0 || args[0] == "-h" || args[0] == "--help" {
		fmt.Fprint(a.Stdout, `Usage:
  spendwatch budget set  --member <name> --limit <amount> [--month YYYY-MM] [--db <path>]
  spendwatch budget list [--month YYYY-MM] [--json] [--db <path>]
`)
		return ExitOK
	}

	switch args[0] {
	case "set":
		return a.runBudgetSet(defaultDB, args[1:])
	case "list":
		return a.runBudgetList(defaultDB, args[1:])
	default:
		fmt.Fprintf(a.Stderr, "error: unknown budget subcommand %q (expected set or list)\n", args[0])
		return ExitError
	}
}

func (a *App) runBudgetSet(defaultDB string, args []string) int {
	fs := flag.NewFlagSet("budget set", flag.ContinueOnError)
	fs.SetOutput(a.Stderr)
	db := fs.String("db", defaultDB, "path to data file")
	member := fs.String("member", "", "team member name (required)")
	limitStr := fs.String("limit", "", "monthly budget limit, e.g. 1000 or 1000.50 (required)")
	month := fs.String("month", a.Now().Format("2006-01"), "calendar month in YYYY-MM format")

	if err := fs.Parse(args); err != nil {
		if errors.Is(err, flag.ErrHelp) {
			return ExitOK
		}
		return ExitError
	}

	limitCents, err := money.ParsePositiveCents(*limitStr)
	if err != nil {
		fmt.Fprintf(a.Stderr, "error: invalid --limit: %v\n", err)
		return ExitError
	}

	st := store.New(*db)
	entry, err := st.SetBudget(*member, *month, limitCents)
	if err != nil {
		fmt.Fprintf(a.Stderr, "error: %v\n", err)
		return ExitError
	}

	fmt.Fprintf(a.Stdout, "Budget set: %s (%s) = %s\n", entry.Member, entry.Month, money.FormatCents(entry.LimitCents))
	return ExitOK
}

func (a *App) runBudgetList(defaultDB string, args []string) int {
	fs := flag.NewFlagSet("budget list", flag.ContinueOnError)
	fs.SetOutput(a.Stderr)
	db := fs.String("db", defaultDB, "path to data file")
	month := fs.String("month", "", "filter by calendar month (YYYY-MM)")
	asJSON := fs.Bool("json", false, "output as JSON")

	if err := fs.Parse(args); err != nil {
		if errors.Is(err, flag.ErrHelp) {
			return ExitOK
		}
		return ExitError
	}

	st := store.New(*db)
	entries, err := st.ListBudgets(*month)
	if err != nil {
		fmt.Fprintf(a.Stderr, "error: %v\n", err)
		return ExitError
	}

	if *asJSON {
		if err := report.RenderJSON(a.Stdout, entries); err != nil {
			fmt.Fprintf(a.Stderr, "error: %v\n", err)
			return ExitError
		}
		return ExitOK
	}

	if len(entries) == 0 {
		fmt.Fprintln(a.Stdout, "No budgets configured.")
		return ExitOK
	}

	tw := tabwriter.NewWriter(a.Stdout, 0, 0, 2, ' ', 0)
	fmt.Fprintln(tw, "MONTH\tMEMBER\tLIMIT")
	for _, e := range entries {
		fmt.Fprintf(tw, "%s\t%s\t%s\n", e.Month, e.Member, money.FormatCents(e.LimitCents))
	}
	_ = tw.Flush()
	return ExitOK
}

func (a *App) runAdd(defaultDB string, args []string) int {
	fs := flag.NewFlagSet("add", flag.ContinueOnError)
	fs.SetOutput(a.Stderr)
	db := fs.String("db", defaultDB, "path to data file")
	member := fs.String("member", "", "team member name (required)")
	amountStr := fs.String("amount", "", "expense amount, e.g. 42.50 (required)")
	date := fs.String("date", a.Now().Format("2006-01-02"), "expense date in YYYY-MM-DD format")
	category := fs.String("category", "", "optional expense category")
	note := fs.String("note", "", "optional note")
	warnPct := fs.Int("warn-pct", 80, "warning threshold percentage (0-100)")

	if err := fs.Parse(args); err != nil {
		if errors.Is(err, flag.ErrHelp) {
			return ExitOK
		}
		return ExitError
	}

	amountCents, err := money.ParsePositiveCents(*amountStr)
	if err != nil {
		fmt.Fprintf(a.Stderr, "error: invalid --amount: %v\n", err)
		return ExitError
	}

	st := store.New(*db)
	exp, err := st.AddExpense(*member, amountCents, *date, *category, *note, a.Now())
	if err != nil {
		fmt.Fprintf(a.Stderr, "error: %v\n", err)
		return ExitError
	}

	fmt.Fprintf(a.Stdout, "Recorded %s: %s spent %s on %s",
		exp.ID, exp.Member, money.FormatCents(exp.AmountCents), exp.Date)
	if exp.Category != "" {
		fmt.Fprintf(a.Stdout, " [%s]", exp.Category)
	}
	if exp.Note != "" {
		fmt.Fprintf(a.Stdout, " - %s", exp.Note)
	}
	fmt.Fprintln(a.Stdout)

	// Immediately evaluate this member's monthly status and emit an alert if needed.
	data, err := st.Load()
	if err != nil {
		fmt.Fprintf(a.Stderr, "error: %v\n", err)
		return ExitError
	}
	summary, err := report.BuildMonthSummary(data, exp.Month, *warnPct)
	if err != nil {
		fmt.Fprintf(a.Stderr, "error: %v\n", err)
		return ExitError
	}
	if mr, ok := summary.FindMember(exp.Member); ok {
		switch mr.Status {
		case report.StatusAlert:
			fmt.Fprintf(a.Stderr, "[ALERT] %s (%s): spent %s / budget %s (over by %s, %.1f%%)\n",
				mr.Member, mr.Month, mr.Spent, mr.Limit, mr.Over, mr.UsagePct)
		case report.StatusWarn:
			fmt.Fprintf(a.Stderr, "[WARN]  %s (%s): spent %s / budget %s (remaining %s, %.1f%%)\n",
				mr.Member, mr.Month, mr.Spent, mr.Limit, mr.Remaining, mr.UsagePct)
		}
	}
	return ExitOK
}

func (a *App) runList(defaultDB string, args []string) int {
	fs := flag.NewFlagSet("list", flag.ContinueOnError)
	fs.SetOutput(a.Stderr)
	db := fs.String("db", defaultDB, "path to data file")
	month := fs.String("month", "", "filter by calendar month (YYYY-MM)")
	member := fs.String("member", "", "filter by member name")
	asJSON := fs.Bool("json", false, "output as JSON")

	if err := fs.Parse(args); err != nil {
		if errors.Is(err, flag.ErrHelp) {
			return ExitOK
		}
		return ExitError
	}

	st := store.New(*db)
	expenses, err := st.ListExpenses(*month, *member)
	if err != nil {
		fmt.Fprintf(a.Stderr, "error: %v\n", err)
		return ExitError
	}

	if *asJSON {
		if err := report.RenderJSON(a.Stdout, expenses); err != nil {
			fmt.Fprintf(a.Stderr, "error: %v\n", err)
			return ExitError
		}
		return ExitOK
	}

	if len(expenses) == 0 {
		fmt.Fprintln(a.Stdout, "No expenses found.")
		return ExitOK
	}

	tw := tabwriter.NewWriter(a.Stdout, 0, 0, 2, ' ', 0)
	fmt.Fprintln(tw, "ID\tDATE\tMEMBER\tAMOUNT\tCATEGORY\tNOTE")
	for _, e := range expenses {
		fmt.Fprintf(tw, "%s\t%s\t%s\t%s\t%s\t%s\n",
			e.ID, e.Date, e.Member, money.FormatCents(e.AmountCents), e.Category, e.Note)
	}
	_ = tw.Flush()
	return ExitOK
}

func (a *App) runReport(defaultDB string, args []string) int {
	fs := flag.NewFlagSet("report", flag.ContinueOnError)
	fs.SetOutput(a.Stderr)
	db := fs.String("db", defaultDB, "path to data file")
	month := fs.String("month", a.Now().Format("2006-01"), "calendar month in YYYY-MM format")
	warnPct := fs.Int("warn-pct", 80, "warning threshold percentage (0-100)")
	asJSON := fs.Bool("json", false, "output as JSON")

	if err := fs.Parse(args); err != nil {
		if errors.Is(err, flag.ErrHelp) {
			return ExitOK
		}
		return ExitError
	}

	st := store.New(*db)
	data, err := st.Load()
	if err != nil {
		fmt.Fprintf(a.Stderr, "error: %v\n", err)
		return ExitError
	}

	summary, err := report.BuildMonthSummary(data, *month, *warnPct)
	if err != nil {
		fmt.Fprintf(a.Stderr, "error: %v\n", err)
		return ExitError
	}

	if *asJSON {
		if err := report.RenderJSON(a.Stdout, summary); err != nil {
			fmt.Fprintf(a.Stderr, "error: %v\n", err)
			return ExitError
		}
		return ExitOK
	}

	if err := report.RenderTable(a.Stdout, summary); err != nil {
		fmt.Fprintf(a.Stderr, "error: %v\n", err)
		return ExitError
	}
	return ExitOK
}

func (a *App) runCheck(defaultDB string, args []string) int {
	fs := flag.NewFlagSet("check", flag.ContinueOnError)
	fs.SetOutput(a.Stderr)
	db := fs.String("db", defaultDB, "path to data file")
	month := fs.String("month", a.Now().Format("2006-01"), "calendar month in YYYY-MM format")
	warnPct := fs.Int("warn-pct", 80, "warning threshold percentage (0-100)")
	asJSON := fs.Bool("json", false, "output as JSON")

	if err := fs.Parse(args); err != nil {
		if errors.Is(err, flag.ErrHelp) {
			return ExitOK
		}
		return ExitError
	}

	st := store.New(*db)
	data, err := st.Load()
	if err != nil {
		fmt.Fprintf(a.Stderr, "error: %v\n", err)
		return ExitError
	}

	summary, err := report.BuildMonthSummary(data, *month, *warnPct)
	if err != nil {
		fmt.Fprintf(a.Stderr, "error: %v\n", err)
		return ExitError
	}

	if *asJSON {
		if err := report.RenderJSON(a.Stdout, summary); err != nil {
			fmt.Fprintf(a.Stderr, "error: %v\n", err)
			return ExitError
		}
	} else {
		if err := report.RenderCheck(a.Stdout, summary); err != nil {
			fmt.Fprintf(a.Stderr, "error: %v\n", err)
			return ExitError
		}
	}

	if summary.AlertCount > 0 {
		return ExitAlert
	}
	return ExitOK
}
