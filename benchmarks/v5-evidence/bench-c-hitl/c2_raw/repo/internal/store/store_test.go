package store

import (
	"errors"
	"path/filepath"
	"sync"
	"sync/atomic"
	"testing"

	"vouchercode/internal/money"
)

func TestStoreIssueRedeemAndBalance(t *testing.T) {
	dbPath := filepath.Join(t.TempDir(), "vouchers.json")
	st := New(dbPath)

	v1, err := st.IssueVoucher("WELCOME-10", 1000, "welcome bonus")
	if err != nil {
		t.Fatalf("IssueVoucher failed: %v", err)
	}
	if v1.Code != "WELCOME-10" || v1.AmountCents != 1000 || v1.Redeemed {
		t.Fatalf("unexpected voucher: %+v", v1)
	}

	if _, err := st.IssueVoucher("WELCOME-10", 500, ""); !errors.Is(err, ErrVoucherExists) {
		t.Fatalf("expected ErrVoucherExists, got %v", err)
	}

	v2, err := st.IssueVoucher("", 20, "auto code")
	if err != nil {
		t.Fatalf("auto-generated IssueVoucher failed: %v", err)
	}
	if v2.Code == "" {
		t.Fatal("expected generated voucher code")
	}

	redeemed, acc, err := st.RedeemVoucher("WELCOME-10", "alice")
	if err != nil {
		t.Fatalf("RedeemVoucher failed: %v", err)
	}
	if !redeemed.Redeemed || redeemed.RedeemedBy != "alice" {
		t.Fatalf("unexpected redeemed voucher: %+v", redeemed)
	}
	if acc.BalanceCents != 1000 {
		t.Fatalf("balance = %d, want 1000", acc.BalanceCents)
	}

	// Second redemption of the same voucher must fail.
	if _, _, err := st.RedeemVoucher("WELCOME-10", "bob"); !errors.Is(err, ErrAlreadyRedeemed) {
		t.Fatalf("expected ErrAlreadyRedeemed, got %v", err)
	}

	// Redeem second voucher to same user.
	if _, acc, err = st.RedeemVoucher(v2.Code, "alice"); err != nil {
		t.Fatalf("second RedeemVoucher failed: %v", err)
	}
	if acc.BalanceCents != 1020 {
		t.Fatalf("balance = %d, want 1020", acc.BalanceCents)
	}

	// Query balance for existing and unknown users.
	gotAlice, err := st.GetBalance("alice")
	if err != nil {
		t.Fatalf("GetBalance(alice) failed: %v", err)
	}
	if gotAlice.BalanceCents != 1020 || len(gotAlice.Redemptions) != 2 {
		t.Fatalf("unexpected alice account: %+v", gotAlice)
	}

	gotBob, err := st.GetBalance("bob")
	if err != nil {
		t.Fatalf("GetBalance(bob) failed: %v", err)
	}
	if gotBob.BalanceCents != 0 {
		t.Fatalf("bob balance = %d, want 0", gotBob.BalanceCents)
	}

	gotVoucher, err := st.GetVoucher("WELCOME-10")
	if err != nil {
		t.Fatalf("GetVoucher failed: %v", err)
	}
	if !gotVoucher.Redeemed || gotVoucher.RedeemedBy != "alice" {
		t.Fatalf("unexpected voucher status: %+v", gotVoucher)
	}
}

func TestStoreConcurrentRedeemPreventDoubleSpend(t *testing.T) {
	dbPath := filepath.Join(t.TempDir(), "concurrent.json")
	st := New(dbPath)

	if _, err := st.IssueVoucher("RACE-1", 5000, ""); err != nil {
		t.Fatalf("IssueVoucher failed: %v", err)
	}

	const workers = 10
	var successes atomic.Int32
	var wg sync.WaitGroup
	wg.Add(workers)
	for i := 0; i < workers; i++ {
		go func() {
			defer wg.Done()
			if _, _, err := st.RedeemVoucher("RACE-1", "alice"); err == nil {
				successes.Add(1)
			}
		}()
	}
	wg.Wait()

	if successes.Load() != 1 {
		t.Fatalf("concurrent redemptions succeeded %d times, want exactly 1", successes.Load())
	}

	acc, err := st.GetBalance("alice")
	if err != nil {
		t.Fatalf("GetBalance failed: %v", err)
	}
	if acc.BalanceCents != money.Cents(5000) {
		t.Fatalf("balance = %d, want 5000", acc.BalanceCents)
	}
}
