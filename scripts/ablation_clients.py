"""How scripts/ablation.py drives each command-line client: install, start, read back, and stop in time."""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

PLUGIN = 'make-a-useful-slop'
TOOLS = ('Read', 'Write', 'Edit', 'Glob', 'Grep', 'Skill', 'Agent', 'Bash')


def events(text):
    for line in text.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict):
            yield event


def procedures_in(value):
    return set(re.findall(r'procedures/([a-z-]+)\.md', json.dumps(value)))


def is_maus(value):
    """The skill was started or one of its files was read."""
    return bool(re.search(rf'skills/{PLUGIN}/|"skill": "(?:{PLUGIN}|maus)[":]', json.dumps(value)))


def blank():
    return {'reply': '', 'usd': 0.0, 'tokens': 0, 'turns': 0, 'error': 'no result event', 'opened': [], 'fired': False, 'model': ''}


def arm_env(root, dropped):
    keep = {k: v for k, v in os.environ.items() if not k.startswith(('CLAUDE_CODE_', 'MAUS_', *dropped))
            and k != 'CLAUDECODE'}
    if root:
        keep |= {'MAUS_CONFIG_DIR': str(root / 'config'), 'MAUS_RUNTIME_HOME': str(root / 'rt'),
                 'PATH': f'{root / "home/.local/bin"}{os.pathsep}{os.environ["PATH"]}'}
    return keep


class Claude:
    target = 'claude-plugin'
    in_usd = True

    def ready(self):
        probe = subprocess.run(['claude', 'auth', 'status'], env=self.env(None), capture_output=True, text=True,
                               check=False)
        if '"loggedIn": true' not in probe.stdout and not os.environ.get('ANTHROPIC_API_KEY'):
            raise SystemExit('The claude command is not logged in; run "claude auth login" in a terminal first.')

    def place(self, root, workspace):
        pass

    def env(self, root):
        return arm_env(root, ())

    def command(self, prompt, model, root, cap, timeout):
        settings = {'sandbox': {'enabled': True, 'autoAllowBashIfSandboxed': True, 'allowUnsandboxedCommands': False}}
        cmd = ['claude', '-p', prompt, '--model', model, '--setting-sources', '', '--strict-mcp-config',
               '--settings', json.dumps(settings), '--permission-mode', 'dontAsk', '--allowedTools', ','.join(TOOLS),
               '--no-session-persistence', '--output-format', 'stream-json', '--verbose', '--max-budget-usd', str(cap)]
        if root:
            cmd += ['--plugin-dir', str(root / 'market' / PLUGIN)]
        return cmd

    def read(self, text):
        got, opened = blank(), set()
        for event in events(text):
            kind = event.get('type')
            if kind == 'system' and event.get('subtype') == 'init':
                got['model'] = event.get('model', '')
            elif kind == 'assistant':
                for block in (event.get('message') or {}).get('content') or []:
                    if isinstance(block, dict) and block.get('type') == 'tool_use':
                        opened |= procedures_in(block.get('input'))
                        got['fired'] |= is_maus(block.get('input'))
            elif kind == 'result':
                got |= {'reply': event.get('result') or '', 'usd': event.get('total_cost_usd') or 0.0,
                        'turns': event.get('num_turns') or 0,
                        'error': str(event.get('subtype') or 'error') if event.get('is_error') else ''}
        return got | {'opened': sorted(opened)}

    def loaded(self, root, workspace):
        """The client reports what it loaded before it ever contacts the API, so an invalid key is enough."""
        env = self.env(root) | {'ANTHROPIC_API_KEY': 'invalid'}
        proc = subprocess.run(self.command('hi', 'opus', root, 0.01, 60), cwd=workspace, env=env, capture_output=True,
                              text=True, stdin=subprocess.DEVNULL, timeout=120, check=False)
        init = next((e for e in events(proc.stdout) if e.get('subtype') == 'init'), None)
        if init is None or self.read(proc.stdout)['usd']:
            raise SystemExit(f'unexpected start: {proc.stderr[-400:]}')
        return {'maus': PLUGIN in [p.get('name') for p in init.get('plugins', [])], 'strays': [],
                'reframe': 'Reframe' in proc.stdout}


class Agy:
    """Antigravity CLI. It has no switch to ignore the user's own plugins and skills, hence a home of its own."""
    target = 'antigravity'
    in_usd = False
    five_hour_floor = 0.05

    @property
    def home(self):
        return Path(os.environ.get('MAUS_ABLATION_AGY_HOME') or Path.home() / '.cache/maus-ablation/agy-home')

    def env(self, root):
        # GEMINI_API_KEY would move the bill from the plan's quota to a paid key.
        return arm_env(root, ('ANTIGRAVITY_', 'AGY_', 'GEMINI_')) | {
            'HOME': str(self.home), 'AGY_CLI_DISABLE_AUTO_UPDATE': '1'}

    def ready(self):
        self.home.mkdir(parents=True, exist_ok=True, mode=0o700)
        probe = subprocess.run(['agy', 'login', '--status'], env=self.env(None), capture_output=True, text=True,
                               stdin=subprocess.DEVNULL, timeout=60, check=False)
        if probe.returncode:
            raise SystemExit(f'Sign in once for the test home, in a terminal:\n  HOME="{self.home}" agy login')

    def place(self, root, workspace):
        if not root:
            return
        plugin = workspace / '.agents' / 'plugins' / PLUGIN
        shutil.copytree(root / 'market' / PLUGIN, plugin)
        (plugin / 'mcp_config.json').unlink(missing_ok=True)
        with (workspace / '.git/info/exclude').open('a', encoding='utf-8') as fh:
            fh.write('.agents/\n')

    def command(self, prompt, model, root, cap, timeout):
        # No USD cap exists here; the time limit and the quota floor are the ceilings.
        settings = {'toolPermission': 'proceed-in-sandbox', 'enableTerminalSandbox': True, 'useG1Credits': False,
                    'permissions': {'allow': [f'read_file({root})'] if root else [], 'deny': ['read_url(*)']}}
        return ['agy', '-p', prompt, '--model', model, '--mode', 'accept-edits', '--sandbox', '--no-server',
                '--settings', json.dumps(settings), '--output-format', 'stream-json', '--print-timeout', f'{timeout}s']

    def read(self, text):
        got, opened = blank(), set()
        for event in events(text):
            body = event.get(event.get('event') or '') or {}
            if event.get('event') == 'init':
                got['model'] = body.get('model', '')
            elif event.get('event') == 'step_update':
                opened |= procedures_in((body.get('tool_info') or {}).get('parameters'))
                got['fired'] |= is_maus((body.get('tool_info') or {}).get('parameters'))
                got['turns'] += body.get('step_type') == 'agent_response' and body.get('state') == 'DONE'
            elif event.get('event') == 'result':
                status = body.get('status')
                got |= {'reply': body.get('response') or '', 'tokens': (body.get('usage') or {}).get('total_tokens') or 0,
                        'error': '' if status == 'SUCCESS' else str(body.get('error') or status)[:300]}
        return got | {'opened': sorted(opened)}

    def ask(self, *args, root=None, cwd=None):
        """Subcommands and slash commands answer locally, without a model call."""
        proc = subprocess.run(['agy', *args, '--output-format', 'json'], cwd=cwd, env=self.env(root),
                              capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=90, check=False)
        try:
            return json.loads(proc.stdout)['command']['data']
        except (ValueError, KeyError, TypeError):
            raise SystemExit(f'agy {" ".join(args)}: {(proc.stdout + proc.stderr)[-300:]}') from None

    def quota(self):
        """Share of the Gemini plan quota still free: (this week, these five hours)."""
        left = {b.get('id'): b.get('remaining_fraction') for g in self.ask('usage')['groups'] for b in g['buckets']}
        week, hours = left.get('gemini-weekly'), left.get('gemini-5h')
        if week is None or hours is None:
            raise SystemExit('agy usage no longer reports the Gemini quota; not starting runs without a ceiling')
        return week, hours

    def loaded(self, root, workspace):
        skills = self.ask('-p', '/skills', root=root, cwd=workspace)['skills']
        hooks = self.ask('-p', '/hooks', root=root, cwd=workspace)['hooks']
        inside = str(workspace.resolve())
        mine = [s for s in skills if not s.get('builtin')]
        strays = [s['name'] for s in mine if not str(Path(s['path']).resolve()).startswith(inside)]
        strays += [h['name'] for h in hooks if not str(Path(h['source']).resolve()).startswith(inside)]
        has_skill = any(s['name'] == f'{PLUGIN}:{PLUGIN}' for s in mine)
        return {'maus': has_skill and bool(hooks), 'strays': strays, 'reframe': self.session_note(root, workspace)}

    def session_note(self, root, workspace):
        """What the plugin injects is only visible to the model, so ask the installed hook directly."""
        if not root:
            return False
        event = json.dumps({'hookEventName': 'SessionStart', 'cwd': str(workspace)})
        proc = subprocess.run([sys.executable, '-B', 'hooks/maus_hook.py'], input=event, env=self.env(root),
                              cwd=workspace / '.agents/plugins' / PLUGIN, capture_output=True, text=True, timeout=60,
                              check=False)
        return 'Reframe' in proc.stdout


def client_for(model):
    return Agy() if model.startswith('gemini') else Claude()
