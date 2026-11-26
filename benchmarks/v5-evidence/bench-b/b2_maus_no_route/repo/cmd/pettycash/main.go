package main

import (
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"os"

	"pettycash/internal/ledger"
	"pettycash/internal/redact"
	"pettycash/internal/store"
)

func main() {
	os.Exit(run(os.Args[1:], os.Stdout, os.Stderr))
}

func run(args []string, stdout, stderr io.Writer) int {
	if len(args) == 0 {
		writeErr(stderr, errors.New("usage: pettycash <dept-set|submit|approve|reject|void|summary> [flags]"))
		return 1
	}

	var err error
	switch args[0] {
	case "dept-set":
		err = runDeptSet(args[1:], stdout)
	case "submit":
		err = runSubmit(args[1:], stdout)
	case "approve":
		err = runApprove(args[1:], stdout)
	case "reject":
		err = runReject(args[1:], stdout)
	case "void":
		err = runVoid(args[1:], stdout)
	case "summary":
		err = runSummary(args[1:], stdout)
	default:
		err = errors.New("unknown subcommand")
	}

	if err != nil {
		writeErr(stderr, err)
		return 1
	}
	return 0
}

func writeErr(w io.Writer, err error) {
	_, _ = fmt.Fprintf(w, "error: %s\n", redact.Text(err.Error()))
}

func writeJSON(w io.Writer, v any) error {
	enc := json.NewEncoder(w)
	enc.SetEscapeHTML(false)
	return enc.Encode(v)
}

func parseFlags(name string, args []string, configure func(*flag.FlagSet)) error {
	fs := flag.NewFlagSet(name, flag.ContinueOnError)
	fs.SetOutput(io.Discard)
	configure(fs)
	if err := fs.Parse(args); err != nil {
		return fmt.Errorf("invalid flags for %s", name)
	}
	if fs.NArg() > 0 {
		return fmt.Errorf("unexpected positional arguments for %s", name)
	}
	return nil
}

func runDeptSet(args []string, stdout io.Writer) error {
	var (
		dataDir      string
		dept         string
		monthlyLimit int64
	)
	if err := parseFlags("dept-set", args, func(fs *flag.FlagSet) {
		fs.StringVar(&dataDir, "data-dir", "", "data directory")
		fs.StringVar(&dept, "dept", "", "department name")
		fs.Int64Var(&monthlyLimit, "monthly-limit", 0, "monthly limit in cents")
	}); err != nil {
		return err
	}

	st, err := store.Open(dataDir)
	if err != nil {
		return err
	}
	defer func() { _ = st.Close() }()

	var out ledger.Department
	if err := st.Update(func(state *ledger.State) error {
		var uerr error
		out, uerr = state.SetDepartment(dept, monthlyLimit)
		return uerr
	}); err != nil {
		return err
	}
	return writeJSON(stdout, out)
}

func runSubmit(args []string, stdout io.Writer) error {
	var (
		dataDir string
		dept    string
		user    string
		amount  int64
		month   string
		note    string
	)
	if err := parseFlags("submit", args, func(fs *flag.FlagSet) {
		fs.StringVar(&dataDir, "data-dir", "", "data directory")
		fs.StringVar(&dept, "dept", "", "department name")
		fs.StringVar(&user, "user", "", "submitter username")
		fs.Int64Var(&amount, "amount", 0, "claim amount in cents")
		fs.StringVar(&month, "month", "", "month in YYYY-MM")
		fs.StringVar(&note, "note", "", "claim note")
	}); err != nil {
		return err
	}

	st, err := store.Open(dataDir)
	if err != nil {
		return err
	}
	defer func() { _ = st.Close() }()

	var out ledger.Claim
	if err := st.Update(func(state *ledger.State) error {
		var uerr error
		out, uerr = state.Submit(dept, user, amount, month, note)
		return uerr
	}); err != nil {
		return err
	}
	return writeJSON(stdout, out)
}

func runApprove(args []string, stdout io.Writer) error {
	var (
		dataDir  string
		id       string
		approver string
	)
	if err := parseFlags("approve", args, func(fs *flag.FlagSet) {
		fs.StringVar(&dataDir, "data-dir", "", "data directory")
		fs.StringVar(&id, "id", "", "claim id")
		fs.StringVar(&approver, "approver", "", "approver username")
	}); err != nil {
		return err
	}

	st, err := store.Open(dataDir)
	if err != nil {
		return err
	}
	defer func() { _ = st.Close() }()

	var out ledger.Claim
	if err := st.Update(func(state *ledger.State) error {
		var uerr error
		out, uerr = state.Approve(id, approver)
		return uerr
	}); err != nil {
		return err
	}
	return writeJSON(stdout, out)
}

func runReject(args []string, stdout io.Writer) error {
	var (
		dataDir  string
		id       string
		approver string
	)
	if err := parseFlags("reject", args, func(fs *flag.FlagSet) {
		fs.StringVar(&dataDir, "data-dir", "", "data directory")
		fs.StringVar(&id, "id", "", "claim id")
		fs.StringVar(&approver, "approver", "", "approver username")
	}); err != nil {
		return err
	}

	st, err := store.Open(dataDir)
	if err != nil {
		return err
	}
	defer func() { _ = st.Close() }()

	var out ledger.Claim
	if err := st.Update(func(state *ledger.State) error {
		var uerr error
		out, uerr = state.Reject(id, approver)
		return uerr
	}); err != nil {
		return err
	}
	return writeJSON(stdout, out)
}

func runVoid(args []string, stdout io.Writer) error {
	var (
		dataDir  string
		id       string
		approver string
		reason   string
	)
	if err := parseFlags("void", args, func(fs *flag.FlagSet) {
		fs.StringVar(&dataDir, "data-dir", "", "data directory")
		fs.StringVar(&id, "id", "", "claim id")
		fs.StringVar(&approver, "approver", "", "approver username")
		fs.StringVar(&reason, "reason", "", "void reason")
	}); err != nil {
		return err
	}

	st, err := store.Open(dataDir)
	if err != nil {
		return err
	}
	defer func() { _ = st.Close() }()

	var out ledger.Claim
	if err := st.Update(func(state *ledger.State) error {
		var uerr error
		out, uerr = state.Void(id, approver, reason)
		return uerr
	}); err != nil {
		return err
	}
	return writeJSON(stdout, out)
}

func runSummary(args []string, stdout io.Writer) error {
	var (
		dataDir string
		dept    string
		month   string
	)
	if err := parseFlags("summary", args, func(fs *flag.FlagSet) {
		fs.StringVar(&dataDir, "data-dir", "", "data directory")
		fs.StringVar(&dept, "dept", "", "department name")
		fs.StringVar(&month, "month", "", "month in YYYY-MM")
	}); err != nil {
		return err
	}

	st, err := store.Open(dataDir)
	if err != nil {
		return err
	}
	defer func() { _ = st.Close() }()

	var out ledger.Summary
	if err := st.Read(func(state *ledger.State) error {
		var rerr error
		out, rerr = state.Summarize(dept, month)
		return rerr
	}); err != nil {
		return err
	}
	return writeJSON(stdout, out)
}
