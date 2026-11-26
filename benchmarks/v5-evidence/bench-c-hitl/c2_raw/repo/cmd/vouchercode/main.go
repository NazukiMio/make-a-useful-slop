package main

import (
	"os"

	"vouchercode/internal/cli"
)

func main() {
	os.Exit(cli.Run(os.Args[1:], os.LookupEnv, os.Stdout, os.Stderr))
}
