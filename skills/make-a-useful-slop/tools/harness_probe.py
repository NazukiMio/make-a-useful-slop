#!/usr/bin/env python3
"""Deterministic local CLI/session harness probe and task-typed routing store for MAUS."""

import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True

ROUTING_SCHEMA = 'maus-routing-1'
MAX_FILE_BYTES = 65_536
SESSION_TTL = 30 * 60
MAIN_HARNESS = 'main_harness'

TASK_SLOTS_META = (
    {'id': 'arch', 'label': '总体方案与架构', 'hint': '系统边界、技术选型与长期规划'},
    {'id': 'backend', 'label': '后端与核心工程', 'hint': '服务端逻辑、数据结构与复杂重构'},
    {'id': 'frontend', 'label': '前端界面与交互', 'hint': '视觉审美、排版布局与细节微调'},
    {'id': 'tests_grunt', 'label': '杂活与测试脚本', 'hint': '样板代码、批量脚本与重复排查'},
    {'id': 'review', 'label': '独立只读审稿', 'hint': '建议与编码尽量选用不同模型家族'},
)
TASK_SLOT_IDS = tuple(item['id'] for item in TASK_SLOTS_META)
TRUST_TIERS = ('official-direct', 'vetted-third-party', 'unreviewed')
SECRET_LIKE_KEYS = frozenset({
    'api_key', 'apikey', 'token', 'secret', 'password',
    'authorization', 'cookie', 'access_token', 'private_key',
})
SECRET_VALUE_RE = re.compile(
    r'(?:sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{16,}|github_pat_[A-Za-z0-9_]{16,}|'
    r'AIza[0-9A-Za-z_-]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|Bearer\s+\S{12,})',
    re.IGNORECASE,
)
HARNESS_ID_RE = re.compile(r'^[a-z0-9][a-z0-9._-]{0,39}$')

KNOWN_HARNESSES = (
    {'id': 'claude', 'name': 'Claude Code', 'bins': ('claude',), 'default_trust_tier': 'official-direct'},
    {
        'id': 'codex',
        'name': 'Codex CLI',
        'bins': ('codex',),
        'darwin_fallbacks': ('/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex',),
        'default_trust_tier': 'official-direct',
    },
    {'id': 'gemini', 'name': 'Gemini CLI', 'bins': ('gemini',), 'default_trust_tier': 'official-direct'},
    {'id': 'antigravity', 'name': 'Antigravity', 'bins': (), 'session_prefixes': ('antigravity',), 'default_trust_tier': 'official-direct'},
    {'id': 'opencode', 'name': 'OpenCode CLI', 'bins': ('opencode',), 'default_trust_tier': 'vetted-third-party'},
    {'id': 'aider', 'name': 'Aider CLI', 'bins': ('aider',), 'default_trust_tier': 'vetted-third-party'},
    {'id': 'ollama', 'name': 'Ollama Local', 'bins': ('ollama',), 'default_trust_tier': 'unreviewed'},
)


def default_config_dir():
    """Return MAUS global config dir, honoring absolute MAUS_CONFIG_DIR."""
    override = os.environ.get('MAUS_CONFIG_DIR', '').strip()
    if override and os.path.isabs(override):
        return Path(override)
    xdg = os.environ.get('XDG_CONFIG_HOME', '').strip()
    base = Path(xdg) if xdg and os.path.isabs(xdg) else (Path.home() / '.config')
    return base / 'make-a-useful-slop'


def _assert_safe_target(path):
    p = Path(path)
    if p.is_symlink():
        raise ValueError(f'拒绝符号链接路径: {p}')
    for parent in p.parents:
        if parent.is_symlink():
            raise ValueError(f'拒绝符号链接父目录: {parent}')
        if parent.exists():
            break


def _atomic_write_json(path, payload):
    p = Path(path)
    _assert_safe_target(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, indent=2) + '\n'
    tmp = p.with_name(f'.{p.name}.{os.getpid()}.tmp')
    try:
        tmp.write_text(text, encoding='utf-8')
        os.replace(tmp, p)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def _active_harness_ids(cfg_dir):
    folder = Path(cfg_dir) / 'sessions'
    active = set()
    if folder.is_symlink() or not folder.is_dir():
        return active
    now = time.time()
    try:
        entries = list(folder.glob('*.json'))
    except OSError:
        return active
    for path in entries:
        try:
            if path.is_symlink() or not path.is_file() or path.stat().st_size > 16_384:
                continue
            data = json.loads(path.read_text(encoding='utf-8'))
            if not isinstance(data, dict):
                continue
            updated = float(data.get('updated_at', 0))
            if not (0 <= now - updated < SESSION_TTL):
                continue
            if data.get('phase') in ('started', 'running') and isinstance(data.get('harness'), str):
                active.add(data['harness'].strip().lower())
        except (OSError, ValueError, TypeError):
            continue
    return active


def _probe_binary(spec):
    for cmd in spec.get('bins', ()):
        hit = shutil.which(cmd)
        if hit:
            return hit
    if sys.platform == 'darwin':
        for cand in spec.get('darwin_fallbacks', ()):
            p = Path(cand)
            if p.is_file() and os.access(p, os.X_OK):
                return str(p)
    return ''


def _probe_version(binary):
    if not binary:
        return ''
    try:
        res = subprocess.run([binary, '--version'], capture_output=True, text=True, check=False, timeout=2)
    except (OSError, subprocess.TimeoutExpired):
        return ''
    line = ((res.stdout or '') + '\n' + (res.stderr or '')).strip().splitlines()
    return (line[0].strip()[:80] if line else '')


def probe_harnesses(config_dir=None, *, check_version=False):
    """Detect available local coding CLIs and active MAUS harness sessions without reading credentials."""
    cfg = Path(config_dir) if config_dir else default_config_dir()
    active_ids = _active_harness_ids(cfg)
    out = []
    for spec in KNOWN_HARNESSES:
        hid = spec['id']
        binary = _probe_binary(spec)
        prefixes = spec.get('session_prefixes', (hid,))
        online = any(a == p or a.startswith(f'{p}-') for a in active_ids for p in prefixes)
        version = _probe_version(binary) if (check_version and binary) else ''
        out.append({
            'id': hid,
            'name': spec['name'],
            'installed': bool(binary),
            'online': online,
            'binary': binary,
            'version': version,
            'default_trust_tier': spec['default_trust_tier'],
        })
    return out


def default_routing_doc():
    """Return a clean default disabled 5-slot routing configuration."""
    return {
        'schema': ROUTING_SCHEMA,
        'enabled': False,
        'slots': {
            sid: {
                'harness': MAIN_HARNESS,
                'model': '',
                'trust_tier': 'official-direct',
                'fallback': MAIN_HARNESS,
            }
            for sid in TASK_SLOT_IDS
        },
        'updated_at': '',
    }


def _scan_secrets(obj, path=''):
    if isinstance(obj, dict):
        for k, v in obj.items():
            kl = str(k).strip().lower()
            if kl in SECRET_LIKE_KEYS:
                return f'禁止写入敏感字段: {k}'
            err = _scan_secrets(v, f'{path}.{k}' if path else str(k))
            if err:
                return err
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            err = _scan_secrets(item, f'{path}[{idx}]')
            if err:
                return err
    elif isinstance(obj, str) and SECRET_VALUE_RE.search(obj):
        return f'禁止写入疑似密钥或令牌值（{path or "value"}）'
    return ''


def validate_and_clean_routing(raw):
    """Validate routing payload and return normalized (doc, error_message)."""
    if not isinstance(raw, dict):
        return None, '路由配置必须是 JSON 对象。'
    sec_err = _scan_secrets(raw)
    if sec_err:
        return None, sec_err
    enabled = raw.get('enabled', False)
    if not isinstance(enabled, bool):
        return None, 'enabled 必须是布尔值。'
    raw_slots = raw.get('slots') if isinstance(raw.get('slots'), dict) else {}
    unknown = sorted(set(raw_slots) - set(TASK_SLOT_IDS))
    if unknown:
        return None, f'包含未知任务槽位: {", ".join(unknown)}'

    base = default_routing_doc()
    base['enabled'] = enabled
    for sid in TASK_SLOT_IDS:
        entry = raw_slots.get(sid)
        if entry is None:
            continue
        if not isinstance(entry, dict):
            return None, f'槽位 {sid} 必须是对象。'
        harness = str(entry.get('harness') or MAIN_HARNESS).strip().lower()
        if harness != MAIN_HARNESS and not HARNESS_ID_RE.match(harness):
            return None, f'槽位 {sid} 的工具标识不合法: {harness}'
        model = str(entry.get('model') or '').strip()
        if '\n' in model or '\r' in model or len(model) > 80:
            return None, f'槽位 {sid} 的模型名称须为不超过 80 字符的单行文本。'
        tier = str(entry.get('trust_tier') or 'official-direct').strip()
        if tier not in TRUST_TIERS:
            return None, f'槽位 {sid} 的信任等级只能是 {" / ".join(TRUST_TIERS)}。'
        fallback = str(entry.get('fallback') or MAIN_HARNESS).strip().lower()
        if fallback != MAIN_HARNESS and not HARNESS_ID_RE.match(fallback):
            return None, f'槽位 {sid} 的兜底工具不合法: {fallback}'
        base['slots'][sid] = {
            'harness': harness,
            'model': model,
            'trust_tier': tier,
            'fallback': fallback,
        }
    return base, ''


def global_routing_path(config_dir=None):
    cfg = Path(config_dir) if config_dir else default_config_dir()
    return cfg / 'routing.json'


def project_routing_path(workspace_path):
    if not workspace_path or not isinstance(workspace_path, str) or not workspace_path.strip():
        return None
    raw = Path(workspace_path).expanduser()
    if raw.is_symlink() or not raw.is_dir():
        return None
    ws = raw.resolve()
    maus_dir = ws / '.maus'
    if maus_dir.is_symlink() or (maus_dir.exists() and not maus_dir.is_dir()):
        return None
    cfg = maus_dir / 'routing.local.json'
    if cfg.is_symlink():
        return None
    return cfg


def _load_safe_json(path):
    if path is None:
        return None
    p = Path(path)
    try:
        _assert_safe_target(p)
        if not p.is_file() or p.stat().st_size > MAX_FILE_BYTES:
            return None
        data = json.loads(p.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def read_routing(config_dir=None, workspace_path=''):
    """Read normalized global routing.json merged with optional local `.maus/routing.local.json`."""
    doc = default_routing_doc()
    gdata = _load_safe_json(global_routing_path(config_dir))
    if gdata:
        cleaned, err = validate_and_clean_routing(gdata)
        if not err and cleaned:
            doc = cleaned
            doc['updated_at'] = str(gdata.get('updated_at') or '')
    pdata = _load_safe_json(project_routing_path(workspace_path))
    if pdata:
        cleaned_p, err_p = validate_and_clean_routing(pdata)
        if not err_p and cleaned_p:
            if 'enabled' in pdata:
                doc['enabled'] = cleaned_p['enabled']
            raw_slots = pdata.get('slots') if isinstance(pdata.get('slots'), dict) else {}
            for sid in raw_slots:
                if sid in cleaned_p['slots']:
                    doc['slots'][sid] = cleaned_p['slots'][sid]
            if pdata.get('updated_at'):
                doc['updated_at'] = str(pdata['updated_at'])
    return doc


def save_routing(raw, config_dir=None, workspace_path=''):
    """Validate and atomically save routing configuration; returns (doc, error_message)."""
    cleaned, err = validate_and_clean_routing(raw)
    if err:
        return None, err
    if workspace_path:
        dest = project_routing_path(workspace_path)
        if dest is None:
            return None, '项目目录或 .maus/routing.local.json 路径不合法。'
    else:
        dest = global_routing_path(config_dir)
    cleaned['updated_at'] = datetime.datetime.now(datetime.UTC).date().isoformat()
    try:
        _atomic_write_json(dest, cleaned)
    except (OSError, ValueError) as exc:
        return None, str(exc)
    return cleaned, ''


def draft_initial_routing(detected):
    """Build a starter task-typed routing table from probed local harnesses."""
    avail = {item['id']: item for item in (detected or []) if item.get('installed') or item.get('online')}

    def pick(*candidates):
        for hid in candidates:
            if hid in avail:
                return hid, avail[hid].get('default_trust_tier', 'official-direct')
        return MAIN_HARNESS, 'official-direct'

    arch_h, arch_t = pick('gemini', 'antigravity', 'claude')
    be_h, be_t = pick('codex', 'claude')
    fe_h, fe_t = pick('claude', 'gemini', 'antigravity')
    grunt_h, grunt_t = pick('ollama', 'opencode', 'aider')

    # Cross-family independent review when multiple official-direct harnesses exist.
    rev_candidates = [h for h in ('claude', 'codex', 'gemini') if h in avail and h not in (be_h, fe_h)]
    if not rev_candidates:
        rev_candidates = [h for h in ('claude', 'codex', 'gemini') if h in avail and h != be_h]
    rev_h, rev_t = pick(*rev_candidates)

    return {
        'schema': ROUTING_SCHEMA,
        'enabled': True,
        'slots': {
            'arch': {'harness': arch_h, 'model': '', 'trust_tier': arch_t, 'fallback': MAIN_HARNESS},
            'backend': {'harness': be_h, 'model': '', 'trust_tier': be_t, 'fallback': MAIN_HARNESS},
            'frontend': {'harness': fe_h, 'model': '', 'trust_tier': fe_t, 'fallback': MAIN_HARNESS},
            'tests_grunt': {'harness': grunt_h, 'model': '', 'trust_tier': grunt_t, 'fallback': MAIN_HARNESS},
            'review': {'harness': rev_h, 'model': '', 'trust_tier': rev_t, 'fallback': MAIN_HARNESS},
        },
        'updated_at': '',
    }


def resolve_slot(doc, slot_id, *, sensitive=False):
    """Resolve effective route for a task type, enforcing official-direct on sensitive steps."""
    if slot_id not in TASK_SLOT_IDS:
        return {'harness': MAIN_HARNESS, 'model': '', 'trust_tier': 'official-direct', 'degraded': False, 'reason': 'unknown_slot'}
    if not isinstance(doc, dict) or doc.get('enabled') is not True:
        return {'harness': MAIN_HARNESS, 'model': '', 'trust_tier': 'official-direct', 'degraded': False, 'reason': 'disabled'}
    slot = (doc.get('slots') or {}).get(slot_id) or {}
    harness = slot.get('harness') or MAIN_HARNESS
    model = slot.get('model') or ''
    tier = slot.get('trust_tier') or 'official-direct'
    if sensitive and tier != 'official-direct':
        return {
            'harness': MAIN_HARNESS,
            'model': '',
            'trust_tier': 'official-direct',
            'degraded': True,
            'reason': 'sensitive_requires_official_direct',
        }
    return {'harness': harness, 'model': model, 'trust_tier': tier, 'degraded': False, 'reason': 'configured'}


def compact_summary(doc):
    """Return a compact 1-line SessionStart summary when enabled, else empty string."""
    if not isinstance(doc, dict) or doc.get('enabled') is not True:
        return ''
    labels = {item['id']: item['label'].split('与', 1)[0] for item in TASK_SLOTS_META}
    parts = []
    for sid in TASK_SLOT_IDS:
        slot = (doc.get('slots') or {}).get(sid) or {}
        h = slot.get('harness') or MAIN_HARNESS
        m = slot.get('model') or ''
        if h == MAIN_HARNESS and not m:
            continue
        target = f'{h}({m})' if m else h
        parts.append(f'{labels.get(sid, sid)}→{target}')
    body = '；'.join(parts) if parts else '已启用（默认主工具）'
    return f'任务分工路由：{body}（涉密/严格档仅官方直连，不可用时退回主工具）。'


def main(argv=None):
    parser = argparse.ArgumentParser(description='Probe local harnesses and manage task-typed routing.')
    sub = parser.add_subparsers(dest='cmd', required=True)

    p_probe = sub.add_parser('probe', help='Detect local coding CLIs and active sessions.')
    p_probe.add_argument('--version', action='store_true')

    p_show = sub.add_parser('show', help='Print merged routing config.')
    p_show.add_argument('--workspace', default='')

    p_draft = sub.add_parser('init-draft', help='Draft a starter routing table from probed tools.')
    p_draft.add_argument('--workspace', default='')
    p_draft.add_argument('--write', action='store_true')

    p_res = sub.add_parser('resolve', help='Resolve effective harness/model for a task slot.')
    p_res.add_argument('--slot', required=True, choices=TASK_SLOT_IDS)
    p_res.add_argument('--sensitive', action='store_true')
    p_res.add_argument('--workspace', default='')

    args = parser.parse_args(argv)
    if args.cmd == 'probe':
        print(json.dumps({'ok': True, 'detected': probe_harnesses(check_version=args.version)}, ensure_ascii=False, indent=2))
        return 0
    if args.cmd == 'show':
        doc = read_routing(workspace_path=args.workspace)
        print(json.dumps({'ok': True, 'routing': doc, 'summary': compact_summary(doc)}, ensure_ascii=False, indent=2))
        return 0
    if args.cmd == 'init-draft':
        detected = probe_harnesses(check_version=True)
        draft = draft_initial_routing(detected)
        if args.write:
            saved, err = save_routing(draft, workspace_path=args.workspace)
            if err:
                print(json.dumps({'ok': False, 'error': err}, ensure_ascii=False))
                return 1
            draft = saved
        print(json.dumps({'ok': True, 'detected': detected, 'routing': draft}, ensure_ascii=False, indent=2))
        return 0
    doc = read_routing(workspace_path=args.workspace)
    print(json.dumps({'ok': True, 'resolved': resolve_slot(doc, args.slot, sensitive=args.sensitive)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
