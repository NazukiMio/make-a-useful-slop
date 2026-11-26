package main

import (
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"os"

	"pettycash/internal/store"
)

func main() {
	if err := run(os.Args[1:], os.Stdout); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

func run(args []string, stdout io.Writer) error {
	if len(args) < 1 {
		return errors.New("expected subcommand: dept-set, submit, approve, reject, summary")
	}

	subcmd := args[0]
	rest := args[1:]

	switch subcmd {
	case "dept-set":
		fs := flag.NewFlagSet("dept-set", flag.ContinueOnError)
		fs.SetOutput(io.Discard)
		dataDir := fs.String("data-dir", "./data", "data directory")
		dept := fs.String("dept", "", "department name")
		limit := fs.Int64("monthly-limit", 0, "monthly limit in cents")
		if err := fs.Parse(rest); err != nil {
			return err
		}
		st, err := store.New(*dataDir)
		if err != nil {
			return err
		}
		return st.DeptSet(*dept, *limit)

	case "submit":
		fs := flag.NewFlagSet("submit", flag.ContinueOnError)
		fs.SetOutput(io.Discard)
		dataDir := fs.String("data-dir", "./data", "data directory")
		dept := fs.String("dept", "", "department name")
		user := fs.String("user", "", "requester username")
		amount := fs.Int64("amount", 0, "amount in cents")
		month := fs.String("month", "", "month in YYYY-MM")
		note := fs.String("note", "", "note")
		if err := fs.Parse(rest); err != nil {
			return err
		}
		st, err := store.New(*dataDir)
		if err != nil {
			return err
		}
		id, err := st.Submit(*dept, *user, *amount, *month, *note)
		if err != nil {
			return err
		}
		return json.NewEncoder(stdout).Encode(map[string]string{"id": id})

	case "approve":
		fs := flag.NewFlagSet("approve", flag.ContinueOnError)
		fs.SetOutput(io.Discard)
		dataDir := fs.String("data-dir", "./data", "data directory")
		id := fs.String("id", "", "submission id")
		approver := fs.String("approver", "", "approver username")
		if err := fs.Parse(rest); err != nil {
			return err
		}
		st, err := store.New(*dataDir)
		if err != nil {
			return err
		}
		return st.Approve(*id, *approver)

	case "reject":
		fs := flag.NewFlagSet("reject", flag.ContinueOnError)
		fs.SetOutput(io.Discard)
		dataDir := fs.String("data-dir", "./data", "data directory")
		id := fs.String("id", "", "submission id")
		approver := fs.String("approver", "", "approver username")
		if err := fs.Parse(rest); err != nil {
			return err
		}
		st, err := store.New(*dataDir)
		if err != nil {
			return err
		}
		return st.Reject(*id, *approver)

	case "void":
		fs := flag.NewFlagSet("void", flag.ContinueOnError)
		fs.SetOutput(io.Discard)
		dataDir := fs.String("data-dir", "./data", "data directory")
		id := fs.String("id", "", "submission id")
		approver := fs.String("approver", "", "approver username")
		reason := fs.String("reason", "", "void reason")
		if err := fs.Parse(rest); err != nil {
			return err
		}
		st, err := store.New(*dataDir)
		if err != nil {
			return err
		}
		return st.Void(*id, *approver, *reason)

	case "summary":
		fs := flag.NewFlagSet("summary", flag.ContinueOnError)
		fs.SetOutput(io.Discard)
		dataDir := fs.String("data-dir", "./data", "data directory")
		dept := fs.String("dept", "", "department name")
		month := fs.String("month", "", "month in YYYY-MM")
		if err := fs.Parse(rest); err != nil {
			return err
		}
		st, err := store.New(*dataDir)
		if err != nil {
			return err
		}
		sum, err := st.Summary(*dept, *month)
		if err != nil {
			return err
		}
		return json.NewEncoder(stdout).Encode(sum)

	default:
		return fmt.Errorf("unknown subcommand: %s", subcmd)
	}
}
