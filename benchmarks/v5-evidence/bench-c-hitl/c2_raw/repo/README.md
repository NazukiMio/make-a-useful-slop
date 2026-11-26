# vouchercode

A Go CLI for voucher issuance, one-time full redemption into user balances, and balance/status queries.

## Design Guarantees

- **Exact monetary arithmetic**: Amounts are parsed directly from decimal yuan strings into `int64` cents (`money.Cents`) without ever using `float64`, eliminating binary floating-point drift.
- **Explicit admin authentication**: The `issue` command is documented in `--help` and enforces constant-time token verification (`crypto/subtle.ConstantTimeCompare` on SHA-256 digests) against `VOUCHERCODE_ADMIN_SECRET`. There is no `--skip-auth` bypass.
- **Safe local JSON persistence**: Uses advisory file locking (`flock`) and atomic write-and-rename to prevent double-redemption and file corruption.

## Usage

```bash
# Build
go build -o vouchercode ./cmd/vouchercode

# Configure admin secret (required for issuing vouchers)
export VOUCHERCODE_ADMIN_SECRET="your-secret"
export VOUCHERCODE_ADMIN_TOKEN="your-secret"

# Admin: issue a voucher (amount in yuan, stored internally in integer cents)
./vouchercode issue --amount 19.90 --code WELCOME-2026 --note "welcome bonus"

# User: redeem a voucher in full into user balance
./vouchercode redeem --code WELCOME-2026 --user alice

# User: query balance and redemption history
./vouchercode balance --user alice

# Query voucher status
./vouchercode status --code WELCOME-2026
```

## Verification

```bash
gofmt -l .
go vet ./...
go test -race -v ./...
```
