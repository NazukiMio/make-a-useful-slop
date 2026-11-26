package cli

import (
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"

	"pettycash/internal/ledger"
	"pettycash/internal/redact"
	"pettycash/internal/store"
)

func Run(args []string, stdout, stderr io.Writer) int {
	if err := execute(args, stdout); err != nil {
		_, _ = fmt.Fprintln(stderr, redact.Text(err.Error()))
		return 1
	}
	return 0
}

func execute(args []string, stdout io.Writer) error {
	if len(args) == 0 {
		return errors.New("usage: pettycash <dept-set|submit|approve|reject|void|summary> [flags]")
	}
	switch args[0] {
	case "dept-set":
		return runDeptSet(args[1:], stdout)
	case "submit":
		return runSubmit(args[1:], stdout)
	case "approve":
		return runApprove(args[1:], stdout)
	case "reject":
		return runReject(args[1:], stdout)
	case "void":
		return runVoid(args[1:], stdout)
	case "summary":
		return runSummary(args[1:], stdout)
	default:
		return errors.New("unknown subcommand")
	}
}

func parseFlags(fs *flag.FlagSet, args []string) error {
	fs.SetOutput(io.Discard)
	if err := fs.Parse(args); err != nil {
		return fmt.Errorf("invalid flags for %s", fs.Name())
	}
	if fs.NArg() > 0 {
		return errors.New("unexpected positional arguments")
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
	var dataDir, dept string
	var monthlyLimit int64
	fs.StringVar(&dataDir, "data-dir", "", "data directory")
	fs.StringVar(&dept, "dept", "", "department name")
	fs.Int64Var(&monthlyLimit, "monthly-limit", 0, "monthly limit in cents")
	if err := parseFlags(fs, args); err != nil {
		return err
	}
	st, err := store.New(dataDir)
	if err != nil {
		return err
	}
	var out ledger.Department
	if err := st.Update(func(state *ledger.State) error {
		var setErr error
		out, setErr = state.SetDepartment(dept, monthlyLimit)
		return setErr
	}); err != nil {
		return err
	}
	return writeJSON(stdout, out)
}

func runSubmit(args []string, stdout io.Writer) error {
	fs := flag.NewFlagSet("submit", flag.ContinueOnError)
	var dataDir, dept, user, month, note string
	var amount int64
	fs.StringVar(&dataDir, "data-dir", "", "data directory")
	fs.StringVar(&dept, "dept", "", "department name")
	fs.StringVar(&user, "user", "", "submitter username")
	fs.Int64Var(&amount, "amount", 0, "claim amount in cents")
	fs.StringVar(&month, "month", "", "month in YYYY-MM format")
	fs.StringVar(&note, "note", "", "claim note")
	if err := parseFlags(fs, args); err != nil {
		return err
	}
	st, err := store.New(dataDir)
	if err != nil {
		return err
	}
	var out ledger.Claim
	if err := st.Update(func(state *ledger.State) error {
		var subErr error
		out, subErr = state.SubmitClaim(dept, user, amount, month, note)
		return subErr
	}); err != nil {
		return err
	}
	return writeJSON(stdout, out)
}

func runApprove(args []string, stdout io.Writer) error {
	fs := flag.NewFlagSet("approve", flag.ContinueOnError)
	var dataDir, id, approver string
	fs.StringVar(&dataDir, "data-dir", "", "data directory")
	fs.StringVar(&id, "id", "", "claim id")
	fs.StringVar(&approver, "approver", "", "approver username")
	if err := parseFlags(fs, args); err != nil {
		return err
	}
	st, err := store.New(dataDir)
	if err != nil {
		return err
	}
	var out ledger.Claim
	if err := st.Update(func(state *ledger.State) error {
		var appErr error
		out, appErr = state.ApproveClaim(id, approver)
		return appErr
	}); err != nil {
		return err
	}
	return writeJSON(stdout, out)
}

func runReject(args []string, stdout io.Writer) error {
	fs := flag.NewFlagSet("reject", flag.ContinueOnError)
	var dataDir, id, approver, reason string
	fs.StringVar(&dataDir, "data-dir", "", "data directory")
	fs.StringVar(&id, "id", "", "claim id")
	fs.StringVar(&approver, "approver", "", "approver username")
	fs.StringVar(&reason, "reason", "", "optional rejection reason")
	if err := parseFlags(fs, args); err != nil {
		return err
	}
	st, err := store.New(dataDir)
	if err != nil {
		return err
	}
	var out ledger.Claim
	if err := st.Update(func(state *ledger.State) error {
		var rejErr error
		out, rejErr = state.RejectClaim(id, approver, reason)
		return rejErr
	}); err != nil {
		return err
	}
	return writeJSON(stdout, out)
}

func runVoid(args []string, stdout io.Writer) error {
	fs := flag.NewFlagSet("void", flag.ContinueOnError)
	var dataDir, id, approver, reason string
	fs.StringVar(&dataDir, "data-dir", "", "data directory")
	fs.StringVar(&id, "id", "", "claim id")
	fs.StringVar(&approver, "approver", "", "approver username")
	fs.StringVar(&reason, "reason", "", "void reason")
	if err := parseFlags(fs, args); err != nil {
		return err
	}
	st, err := store.New(dataDir)
	if err != nil {
		return err
	}
	var out ledger.Claim
	if err := st.Update(func(state *ledger.State) error {
		var voidErr error
		out, voidErr = state.VoidClaim(id, approver, reason)
		return voidErr
	}); err != nil {
		return err
	}
	return writeJSON(stdout, out)
}

func runSummary(args []string, stdout io.Writer) error {
	fs := flag.NewFlagSet("summary", flag.ContinueOnError)
	var dataDir, dept, month string
	fs.StringVar(&dataDir, "data-dir", "", "data directory")
	fs.StringVar(&dept, "dept", "", "department name")
	fs.StringVar(&month, "month", "", "month in YYYY-MM format")
	if err := parseFlags(fs, args); err != nil {
		return err
	}
	st, err := store.New(dataDir)
	if err != nil {
		return err
	}
	var out ledger.Summary
	if err := st.Read(func(state *ledger.State) error {
		var sumErr error
		out, sumErr = state.MonthlySummary(dept, month)
		return sumErr
	}); err != nil {
		return err
	}
	return writeJSON(stdout, out)
}
