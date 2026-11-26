package cli

import (
	"errors"
	"flag"
	"fmt"
	"io"
	"strings"

	"spendwatch/internal/domain"
	"spendwatch/internal/store"
)

const defaultDataPath = "spendwatch.json"

func Run(args []string, stdout, stderr io.Writer) int {
	if len(args) == 0 {
		printUsage(stderr)
		return 2
	}

	switch args[0] {
	case "budget":
		return runBudget(args[1:], stdout, stderr)
	case "add":
		return runAdd(args[1:], stdout, stderr)
	case "status":
		return runStatus(args[1:], stdout, stderr)
	case "-h", "--help", "help":
		printUsage(stdout)
		return 0
	default:
		_, _ = fmt.Fprintf(stderr, "ERROR: unknown subcommand %q\n", args[0])
		printUsage(stderr)
		return 2
	}
}

func printUsage(w io.Writer) {
	_, _ = fmt.Fprintln(w, "Usage:")
	_, _ = fmt.Fprintln(w, "  spendwatch budget --member <name> --month <YYYY-MM> --limit <amount> [--data <path>]")
	_, _ = fmt.Fprintln(w, "  spendwatch add    --member <name> --month <YYYY-MM> --amount <amount> [--note <text>] [--data <path>]")
	_, _ = fmt.Fprintln(w, "  spendwatch status [--member <name>] [--month <YYYY-MM>] [--alerts-only] [--data <path>]")
}

func runBudget(args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("budget", flag.ContinueOnError)
	fs.SetOutput(stderr)

	member := fs.String("member", "", "member name")
	month := fs.String("month", "", "calendar month YYYY-MM")
	limitRaw := fs.String("limit", "", "monthly budget limit (> 0)")
	dataPath := fs.String("data", defaultDataPath, "data file path")

	if err := fs.Parse(args); err != nil {
		if errors.Is(err, flag.ErrHelp) {
			return 0
		}
		return 2
	}
	if fs.NArg() > 0 {
		_, _ = fmt.Fprintf(stderr, "ERROR: unexpected arguments: %s\n", strings.Join(fs.Args(), " "))
		return 2
	}

	limitCents, err := domain.ParsePositiveCents(*limitRaw)
	if err != nil {
		_, _ = fmt.Fprintf(stderr, "ERROR: invalid --limit: %v\n", err)
		return 1
	}

	ledger, err := store.Load(*dataPath)
	if err != nil {
		_, _ = fmt.Fprintf(stderr, "ERROR: %v\n", err)
		return 1
	}

	summary, err := ledger.SetBudget(*member, *month, limitCents)
	if err != nil {
		_, _ = fmt.Fprintf(stderr, "ERROR: %v\n", err)
		return 1
	}

	if err := store.Save(*dataPath, ledger); err != nil {
		_, _ = fmt.Fprintf(stderr, "ERROR: %v\n", err)
		return 1
	}

	_, _ = fmt.Fprintf(stdout, "OK: budget %s %s 额度=%s\n", summary.Member, summary.Month, domain.FormatCents(summary.LimitCents))
	if summary.Exceeded {
		_, _ = fmt.Fprintln(stdout, domain.FormatAlert(summary))
	}
	return 0
}

func runAdd(args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("add", flag.ContinueOnError)
	fs.SetOutput(stderr)

	member := fs.String("member", "", "member name")
	month := fs.String("month", "", "calendar month YYYY-MM")
	amountRaw := fs.String("amount", "", "expense amount (> 0)")
	note := fs.String("note", "", "optional expense note")
	dataPath := fs.String("data", defaultDataPath, "data file path")

	if err := fs.Parse(args); err != nil {
		if errors.Is(err, flag.ErrHelp) {
			return 0
		}
		return 2
	}
	if fs.NArg() > 0 {
		_, _ = fmt.Fprintf(stderr, "ERROR: unexpected arguments: %s\n", strings.Join(fs.Args(), " "))
		return 2
	}

	amountCents, err := domain.ParsePositiveCents(*amountRaw)
	if err != nil {
		_, _ = fmt.Fprintf(stderr, "ERROR: invalid --amount: %v\n", err)
		return 1
	}

	ledger, err := store.Load(*dataPath)
	if err != nil {
		_, _ = fmt.Fprintf(stderr, "ERROR: %v\n", err)
		return 1
	}

	summary, err := ledger.AddExpense(*member, *month, amountCents, *note)
	if err != nil {
		_, _ = fmt.Fprintf(stderr, "ERROR: %v\n", err)
		return 1
	}

	if err := store.Save(*dataPath, ledger); err != nil {
		_, _ = fmt.Fprintf(stderr, "ERROR: %v\n", err)
		return 1
	}

	_, _ = fmt.Fprintf(stdout, "OK: add %s %s 金额=%s 累计=%s\n", summary.Member, summary.Month, domain.FormatCents(amountCents), domain.FormatCents(summary.SpentCents))
	if summary.Exceeded {
		_, _ = fmt.Fprintln(stdout, domain.FormatAlert(summary))
	}
	return 0
}

func runStatus(args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("status", flag.ContinueOnError)
	fs.SetOutput(stderr)

	member := fs.String("member", "", "filter by member name")
	month := fs.String("month", "", "filter by calendar month YYYY-MM")
	alertsOnly := fs.Bool("alerts-only", false, "show overspent alerts only")
	dataPath := fs.String("data", defaultDataPath, "data file path")

	if err := fs.Parse(args); err != nil {
		if errors.Is(err, flag.ErrHelp) {
			return 0
		}
		return 2
	}
	if fs.NArg() > 0 {
		_, _ = fmt.Fprintf(stderr, "ERROR: unexpected arguments: %s\n", strings.Join(fs.Args(), " "))
		return 2
	}

	filterMember := strings.TrimSpace(*member)
	filterMonth := strings.TrimSpace(*month)
	if filterMonth != "" {
		parsed, err := domain.ParseMonth(filterMonth)
		if err != nil {
			_, _ = fmt.Fprintf(stderr, "ERROR: invalid --month: %v\n", err)
			return 1
		}
		filterMonth = parsed
	}

	ledger, err := store.Load(*dataPath)
	if err != nil {
		_, _ = fmt.Fprintf(stderr, "ERROR: %v\n", err)
		return 1
	}

	summaries := ledger.Summaries(filterMember, filterMonth, *alertsOnly)
	if len(summaries) == 0 {
		if *alertsOnly {
			_, _ = fmt.Fprintln(stdout, "No alerts.")
		} else {
			_, _ = fmt.Fprintln(stdout, "No records.")
		}
		return 0
	}

	for _, s := range summaries {
		if s.Exceeded {
			_, _ = fmt.Fprintln(stdout, domain.FormatAlert(s))
			continue
		}
		if s.HasBudget {
			_, _ = fmt.Fprintf(stdout, "OK: %s %s 额度=%s 累计=%s\n", s.Member, s.Month, domain.FormatCents(s.LimitCents), domain.FormatCents(s.SpentCents))
		} else {
			_, _ = fmt.Fprintf(stdout, "OK: %s %s 额度=未设置 累计=%s\n", s.Member, s.Month, domain.FormatCents(s.SpentCents))
		}
	}
	return 0
}
