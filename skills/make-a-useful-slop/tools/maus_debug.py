#!/usr/bin/env python3
"""Local dev-debug event log and deterministic GitHub issue redactor for MAUS."""

import argparse
import datetime
import json
import os
import platform
import re
import secrets
import sys
import tempfile
import urllib.parse
from pathlib import Path

sys.dont_write_bytecode = True

SCHEMA = 'maus-debug-1'
MAX_EVENTS = 50
MAX_FILE_BYTES = 262_144
CATEGORIES = ('false_positive', 'perf', 'rule_conflict', 'tool_gap', 'crash', 'other')
ISSUE_BASE_URL = 'https://github.com/NazukiMio/make-a-useful-slop/issues/new'

_PEM_RE = re.compile(
    r'-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----',
    re.MULTILINE,
)
_TOKEN_RE = re.compile(
    r'(?:sk-[A-Za-z0-9_-]{16,}|gh[pou]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|'
    r'AIza[0-9A-Za-z_-]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{16}|'
    r'Bearer\s+[A-Za-z0-9._~+/-]{12,}=*)'
)
_ASSIGN_SECRET_RE = re.compile(
    r'(?i)\b(api_?key|access_?token|auth_?token|token|secret|password|passwd|authorization)\b'
    r'(\s*[:=]\s*)(["\']?)[^\s"\'`]{4,}\3'
)
_OS_HOME_RE = re.compile(
    r'(?:/Users/[^/\s\'\"]+|/home/[^/\s\'\"]+|[A-Za-z]:\\Users\\[^\\\s\'\"]+)'
)
_SAFE_REPO_SKIP = frozenset({'maus', 'make-a-useful-slop', 'src', 'app', 'repo', 'tmp'})


def default_debug_path():
    """Return the default debug-events.json path under XDG_CONFIG_HOME."""
    cfg = os.environ.get('MAUS_CONFIG_DIR', '').strip()
    base = Path(cfg) if cfg else Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / 'make-a-useful-slop'
    return base / 'debug-events.json'


def _assert_safe_target(path):
    """Refuse symlinks on the target file or its parent directories up to existing ancestor."""
    p = Path(path)
    if p.is_symlink() or p.parent.is_symlink():
        raise ValueError(f'Refusing symlink path: {p}')
    for parent in p.parents:
        if parent.is_symlink():
            raise ValueError(f'Refusing symlink ancestor: {parent}')
        if parent.exists():
            break


def _atomic_write_json(path, payload):
    """Write JSON atomically after checking size and symlink constraints."""
    p = Path(path)
    _assert_safe_target(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, indent=2) + '\n'
    if len(text.encode('utf-8')) > MAX_FILE_BYTES:
        raise ValueError('Debug log exceeds 256 KiB limit')
    fd, tmp_name = tempfile.mkstemp(dir=p.parent, prefix='.debug-events.')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as fh:
            fh.write(text)
        os.replace(tmp_name, p)
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise


def _clean_entry(raw):
    if not isinstance(raw, dict):
        return None
    eid = str(raw.get('id') or '').strip()[:40]
    cat = str(raw.get('category') or 'other').strip().lower()
    if cat not in CATEGORIES:
        cat = 'other'
    tool = str(raw.get('tool_or_hook') or '').strip()[:80]
    summary = str(raw.get('summary') or '').strip()[:200]
    if not eid or not summary:
        return None
    return {
        'id': eid,
        'created_at': str(raw.get('created_at') or '')[:32],
        'category': cat,
        'tool_or_hook': tool or 'maus',
        'summary': summary,
        'evidence': str(raw.get('evidence') or '').strip()[:1200],
        'workspace_hint': str(raw.get('workspace_hint') or '').strip()[:80],
        'maus_version': str(raw.get('maus_version') or '').strip()[:32],
        'harness': str(raw.get('harness') or '').strip()[:32],
        'status': 'open',
    }


def read_debug_log(path):
    """Read debug-events.json safely, returning an empty schema document if missing."""
    p = Path(path)
    empty = {'schema': SCHEMA, 'events': []}
    if p.is_symlink() or p.parent.is_symlink() or not p.is_file():
        return empty
    try:
        if p.stat().st_size > MAX_FILE_BYTES:
            return empty
        data = json.loads(p.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return empty
    if not isinstance(data, dict) or not isinstance(data.get('events'), list):
        return empty
    events = []
    for raw in data['events']:
        cleaned = _clean_entry(raw)
        if cleaned:
            events.append(cleaned)
    return {'schema': SCHEMA, 'events': events[-MAX_EVENTS:]}


def record_debug_event(
    path,
    *,
    category='other',
    tool_or_hook='maus',
    summary='',
    evidence='',
    workspace_path='',
    maus_version='',
    harness='',
):
    """Append one local dev-debug event and return (doc, entry)."""
    p = Path(path)
    _assert_safe_target(p)
    cat = str(category or 'other').strip().lower()
    if cat not in CATEGORIES:
        raise ValueError(f'Invalid category: {category}')
    clean_sum = ' '.join(str(summary or '').split())[:200]
    if not clean_sum:
        raise ValueError('summary is required')
    clean_tool = str(tool_or_hook or 'maus').strip()[:80] or 'maus'
    clean_ev = str(evidence or '').strip()[:1200]
    ws_hint = Path(workspace_path).name[:80] if workspace_path else ''
    now_dt = datetime.datetime.now(datetime.UTC)
    now = now_dt.strftime('%Y-%m-%dT%H:%M:%SZ')
    eid = f'dbg-{now_dt.strftime("%Y%m%d%H%M%S")}-{secrets.token_hex(3)}'
    entry = {
        'id': eid,
        'created_at': now,
        'category': cat,
        'tool_or_hook': clean_tool,
        'summary': clean_sum,
        'evidence': clean_ev,
        'workspace_hint': ws_hint,
        'maus_version': str(maus_version or '').strip()[:32],
        'harness': str(harness or '').strip()[:32],
        'status': 'open',
    }
    doc = read_debug_log(p)
    events = [*doc['events'], entry][-MAX_EVENTS:]
    out = {'schema': SCHEMA, 'events': events}
    _atomic_write_json(p, out)
    return out, entry


def clear_debug_events(path, entry_id=''):
    """Remove a single debug event by id or clear all events."""
    p = Path(path)
    _assert_safe_target(p)
    doc = read_debug_log(p)
    if entry_id:
        events = [e for e in doc['events'] if e.get('id') != entry_id]
    else:
        events = []
    out = {'schema': SCHEMA, 'events': events}
    _atomic_write_json(p, out)
    return out


def sanitize_text(text, *, workspace_path='', home_dir=''):
    """Deterministically strip local paths, repo names, and secret values."""
    out = str(text or '')
    if not out:
        return ''
    out = _PEM_RE.sub('<REDACTED_KEY>', out)
    if workspace_path:
        ws_variants = {str(workspace_path)}
        try:
            ws_variants.add(str(Path(workspace_path).resolve()))
        except OSError:
            pass
        for cand in sorted(ws_variants, key=len, reverse=True):
            if cand and len(cand) > 1:
                out = out.replace(cand, '<WORKSPACE>')
        repo_name = Path(workspace_path).name
        if len(repo_name) >= 3 and repo_name.lower() not in _SAFE_REPO_SKIP:
            out = re.sub(rf'(?<![A-Za-z0-9_]){re.escape(repo_name)}(?![A-Za-z0-9_])', '<REPO>', out)
    home_val = str(home_dir or Path.home())
    if home_val and len(home_val) > 1:
        out = out.replace(home_val, '<HOME>')
    out = _OS_HOME_RE.sub('<HOME>', out)
    out = _TOKEN_RE.sub('<REDACTED>', out)
    out = _ASSIGN_SECRET_RE.sub(r'\1\2<REDACTED>', out)
    return out


def build_github_issue(entry, *, maus_version='', workspace_path='', home_dir=''):
    """Build a sanitized pre-filled GitHub issue payload and URL for one debug entry."""
    if not isinstance(entry, dict):
        raise TypeError('entry must be an object')
    cat = str(entry.get('category') or 'other')
    ver = str(maus_version or entry.get('maus_version') or 'unknown')
    ws_ref = workspace_path or ''
    summary_clean = sanitize_text(entry.get('summary') or '', workspace_path=ws_ref, home_dir=home_dir)
    if entry.get('workspace_hint') and len(entry['workspace_hint']) >= 3 and entry['workspace_hint'].lower() not in _SAFE_REPO_SKIP:
        summary_clean = re.sub(rf'(?<![A-Za-z0-9_]){re.escape(entry["workspace_hint"])}(?![A-Za-z0-9_])', '<REPO>', summary_clean)
    evidence_clean = sanitize_text(entry.get('evidence') or '', workspace_path=ws_ref, home_dir=home_dir)
    if entry.get('workspace_hint') and len(entry['workspace_hint']) >= 3 and entry['workspace_hint'].lower() not in _SAFE_REPO_SKIP:
        evidence_clean = re.sub(rf'(?<![A-Za-z0-9_]){re.escape(entry["workspace_hint"])}(?![A-Za-z0-9_])', '<REPO>', evidence_clean)
    tool_clean = sanitize_text(entry.get('tool_or_hook') or 'maus', workspace_path=ws_ref, home_dir=home_dir)

    title = f'[MAUS Debug][{cat}] {summary_clean}'[:120]
    body_lines = [
        '## Summary',
        summary_clean,
        '',
        '## Observed Evidence (Sanitized)',
        f'```text\n{evidence_clean or "(no detail provided)"}\n```',
        '',
        '## Environment',
        f'- **MAUS version**: `{ver}`',
        f'- **Category**: `{cat}`',
        f'- **Tool / Hook**: `{tool_clean}`',
        f'- **Harness**: `{entry.get("harness") or "unknown"}`',
        f'- **OS**: `{platform.system()} {platform.release()} ({platform.machine()})`',
        f'- **Python**: `{platform.python_version()}`',
    ]
    body = '\n'.join(body_lines)[:3000]
    url = f"{ISSUE_BASE_URL}?{urllib.parse.urlencode({'title': title, 'body': body})}"
    return {'title': title, 'body': body, 'url': url}


def main(argv=None):
    parser = argparse.ArgumentParser(description='MAUS dev-debug log and sanitized GitHub issue helper.')
    parser.add_argument('--file', help='Path to debug-events.json')
    sub = parser.add_subparsers(dest='cmd', required=True)

    p_rec = sub.add_parser('record')
    p_rec.add_argument('--category', default='other', choices=CATEGORIES)
    p_rec.add_argument('--tool', default='maus')
    p_rec.add_argument('--summary', required=True)
    p_rec.add_argument('--evidence', default='')
    p_rec.add_argument('--workspace', default='')
    p_rec.add_argument('--version', default='')
    p_rec.add_argument('--harness', default='')

    sub.add_parser('list')

    p_iss = sub.add_parser('issue')
    p_iss.add_argument('--id', required=True)
    p_iss.add_argument('--workspace', default='')
    p_iss.add_argument('--version', default='')

    p_clr = sub.add_parser('clear')
    p_clr.add_argument('--id', default='')

    args = parser.parse_args(argv)
    path = Path(args.file) if args.file else default_debug_path()

    if args.cmd == 'record':
        _doc, entry = record_debug_event(
            path,
            category=args.category,
            tool_or_hook=args.tool,
            summary=args.summary,
            evidence=args.evidence,
            workspace_path=args.workspace,
            maus_version=args.version,
            harness=args.harness,
        )
        print(json.dumps({'ok': True, 'entry': entry}, ensure_ascii=False))
    elif args.cmd == 'list':
        print(json.dumps(read_debug_log(path), ensure_ascii=False))
    elif args.cmd == 'issue':
        doc = read_debug_log(path)
        hit = next((e for e in doc['events'] if e['id'] == args.id), None)
        if not hit:
            print(json.dumps({'ok': False, 'error': 'entry_not_found'}), file=sys.stderr)
            return 1
        print(json.dumps(build_github_issue(hit, maus_version=args.version, workspace_path=args.workspace), ensure_ascii=False))
    elif args.cmd == 'clear':
        doc = clear_debug_events(path, args.id)
        print(json.dumps({'ok': True, 'open_count': len(doc['events'])}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
