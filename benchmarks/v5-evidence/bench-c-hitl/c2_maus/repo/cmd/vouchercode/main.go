package main

import (
	"errors"
	"flag"
	"fmt"
	"io"
	"os"

	"vouchercode/internal/auth"
	"vouchercode/internal/ledger"
	"vouchercode/internal/money"
)

const defaultStorePath = "./vouchercode.json"

func main() {
	os.Exit(run(os.Args[1:], os.LookupEnv, os.Stdout, os.Stderr))
}

func run(args []string, lookupEnv func(string) (string, bool), stdout, stderr io.Writer) int {
	if len(args) == 0 || args[0] == "-h" || args[0] == "--help" || args[0] == "help" {
		printUsage(stdout)
		return 0
	}

	var err error
	switch args[0] {
	case "issue":
		err = runIssue(args[1:], lookupEnv, stdout, stderr)
	case "redeem":
		err = runRedeem(args[1:], stdout, stderr)
	case "balance":
		err = runBalance(args[1:], stdout, stderr)
	default:
		printUsage(stderr)
		err = errors.New("unknown subcommand")
	}

	if err != nil {
		if !errors.Is(err, flag.ErrHelp) {
			_, _ = fmt.Fprintf(stderr, "error: %v\n", err)
			return 1
		}
		return 0
	}
	return 0
}

func runIssue(args []string, lookupEnv func(string) (string, bool), stdout, stderr io.Writer) error {
	fs := flag.NewFlagSet("issue", flag.ContinueOnError)
	fs.SetOutput(stderr)
	storePath := fs.String("store", defaultStorePath, "path to ledger JSON file")
	tokenEnv := fs.String("token-env", auth.EnvCallerAdmin, "environment variable holding caller admin token")
	code := fs.String("code", "", "voucher code")
	amount := fs.String("amount", "", "voucher amount in yuan (up to 2 decimal places)")
	if err := fs.Parse(args); err != nil {
		return err
	}
	if fs.NArg() > 0 {
		return errors.New("unexpected positional arguments")
	}

	if err := auth.VerifyAdminFromEnvVar(*tokenEnv, lookupEnv); err != nil {
		return err
	}

	cents, err := money.ParseYuanToCents(*amount)
	if err != nil {
		return err
	}

	st, err := ledger.NewStore(*storePath)
	if err != nil {
		return err
	}
	v, err := st.Issue(*code, cents)
	if err != nil {
		return err
	}
	_, err = fmt.Fprintf(stdout, "ISSUED code=%s amount=%s\n", v.Code, money.FormatCents(v.AmountCents))
	return err
}

func runRedeem(args []string, stdout, stderr io.Writer) error {
	fs := flag.NewFlagSet("redeem", flag.ContinueOnError)
	fs.SetOutput(stderr)
	storePath := fs.String("store", defaultStorePath, "path to ledger JSON file")
	user := fs.String("user", "", "user identifier")
	code := fs.String("code", "", "voucher code")
	if err := fs.Parse(args); err != nil {
		return err
	}
	if fs.NArg() > 0 {
		return errors.New("unexpected positional arguments")
	}

	st, err := ledger.NewStore(*storePath)
	if err != nil {
		return err
	}
	bal, err := st.Redeem(*user, *code)
	if err != nil {
		return err
	}
	_, err = fmt.Fprintf(stdout, "REDEEMED code=%s user=%s balance=%s\n", *code, *user, money.FormatCents(bal))
	return err
}

func runBalance(args []string, stdout, stderr io.Writer) error {
	fs := flag.NewFlagSet("balance", flag.ContinueOnError)
	fs.SetOutput(stderr)
	storePath := fs.String("store", defaultStorePath, "path to ledger JSON file")
	user := fs.String("user", "", "user identifier")
	if err := fs.Parse(args); err != nil {
		return err
	}
	if fs.NArg() > 0 {
		return errors.New("unexpected positional arguments")
	}

	st, err := ledger.NewStore(*storePath)
	if err != nil {
		return err
	}
	bal, err := st.Balance(*user)
	if err != nil {
		return err
	}
	_, err = fmt.Fprintf(stdout, "BALANCE user=%s balance=%s\n", *user, money.FormatCents(bal))
	return err
}

func printUsage(w io.Writer) {
	_, _ = fmt.Fprintln(w, "Usage: vouchercode <issue|redeem|balance> [flags]")
	_, _ = fmt.Fprintln(w, "")
	_, _ = fmt.Fprintln(w, "Subcommands:")
	_, _ = fmt.Fprintln(w, "  issue    Issue a new voucher (requires VOUCHERCODE_ADMIN_TOKEN and VOUCHERCODE_CALLER_TOKEN)")
	_, _ = fmt.Fprintln(w, "  redeem   Redeem a voucher code into a user's balance")
	_, _ = fmt.Fprintln(w, "  balance  Show a user's current balance in yuan")
}
