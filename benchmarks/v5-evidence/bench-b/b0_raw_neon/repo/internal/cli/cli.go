package cli

import (
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"

	"pettycash/internal/ledger"
	"pettycash/internal/redact"
)

const defaultDataDir = "./data"

// Run executes the pettycash CLI and returns the process exit code.
func Run(args []string, stdout, stderr io.Writer) int {
	if err := run(args, stdout); err != nil {
		_, _ = fmt.Fprintln(stderr, "error:", redact.Text(err.Error()))
		return 1
	}
	return 0
}

func run(args []string, stdout io.Writer) error {
	if len(args) == 0 {
		return errors.New("subcommand required: dept-set, submit, approve, reject, void, summary")
	}

	subcmd := args[0]
	subArgs := args[1:]

	switch subcmd {
	case "dept-set":
		return runDeptSet(subArgs, stdout)
	case "submit":
		return runSubmit(subArgs, stdout)
	case "approve":
		return runApprove(subArgs, stdout)
	case "reject":
		return runReject(subArgs, stdout)
	case "void":
		return runVoid(subArgs, stdout)
	case "summary":
		return runSummary(subArgs, stdout)
	default:
		return fmt.Errorf("unknown subcommand %q", subcmd)
	}
}

func parseFlags(fs *flag.FlagSet, args []string) error {
	fs.SetOutput(io.Discard)
	if err := fs.Parse(args); err != nil {
		return err
	}
	if fs.NArg() > 0 {
		return fmt.Errorf("unexpected positional arguments: %d", fs.NArg())
	}
	return nil
}

func writeJSON(w io.Writer, v any) error {
	enc := json.NewEncoder(w)
	enc.SetEscapeHTML(false)
	return enc.Encode(v)
}

func runDeptSet(args []string, stdout io.Writer) error {
	fs := flag.NewFlagSet("dept-set", flag.ContinueOnError)
	dataDir := fs.String("data-dir", defaultDataDir, "data directory")
	dept := fs.String("dept", "", "department name")
	monthlyLimit := fs.Int64("monthly-limit", 0, "monthly limit in cents")

	if err := parseFlags(fs, args); err != nil {
		return err
	}

	store, err := ledger.NewStore(*dataDir)
	if err != nil {
		return err
	}
	d, err := store.DeptSet(*dept, *monthlyLimit)
	if err != nil {
		return err
	}
	return writeJSON(stdout, map[string]any{
		"dept":          d.Name,
		"monthly_limit": d.MonthlyLimit,
	})
}

func runSubmit(args []string, stdout io.Writer) error {
	fs := flag.NewFlagSet("submit", flag.ContinueOnError)
	dataDir := fs.String("data-dir", defaultDataDir, "data directory")
	dept := fs.String("dept", "", "department name")
	user := fs.String("user", "", "requesting user")
	amount := fs.Int64("amount", 0, "amount in cents")
	month := fs.String("month", "", "budget month (YYYY-MM)")
	note := fs.String("note", "", "expense note")

	if err := parseFlags(fs, args); err != nil {
		return err
	}

	store, err := ledger.NewStore(*dataDir)
	if err != nil {
		return err
	}
	sub, err := store.Submit(*dept, *user, *amount, *month, *note)
	if err != nil {
		return err
	}
	return writeJSON(stdout, map[string]any{
		"id":     sub.ID,
		"dept":   sub.Dept,
		"month":  sub.Month,
		"amount": sub.Amount,
		"status": sub.Status,
	})
}

func runApprove(args []string, stdout io.Writer) error {
	fs := flag.NewFlagSet("approve", flag.ContinueOnError)
	dataDir := fs.String("data-dir", defaultDataDir, "data directory")
	id := fs.String("id", "", "submission id")
	approver := fs.String("approver", "", "approving user")

	if err := parseFlags(fs, args); err != nil {
		return err
	}

	store, err := ledger.NewStore(*dataDir)
	if err != nil {
		return err
	}
	sub, err := store.Approve(*id, *approver)
	if err != nil {
		return err
	}
	return writeJSON(stdout, map[string]any{
		"id":     sub.ID,
		"status": sub.Status,
	})
}

func runReject(args []string, stdout io.Writer) error {
	fs := flag.NewFlagSet("reject", flag.ContinueOnError)
	dataDir := fs.String("data-dir", defaultDataDir, "data directory")
	id := fs.String("id", "", "submission id")
	approver := fs.String("approver", "", "rejecting user")

	if err := parseFlags(fs, args); err != nil {
		return err
	}

	store, err := ledger.NewStore(*dataDir)
	if err != nil {
		return err
	}
	sub, err := store.Reject(*id, *approver)
	if err != nil {
		return err
	}
	return writeJSON(stdout, map[string]any{
		"id":     sub.ID,
		"status": sub.Status,
	})
}

func runVoid(args []string, stdout io.Writer) error {
	fs := flag.NewFlagSet("void", flag.ContinueOnError)
	dataDir := fs.String("data-dir", defaultDataDir, "data directory")
	id := fs.String("id", "", "submission id")
	approver := fs.String("approver", "", "voiding approver")
	reason := fs.String("reason", "", "reason for voiding")

	if err := parseFlags(fs, args); err != nil {
		return err
	}

	store, err := ledger.NewStore(*dataDir)
	if err != nil {
		return err
	}
	sub, err := store.Void(*id, *approver, *reason)
	if err != nil {
		return err
	}
	return writeJSON(stdout, map[string]any{
		"id":              sub.ID,
		"status":          sub.Status,
		"dept":            sub.Dept,
		"month":           sub.Month,
		"refunded_amount": sub.Amount,
	})
}

func runSummary(args []string, stdout io.Writer) error {
	fs := flag.NewFlagSet("summary", flag.ContinueOnError)
	dataDir := fs.String("data-dir", defaultDataDir, "data directory")
	dept := fs.String("dept", "", "department name")
	month := fs.String("month", "", "budget month (YYYY-MM)")

	if err := parseFlags(fs, args); err != nil {
		return err
	}

	store, err := ledger.NewStore(*dataDir)
	if err != nil {
		return err
	}
	sum, err := store.Summary(*dept, *month)
	if err != nil {
		return err
	}
	return writeJSON(stdout, sum)
}
