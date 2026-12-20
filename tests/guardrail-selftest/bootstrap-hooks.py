"""Run the packaged bootstrap commands against real Git commits."""

import os
from pathlib import Path
import re
import subprocess
import sys


skill, sandbox = map(Path, sys.argv[1:])
assets = Path(os.environ['MAUS_RUNTIME_HOME'])
procedure = (skill / 'procedures/bootstrap.md').read_text()
detect, activate = re.findall(r'^```sh\n(.*?)^```$', procedure, re.M | re.S)
gate_dir = assets / 'guardrails'
env = {
    **os.environ,
    'SRC': str(assets),
    'MAUS_GATE_HOME': str(gate_dir),
    'PATH': f"{gate_dir}:{os.environ.get('PATH', '')}",
    'GIT_CONFIG_GLOBAL': os.devnull,
    'GIT_CONFIG_NOSYSTEM': '1',
}


def run(repo, *args, check=True, **extra_env):
    return subprocess.run(args, cwd=repo, env={**env, **extra_env}, text=True,
                          capture_output=True, check=check)


def bootstrap(repo, expected):
    mode = run(repo, 'sh', '-c', detect).stdout.strip()
    assert mode == expected, (repo, mode)
    if not (repo / '.maus/policy.json').exists():
        (repo / '.maus').mkdir(parents=True, exist_ok=True)
        (repo / '.maus/policy.json').write_text('{"level": "standard", "modules": ["gate", "security:light"]}\n')
    run(repo, 'sh', '-c', activate, hook_mode=mode)


def commit(repo, *, error=None):
    run(repo, 'git', 'add', '.maus')
    result = run(repo, 'git', 'commit', '-qm', 'Exercise hooks', '--allow-empty', check=False)
    if error is None:
        assert result.returncode == 0, result.stderr
    else:
        assert result.returncode != 0 and error in result.stderr, result.stderr


for case in ('fresh', 'custom', 'default-active', 'connected'):
    repo = sandbox / f'bootstrap-{case}'
    repo.mkdir()
    run(repo, 'git', 'init', '-q')
    for key, value in [('user.name', 'Trial'), ('user.email', 'trial@example.test'), ('commit.gpgsign', 'false')]:
        run(repo, 'git', 'config', key, value)
    team_hook = None
    if case in ('custom', 'default-active'):
        if case == 'custom':
            run(repo, 'git', 'config', 'core.hooksPath', 'team hooks')
        team_hook = repo / run(repo, 'git', 'rev-parse', '--git-path', 'hooks/pre-commit').stdout.strip()
        team_hook.parent.mkdir(parents=True, exist_ok=True)
        team = '#!/bin/sh\necho run >> .git/team-runs\nif test -f .git/hold; then echo TEAM-HOLD >&2; exit 1; fi\n'
        team_hook.write_text(team)
        team_hook.chmod(0o755)
    if case == 'connected':
        bootstrap(repo, 'default')
    bootstrap(repo, 'default' if case == 'fresh' else 'keep')
    if team_hook:
        assert team_hook.read_text() == team
        commit(repo)
        assert (repo / '.git/team-runs').read_text().splitlines() == ['run']
        # Simulate the repo owner connecting the gate at the existing success exit.
        team_hook.write_text(team + 'exec maus-gate commit\n')
        chain = team_hook.read_bytes()
        bootstrap(repo, 'keep')
        assert team_hook.read_bytes() == chain
        hold = repo / '.git/hold'
        hold.touch()
        commit(repo, error='TEAM-HOLD')
        hold.unlink()
    commit(repo)
    (repo / '.maus/policy.json').write_text('level=invalid\n')
    commit(repo, error='Invalid .maus/policy.json')
    if team_hook:
        assert (repo / '.git/team-runs').read_text().splitlines() == ['run'] * 4
    print(f'PASS {case}')
