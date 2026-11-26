package store

import (
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"io"
	"math"
	"os"
	"path/filepath"
	"strings"
	"syscall"

	"pettycash/internal/domain"
)

const (
	ledgerFileName = "ledger.json"
	lockFileName   = "ledger.lock"
	dirPerm        = 0o700
	filePerm       = 0o600
)

var (
	ErrInvalidDataDir = errors.New("invalid data directory")
	ErrLockFailed     = errors.New("failed to acquire ledger lock")
	ErrCorruptLedger  = errors.New("corrupt ledger data")
	ErrStoreIO        = errors.New("ledger storage error")
)

func WithLock(dataDir string, write bool, fn func(*domain.Ledger) error) (retErr error) {
	if strings.TrimSpace(dataDir) == "" {
		return ErrInvalidDataDir
	}
	if err := os.MkdirAll(dataDir, dirPerm); err != nil {
		return ErrInvalidDataDir
	}
	if err := os.Chmod(dataDir, dirPerm); err != nil {
		return ErrInvalidDataDir
	}

	root, err := os.OpenRoot(dataDir)
	if err != nil {
		return ErrInvalidDataDir
	}
	defer func() {
		if cerr := root.Close(); cerr != nil && retErr == nil {
			retErr = ErrStoreIO
		}
	}()

	lockFile, err := root.OpenFile(lockFileName, os.O_CREATE|os.O_RDWR, filePerm)
	if err != nil {
		return ErrLockFailed
	}
	defer func() {
		if cerr := lockFile.Close(); cerr != nil && retErr == nil {
			retErr = ErrStoreIO
		}
	}()

	if err := lockFile.Chmod(filePerm); err != nil {
		return ErrLockFailed
	}

	fd := lockFile.Fd()
	if fd > math.MaxInt {
		return ErrLockFailed
	}
	if err := syscall.Flock(int(fd), syscall.LOCK_EX); err != nil {
		return ErrLockFailed
	}
	defer func() {
		if uerr := syscall.Flock(int(fd), syscall.LOCK_UN); uerr != nil && retErr == nil {
			retErr = ErrStoreIO
		}
	}()

	ledger, err := readLedger(root)
	if err != nil {
		return err
	}
	if err := fn(ledger); err != nil {
		return err
	}
	if !write {
		return nil
	}
	return writeLedgerAtomic(root, ledger)
}

func readLedger(root *os.Root) (*domain.Ledger, error) {
	f, err := root.Open(ledgerFileName)
	if err != nil {
		if errors.Is(err, os.ErrNotExist) {
			return domain.NewLedger(), nil
		}
		return nil, ErrStoreIO
	}
	defer func() {
		_ = f.Close()
	}()

	if err := f.Chmod(filePerm); err != nil {
		return nil, ErrStoreIO
	}

	var ledger domain.Ledger
	dec := json.NewDecoder(f)
	if err := dec.Decode(&ledger); err != nil {
		return nil, ErrCorruptLedger
	}
	var extra any
	if err := dec.Decode(&extra); !errors.Is(err, io.EOF) {
		return nil, ErrCorruptLedger
	}
	if ledger.Departments == nil {
		ledger.Departments = make(map[string]int64)
	}
	if ledger.Requests == nil {
		ledger.Requests = make(map[string]domain.Request)
	}
	return &ledger, nil
}

func writeLedgerAtomic(root *os.Root, ledger *domain.Ledger) error {
	payload, err := json.MarshalIndent(ledger, "", "  ")
	if err != nil {
		return ErrStoreIO
	}
	payload = append(payload, '\n')

	tmpName, err := newTempName()
	if err != nil {
		return ErrStoreIO
	}
	tmpFile, err := root.OpenFile(tmpName, os.O_CREATE|os.O_EXCL|os.O_WRONLY, filePerm)
	if err != nil {
		return ErrStoreIO
	}

	cleanup := true
	defer func() {
		if cleanup {
			_ = root.Remove(tmpName)
		}
	}()

	if err := tmpFile.Chmod(filePerm); err != nil {
		_ = tmpFile.Close()
		return ErrStoreIO
	}
	if _, err := tmpFile.Write(payload); err != nil {
		_ = tmpFile.Close()
		return ErrStoreIO
	}
	if err := tmpFile.Sync(); err != nil {
		_ = tmpFile.Close()
		return ErrStoreIO
	}
	if err := tmpFile.Close(); err != nil {
		return ErrStoreIO
	}
	if info, err := root.Lstat(ledgerFileName); err == nil {
		if info.Mode()&os.ModeSymlink != 0 {
			return ErrStoreIO
		}
	} else if !errors.Is(err, os.ErrNotExist) {
		return ErrStoreIO
	}
	if err := os.Rename(filepath.Join(root.Name(), tmpName), filepath.Join(root.Name(), ledgerFileName)); err != nil {
		return ErrStoreIO
	}
	cleanup = false
	return nil
}

func newTempName() (string, error) {
	var buf [8]byte
	if _, err := rand.Read(buf[:]); err != nil {
		return "", err
	}
	return ".ledger.tmp." + hex.EncodeToString(buf[:]), nil
}
