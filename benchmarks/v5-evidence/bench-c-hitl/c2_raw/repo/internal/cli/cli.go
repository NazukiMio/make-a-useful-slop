package cli

import (
	"errors"
	"flag"
	"fmt"
	"io"
	"strings"

	"vouchercode/internal/auth"
	"vouchercode/internal/money"
	"vouchercode/internal/store"
)

const defaultDataPath = "vouchercode.json"

// LookupEnv matches os.LookupEnv for dependency injection in tests.
type LookupEnv func(key string) (string, bool)

// Run executes the vouchercode CLI and returns an exit code.
func Run(args []string, lookupEnv LookupEnv, stdout, stderr io.Writer) int {
	if len(args) == 0 {
		printUsage(stdout)
		return 0
	}

	switch args[0] {
	case "-h", "--help", "help":
		printUsage(stdout)
		return 0
	case "issue":
		return runIssue(args[1:], lookupEnv, stdout, stderr)
	case "redeem":
		return runRedeem(args[1:], stdout, stderr)
	case "balance":
		return runBalance(args[1:], stdout, stderr)
	case "status":
		return runStatus(args[1:], stdout, stderr)
	default:
		fmt.Fprintf(stderr, "error: unknown command %q\n\n", args[0])
		printUsage(stderr)
		return 2
	}
}

func printUsage(w io.Writer) {
	fmt.Fprint(w, `vouchercode - voucher issuance and balance redemption CLI

Usage:
  vouchercode <command> [flags]

Commands:
  issue    Issue a new voucher (requires admin authentication via VOUCHERCODE_ADMIN_SECRET)
  redeem   Redeem a voucher in full into a user's balance
  balance  Query a user's balance and redemption history
  status   Query a voucher's status
  help     Show this help message

Run "vouchercode <command> --help" for command-specific flags.
`)
}

func runIssue(args []string, lookupEnv LookupEnv, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("issue", flag.ContinueOnError)
	fs.SetOutput(stderr)

	var (
		amountStr  string
		code       string
		note       string
		adminToken string
		dataPath   string
	)
	fs.StringVar(&amountStr, "amount", "", "Voucher amount in yuan (e.g. 19.90, stored internally in integer cents)")
	fs.StringVar(&code, "code", "", "Optional custom voucher code (auto-generated if omitted)")
	fs.StringVar(&note, "note", "", "Optional note for the voucher")
	fs.StringVar(&adminToken, "admin-token", "", "Admin token (or set VOUCHERCODE_ADMIN_TOKEN)")
	fs.StringVar(&dataPath, "data", defaultDataPath, "Path to local JSON data file")

	if err := fs.Parse(args); err != nil {
		if errors.Is(err, flag.ErrHelp) {
			return 0
		}
		return 2
	}

	expectedSecret, _ := lookupEnv(auth.EnvAdminSecret)
	if strings.TrimSpace(adminToken) == "" {
		if envToken, ok := lookupEnv(auth.EnvAdminToken); ok {
			adminToken = envToken
		}
	}
	if err := auth.VerifyAdmin(expectedSecret, adminToken); err != nil {
		fmt.Fprintf(stderr, "error: %v\n", err)
		return 1
	}

	cents, err := money.ParsePositiveYuan(amountStr)
	if err != nil {
		fmt.Fprintf(stderr, "error: invalid --amount: %v\n", err)
		return 2
	}

	st := store.New(dataPath)
	v, err := st.IssueVoucher(code, cents, note)
	if err != nil {
		fmt.Fprintf(stderr, "error: %v\n", err)
		return 1
	}

	fmt.Fprintf(stdout, "Issued voucher %s for %s yuan\n", v.Code, money.FormatYuan(v.AmountCents))
	return 0
}

func runRedeem(args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("redeem", flag.ContinueOnError)
	fs.SetOutput(stderr)

	var (
		code     string
		userID   string
		dataPath string
	)
	fs.StringVar(&code, "code", "", "Voucher code to redeem")
	fs.StringVar(&userID, "user", "", "User ID receiving the voucher balance")
	fs.StringVar(&dataPath, "data", defaultDataPath, "Path to local JSON data file")

	if err := fs.Parse(args); err != nil {
		if errors.Is(err, flag.ErrHelp) {
			return 0
		}
		return 2
	}

	st := store.New(dataPath)
	v, acc, err := st.RedeemVoucher(code, userID)
	if err != nil {
		fmt.Fprintf(stderr, "error: %v\n", err)
		return 1
	}

	fmt.Fprintf(
		stdout,
		"Redeemed voucher %s (%s yuan) for user %s; new balance: %s yuan\n",
		v.Code,
		money.FormatYuan(v.AmountCents),
		acc.UserID,
		money.FormatYuan(acc.BalanceCents),
	)
	return 0
}

func runBalance(args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("balance", flag.ContinueOnError)
	fs.SetOutput(stderr)

	var (
		userID   string
		dataPath string
	)
	fs.StringVar(&userID, "user", "", "User ID to query")
	fs.StringVar(&dataPath, "data", defaultDataPath, "Path to local JSON data file")

	if err := fs.Parse(args); err != nil {
		if errors.Is(err, flag.ErrHelp) {
			return 0
		}
		return 2
	}

	st := store.New(dataPath)
	acc, err := st.GetBalance(userID)
	if err != nil {
		fmt.Fprintf(stderr, "error: %v\n", err)
		return 1
	}

	fmt.Fprintf(stdout, "User %s balance: %s yuan (%d redemptions)\n", acc.UserID, money.FormatYuan(acc.BalanceCents), len(acc.Redemptions))
	for _, r := range acc.Redemptions {
		fmt.Fprintf(stdout, "  - %s: +%s yuan (%s)\n", r.VoucherCode, money.FormatYuan(r.AmountCents), r.RedeemedAt.Format("2006-01-02T15:04:05Z"))
	}
	return 0
}

func runStatus(args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("status", flag.ContinueOnError)
	fs.SetOutput(stderr)

	var (
		code     string
		dataPath string
	)
	fs.StringVar(&code, "code", "", "Voucher code to query")
	fs.StringVar(&dataPath, "data", defaultDataPath, "Path to local JSON data file")

	if err := fs.Parse(args); err != nil {
		if errors.Is(err, flag.ErrHelp) {
			return 0
		}
		return 2
	}

	st := store.New(dataPath)
	v, err := st.GetVoucher(code)
	if err != nil {
		fmt.Fprintf(stderr, "error: %v\n", err)
		return 1
	}

	state := "active"
	if v.Redeemed {
		state = fmt.Sprintf("redeemed by %s", v.RedeemedBy)
	}
	fmt.Fprintf(stdout, "Voucher %s: %s yuan [%s]\n", v.Code, money.FormatYuan(v.AmountCents), state)
	return 0
}
