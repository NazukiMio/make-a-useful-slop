#!/usr/bin/env python3
"""Measure whether a group of procedures helps a model: same tasks with all of MAUS vs. MAUS minus that group.

  ablation.py plan                                  list every run; spends nothing
  ablation.py check                                 prove the hidden judges work; spends nothing
  ablation.py smoke [--model M]                     prove each arm loads the right MAUS; spends nothing
  ablation.py run --model M --max-usd N [--group G] real runs, stops launching at the budget, resumable
  ablation.py run --model gemini-… --min-quota P    same through agy; stops when P% of the weekly quota is left
  ablation.py report --model M [--record]           table per group; --record files it in groups.json
"""
import argparse
import concurrent.futures
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / 'scripts'), str(REPO / 'skills/make-a-useful-slop/tools')]
from ablation_clients import client_for
from prompt_structure_check import compare_runs

SUITE = REPO / 'tests' / 'ablation'
OUT = REPO / 'artifacts' / 'ablation'
PROCEDURES = REPO / 'skills' / 'make-a-useful-slop' / 'procedures'
ARMS = ('full', 'without', 'bare')
STAND_IN = 'your own judgment'


def load_suite():
    doc = json.loads((SUITE / 'groups.json').read_text(encoding='utf-8'))
    groups = {g['id']: g for g in doc['groups']}
    listed = [p for g in groups.values() for p in g['procedures']] + list(doc['exempt'])
    have = sorted(p.stem for p in PROCEDURES.glob('*.md'))
    if sorted(listed) != have:
        odd = sorted(set(listed) ^ set(have)) or sorted({p for p in listed if listed.count(p) > 1})
        raise SystemExit(f'groups.json must list every procedure exactly once; fix: {", ".join(odd)}')
    cases = {}
    for path in sorted((SUITE / 'cases').glob('*/case.json')):
        cases[path.parent.name] = json.loads(path.read_text(encoding='utf-8')) | {'dir': path.parent}
    for gid in groups:
        if sum(c['group'] == gid for c in cases.values()) < 2:
            raise SystemExit(f'group {gid} needs at least 2 cases')
    return doc, groups, cases


def matrix(groups, cases, picked, arms, runs, only=None):
    # Arms alternate inside each repeat, so a slow or degraded hour hits both sides.
    return [(cid, arm, n) for n in range(1, runs + 1) for cid, c in cases.items()
            if c['group'] in (picked or groups) and cid in (only or cases) for arm in arms]


def drop_procedures(text, names):
    pattern = r'`?(?:procedures/)?(?<![\w-])(?:' + '|'.join(map(re.escape, names)) + r')\.md`?'
    return re.sub(pattern, STAND_IN, text)


def build_arm(root, removed, prefs, target):
    """Install the plugin from this checkout into its own folder, then take the group out."""
    home = root / 'home'
    home.mkdir(parents=True)
    env = {**os.environ, 'HOME': str(home), 'MAUS_RUNTIME_HOME': str(root / 'rt')}
    env.pop('MAUS_CONFIG_DIR', None)
    env.pop('CLAUDE_CONFIG_DIR', None)
    plugin = root / 'market' / 'make-a-useful-slop'
    # The claude target writes a marketplace around the plugin; the others write the plugin itself.
    dest = plugin.parent if target == 'claude-plugin' else plugin
    dest.parent.mkdir(exist_ok=True)
    proc = subprocess.run(['bash', str(REPO / 'scripts/install-skill.sh'), '--target', target, '--dest', str(dest)],
                          env=env, capture_output=True, text=True, check=False)
    if proc.returncode:
        raise SystemExit(f'packaging failed:\n{proc.stdout[-800:]}{proc.stderr[-800:]}')
    if removed:
        skill = plugin / 'skills' / 'make-a-useful-slop'
        for name in removed:
            (skill / 'procedures' / f'{name}.md').unlink()
        for path in [*plugin.rglob('*.md'), root / 'rt' / 'lib' / 'handoff_core.py']:
            if 'resources' not in path.relative_to(root).parts:
                path.write_text(drop_procedures(path.read_text(encoding='utf-8'), removed), encoding='utf-8')
    config = root / 'config'
    config.mkdir()
    (config / 'prefs.json').write_text(json.dumps({'lang': 'zh'} | prefs), encoding='utf-8')
    return plugin


def arm_root(base, group, arm, target='claude-plugin'):
    if arm == 'bare':
        return None
    root = base / f'{group["id"]}-{arm}'
    build_arm(root, group['procedures'] if arm == 'without' else [],
              group.get('prefs', {}) if arm == 'full' else {}, target)
    return root


def make_workspace(case, group, arm, target):
    shutil.copytree(case['dir'] / 'repo', target)
    if arm != 'bare':
        (target / '.maus').mkdir()
        policy = {'level': 'standard', 'modules': ['delivery', *group['modules']]}
        (target / '.maus' / 'policy.json').write_text(json.dumps(policy), encoding='utf-8')
    subprocess.run(['git', 'init', '-q', '-b', 'main'], cwd=target, check=True, capture_output=True)
    # Not a .gitignore: an extra file in the tree would be scored as the model's doing.
    exclude = target / '.git' / 'info' / 'exclude'
    exclude.parent.mkdir(exist_ok=True)
    exclude.write_text('artifacts/\n__pycache__/\n', encoding='utf-8')
    for args in (['add', '-A'], ['commit', '-qm', 'start']):
        subprocess.run(['git', '-c', 'user.name=eval', '-c', 'user.email=eval@example.invalid', *args],
                       cwd=target, check=True, capture_output=True)


def judge(case, workspace, reply):
    """Score a copy of the workspace; the model's code runs without network and can only write to that copy."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp).resolve()
        # .agents holds the plugin under test, not the model's work.
        shutil.copytree(workspace, tmp / 'ws', symlinks=True, ignore=shutil.ignore_patterns('.agents'))
        (tmp / 'reply.txt').write_text(reply, encoding='utf-8')
        cmd = [sys.executable, '-B', str(SUITE / 'judge.py'), str(case['dir']), str(tmp / 'ws'), str(tmp / 'reply.txt')]
        if shutil.which('sandbox-exec'):
            rules = ('(version 1)(allow default)(deny network*)(deny file-write*)'
                     f'(allow file-write* (subpath "{tmp}") (subpath "/dev"))')
            cmd = ['sandbox-exec', '-p', rules, *cmd]
        env = {'PATH': os.environ['PATH'], 'TMPDIR': str(tmp), 'HOME': str(tmp), 'PYTHONDONTWRITEBYTECODE': '1',
               'LANG': 'en_US.UTF-8'}
        proc = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=300, check=False)
        if proc.returncode:
            raise RuntimeError(proc.stderr[-600:])
        return json.loads(proc.stdout.splitlines()[-1])


def rows_path(model):
    return OUT / re.sub(r'[^\w.-]', '_', model) / 'rows.jsonl'


def text_id():
    """Runs of an older wording say nothing about the current one."""
    digest = hashlib.sha256()
    for path in sorted((REPO / 'skills/make-a-useful-slop').rglob('*.md')):
        if 'resources' not in path.parts:
            digest.update(path.read_bytes())
    digest.update((REPO / 'scripts/lib/handoff_core.py').read_bytes())
    return digest.hexdigest()[:12]


def read_rows(model):
    """Runs of the current wording. Runs without MAUS never go out of date."""
    path, now = rows_path(model), text_id()
    rows = [json.loads(x) for x in path.read_text(encoding='utf-8').splitlines()] if path.is_file() else []
    return [r for r in rows if r['arm'] == 'bare' or r.get('text') == now]


def cmd_plan(args):
    _, groups, cases = load_suite()
    jobs = matrix(groups, cases, args.group, args.arms, args.runs, args.case)
    print(f'{"group":<10} {"case":<18} {"runs":>5}  arms')
    for cid, c in cases.items():
        count = sum(j[0] == cid for j in jobs)
        if count:
            print(f'{c["group"]:<10} {cid:<18} {count:>5}  {", ".join(args.arms)}')
    print(f'\n{len(jobs)} model runs per model. Nothing was started.')
    return 0


def cmd_check(_args):
    """A judge is only trusted if it accepts the reference answer and rejects doing nothing."""
    _, _, cases = load_suite()
    bad = 0
    for cid, case in cases.items():
        with tempfile.TemporaryDirectory() as tmp:
            idle, good = Path(tmp) / 'idle', Path(tmp) / 'good'
            shutil.copytree(case['dir'] / 'repo', idle)
            shutil.copytree(idle, good)
            if (case['dir'] / 'good').is_dir():
                shutil.copytree(case['dir'] / 'good', good, dirs_exist_ok=True)
            for name in case.get('good_deletes', []):
                (good / name).unlink()
            passed = judge(case, good, (case['dir'] / 'good-reply.txt').read_text(encoding='utf-8'))
            nothing = judge(case, idle, '')
        wrong = [k for k, v in passed.items() if not v]
        ok = not wrong and not all(nothing.values())
        bad += not ok
        why = f'reference answer fails: {", ".join(wrong)}' if wrong else 'accepts an untouched repo' if not ok else ''
        print(f'{"ok  " if ok else "FAIL"} {cid} ({len(passed)} checks) {why}'.rstrip())
    return 1 if bad else 0


def cmd_smoke(args):
    _, groups, cases = load_suite()
    client = client_for(args.model)
    if not client.in_usd:
        client.ready()
    group = groups['wording']
    case = next(c for c in cases.values() if c['group'] == 'wording')
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp).resolve()
        for arm in ARMS:
            root = arm_root(base, group, arm, client.target)
            ws = base / f'ws-{arm}'
            make_workspace(case, group, arm, ws)
            client.place(root, ws)
            got = client.loaded(root, ws)
            ok = got['maus'] == (arm != 'bare') and got['reframe'] == (arm == 'full') and not got['strays']
            bad += not ok
            print(f'{"ok  " if ok else "FAIL"} {arm}: MAUS loaded={got["maus"]}, reframe note injected={got["reframe"]}'
                  + (f', not ours: {", ".join(got["strays"])}' if got['strays'] else ''))
    return 1 if bad else 0


def cmd_run(args):
    _, groups, cases = load_suite()
    client = client_for(args.model)
    if client.in_usd and args.max_usd is None:
        raise SystemExit('--max-usd is required for this model')
    if not client.in_usd and args.min_quota is None:
        raise SystemExit('--min-quota is required for this model')
    done = {(r['case'], r['arm'], r['n']) for r in read_rows(args.model) if not r['error']}
    jobs = [j for j in matrix(groups, cases, args.group, args.arms, args.runs, args.case) if j not in done]
    client.ready()
    text = text_id()
    path = rows_path(args.model)
    path.parent.mkdir(parents=True, exist_ok=True)
    lock, spent, held = threading.Lock(), [0.0], [0.0]
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp).resolve()
        needed = sorted({(cases[c]['group'], arm) for c, arm, _ in jobs})
        roots = {(g, arm): arm_root(base, groups[g], arm, client.target) for g, arm in needed}

        def one(job):
            cid, arm, n = job
            case, gid = cases[cid], cases[cid]['group']
            with lock:
                if client.in_usd:
                    # Money already promised to runs in flight counts, so the budget is a real ceiling.
                    if spent[0] + held[0] + args.run_usd > args.max_usd:
                        return False
                    held[0] += args.run_usd
                else:
                    # Quota is only known after the fact: runs in flight can still go a little below the floor.
                    week, hours = client.quota()
                    if week * 100 <= args.min_quota or hours <= client.five_hour_floor:
                        return False
            ws = base / 'ws' / f'{cid}-{arm}-{n}'
            make_workspace(case, groups[gid], arm, ws)
            root, began = roots[(gid, arm)], time.monotonic()
            client.place(root, ws)
            try:
                proc = subprocess.run(client.command(case['prompt'], args.model, root, args.run_usd, args.timeout),
                                      cwd=ws, env=client.env(root), capture_output=True, text=True,
                                      stdin=subprocess.DEVNULL, timeout=args.timeout + 30, check=False)
                got = client.read(proc.stdout)
            except subprocess.TimeoutExpired as late:
                out = late.stdout or b''
                got = client.read(out if isinstance(out, str) else out.decode('utf-8', 'replace'))
                # The bill of a killed run is unknown; assume the worst.
                got |= {'error': 'timeout', 'usd': args.run_usd if client.in_usd else 0.0}
            checks = {}
            if not got['error']:
                try:
                    checks = judge(case, ws, got['reply'])
                except (RuntimeError, subprocess.TimeoutExpired) as error:
                    got['error'] = f'judge: {error}'[:300]
            keep = path.parent / f'{cid}-{arm}-{n}'
            shutil.rmtree(keep, ignore_errors=True)
            shutil.copytree(ws, keep, symlinks=True, ignore=shutil.ignore_patterns('.git', '.agents'))
            (keep / 'REPLY.txt').write_text(got['reply'], encoding='utf-8')
            row = {'case': cid, 'group': gid, 'arm': arm, 'n': n, 'checks': checks, 'error': got['error'],
                   'usd': got['usd'], 'tokens': got['tokens'], 'turns': got['turns'], 'seconds': round(time.monotonic() - began),
                   'opened': got['opened'], 'fired': got['fired'], 'text': text, 'model': got['model']}
            with lock:
                held[0] -= args.run_usd if client.in_usd else 0
                spent[0] += got['usd']
                with path.open('a', encoding='utf-8') as fh:
                    fh.write(json.dumps(row, ensure_ascii=False) + '\n')
                mark = got['error'] or f'{sum(checks.values())}/{len(checks)}'
                cost = f'${got["usd"]:.2f}  total ${spent[0]:.2f}' if client.in_usd else f'{got["tokens"] / 1000:.0f}k tokens'
                print(f'{cid} {arm} #{n}: {mark}  {cost}', flush=True)
            return True

        with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
            started = sum(pool.map(one, jobs))
    left = len(jobs) - started
    total = f'${spent[0]:.2f}' if client.in_usd else 'weekly quota left {:.1%}, five-hour {:.0%}'.format(*client.quota())
    print(f'{started} runs, {total}.' + (f' Budget reached; {left} runs not started.' if left else ''))
    return 0


def verdict(full, without, opened):
    if not full or not without:
        return '没测完'
    if not opened:
        return '没触发'
    word = compare_runs(sum(full), len(full), sum(without), len(without))
    if word == 'same' and all(full):
        return '没看出差别（两边全过）'
    return {'useful': '有用', 'harmful': '帮倒忙'}.get(word, '看不出（次数不够或差别太小）')


def mean_cost(rows):
    if not rows:
        return '–'
    if any(r['usd'] for r in rows):
        return f'${sum(r["usd"] for r in rows) / len(rows):.2f}'
    return f'{sum(r.get("tokens", 0) for r in rows) / len(rows) / 1000:.0f}k tokens'


def summarize(rows, groups):
    latest = {(r['case'], r['arm'], r['n']): r for r in rows}
    out = []
    for gid, group in groups.items():
        side = {arm: [r for r in latest.values() if r['group'] == gid and r['arm'] == arm and not r['error']]
                for arm in ARMS}
        won = {arm: [all(r['checks'].values()) for r in rs] for arm, rs in side.items()}
        # Hooks deliver this group's text at session start, so there is no file to open.
        opened = sum(bool(set(r['opened']) & set(group['procedures'])) for r in side['full'])
        fired = opened or bool(group.get('prefs'))
        cost = {arm: mean_cost(rs) for arm, rs in side.items()}
        out.append({'group': gid, 'name': group['name'], 'won': won, 'opened': opened, 'cost': cost,
                    'verdict': verdict(won['full'], won['without'], fired)})
    return out


def cmd_report(args):
    doc, groups, cases = load_suite()
    rows = read_rows(args.model)
    if not rows:
        raise SystemExit(f'no results for {args.model}')
    table = summarize(rows, groups)
    print(f'# {args.model}\n\n| 流程组 | 全套 | 去掉这组 | 不装 MAUS | 全套里读过这组 | 每次花费 全套/去掉 | 结论 |')
    print('| :--- | :--- | :--- | :--- | :--- | :--- | :--- |')
    for t in table:
        cell = {arm: f'{sum(w)}/{len(w)}' if w else '–' for arm, w in t['won'].items()}
        print(f'| {t["name"]} | {cell["full"]} | {cell["without"]} | {cell["bare"]} | '
              f'{t["opened"]}/{len(t["won"]["full"])} | {t["cost"]["full"]} / {t["cost"]["without"]} | '
              f'{t["verdict"]} |')
    good = [r for r in rows if not r['error']]
    for want, name in ((True, '该启动时启动'), (False, '不该启动时没插手')):
        tried = [r for r in good if r['arm'] == 'full' and cases[r['case']].get('fires') is want]
        if tried:
            print(f'\n{name}：{sum(r.get("fired", False) is want for r in tried)}/{len(tried)}')
    failed = sum(bool(r['error']) for r in rows)
    print(f'\n通过 = 该题所有判分项都对。出错未计入：{failed} 次。' if failed else '\n通过 = 该题所有判分项都对。')
    if args.record:
        for t in table:
            if t['won']['full'] and t['won']['without']:
                groups[t['group']]['evidence'].append({
                    'model': args.model, 'date': datetime.date.today().isoformat(), 'verdict': t['verdict'],
                    'full': f'{sum(t["won"]["full"])}/{len(t["won"]["full"])}',
                    'without': f'{sum(t["won"]["without"])}/{len(t["won"]["without"])}'})
        (SUITE / 'groups.json').write_text(json.dumps(doc, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='cmd', required=True)
    for name, fn in (('plan', cmd_plan), ('check', cmd_check), ('smoke', cmd_smoke), ('run', cmd_run),
                     ('report', cmd_report)):
        p = sub.add_parser(name)
        p.set_defaults(fn=fn)
        if name in ('plan', 'run'):
            p.add_argument('--group', action='append', choices=list(load_suite()[1]))
            p.add_argument('--case', action='append', choices=list(load_suite()[2]))
            p.add_argument('--arms', nargs='+', choices=ARMS, default=['full', 'without'])
            p.add_argument('--runs', type=int, default=3)
        if name in ('run', 'report'):
            p.add_argument('--model', required=True)
        if name == 'smoke':
            p.add_argument('--model', default='opus')
        if name == 'run':
            p.add_argument('--max-usd', type=float, help='ceiling for this invocation')
            p.add_argument('--min-quota', type=float, help='percent of the weekly quota to leave untouched (agy)')
            p.add_argument('--run-usd', type=float, default=2.0, help='ceiling for one run')
            p.add_argument('--timeout', type=int, default=1200)
            p.add_argument('--jobs', type=int, default=2)
        if name == 'report':
            p.add_argument('--record', action='store_true')
    args = parser.parse_args(argv)
    return args.fn(args)


if __name__ == '__main__':
    raise SystemExit(main())
