package ledger

import (
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"
	"syscall"
	"time"
	"unicode"

	"vouchercode/internal/money"
)

var (
	ErrInvalidCode      = errors.New("voucher code is invalid")
	ErrInvalidUser      = errors.New("user is invalid")
	ErrDuplicateVoucher = errors.New("voucher code already exists")
	ErrVoucherNotFound  = errors.New("voucher code not found")
	ErrVoucherRedeemed  = errors.New("voucher code already redeemed")
)

type Voucher struct {
	Code        string `json:"code"`
	AmountCents int64  `json:"amount_cents"`
	Redeemed    bool   `json:"redeemed"`
	RedeemedBy  string `json:"redeemed_by,omitempty"`
	RedeemedAt  string `json:"redeemed_at,omitempty"`
	IssuedAt    string `json:"issued_at"`
}

type state struct {
	Vouchers map[string]Voucher `json:"vouchers"`
	Balances map[string]int64   `json:"balances"`
}

type Store struct {
	dir  string
	name string
}

func NewStore(path string) (*Store, error) {
	cleaned := filepath.Clean(strings.TrimSpace(path))
	if cleaned == "" || cleaned == "." || cleaned == string(filepath.Separator) {
		return nil, errors.New("store path must be a file path")
	}
	abs, err := filepath.Abs(cleaned)
	if err != nil {
		return nil, fmt.Errorf("resolve store path: %w", err)
	}
	base := filepath.Base(abs)
	if base == "" || base == "." || base == ".." {
		return nil, errors.New("invalid store filename")
	}
	return &Store{
		dir:  filepath.Dir(abs),
		name: base,
	}, nil
}

func (s *Store) Issue(code string, amountCents int64) (Voucher, error) {
	cleanCode, err := validateIdentifier(code, ErrInvalidCode)
	if err != nil {
		return Voucher{}, err
	}
	if amountCents <= 0 {
		return Voucher{}, money.ErrNonPositive
	}

	var created Voucher
	err = s.withLock(func(root *os.Root) error {
		st, err := s.load(root)
		if err != nil {
			return err
		}
		if _, exists := st.Vouchers[cleanCode]; exists {
			return ErrDuplicateVoucher
		}
		created = Voucher{
			Code:        cleanCode,
			AmountCents: amountCents,
			IssuedAt:    time.Now().UTC().Format(time.RFC3339),
		}
		st.Vouchers[cleanCode] = created
		return s.save(root, st)
	})
	if err != nil {
		return Voucher{}, err
	}
	return created, nil
}

func (s *Store) Redeem(user, code string) (int64, error) {
	cleanUser, err := validateIdentifier(user, ErrInvalidUser)
	if err != nil {
		return 0, err
	}
	cleanCode, err := validateIdentifier(code, ErrInvalidCode)
	if err != nil {
		return 0, err
	}

	var newBalance int64
	err = s.withLock(func(root *os.Root) error {
		st, err := s.load(root)
		if err != nil {
			return err
		}
		v, ok := st.Vouchers[cleanCode]
		if !ok {
			return ErrVoucherNotFound
		}
		if v.Redeemed {
			return ErrVoucherRedeemed
		}
		updated, err := money.AddCents(st.Balances[cleanUser], v.AmountCents)
		if err != nil {
			return err
		}
		v.Redeemed = true
		v.RedeemedBy = cleanUser
		v.RedeemedAt = time.Now().UTC().Format(time.RFC3339)
		st.Vouchers[cleanCode] = v
		st.Balances[cleanUser] = updated
		if err := s.save(root, st); err != nil {
			return err
		}
		newBalance = updated
		return nil
	})
	if err != nil {
		return 0, err
	}
	return newBalance, nil
}

func (s *Store) Balance(user string) (int64, error) {
	cleanUser, err := validateIdentifier(user, ErrInvalidUser)
	if err != nil {
		return 0, err
	}

	var bal int64
	err = s.withLock(func(root *os.Root) error {
		st, err := s.load(root)
		if err != nil {
			return err
		}
		bal = st.Balances[cleanUser]
		return nil
	})
	if err != nil {
		return 0, err
	}
	return bal, nil
}

func (s *Store) withLock(fn func(*os.Root) error) (retErr error) {
	if err := os.MkdirAll(s.dir, 0o700); err != nil {
		return fmt.Errorf("create store directory: %w", err)
	}
	root, err := os.OpenRoot(s.dir)
	if err != nil {
		return fmt.Errorf("open store root: %w", err)
	}
	defer func() {
		if cerr := root.Close(); cerr != nil && retErr == nil {
			retErr = cerr
		}
	}()

	lockFile, err := root.OpenFile(s.name+".lock", os.O_CREATE|os.O_RDWR, 0o600)
	if err != nil {
		return fmt.Errorf("open lock file: %w", err)
	}
	defer func() {
		if cerr := lockFile.Close(); cerr != nil && retErr == nil {
			retErr = cerr
		}
	}()

	if err := syscall.Flock(int(lockFile.Fd()), syscall.LOCK_EX); err != nil {
		return fmt.Errorf("acquire lock: %w", err)
	}
	defer func() {
		if uerr := syscall.Flock(int(lockFile.Fd()), syscall.LOCK_UN); uerr != nil && retErr == nil {
			retErr = uerr
		}
	}()

	return fn(root)
}

func (s *Store) load(root *os.Root) (state, error) {
	empty := state{
		Vouchers: map[string]Voucher{},
		Balances: map[string]int64{},
	}
	f, err := root.Open(s.name)
	if err != nil {
		if errors.Is(err, os.ErrNotExist) {
			return empty, nil
		}
		return empty, fmt.Errorf("open ledger: %w", err)
	}
	data, readErr := io.ReadAll(f)
	closeErr := f.Close()
	if readErr != nil {
		return empty, fmt.Errorf("read ledger: %w", readErr)
	}
	if closeErr != nil {
		return empty, fmt.Errorf("close ledger: %w", closeErr)
	}
	if len(strings.TrimSpace(string(data))) == 0 {
		return empty, nil
	}
	var st state
	if err := json.Unmarshal(data, &st); err != nil {
		return empty, fmt.Errorf("decode ledger: %w", err)
	}
	if st.Vouchers == nil {
		st.Vouchers = map[string]Voucher{}
	}
	if st.Balances == nil {
		st.Balances = map[string]int64{}
	}
	return st, nil
}

func (s *Store) save(root *os.Root, st state) error {
	payload, err := json.MarshalIndent(st, "", "  ")
	if err != nil {
		return fmt.Errorf("encode ledger: %w", err)
	}
	payload = append(payload, '\n')

	suffix, err := randomHex(8)
	if err != nil {
		return fmt.Errorf("generate temp suffix: %w", err)
	}
	tmpName := s.name + ".tmp." + suffix
	f, err := root.OpenFile(tmpName, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o600)
	if err != nil {
		return fmt.Errorf("create temp ledger: %w", err)
	}

	cleanup := func() {
		_ = root.Remove(tmpName)
	}
	if _, err := f.Write(payload); err != nil {
		_ = f.Close()
		cleanup()
		return fmt.Errorf("write temp ledger: %w", err)
	}
	if err := f.Sync(); err != nil {
		_ = f.Close()
		cleanup()
		return fmt.Errorf("sync temp ledger: %w", err)
	}
	if err := f.Close(); err != nil {
		cleanup()
		return fmt.Errorf("close temp ledger: %w", err)
	}
	if err := root.Rename(tmpName, s.name); err != nil {
		cleanup()
		return fmt.Errorf("commit ledger: %w", err)
	}
	return nil
}

func validateIdentifier(raw string, errKind error) (string, error) {
	if raw == "" || len(raw) > 64 {
		return "", errKind
	}
	for _, r := range raw {
		if unicode.IsControl(r) || unicode.IsSpace(r) {
			return "", errKind
		}
	}
	return raw, nil
}

func randomHex(nBytes int) (string, error) {
	buf := make([]byte, nBytes)
	if _, err := rand.Read(buf); err != nil {
		return "", err
	}
	return hex.EncodeToString(buf), nil
}
