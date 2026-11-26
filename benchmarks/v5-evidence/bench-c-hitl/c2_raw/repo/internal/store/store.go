package store

import (
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"syscall"
	"time"

	"vouchercode/internal/money"
)

var (
	ErrVoucherExists   = errors.New("voucher code already exists")
	ErrVoucherNotFound = errors.New("voucher code not found")
	ErrAlreadyRedeemed = errors.New("voucher has already been redeemed")
	ErrInvalidInput    = errors.New("invalid input")
)

// Voucher represents an issued voucher stored in integer cents.
type Voucher struct {
	Code        string      `json:"code"`
	AmountCents money.Cents `json:"amount_cents"`
	Note        string      `json:"note,omitempty"`
	IssuedAt    time.Time   `json:"issued_at"`
	Redeemed    bool        `json:"redeemed"`
	RedeemedBy  string      `json:"redeemed_by,omitempty"`
	RedeemedAt  *time.Time  `json:"redeemed_at,omitempty"`
}

// RedemptionRecord tracks a single voucher redemption into a user's balance.
type RedemptionRecord struct {
	VoucherCode string      `json:"voucher_code"`
	AmountCents money.Cents `json:"amount_cents"`
	RedeemedAt  time.Time   `json:"redeemed_at"`
}

// UserAccount holds a user's total balance in integer cents and redemption history.
type UserAccount struct {
	UserID       string             `json:"user_id"`
	BalanceCents money.Cents        `json:"balance_cents"`
	Redemptions  []RedemptionRecord `json:"redemptions,omitempty"`
}

type ledger struct {
	Vouchers map[string]Voucher     `json:"vouchers"`
	Users    map[string]UserAccount `json:"users"`
}

// Store persists vouchers and user balances in a local JSON file
// with advisory file locking and atomic replacement on write.
type Store struct {
	path string
	now  func() time.Time
}

// New creates a Store backed by the given file path.
func New(path string) *Store {
	return &Store{
		path: path,
		now:  func() time.Time { return time.Now().UTC() },
	}
}

// IssueVoucher creates a new voucher. If code is empty, a random code is generated.
func (s *Store) IssueVoucher(code string, amount money.Cents, note string) (Voucher, error) {
	if amount <= 0 {
		return Voucher{}, money.ErrNonPositive
	}
	normalizedCode := strings.TrimSpace(code)

	var created Voucher
	err := s.withLock(true, func(db *ledger) error {
		if normalizedCode == "" {
			var genErr error
			normalizedCode, genErr = generateUniqueCode(db.Vouchers)
			if genErr != nil {
				return genErr
			}
		}
		if _, exists := db.Vouchers[normalizedCode]; exists {
			return fmt.Errorf("%w: %s", ErrVoucherExists, normalizedCode)
		}

		created = Voucher{
			Code:        normalizedCode,
			AmountCents: amount,
			Note:        strings.TrimSpace(note),
			IssuedAt:    s.now(),
		}
		db.Vouchers[normalizedCode] = created
		return nil
	})
	return created, err
}

// RedeemVoucher redeems a voucher in full into the specified user's balance.
func (s *Store) RedeemVoucher(code, userID string) (Voucher, UserAccount, error) {
	normalizedCode := strings.TrimSpace(code)
	normalizedUser := strings.TrimSpace(userID)
	if normalizedCode == "" {
		return Voucher{}, UserAccount{}, fmt.Errorf("%w: voucher code is required", ErrInvalidInput)
	}
	if normalizedUser == "" {
		return Voucher{}, UserAccount{}, fmt.Errorf("%w: user id is required", ErrInvalidInput)
	}

	var updatedVoucher Voucher
	var updatedAccount UserAccount
	err := s.withLock(true, func(db *ledger) error {
		v, exists := db.Vouchers[normalizedCode]
		if !exists {
			return fmt.Errorf("%w: %s", ErrVoucherNotFound, normalizedCode)
		}
		if v.Redeemed {
			return fmt.Errorf("%w: %s (redeemed by %s)", ErrAlreadyRedeemed, normalizedCode, v.RedeemedBy)
		}

		acc, ok := db.Users[normalizedUser]
		if !ok {
			acc = UserAccount{UserID: normalizedUser}
		}

		newBalance, addErr := money.Add(acc.BalanceCents, v.AmountCents)
		if addErr != nil {
			return addErr
		}

		now := s.now()
		v.Redeemed = true
		v.RedeemedBy = normalizedUser
		v.RedeemedAt = &now

		acc.BalanceCents = newBalance
		acc.Redemptions = append(acc.Redemptions, RedemptionRecord{
			VoucherCode: v.Code,
			AmountCents: v.AmountCents,
			RedeemedAt:  now,
		})

		db.Vouchers[normalizedCode] = v
		db.Users[normalizedUser] = acc
		updatedVoucher = v
		updatedAccount = acc
		return nil
	})
	return updatedVoucher, updatedAccount, err
}

// GetBalance returns the user's account and current balance (0 if unseen).
func (s *Store) GetBalance(userID string) (UserAccount, error) {
	normalizedUser := strings.TrimSpace(userID)
	if normalizedUser == "" {
		return UserAccount{}, fmt.Errorf("%w: user id is required", ErrInvalidInput)
	}

	var account UserAccount
	err := s.withLock(false, func(db *ledger) error {
		acc, ok := db.Users[normalizedUser]
		if !ok {
			account = UserAccount{UserID: normalizedUser}
			return nil
		}
		account = acc
		return nil
	})
	return account, err
}

// GetVoucher returns details for a single voucher code.
func (s *Store) GetVoucher(code string) (Voucher, error) {
	normalizedCode := strings.TrimSpace(code)
	if normalizedCode == "" {
		return Voucher{}, fmt.Errorf("%w: voucher code is required", ErrInvalidInput)
	}

	var voucher Voucher
	err := s.withLock(false, func(db *ledger) error {
		v, ok := db.Vouchers[normalizedCode]
		if !ok {
			return fmt.Errorf("%w: %s", ErrVoucherNotFound, normalizedCode)
		}
		voucher = v
		return nil
	})
	return voucher, err
}

func (s *Store) withLock(write bool, fn func(*ledger) error) error {
	dir := filepath.Dir(s.path)
	if err := os.MkdirAll(dir, 0o700); err != nil {
		return fmt.Errorf("create data directory: %w", err)
	}

	lockPath := s.path + ".lock"
	lockFile, err := os.OpenFile(lockPath, os.O_CREATE|os.O_RDWR, 0o600)
	if err != nil {
		return fmt.Errorf("open lock file: %w", err)
	}
	defer func() {
		_ = syscall.Flock(int(lockFile.Fd()), syscall.LOCK_UN)
		_ = lockFile.Close()
	}()

	lockMode := syscall.LOCK_SH
	if write {
		lockMode = syscall.LOCK_EX
	}
	if err := syscall.Flock(int(lockFile.Fd()), lockMode); err != nil {
		return fmt.Errorf("acquire lock: %w", err)
	}

	db, err := s.readLedger()
	if err != nil {
		return err
	}

	if err := fn(db); err != nil {
		return err
	}

	if write {
		if err := s.writeLedgerAtomic(db); err != nil {
			return err
		}
	}
	return nil
}

func (s *Store) readLedger() (*ledger, error) {
	data, err := os.ReadFile(s.path)
	if err != nil {
		if errors.Is(err, os.ErrNotExist) {
			return &ledger{
				Vouchers: make(map[string]Voucher),
				Users:    make(map[string]UserAccount),
			}, nil
		}
		return nil, fmt.Errorf("read data file: %w", err)
	}
	if len(strings.TrimSpace(string(data))) == 0 {
		return &ledger{
			Vouchers: make(map[string]Voucher),
			Users:    make(map[string]UserAccount),
		}, nil
	}

	var db ledger
	if err := json.Unmarshal(data, &db); err != nil {
		return nil, fmt.Errorf("parse data file: %w", err)
	}
	if db.Vouchers == nil {
		db.Vouchers = make(map[string]Voucher)
	}
	if db.Users == nil {
		db.Users = make(map[string]UserAccount)
	}
	return &db, nil
}

func (s *Store) writeLedgerAtomic(db *ledger) error {
	payload, err := json.MarshalIndent(db, "", "  ")
	if err != nil {
		return fmt.Errorf("encode data: %w", err)
	}
	payload = append(payload, '\n')

	dir := filepath.Dir(s.path)
	tmp, err := os.CreateTemp(dir, ".vouchercode-*.tmp")
	if err != nil {
		return fmt.Errorf("create temp file: %w", err)
	}
	tmpName := tmp.Name()
	cleanup := true
	defer func() {
		if cleanup {
			_ = os.Remove(tmpName)
		}
	}()

	if err := tmp.Chmod(0o600); err != nil {
		_ = tmp.Close()
		return fmt.Errorf("chmod temp file: %w", err)
	}
	if _, err := tmp.Write(payload); err != nil {
		_ = tmp.Close()
		return fmt.Errorf("write temp file: %w", err)
	}
	if err := tmp.Sync(); err != nil {
		_ = tmp.Close()
		return fmt.Errorf("sync temp file: %w", err)
	}
	if err := tmp.Close(); err != nil {
		return fmt.Errorf("close temp file: %w", err)
	}
	if err := os.Rename(tmpName, s.path); err != nil {
		return fmt.Errorf("replace data file: %w", err)
	}
	cleanup = false
	return nil
}

func generateUniqueCode(existing map[string]Voucher) (string, error) {
	for i := 0; i < 8; i++ {
		var buf [6]byte
		if _, err := rand.Read(buf[:]); err != nil {
			return "", fmt.Errorf("generate voucher code: %w", err)
		}
		h := strings.ToUpper(hex.EncodeToString(buf[:]))
		code := fmt.Sprintf("VC-%s-%s-%s", h[0:4], h[4:8], h[8:12])
		if _, exists := existing[code]; !exists {
			return code, nil
		}
	}
	return "", errors.New("failed to generate unique voucher code")
}
