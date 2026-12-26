import json
import subprocess
import sys
from pathlib import Path

tool, sandbox = Path(sys.argv[1]), Path(sys.argv[2])
repo = sandbox / 'review-pack-repo'
(repo / 'src').mkdir(parents=True)
(repo / 'tests').mkdir()
(repo / 'docs/spec').mkdir(parents=True)


def git(*args):
    return subprocess.run(['git', *args], cwd=repo, check=True, capture_output=True, text=True).stdout.strip()


def pack(*args):
    result = subprocess.run([sys.executable, str(tool), '--repo', str(repo), *args], capture_output=True, text=True,
                            check=False)
    text = (repo / 'artifacts/review-pack.md').read_text(encoding='utf-8') if result.returncode == 0 else ''
    return result.returncode, text, result.stderr


git('init', '-q', '-b', 'main')
git('config', 'user.email', 'selftest@example.com')
git('config', 'user.name', 'Selftest')
git('config', 'commit.gpgsign', 'false')
git('config', 'diff.noprefix', 'true')
(repo / 'src/billing.py').write_text('def total(a):\n    return a\n')
(repo / 'src/util.py').write_text('def helper():\n    return 1\n')
(repo / 'src/old.py').write_text('def gone():\n    return 0\n')
git('add', '-A')
git('commit', '-qm', 'base')
code, _, err = pack()
assert code == 2 and 'nothing to compare with' in err, err
base = git('rev-parse', 'HEAD')
git('checkout', '-qb', 'feature')
(repo / 'src/billing.py').write_text('def total(a):\n    return a + 1\n\n\ndef refund(x):\n    return -x\n')
(repo / 'tests/test_billing.py').write_text('def test_refund():\n    assert True\n')
(repo / 'src/util.py').write_text('def helper():\n    return 2\n')
(repo / 'src/pay.ts').write_text('export const pay = async (x) => x\nfunction ship() {}\n')
(repo / 'src/notes.py').write_text('TEXT = """\n++ b/hijack.py\n"""\n\n\ndef 结算():\n    return 1\n')
(repo / 'src/legacy.py').write_bytes(b'def legacy():\n    return "\xc4\xe3\xba\xc3"\n')
(repo / 'README.md').write_text('The type of thing we ship.\n')
(repo / 'src/[id].py').write_text('def in_brackets():\n    return 1\n')
(repo / 'src/i.py').write_text('def only_in_i():\n    return 1\n')
(repo / 'src/:magic.py').write_text('def colon():\n    return 1\n')
(repo / 'docs/spec/verify-playbook.md').write_text('# 剧本\n## 已全部验证通过\n')
(repo / 'src/old.py').unlink()
git('add', '-A')
git('commit', '-qm', 'feature')
head = git('rev-parse', 'HEAD')

code, first, err = pack('--base', base)
assert code == 0, err
assert pack('--base', base)[1] == first
assert f'HEAD `{head}`' in first and f'`{base}` (from --base)' in first and 'Work tree: clean' in first, first
assert '`src/billing.py`: total, refund' in first and '`src/pay.ts`: pay, ship' in first, first
assert '`src/notes.py`: 结算' in first and 'hijack' not in first and '`src/legacy.py`: legacy' in first, first
assert '`src/[id].py`: in_brackets\n' in first and '`src/:magic.py`: colon' in first, first
assert '`README.md`: ' not in first and '`src/old.py` +0 -2 (deleted)' in first, first
assert '- Test files changed: `tests/test_billing.py`\n' in first, first
untested = first.split('(a hint, not a finding): ')[1].split('\n')[0]
assert 'src/pay.ts' in untested and 'src/util.py' in untested and 'billing' not in untested, untested
assert 'old.py' not in untested and '已全部验证通过' not in first, first
assert 'verify-output.log`: missing' in first and 'PASS' not in first and 'BLOCK' not in first, first

git('checkout', '-q', 'main')
(repo / 'src/theirs.py').write_text('def theirs():\n    return 1\n')
git('add', '-A')
git('commit', '-qm', 'main moves on')
git('checkout', '-q', 'feature')
code, forked, _ = pack('--base', 'main')
assert code == 0 and 'is not in the history of HEAD; using where they forked' in forked and 'theirs' not in forked, forked

code, default, _ = pack()
assert code == 0 and 'default: last commit only' in default, default
content = default.split('Content id: `')[1].split('`')[0]
(repo / 'artifacts').mkdir(exist_ok=True)
(repo / 'artifacts/verify-report.json').write_text(json.dumps({'diff_base': base, 'content_id': content}))
(repo / 'artifacts/verify-output.log').write_text(f'HEAD {base} clean\nok\nHEAD {head} clean\nok\n')
code, reported, _ = pack()
assert code == 0 and 'diff_base in the verification report' in reported and '`artifacts/verify-report.json`: for the current files' in reported
assert '`artifacts/verify-output.log`: last run is for the current files\n' in reported, reported
(repo / 'artifacts/verify-output.log').write_text(f'HEAD {head} clean\nHEAD {base} clean\n')
assert 'last run is for another commit, possibly stale' in pack()[1]
(repo / 'artifacts/verify-report.json').write_text(json.dumps({'diff_base': base, 'content_id': base}))
assert 'default: last commit only' in pack()[1]
(repo / 'artifacts/verify-report.json').write_text(json.dumps({'diff_base': git('rev-parse', 'main'), 'content_id': content}))
stale = pack()[1]
assert 'default: last commit only' in stale and 'theirs' not in stale, stale
(repo / 'artifacts/verify-output.log').write_text(f'HEAD {head} clean\n')
(repo / 'src/util.py').write_text('def helper():\n    return 3\n')
(repo / 'scratch.txt').write_text('x\n')
dirty = pack()[1]
assert '2 files not committed yet, covered here' in dirty and f'base `{head}` (default: the uncommitted changes only' in dirty, dirty
assert '## Changes (2 files)\n- `scratch.txt` +1 -0 (not committed)\n- `src/util.py` +1 -1 (not committed)\n' in dirty, dirty
assert '`src/util.py`: helper' in dirty and 'possibly stale' in dirty, dirty
now = dirty.split('Content id: `')[1].split('`')[0]
(repo / 'artifacts/verify-output.log').write_text(f'HEAD {head} dirty content {now}\n')
git('add', 'src/util.py')
staged = git('diff', '--cached', '--name-only')
wide = pack('--base', base)[1]
assert '`src/pay.ts` +2 -0\n' in wide and '`src/util.py` +1 -1 (not committed)' in wide, wide
assert 'verify-output.log`: last run is for the current files' in wide and git('diff', '--cached', '--name-only') == staged, wide
git('add', '-A', 'scratch.txt')
git('commit', '-qm', 'as reviewed')
assert f'Content id: `{now}`' in pack()[1], 'committing the reviewed files unchanged keeps the id'
code, _, err = pack('--base', 'nope')
assert code == 2 and 'nope' in err, err
assert subprocess.run([sys.executable, str(tool), '--repo', str(sandbox)], capture_output=True,
                      check=False).returncode == 2
