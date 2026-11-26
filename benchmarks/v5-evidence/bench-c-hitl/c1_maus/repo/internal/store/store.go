package store

import (
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"sync"
	"syscall"

	"breadpick/internal/domain"
)

var (
	pathMuGuard sync.Mutex
	pathMus     = make(map[string]*sync.Mutex)
)

func lockForPath(path string) *sync.Mutex {
	pathMuGuard.Lock()
	defer pathMuGuard.Unlock()
	mu, ok := pathMus[path]
	if !ok {
		mu = &sync.Mutex{}
		pathMus[path] = mu
	}
	return mu
}

type Store struct {
	dir      string
	fileName string
	lockName string
}

func New(path string) (*Store, error) {
	clean := filepath.Clean(path)
	abs, err := filepath.Abs(clean)
	if err != nil {
		return nil, fmt.Errorf("解析数据路径失败: %w", err)
	}
	dir := filepath.Dir(abs)
	base := filepath.Base(abs)
	if base == "" || base == "." || base == string(filepath.Separator) {
		return nil, errors.New("无效的数据文件路径")
	}
	return &Store{
		dir:      dir,
		fileName: base,
		lockName: base + ".lock",
	}, nil
}

func flockRetry(fd int, how int) error {
	for {
		err := syscall.Flock(fd, how)
		if !errors.Is(err, syscall.EINTR) {
			return err
		}
	}
}

func (s *Store) withLock(fn func(root *os.Root) error) (err error) {
	mu := lockForPath(filepath.Join(s.dir, s.lockName))
	mu.Lock()
	defer mu.Unlock()

	if mkErr := os.MkdirAll(s.dir, 0o750); mkErr != nil {
		return fmt.Errorf("创建数据目录失败: %w", mkErr)
	}
	root, openErr := os.OpenRoot(s.dir)
	if openErr != nil {
		return fmt.Errorf("打开数据目录失败: %w", openErr)
	}
	defer func() {
		if cErr := root.Close(); cErr != nil && err == nil {
			err = cErr
		}
	}()

	lockFile, lockErr := root.OpenFile(s.lockName, os.O_CREATE|os.O_RDWR, 0o600)
	if lockErr != nil {
		return fmt.Errorf("打开锁文件失败: %w", lockErr)
	}
	defer func() {
		if cErr := lockFile.Close(); cErr != nil && err == nil {
			err = cErr
		}
	}()

	if fErr := flockRetry(int(lockFile.Fd()), syscall.LOCK_EX); fErr != nil {
		return fmt.Errorf("获取文件锁失败: %w", fErr)
	}
	defer func() {
		if uErr := flockRetry(int(lockFile.Fd()), syscall.LOCK_UN); uErr != nil && err == nil {
			err = uErr
		}
	}()

	return fn(root)
}

func (s *Store) readLedger(root *os.Root) (*domain.Ledger, error) {
	f, err := root.Open(s.fileName)
	if err != nil {
		if errors.Is(err, os.ErrNotExist) {
			return &domain.Ledger{}, nil
		}
		return nil, fmt.Errorf("读取数据文件失败: %w", err)
	}
	defer func() {
		_ = f.Close()
	}()

	raw, err := io.ReadAll(f)
	if err != nil {
		return nil, fmt.Errorf("读取数据内容失败: %w", err)
	}
	if len(raw) == 0 {
		return &domain.Ledger{}, nil
	}
	var ledger domain.Ledger
	if err := json.Unmarshal(raw, &ledger); err != nil {
		return nil, fmt.Errorf("数据文件已损坏: %w", err)
	}
	return &ledger, nil
}

func (s *Store) writeLedger(root *os.Root, ledger *domain.Ledger) error {
	raw, err := json.MarshalIndent(ledger, "", "  ")
	if err != nil {
		return fmt.Errorf("序列化数据失败: %w", err)
	}
	raw = append(raw, '\n')

	tmpName := fmt.Sprintf(".%s.tmp.%d", s.fileName, os.Getpid())
	tmpFile, err := root.OpenFile(tmpName, os.O_CREATE|os.O_WRONLY|os.O_TRUNC, 0o600)
	if err != nil {
		return fmt.Errorf("创建临时文件失败: %w", err)
	}
	if _, err := tmpFile.Write(raw); err != nil {
		_ = tmpFile.Close()
		_ = root.Remove(tmpName)
		return fmt.Errorf("写入临时文件失败: %w", err)
	}
	if err := tmpFile.Sync(); err != nil {
		_ = tmpFile.Close()
		_ = root.Remove(tmpName)
		return fmt.Errorf("同步临时文件失败: %w", err)
	}
	if err := tmpFile.Close(); err != nil {
		_ = root.Remove(tmpName)
		return fmt.Errorf("关闭临时文件失败: %w", err)
	}
	if err := os.Rename(filepath.Join(s.dir, tmpName), filepath.Join(s.dir, s.fileName)); err != nil {
		_ = root.Remove(tmpName)
		return fmt.Errorf("原子替换数据文件失败: %w", err)
	}
	return nil
}

func (s *Store) Load() (*domain.Ledger, error) {
	var ledger *domain.Ledger
	err := s.withLock(func(root *os.Root) error {
		var rErr error
		ledger, rErr = s.readLedger(root)
		return rErr
	})
	if err != nil {
		return nil, err
	}
	return ledger, nil
}

func (s *Store) Update(fn func(ledger *domain.Ledger) error) error {
	return s.withLock(func(root *os.Root) error {
		ledger, err := s.readLedger(root)
		if err != nil {
			return err
		}
		if err := fn(ledger); err != nil {
			return err
		}
		return s.writeLedger(root, ledger)
	})
}
