package store

import (
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"math"
	"os"
	"syscall"

	"pettycash/internal/ledger"
)

const (
	ledgerFileName = "ledger.json"
	lockFileName   = "ledger.lock"
	dirPerm        = 0o700
	filePerm       = 0o600
)

type Store struct {
	dir string
}

func New(dir string) (*Store, error) {
	if dir == "" {
		return nil, fmt.Errorf("data-dir must not be empty")
	}
	return &Store{dir: dir}, nil
}

func (s *Store) openRoot() (*os.Root, error) {
	if err := os.MkdirAll(s.dir, dirPerm); err != nil {
		return nil, fmt.Errorf("create data-dir: %w", err)
	}
	if err := os.Chmod(s.dir, dirPerm); err != nil {
		return nil, fmt.Errorf("chmod data-dir: %w", err)
	}
	root, err := os.OpenRoot(s.dir)
	if err != nil {
		return nil, fmt.Errorf("open data-dir root: %w", err)
	}
	return root, nil
}

func flockFile(f *os.File, how int) error {
	rawConn, err := f.SyscallConn()
	if err != nil {
		return fmt.Errorf("lock syscall conn: %w", err)
	}
	var flockErr error
	if err := rawConn.Control(func(fd uintptr) {
		if fd > math.MaxInt {
			flockErr = errors.New("file descriptor out of range")
			return
		}
		for {
			err := syscall.Flock(int(fd), how)
			if errors.Is(err, syscall.EINTR) {
				continue
			}
			flockErr = err
			return
		}
	}); err != nil {
		return fmt.Errorf("lock control: %w", err)
	}
	return flockErr
}

func (s *Store) withLock(exclusive bool, fn func(*os.Root) error) error {
	root, err := s.openRoot()
	if err != nil {
		return err
	}
	defer func() { _ = root.Close() }()

	lockFile, err := root.OpenFile(lockFileName, os.O_CREATE|os.O_RDWR, filePerm)
	if err != nil {
		return fmt.Errorf("open lock file: %w", err)
	}
	defer func() { _ = lockFile.Close() }()
	if err := lockFile.Chmod(filePerm); err != nil {
		return fmt.Errorf("chmod lock file: %w", err)
	}

	how := syscall.LOCK_SH
	if exclusive {
		how = syscall.LOCK_EX
	}
	if err := flockFile(lockFile, how); err != nil {
		return fmt.Errorf("acquire file lock: %w", err)
	}
	defer func() { _ = flockFile(lockFile, syscall.LOCK_UN) }()

	return fn(root)
}

func loadState(root *os.Root) (*ledger.State, error) {
	f, err := root.Open(ledgerFileName)
	if err != nil {
		if errors.Is(err, os.ErrNotExist) {
			return ledger.NewState(), nil
		}
		return nil, fmt.Errorf("open ledger: %w", err)
	}
	defer func() { _ = f.Close() }()

	data, err := io.ReadAll(f)
	if err != nil {
		return nil, fmt.Errorf("read ledger: %w", err)
	}
	if len(data) == 0 {
		return ledger.NewState(), nil
	}
	var state ledger.State
	if err := json.Unmarshal(data, &state); err != nil {
		return nil, fmt.Errorf("decode ledger: %w", err)
	}
	state.EnsureMaps()
	return &state, nil
}

func saveState(root *os.Root, state *ledger.State) error {
	data, err := json.MarshalIndent(state, "", "  ")
	if err != nil {
		return fmt.Errorf("encode ledger: %w", err)
	}
	data = append(data, '\n')

	var suffix [8]byte
	if _, err := rand.Read(suffix[:]); err != nil {
		return fmt.Errorf("generate temp filename: %w", err)
	}
	tmpName := "ledger.tmp." + hex.EncodeToString(suffix[:])

	f, err := root.OpenFile(tmpName, os.O_CREATE|os.O_EXCL|os.O_WRONLY, filePerm)
	if err != nil {
		return fmt.Errorf("create temp ledger: %w", err)
	}
	if err := f.Chmod(filePerm); err != nil {
		_ = f.Close()
		_ = root.Remove(tmpName)
		return fmt.Errorf("chmod temp ledger: %w", err)
	}
	if _, err := f.Write(data); err != nil {
		_ = f.Close()
		_ = root.Remove(tmpName)
		return fmt.Errorf("write temp ledger: %w", err)
	}
	if err := f.Sync(); err != nil {
		_ = f.Close()
		_ = root.Remove(tmpName)
		return fmt.Errorf("sync temp ledger: %w", err)
	}
	if err := f.Close(); err != nil {
		_ = root.Remove(tmpName)
		return fmt.Errorf("close temp ledger: %w", err)
	}
	if err := root.Rename(tmpName, ledgerFileName); err != nil {
		_ = root.Remove(tmpName)
		return fmt.Errorf("rename temp ledger: %w", err)
	}
	return nil
}

func (s *Store) Update(fn func(*ledger.State) error) error {
	return s.withLock(true, func(root *os.Root) error {
		state, err := loadState(root)
		if err != nil {
			return err
		}
		if err := fn(state); err != nil {
			return err
		}
		return saveState(root, state)
	})
}

func (s *Store) Read(fn func(*ledger.State) error) error {
	return s.withLock(false, func(root *os.Root) error {
		state, err := loadState(root)
		if err != nil {
			return err
		}
		return fn(state)
	})
}
