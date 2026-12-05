#!/usr/bin/env python3
"""Local-first UI taste profile & reusable style-pack library for MAUS module `ui`."""

import argparse
import datetime
import json
import os
import re
import shutil
import sys
from pathlib import Path

SLUG_RE = re.compile(r'^[a-z0-9][a-z0-9-]{0,39}$')


def default_store_dir():
    cfg_home = os.environ.get('XDG_CONFIG_HOME') or str(Path.home() / '.config')
    return Path(cfg_home) / 'make-a-useful-slop' / 'ui-taste'


def default_builtin_dir():
    script_dir = Path(__file__).resolve().parent
    installed = script_dir.parent / 'resources' / 'templates' / 'ui-presets'
    if (installed / 'manifest.json').is_file():
        return installed
    return script_dir.parents[2] / 'templates' / 'ui-presets'


def empty_profile():
    return {
        'schema': 'ui-taste-1',
        'default_mode': 'standard',
        'whitespace_pref': 'balanced',
        'liked_traits': [],
        'disliked_traits': [],
        'copy_voice': '',
        'updated_at': '',
    }


def load_profile(store):
    pf = store / 'profile.json'
    if not pf.is_file():
        return empty_profile()
    data = json.loads(pf.read_text(encoding='utf-8'))
    base = empty_profile()
    base.update({k: v for k, v in data.items() if k in base})
    return base


def list_personal_packs(store):
    packs_dir = store / 'packs'
    if not packs_dir.is_dir():
        return []
    out = []
    for d in sorted(packs_dir.iterdir()):
        mf = d / 'manifest.json'
        if d.is_dir() and mf.is_file():
            item = json.loads(mf.read_text(encoding='utf-8'))
            item['source'] = 'personal'
            out.append(item)
    return out


def dedup_extend(existing, additions):
    seen = set(existing)
    merged = list(existing)
    for item in additions:
        val = item.strip()
        if val and val not in seen:
            seen.add(val)
            merged.append(val)
    return merged


def cmd_show(store):
    profile = load_profile(store)
    packs = list_personal_packs(store)
    print(json.dumps({'profile': profile, 'packs': packs}, ensure_ascii=False, indent=2))
    return 0


def cmd_update(store, args):
    profile = load_profile(store)
    if args.default_mode:
        profile['default_mode'] = args.default_mode
    if args.whitespace:
        profile['whitespace_pref'] = args.whitespace
    if args.voice is not None:
        profile['copy_voice'] = args.voice.strip()
    if args.like:
        profile['liked_traits'] = dedup_extend(profile['liked_traits'], args.like)
    if args.dislike:
        profile['disliked_traits'] = dedup_extend(profile['disliked_traits'], args.dislike)
    profile['updated_at'] = datetime.date.today().isoformat()
    store.mkdir(parents=True, exist_ok=True)
    (store / 'profile.json').write_text(json.dumps(profile, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(profile, ensure_ascii=False, indent=2))
    return 0


def extract_pack_bullets(pack_path):
    """Extract compact metadata from 03-frontend-pack.md if provided."""
    info = {'plain_summary': '', 'copy_voice': '', 'anti_slop': []}
    if not pack_path:
        return info
    p = Path(pack_path)
    if not p.is_file():
        return info
    section = ''
    for raw in p.read_text(encoding='utf-8', errors='replace').splitlines():
        line = raw.strip()
        if line.startswith('#'):
            section = line.lower()
            continue
        if not line:
            continue
        clean = line.lstrip('-*0123456789. ').strip()
        if 'anti-slop' in section and len(info['anti_slop']) < 3:
            info['anti_slop'].append(clean)
        elif ('copy' in section or 'voice' in section) and not info['copy_voice']:
            info['copy_voice'] = clean
        elif 'aesthetic dials' in section and not info['plain_summary']:
            info['plain_summary'] = clean
    return info


def cmd_save_pack(store, args):
    if not SLUG_RE.fullmatch(args.id):
        print(f'[ui-taste] Invalid pack id "{args.id}". Use lowercase a-z, 0-9, and hyphens (max 40 chars).', file=sys.stderr)
        return 1
    css_src = Path(args.css)
    if not css_src.is_file():
        print(f'[ui-taste] CSS file not found: {css_src}', file=sys.stderr)
        return 1

    pack_dir = store / 'packs' / args.id
    pack_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(css_src, pack_dir / 'theme.css')

    extracted = extract_pack_bullets(args.pack)
    manifest = {
        'id': args.id,
        'name': args.name or args.id,
        'mode': args.mode,
        'layout_archetype': args.archetype,
        'plain_summary': extracted['plain_summary'] or f'Saved personal {args.mode} pack ({args.archetype}).',
        'copy_voice': extracted['copy_voice'] or 'Direct and plain domain prose.',
        'anti_slop': extracted['anti_slop'],
        'css_file': 'theme.css',
        'saved_at': datetime.date.today().isoformat(),
    }
    (pack_dir / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


def cmd_list_packs(store, builtin_dir):
    out = []
    bdir = Path(builtin_dir) if builtin_dir else default_builtin_dir()
    mf = bdir / 'manifest.json'
    if mf.is_file():
        data = json.loads(mf.read_text(encoding='utf-8'))
        for p in data.get('presets', []):
            item = dict(p)
            item['source'] = 'builtin'
            out.append(item)
    out.extend(list_personal_packs(store))
    print(json.dumps({'packs': out}, ensure_ascii=False, indent=2))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description='Manage local MAUS UI taste profile and saved style packs')
    parser.add_argument('--store', default=None, help='Override taste directory (default: XDG config ui-taste)')
    sub = parser.add_subparsers(dest='cmd', required=True)

    sub.add_parser('show', help='Show current personal taste profile and saved packs')

    p_upd = sub.add_parser('update', help='Update personal UI taste traits')
    p_upd.add_argument('--default-mode', choices=('standard', 'creative'), default=None)
    p_upd.add_argument('--whitespace', choices=('airy', 'balanced', 'dense'), default=None)
    p_upd.add_argument('--voice', default=None)
    p_upd.add_argument('--like', action='append', default=[])
    p_upd.add_argument('--dislike', action='append', default=[])

    p_save = sub.add_parser('save-pack', help='Save a confirmed UI direction into personal packs')
    p_save.add_argument('--id', required=True, help='Slug identifier (a-z, 0-9, hyphen)')
    p_save.add_argument('--name', default='', help='Display name')
    p_save.add_argument('--pack', default=None, help='Optional 03-frontend-pack.md path')
    p_save.add_argument('--css', required=True, help='CSS token/theme file to copy')
    p_save.add_argument('--mode', choices=('standard', 'creative'), default='standard')
    p_save.add_argument('--archetype', default='single-column-ledger')

    p_list = sub.add_parser('list-packs', help='List built-in and personal style packs')
    p_list.add_argument('--builtin-dir', default=None, help='Override built-in ui-presets directory')

    args = parser.parse_args(argv)
    store = Path(args.store) if args.store else default_store_dir()

    if args.cmd == 'show':
        return cmd_show(store)
    if args.cmd == 'update':
        return cmd_update(store, args)
    if args.cmd == 'save-pack':
        return cmd_save_pack(store, args)
    if args.cmd == 'list-packs':
        return cmd_list_packs(store, args.builtin_dir)
    return 2


if __name__ == '__main__':
    raise SystemExit(main())
