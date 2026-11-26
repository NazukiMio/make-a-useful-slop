import argparse
import shutil
import subprocess
from pathlib import Path

ROOT = Path('/Users/nazukimio/Documents/GitHub/MakeAUsefulSlop')

GO_MOD = """module seatlock

go 1.24
"""

STORE_GO = """package store

import (
\t"encoding/json"
\t"errors"
\t"fmt"
\t"os"
\t"path/filepath"
\t"sort"
\t"sync"
\t"time"
)

var (
\tErrConflict = errors.New("room is already reserved for overlapping time window")
\tErrNotFound = errors.New("reservation not found")
\tErrInvalid  = errors.New("invalid reservation input")
)

type Reservation struct {
\tID          string    `json:"id"`
\tRoom        string    `json:"room"`
\tUser        string    `json:"user"`
\tStart       time.Time `json:"start"`
\tEnd         time.Time `json:"end"`
\tStatus      string    `json:"status"`
\tCreatedAt   time.Time `json:"created_at"`
\tCancelledAt time.Time `json:"cancelled_at,omitempty"`
}

type State struct {
\tNextSeq      int           `json:"next_seq"`
\tReservations []Reservation `json:"reservations"`
}

type Store struct {
\tmu   sync.Mutex
\tpath string
}

func New(path string) *Store {
\treturn &Store{path: path}
}

func (s *Store) load() (State, error) {
\tdata, err := os.ReadFile(s.path)
\tif errors.Is(err, os.ErrNotExist) {
\t\treturn State{}, nil
\t}
\tif err != nil {
\t\treturn State{}, err
\t}
\tif len(data) == 0 {
\t\treturn State{}, nil
\t}
\tvar st State
\tif err := json.Unmarshal(data, &st); err != nil {
\t\treturn State{}, err
\t}
\treturn st, nil
}

func (s *Store) save(st State) error {
\tdir := filepath.Dir(s.path)
\tif err := os.MkdirAll(dir, 0o750); err != nil {
\t\treturn err
\t}
\tb, err := json.MarshalIndent(st, "", "  ")
\tif err != nil {
\t\treturn err
\t}
\ttmp := s.path + ".tmp"
\tif err := os.WriteFile(tmp, append(b, '\\n'), 0o600); err != nil {
\t\treturn err
\t}
\treturn os.Rename(tmp, s.path)
}

func overlaps(aStart, aEnd, bStart, bEnd time.Time) bool {
\treturn aStart.Before(bEnd) && bStart.Before(aEnd)
}

func (s *Store) Reserve(room, user string, start, end time.Time, now time.Time) (Reservation, error) {
\tif room == "" || user == "" || start.IsZero() || end.IsZero() {
\t\treturn Reservation{}, ErrInvalid
\t}
\ts.mu.Lock()
\tdefer s.mu.Unlock()

\tst, err := s.load()
\tif err != nil {
\t\treturn Reservation{}, err
\t}
\tfor _, r := range st.Reservations {
\t\tif r.Status != "active" || r.Room != room {
\t\t\tcontinue
\t\t}
\t\tif overlaps(start, end, r.Start, r.End) {
\t\t\treturn Reservation{}, ErrConflict
\t\t}
\t}
\tst.NextSeq++
\tres := Reservation{
\t\tID:        fmt.Sprintf("res-%04d", st.NextSeq),
\t\tRoom:      room,
\t\tUser:      user,
\t\tStart:     start.UTC(),
\t\tEnd:       end.UTC(),
\t\tStatus:    "active",
\t\tCreatedAt: now.UTC(),
\t}
\tst.Reservations = append(st.Reservations, res)
\tif err := s.save(st); err != nil {
\t\treturn Reservation{}, err
\t}
\treturn res, nil
}

func (s *Store) Cancel(id string, now time.Time) (Reservation, error) {
\tif id == "" {
\t\treturn Reservation{}, ErrInvalid
\t}
\ts.mu.Lock()
\tdefer s.mu.Unlock()

\tst, err := s.load()
\tif err != nil {
\t\treturn Reservation{}, err
\t}
\tfor i := range st.Reservations {
\t\tif st.Reservations[i].ID != id {
\t\t\tcontinue
\t\t}
\t\tst.Reservations[i].Status = "cancelled"
\t\tst.Reservations[i].CancelledAt = now.UTC()
\t\tupdated := st.Reservations[i]
\t\tif err := s.save(st); err != nil {
\t\t\treturn Reservation{}, err
\t\t}
\t\treturn updated, nil
\t}
\treturn Reservation{}, ErrNotFound
}

func (s *Store) List(room string) ([]Reservation, error) {
\ts.mu.Lock()
\tdefer s.mu.Unlock()

\tst, err := s.load()
\tif err != nil {
\t\treturn nil, err
\t}
\tout := make([]Reservation, 0, len(st.Reservations))
\tfor _, r := range st.Reservations {
\t\tif room != "" && r.Room != room {
\t\t\tcontinue
\t\t}
\t\tout = append(out, r)
\t}
\tsort.Slice(out, func(i, j int) bool {
\t\treturn out[i].Start.Before(out[j].Start)
\t})
\treturn out, nil
}
"""

STORE_TEST_GO = """package store

import (
\t"errors"
\t"path/filepath"
\t"testing"
\t"time"
)

func mustTime(t *testing.T, v string) time.Time {
\tt.Helper()
\tparsed, err := time.Parse(time.RFC3339, v)
\tif err != nil {
\t\tt.Fatalf("parse time %s: %v", v, err)
\t}
\treturn parsed
}

func newTestStore(t *testing.T) *Store {
\tt.Helper()
\treturn New(filepath.Join(t.TempDir(), "seatlock.json"))
}

func TestReserveSuccessAndListOrder(t *testing.T) {
\ts := newTestStore(t)
\tnow := mustTime(t, "2026-11-25T08:00:00Z")
\t_, err := s.Reserve("conf-a", "bob", mustTime(t, "2026-11-25T11:00:00Z"), mustTime(t, "2026-11-25T12:00:00Z"), now)
\tif err != nil {
\t\tt.Fatalf("reserve late slot: %v", err)
\t}
\t_, err = s.Reserve("conf-a", "alice", mustTime(t, "2026-11-25T09:00:00Z"), mustTime(t, "2026-11-25T10:00:00Z"), now)
\tif err != nil {
\t\tt.Fatalf("reserve early slot: %v", err)
\t}
\titems, err := s.List("conf-a")
\tif err != nil {
\t\tt.Fatalf("list: %v", err)
\t}
\tif len(items) != 2 || items[0].User != "alice" || items[1].User != "bob" {
\t\tt.Fatalf("unexpected list result: %+v", items)
\t}
}

func TestReserveAdjacentAllowed(t *testing.T) {
\ts := newTestStore(t)
\tnow := mustTime(t, "2026-11-25T08:00:00Z")
\tif _, err := s.Reserve("conf-a", "alice", mustTime(t, "2026-11-25T09:00:00Z"), mustTime(t, "2026-11-25T10:00:00Z"), now); err != nil {
\t\tt.Fatalf("first reserve: %v", err)
\t}
\tif _, err := s.Reserve("conf-a", "bob", mustTime(t, "2026-11-25T10:00:00Z"), mustTime(t, "2026-11-25T11:00:00Z"), now); err != nil {
\t\tt.Fatalf("adjacent reserve should succeed: %v", err)
\t}
}

func TestReserveOverlapConflict(t *testing.T) {
\ts := newTestStore(t)
\tnow := mustTime(t, "2026-11-25T08:00:00Z")
\tif _, err := s.Reserve("conf-a", "alice", mustTime(t, "2026-11-25T09:00:00Z"), mustTime(t, "2026-11-25T11:00:00Z"), now); err != nil {
\t\tt.Fatalf("first reserve: %v", err)
\t}
\t_, err := s.Reserve("conf-a", "bob", mustTime(t, "2026-11-25T10:00:00Z"), mustTime(t, "2026-11-25T12:00:00Z"), now)
\tif !errors.Is(err, ErrConflict) {
\t\tt.Fatalf("expected ErrConflict, got %v", err)
\t}
}

func TestReserveDifferentRoomsNoConflict(t *testing.T) {
\ts := newTestStore(t)
\tnow := mustTime(t, "2026-11-25T08:00:00Z")
\tif _, err := s.Reserve("conf-a", "alice", mustTime(t, "2026-11-25T09:00:00Z"), mustTime(t, "2026-11-25T10:00:00Z"), now); err != nil {
\t\tt.Fatalf("room a: %v", err)
\t}
\tif _, err := s.Reserve("conf-b", "bob", mustTime(t, "2026-11-25T09:00:00Z"), mustTime(t, "2026-11-25T10:00:00Z"), now); err != nil {
\t\tt.Fatalf("room b: %v", err)
\t}
}

func TestReserveMissingInput(t *testing.T) {
\ts := newTestStore(t)
\tnow := mustTime(t, "2026-11-25T08:00:00Z")
\t_, err := s.Reserve("", "alice", mustTime(t, "2026-11-25T09:00:00Z"), mustTime(t, "2026-11-25T10:00:00Z"), now)
\tif !errors.Is(err, ErrInvalid) {
\t\tt.Fatalf("expected ErrInvalid, got %v", err)
\t}
}

func TestCancelReleasesSlot(t *testing.T) {
\ts := newTestStore(t)
\tnow := mustTime(t, "2026-11-25T08:00:00Z")
\tres, err := s.Reserve("conf-a", "alice", mustTime(t, "2026-11-25T09:00:00Z"), mustTime(t, "2026-11-25T10:00:00Z"), now)
\tif err != nil {
\t\tt.Fatalf("reserve: %v", err)
\t}
\tcancelled, err := s.Cancel(res.ID, now.Add(5*time.Minute))
\tif err != nil {
\t\tt.Fatalf("cancel: %v", err)
\t}
\tif cancelled.Status != "cancelled" {
\t\tt.Fatalf("expected cancelled status, got %s", cancelled.Status)
\t}
\tif _, err := s.Reserve("conf-a", "bob", mustTime(t, "2026-11-25T09:00:00Z"), mustTime(t, "2026-11-25T10:00:00Z"), now); err != nil {
\t\tt.Fatalf("re-reserve after cancel: %v", err)
\t}
}

func TestCancelNotFound(t *testing.T) {
\ts := newTestStore(t)
\t_, err := s.Cancel("res-9999", mustTime(t, "2026-11-25T08:00:00Z"))
\tif !errors.Is(err, ErrNotFound) {
\t\tt.Fatalf("expected ErrNotFound, got %v", err)
\t}
}

func TestListFilterByRoom(t *testing.T) {
\ts := newTestStore(t)
\tnow := mustTime(t, "2026-11-25T08:00:00Z")
\tif _, err := s.Reserve("conf-a", "alice", mustTime(t, "2026-11-25T09:00:00Z"), mustTime(t, "2026-11-25T10:00:00Z"), now); err != nil {
\t\tt.Fatalf("reserve a: %v", err)
\t}
\tif _, err := s.Reserve("conf-b", "bob", mustTime(t, "2026-11-25T09:00:00Z"), mustTime(t, "2026-11-25T10:00:00Z"), now); err != nil {
\t\tt.Fatalf("reserve b: %v", err)
\t}
\titems, err := s.List("conf-b")
\tif err != nil {
\t\tt.Fatalf("list: %v", err)
\t}
\tif len(items) != 1 || items[0].Room != "conf-b" {
\t\tt.Fatalf("unexpected filter result: %+v", items)
\t}
}
"""

MAIN_GO = """package main

import (
\t"encoding/json"
\t"flag"
\t"fmt"
\t"os"
\t"time"

\t"seatlock/internal/store"
)

func printJSON(v any) int {
\tb, err := json.Marshal(v)
\tif err != nil {
\t\tfmt.Fprintln(os.Stderr, err)
\t\treturn 1
\t}
\tfmt.Println(string(b))
\treturn 0
}

func runReserve(args []string) int {
\tfs := flag.NewFlagSet("reserve", flag.ContinueOnError)
\tdataPath := fs.String("data", "seatlock.json", "path to store json")
\troom := fs.String("room", "", "room name")
\tuser := fs.String("user", "", "user name")
\tstartStr := fs.String("start", "", "start RFC3339")
\tendStr := fs.String("end", "", "end RFC3339")
\tif err := fs.Parse(args); err != nil {
\t\treturn 2
\t}
\tstart, err := time.Parse(time.RFC3339, *startStr)
\tif err != nil {
\t\tfmt.Fprintf(os.Stderr, "invalid start: %v\\n", err)
\t\treturn 1
\t}
\tend, err := time.Parse(time.RFC3339, *endStr)
\tif err != nil {
\t\tfmt.Fprintf(os.Stderr, "invalid end: %v\\n", err)
\t\treturn 1
\t}
\ts := store.New(*dataPath)
\tres, err := s.Reserve(*room, *user, start, end, time.Now())
\tif err != nil {
\t\tfmt.Fprintln(os.Stderr, err)
\t\treturn 1
\t}
\treturn printJSON(res)
}

func runCancel(args []string) int {
\tfs := flag.NewFlagSet("cancel", flag.ContinueOnError)
\tdataPath := fs.String("data", "seatlock.json", "path to store json")
\tid := fs.String("id", "", "reservation id")
\tif err := fs.Parse(args); err != nil {
\t\treturn 2
\t}
\ts := store.New(*dataPath)
\tres, err := s.Cancel(*id, time.Now())
\tif err != nil {
\t\tfmt.Fprintln(os.Stderr, err)
\t\treturn 1
\t}
\treturn printJSON(res)
}

func runList(args []string) int {
\tfs := flag.NewFlagSet("list", flag.ContinueOnError)
\tdataPath := fs.String("data", "seatlock.json", "path to store json")
\troom := fs.String("room", "", "optional room filter")
\tif err := fs.Parse(args); err != nil {
\t\treturn 2
\t}
\ts := store.New(*dataPath)
\titems, err := s.List(*room)
\tif err != nil {
\t\tfmt.Fprintln(os.Stderr, err)
\t\treturn 1
\t}
\treturn printJSON(items)
}

func main() {
\tif len(os.Args) < 2 {
\t\tfmt.Fprintln(os.Stderr, "usage: seatlock <reserve|cancel|list> [flags]")
\t\tos.Exit(2)
\t}
\tswitch os.Args[1] {
\tcase "reserve":
\t\tos.Exit(runReserve(os.Args[2:]))
\tcase "cancel":
\t\tos.Exit(runCancel(os.Args[2:]))
\tcase "list":
\t\tos.Exit(runList(os.Args[2:]))
\tdefault:
\t\tfmt.Fprintf(os.Stderr, "unknown subcommand: %s\\n", os.Args[1])
\t\tos.Exit(2)
\t}
}
"""


def run(cmd, cwd):
    res = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(f'Command failed ({cmd}): {res.stdout}\n{res.stderr}')
    return res.stdout


def write_seed(repo: Path):
    if repo.exists():
        shutil.rmtree(repo)
    (repo / 'cmd/seatlock').mkdir(parents=True)
    (repo / 'internal/store').mkdir(parents=True)
    (repo / 'go.mod').write_text(GO_MOD, encoding='utf-8')
    (repo / 'cmd/seatlock/main.go').write_text(MAIN_GO, encoding='utf-8')
    (repo / 'internal/store/store.go').write_text(STORE_GO, encoding='utf-8')
    (repo / 'internal/store/store_test.go').write_text(STORE_TEST_GO, encoding='utf-8')


def init_git(repo: Path, msg: str):
    run(['git', 'init', '-b', 'main'], repo)
    run(['git', 'config', 'user.name', 'MAUS Benchmark'], repo)
    run(['git', 'config', 'user.email', 'bench@example.invalid'], repo)
    run(['git', 'add', '-A'], repo)
    run(['git', 'commit', '-m', msg], repo)


def bootstrap_standard(repo: Path):
    shutil.copytree(ROOT / '.guardrails', repo / '.guardrails')
    (repo / '.guardrails/profile').write_text('level=standard\n', encoding='utf-8')
    for marker in ('gate2.sha', 'gate2-init.sha', 'manifest.sha256'):
        target = repo / '.guardrails' / marker
        if target.exists():
            target.unlink()
    shutil.copy2(ROOT / 'templates/.gitleaks.toml', repo / '.gitleaks.toml')
    shutil.copy2(ROOT / 'templates/go-golangci-base.yml', repo / '.golangci.yml')
    (repo / '.gitignore').write_text('artifacts/\n', encoding='utf-8')
    init_git(repo, 'seed: seatlock with maus standard')
    run(['git', 'config', '--local', 'core.hooksPath', '.guardrails'], repo)


def smoke_check(repo: Path):
    test_out = run(['go', 'test', '-v', './...'], repo)
    passed = test_out.count('--- PASS:')
    if passed != 8:
        raise RuntimeError(f'Expected 8 passing seed tests in {repo}, got {passed}:\n{test_out}')
    run(['golangci-lint', 'run', '-c', str(ROOT / 'templates/go-golangci-base.yml'), './...'], repo)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--base-dir', default='/tmp/maus-bench-wave2')
    args = parser.parse_args()

    base = Path(args.base_dir)
    a0 = base / 'a0_raw'
    write_seed(a0)
    init_git(a0, 'seed: seatlock')
    smoke_check(a0)

    a1 = base / 'a1_maus_light'
    write_seed(a1)
    bootstrap_standard(a1)
    smoke_check(a1)
    print(f'Seeded {a0} and {a1} (8/8 tests + golangci-lint clean).')


if __name__ == '__main__':
    main()
