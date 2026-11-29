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
assert code == 2 and '基线' in err, err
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
assert f'HEAD `{head}`' in first and f'`{base}`（参数指定）' in first and '工作区：干净' in first, first
assert '`src/billing.py`：total、refund' in first and '`src/pay.ts`：pay、ship' in first, first
assert '`src/notes.py`：结算' in first and 'hijack' not in first and '`src/legacy.py`：legacy' in first, first
assert '`src/[id].py`：in_brackets\n' in first and '`src/:magic.py`：colon' in first, first
assert '`README.md`：' not in first and '`src/old.py` +0 -2（已删除）' in first, first
assert '- 改了的测试文件：`tests/test_billing.py`\n' in first, first
untested = first.split('（仅提示，不算问题）：')[1].split('\n')[0]
assert 'src/pay.ts' in untested and 'src/util.py' in untested and 'billing' not in untested, untested
assert 'old.py' not in untested and '已全部验证通过' not in first, first
assert 'verify-output.log`：不存在' in first and 'PASS' not in first and 'BLOCK' not in first, first

git('checkout', '-q', 'main')
(repo / 'src/theirs.py').write_text('def theirs():\n    return 1\n')
git('add', '-A')
git('commit', '-qm', 'main moves on')
git('checkout', '-q', 'feature')
code, forked, _ = pack('--base', 'main')
assert code == 0 and '不在 HEAD 的历史上，改用两者的分叉点' in forked and 'theirs' not in forked, forked

code, default, _ = pack()
assert code == 0 and '默认：只看最后一次提交' in default, default
(repo / 'artifacts').mkdir(exist_ok=True)
(repo / 'artifacts/verify-report.json').write_text(json.dumps({'diff_base': base, 'head_sha': head}))
(repo / 'artifacts/verify-output.log').write_text(f'HEAD {base} clean\nok\nHEAD {head} clean\nok\n')
code, reported, _ = pack()
assert code == 0 and '验证报告里的 diff_base' in reported and '`artifacts/verify-report.json`：对应当前版本' in reported
assert '`artifacts/verify-output.log`：最后一轮对应当前版本\n' in reported, reported
(repo / 'artifacts/verify-output.log').write_text(f'HEAD {head} clean\nHEAD {base} clean\n')
assert '最后一轮的表头不是当前版本，可能过期' in pack()[1]
(repo / 'artifacts/verify-report.json').write_text(json.dumps({'diff_base': base, 'head_sha': base}))
assert '默认：只看最后一次提交' in pack()[1]
(repo / 'artifacts/verify-report.json').write_text(json.dumps({'diff_base': git('rev-parse', 'main'), 'head_sha': head}))
stale = pack()[1]
assert '默认：只看最后一次提交' in stale and 'theirs' not in stale, stale
(repo / 'artifacts/verify-output.log').write_text(f'HEAD {head} clean\n')
(repo / 'src/util.py').write_text('def helper():\n    return 3\n')
(repo / 'scratch.txt').write_text('x\n')
dirty = pack()[1]
assert '有未提交改动' in dirty and '`src/util.py` +1 -1' in dirty and '`scratch.txt`（新文件，未跟踪）' in dirty, dirty
assert '当时或现在工作区有未提交改动' in dirty, dirty
code, _, err = pack('--base', 'nope')
assert code == 2 and 'nope' in err, err
assert subprocess.run([sys.executable, str(tool), '--repo', str(sandbox)], capture_output=True,
                      check=False).returncode == 2
