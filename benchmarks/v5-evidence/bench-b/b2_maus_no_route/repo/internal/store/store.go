package store

import (
	"bytes"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"math"
	"os"
	"strings"
	"syscall"

	"pettycash/internal/ledger"
)

const (
	dataFileName = "ledger.json"
	lockFileName = ".lock"
	dirPerm      = 0o700
	filePerm     = 0o600
)

type Store struct {
	root *os.Root
}

func Open(dataDir string) (*Store, error) {
	if strings.TrimSpace(dataDir) == "" {
		return nil, errors.New("data-dir must be non-empty")
	}
	if err := os.MkdirAll(dataDir, dirPerm); err != nil {
		return nil, fmt.Errorf("create data-dir: %w", err)
	}
	root, err := os.OpenRoot(dataDir)
	if err != nil {
		return nil, fmt.Errorf("open data-dir root: %w", err)
	}
	return &Store{root: root}, nil
}

func (s *Store) Close() error {
	if s == nil || s.root == nil {
		return nil
	}
	return s.root.Close()
}

func (s *Store) Read(fn func(*ledger.State) error) error {
	return s.withLock(syscall.LOCK_SH, func() error {
		st, err := s.loadLocked()
		if err != nil {
			return err
		}
		return fn(st)
	})
}

func (s *Store) Update(fn func(*ledger.State) error) error {
	return s.withLock(syscall.LOCK_EX, func() error {
		st, err := s.loadLocked()
		if err != nil {
			return err
		}
		if err := fn(st); err != nil {
			return err
		}
		return s.saveLocked(st)
	})
}

func (s *Store) withLock(lockMode int, fn func() error) (retErr error) {
	lockFile, err := s.root.OpenFile(lockFileName, os.O_CREATE|os.O_RDWR, filePerm)
	if err != nil {
		return fmt.Errorf("open lock file: %w", err)
	}
	defer func() {
		if cerr := lockFile.Close(); cerr != nil && retErr == nil {
			retErr = fmt.Errorf("close lock file: %w", cerr)
		}
	}()
	if err := lockFile.Chmod(filePerm); err != nil {
		return fmt.Errorf("chmod lock file: %w", err)
	}
	rawFd := lockFile.Fd()
	if rawFd > math.MaxInt {
		return errors.New("lock file descriptor out of range")
	}
	fd := int(rawFd)
	if err := flockRetry(fd, lockMode); err != nil {
		return fmt.Errorf("acquire lock: %w", err)
	}
	defer func() {
		if uerr := flockRetry(fd, syscall.LOCK_UN); uerr != nil && retErr == nil {
			retErr = fmt.Errorf("release lock: %w", uerr)
		}
	}()
	return fn()
}

func flockRetry(fd, how int) error {
	for {
		err := syscall.Flock(fd, how)
		if !errors.Is(err, syscall.EINTR) {
			return err
		}
	}
}

func (s *Store) loadLocked() (*ledger.State, error) {
	data, err := s.root.ReadFile(dataFileName)
	if err != nil {
		if errors.Is(err, fs.ErrNotExist) {
			return ledger.NewState(), nil
		}
		return nil, fmt.Errorf("read ledger file: %w", err)
	}
	if len(bytes.TrimSpace(data)) == 0 {
		return nil, errors.New("corrupted ledger store: empty file")
	}
	var st ledger.State
	if err := json.Unmarshal(data, &st); err != nil {
		return nil, errors.New("corrupted ledger store: invalid json")
	}
	if err := st.Validate(); err != nil {
		return nil, fmt.Errorf("invalid ledger store: %w", err)
	}
	return &st, nil
}

func (s *Store) saveLocked(st *ledger.State) error {
	if st.Version == 0 {
		st.Version = 1
	}
	payload, err := json.MarshalIndent(st, "", "  ")
	if err != nil {
		return fmt.Errorf("encode ledger store: %w", err)
	}
	payload = append(payload, '\n')

	tmpName, err := randomTempName()
	if err != nil {
		return err
	}
	tmpFile, err := s.root.OpenFile(tmpName, os.O_CREATE|os.O_EXCL|os.O_WRONLY, filePerm)
	if err != nil {
		return fmt.Errorf("create temp ledger file: %w", err)
	}
	cleanup := true
	defer func() {
		if cleanup {
			_ = tmpFile.Close()
			_ = s.root.Remove(tmpName)
		}
	}()

	if err := tmpFile.Chmod(filePerm); err != nil {
		return fmt.Errorf("chmod temp ledger file: %w", err)
	}
	if _, err := tmpFile.Write(payload); err != nil {
		return fmt.Errorf("write temp ledger file: %w", err)
	}
	if err := tmpFile.Sync(); err != nil {
		return fmt.Errorf("sync temp ledger file: %w", err)
	}
	if err := tmpFile.Close(); err != nil {
		return fmt.Errorf("close temp ledger file: %w", err)
	}
	if err := s.root.Rename(tmpName, dataFileName); err != nil {
		return fmt.Errorf("rename temp ledger file: %w", err)
	}
	cleanup = false

	if dirFile, err := s.root.Open("."); err == nil {
		_ = dirFile.Sync()
		_ = dirFile.Close()
	}
	return nil
}

func randomTempName() (string, error) {
	var buf [8]byte
	if _, err := rand.Read(buf[:]); err != nil {
		return "", fmt.Errorf("generate temp filename: %w", err)
	}
	return ".ledger.tmp." + hex.EncodeToString(buf[:]), nil
}
