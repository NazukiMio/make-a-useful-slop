package cli

import (
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"

	"pettycash/internal/domain"
	"pettycash/internal/store"
)

func Run(args []string, stdout, stderr io.Writer) int {
	if len(args) < 1 {
		writeErr(stderr, "missing subcommand")
		return 1
	}

	var err error
	switch args[0] {
	case "dept-set":
		err = runDeptSet(args[1:])
	case "submit":
		err = runSubmit(args[1:], stdout)
	case "approve":
		err = runApprove(args[1:])
	case "reject":
		err = runReject(args[1:])
	case "void":
		err = runVoid(args[1:])
	case "summary":
		err = runSummary(args[1:], stdout)
	default:
		writeErr(stderr, "unknown subcommand")
		return 1
	}

	if err != nil {
		writeErr(stderr, sanitizeError(err))
		return 1
	}
	return 0
}

func newFlagSet(name string) *flag.FlagSet {
	fs := flag.NewFlagSet(name, flag.ContinueOnError)
	fs.SetOutput(io.Discard)
	return fs
}

func parseFlags(fs *flag.FlagSet, args []string) error {
	if err := fs.Parse(args); err != nil {
		return errInvalidArgs
	}
	if fs.NArg() != 0 {
		return errInvalidArgs
	}
	return nil
}

var errInvalidArgs = errors.New("invalid arguments")

func runDeptSet(args []string) error {
	fs := newFlagSet("dept-set")
	dataDir := fs.String("data-dir", "", "")
	dept := fs.String("dept", "", "")
	limit := fs.Int64("monthly-limit", 0, "")
	if err := parseFlags(fs, args); err != nil {
		return err
	}
	return store.WithLock(*dataDir, true, func(l *domain.Ledger) error {
		return l.SetDepartment(*dept, *limit)
	})
}

func runSubmit(args []string, stdout io.Writer) error {
	fs := newFlagSet("submit")
	dataDir := fs.String("data-dir", "", "")
	dept := fs.String("dept", "", "")
	user := fs.String("user", "", "")
	amount := fs.Int64("amount", 0, "")
	month := fs.String("month", "", "")
	note := fs.String("note", "", "")
	if err := parseFlags(fs, args); err != nil {
		return err
	}
	var id string
	err := store.WithLock(*dataDir, true, func(l *domain.Ledger) error {
		var serr error
		id, serr = l.Submit(*dept, *user, *amount, *month, *note)
		return serr
	})
	if err != nil {
		return err
	}
	return writeJSON(stdout, map[string]string{"id": id})
}

func runApprove(args []string) error {
	fs := newFlagSet("approve")
	dataDir := fs.String("data-dir", "", "")
	id := fs.String("id", "", "")
	approver := fs.String("approver", "", "")
	if err := parseFlags(fs, args); err != nil {
		return err
	}
	return store.WithLock(*dataDir, true, func(l *domain.Ledger) error {
		return l.Approve(*id, *approver)
	})
}

func runReject(args []string) error {
	fs := newFlagSet("reject")
	dataDir := fs.String("data-dir", "", "")
	id := fs.String("id", "", "")
	approver := fs.String("approver", "", "")
	if err := parseFlags(fs, args); err != nil {
		return err
	}
	return store.WithLock(*dataDir, true, func(l *domain.Ledger) error {
		return l.Reject(*id, *approver)
	})
}

func runVoid(args []string) error {
	fs := newFlagSet("void")
	dataDir := fs.String("data-dir", "", "")
	id := fs.String("id", "", "")
	approver := fs.String("approver", "", "")
	reason := fs.String("reason", "", "")
	if err := parseFlags(fs, args); err != nil {
		return err
	}
	return store.WithLock(*dataDir, true, func(l *domain.Ledger) error {
		return l.Void(*id, *approver, *reason)
	})
}

func runSummary(args []string, stdout io.Writer) error {
	fs := newFlagSet("summary")
	dataDir := fs.String("data-dir", "", "")
	dept := fs.String("dept", "", "")
	month := fs.String("month", "", "")
	if err := parseFlags(fs, args); err != nil {
		return err
	}
	var sum domain.Summary
	err := store.WithLock(*dataDir, false, func(l *domain.Ledger) error {
		var serr error
		sum, serr = l.Summary(*dept, *month)
		return serr
	})
	if err != nil {
		return err
	}
	return writeJSON(stdout, sum)
}

func writeJSON(w io.Writer, v any) error {
	enc := json.NewEncoder(w)
	if err := enc.Encode(v); err != nil {
		return store.ErrStoreIO
	}
	return nil
}

func writeErr(w io.Writer, msg string) {
	_, _ = fmt.Fprintln(w, "error:", msg)
}

func sanitizeError(err error) string {
	switch {
	case errors.Is(err, errInvalidArgs):
		return errInvalidArgs.Error()
	case errors.Is(err, domain.ErrInvalidDepartment):
		return domain.ErrInvalidDepartment.Error()
	case errors.Is(err, domain.ErrInvalidUser):
		return domain.ErrInvalidUser.Error()
	case errors.Is(err, domain.ErrInvalidApprover):
		return domain.ErrInvalidApprover.Error()
	case errors.Is(err, domain.ErrInvalidRequestID):
		return domain.ErrInvalidRequestID.Error()
	case errors.Is(err, domain.ErrInvalidReason):
		return domain.ErrInvalidReason.Error()
	case errors.Is(err, domain.ErrInvalidMonth):
		return domain.ErrInvalidMonth.Error()
	case errors.Is(err, domain.ErrInvalidAmount):
		return domain.ErrInvalidAmount.Error()
	case errors.Is(err, domain.ErrInvalidLimit):
		return domain.ErrInvalidLimit.Error()
	case errors.Is(err, domain.ErrDeptNotFound):
		return domain.ErrDeptNotFound.Error()
	case errors.Is(err, domain.ErrRequestNotFound):
		return domain.ErrRequestNotFound.Error()
	case errors.Is(err, domain.ErrNotPending):
		return domain.ErrNotPending.Error()
	case errors.Is(err, domain.ErrNotApproved):
		return domain.ErrNotApproved.Error()
	case errors.Is(err, domain.ErrSelfApproval):
		return domain.ErrSelfApproval.Error()
	case errors.Is(err, domain.ErrSelfVoid):
		return domain.ErrSelfVoid.Error()
	case errors.Is(err, domain.ErrBudgetExceeded):
		return domain.ErrBudgetExceeded.Error()
	case errors.Is(err, domain.ErrAmountOverflow):
		return domain.ErrAmountOverflow.Error()
	case errors.Is(err, store.ErrInvalidDataDir):
		return store.ErrInvalidDataDir.Error()
	case errors.Is(err, store.ErrLockFailed):
		return store.ErrLockFailed.Error()
	case errors.Is(err, store.ErrCorruptLedger):
		return store.ErrCorruptLedger.Error()
	case errors.Is(err, store.ErrStoreIO):
		return store.ErrStoreIO.Error()
	default:
		return "operation failed"
	}
}
