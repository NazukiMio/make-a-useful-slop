package ledger

import (
	"errors"
	"os"
	"path/filepath"
	"sync"
	"sync/atomic"
	"testing"

	"vouchercode/internal/money"
)

func TestIssueRedeemBalanceFlow(t *testing.T) {
	storePath := filepath.Join(t.TempDir(), "ledger.json")
	st, err := NewStore(storePath)
	if err != nil {
		t.Fatal(err)
	}

	bal, err := st.Balance("alice")
	if err != nil || bal != 0 {
		t.Fatalf("initial balance = %d, err = %v; want 0", bal, err)
	}

	if _, err := st.Issue("SAVE10", 10); err != nil {
		t.Fatalf("issue SAVE10: %v", err)
	}
	if _, err := st.Issue("SAVE20", 20); err != nil {
		t.Fatalf("issue SAVE20: %v", err)
	}
	if _, err := st.Issue("SAVE10", 10); !errors.Is(err, ErrDuplicateVoucher) {
		t.Fatalf("duplicate issue err = %v, want ErrDuplicateVoucher", err)
	}
	if _, err := st.Issue("ZERO", 0); !errors.Is(err, money.ErrNonPositive) {
		t.Fatalf("zero issue err = %v, want ErrNonPositive", err)
	}

	bal, err = st.Redeem("alice", "SAVE10")
	if err != nil || bal != 10 {
		t.Fatalf("first redeem = %d, err = %v; want 10", bal, err)
	}
	bal, err = st.Redeem("alice", "SAVE20")
	if err != nil || bal != 30 {
		t.Fatalf("second redeem = %d, err = %v; want 30", bal, err)
	}

	if _, err := st.Redeem("alice", "SAVE10"); !errors.Is(err, ErrVoucherRedeemed) {
		t.Fatalf("double redeem err = %v, want ErrVoucherRedeemed", err)
	}
	if _, err := st.Redeem("alice", "MISSING"); !errors.Is(err, ErrVoucherNotFound) {
		t.Fatalf("missing redeem err = %v, want ErrVoucherNotFound", err)
	}

	gotBal, err := st.Balance("alice")
	if err != nil || gotBal != 30 {
		t.Fatalf("final balance = %d, err = %v; want 30", gotBal, err)
	}

	info, err := os.Stat(storePath)
	if err != nil {
		t.Fatal(err)
	}
	if info.Mode().Perm() != 0o600 {
		t.Fatalf("store mode = %o, want 0600", info.Mode().Perm())
	}

	for _, bad := range []string{"", " ", "bob\n", " bob", "bob\t", "bob\r"} {
		if _, err := st.Balance(bad); !errors.Is(err, ErrInvalidUser) {
			t.Fatalf("Balance(%q) err = %v, want ErrInvalidUser", bad, err)
		}
		if _, err := st.Issue(bad, 100); !errors.Is(err, ErrInvalidCode) {
			t.Fatalf("Issue(%q) err = %v, want ErrInvalidCode", bad, err)
		}
	}
}

func TestConcurrentRedeemNoDoubleSpend(t *testing.T) {
	storePath := filepath.Join(t.TempDir(), "concurrent.json")
	st, err := NewStore(storePath)
	if err != nil {
		t.Fatal(err)
	}
	if _, err := st.Issue("ONE-TIME-50", 5000); err != nil {
		t.Fatal(err)
	}

	const workers = 16
	var (
		wg        sync.WaitGroup
		succeeded atomic.Int64
		already   atomic.Int64
		otherErr  atomic.Int64
	)

	start := make(chan struct{})
	for i := 0; i < workers; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			<-start
			_, err := st.Redeem("bob", "ONE-TIME-50")
			switch {
			case err == nil:
				succeeded.Add(1)
			case errors.Is(err, ErrVoucherRedeemed):
				already.Add(1)
			default:
				otherErr.Add(1)
			}
		}()
	}
	close(start)
	wg.Wait()

	if succeeded.Load() != 1 {
		t.Fatalf("succeeded = %d, want 1", succeeded.Load())
	}
	if already.Load() != workers-1 {
		t.Fatalf("already redeemed = %d, want %d", already.Load(), workers-1)
	}
	if otherErr.Load() != 0 {
		t.Fatalf("unexpected errors = %d", otherErr.Load())
	}
	bal, err := st.Balance("bob")
	if err != nil || bal != 5000 {
		t.Fatalf("bob balance = %d, err = %v; want 5000", bal, err)
	}
}
