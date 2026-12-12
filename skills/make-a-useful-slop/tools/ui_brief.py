"""Frontend kickoff brief, design-tool probe, and reference funnel helper for MAUS module `ui`."""

import argparse
import datetime
import json
import os
import re
import shutil
import sys
from pathlib import Path

VALID_CATEGORIES = ('workbench', 'ledger', 'reading', 'landing', 'portfolio', 'experimental')
VALID_SURFACES = ('desktop-wide', 'side-pane-390', 'mobile')
VALID_MODES = ('standard', 'creative')
MAX_BRIEF_LINES = 120
UNRESOLVED_RE = re.compile(r'\b(?:TODO|TBD)\b')

REQUIRED_SECTIONS = (
    ('Project & Package', re.compile(r'^#{1,6}\s+project\s*&\s*package\b', re.IGNORECASE)),
    ('Tools & MCP', re.compile(r'^#{1,6}\s+tools\s*&\s*mcp\b', re.IGNORECASE)),
    ('Reference Sources', re.compile(r'^#{1,6}\s+reference\s+sources\b', re.IGNORECASE)),
    ('Anti-References & Boundaries', re.compile(r'^#{1,6}\s+anti-references\b', re.IGNORECASE)),
    ('Drafting & Asset Plan', re.compile(r'^#{1,6}\s+drafting\s*&\s*asset\s+plan\b', re.IGNORECASE)),
)


def default_catalog_path():
    """Locate design-tools.json under installed resources/ or source repo templates/."""
    script_dir = Path(__file__).resolve().parent
    root = script_dir.parent
    if not (root / 'manifest.json').is_file():
        root = root / 'resources'
    installed = root / 'templates' / 'ui-presets' / 'design-tools.json'
    if installed.is_file():
        return installed
    repo_fallback = script_dir.parents[2] / 'templates' / 'ui-presets' / 'design-tools.json'
    if repo_fallback.is_file():
        return repo_fallback
    return installed


def default_store_dir():
    cfg_home = os.environ.get('XDG_CONFIG_HOME') or str(Path.home() / '.config')
    return Path(cfg_home) / 'make-a-useful-slop' / 'ui-taste'


def default_custom_tools_path():
    cfg_home = os.environ.get('XDG_CONFIG_HOME') or str(Path.home() / '.config')
    return Path(cfg_home) / 'make-a-useful-slop' / 'custom-tools.json'


def load_custom_tools(custom_path=None):
    path = Path(custom_path) if custom_path else default_custom_tools_path()
    if not path.is_file() or path.is_symlink():
        return []
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    if not isinstance(data, dict) or data.get('schema') != 'maus-custom-tools-1':
        return []
    raw_tools = data.get('tools')
    if not isinstance(raw_tools, list):
        return []
    out = []
    for item in raw_tools:
        if not isinstance(item, dict) or not item.get('id'):
            continue
        out.append(item)
    return out


def load_catalog(catalog_path=None):
    path = Path(catalog_path) if catalog_path else default_catalog_path()
    if not path.is_file():
        raise FileNotFoundError(f'Design tool catalog not found: {path}')
    data = json.loads(path.read_text(encoding='utf-8'))
    if data.get('schema') != 'ui-design-tools-1' or not isinstance(data.get('tools'), list):
        raise ValueError(f'Invalid design tool catalog schema in {path}')
    return data


def split_csv(raw):
    if not raw:
        return []
    return [part.strip() for part in str(raw).split(',') if part.strip()]


def read_profile_summary(repo_path):
    prof_path = repo_path / '.maus' / 'profile'
    if not prof_path.is_file():
        prof_path = repo_path / '.guardrails' / 'profile'
    if not prof_path.is_file():
        return ''
    try:
        vals = {}
        for line in prof_path.read_text(encoding='utf-8', errors='replace').splitlines():
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            k, v = line.split('=', 1)
            vals[k.strip()] = v.strip()
        preset = vals.get('preset', '')
        modules = vals.get('modules', '')
        if preset and modules:
            return f'{preset} ({modules})'
        return preset or modules
    except OSError:
        return ''


def check_artifacts_ignored(repo_path):
    gi = repo_path / '.gitignore'
    if not gi.is_file():
        return False
    try:
        for line in gi.read_text(encoding='utf-8', errors='replace').splitlines():
            clean = line.strip().lstrip('/')
            if clean in ('artifacts', 'artifacts/'):
                return True
    except OSError:
        return False
    return False


def is_safe_repo_target(repo_path, target_path):
    """Ensure target_path and every relative ancestor stay symlink-free inside repo_path."""
    try:
        rel = target_path.relative_to(repo_path)
    except ValueError:
        return False
    cur = repo_path
    for part in rel.parts:
        cur = cur / part
        if cur.is_symlink():
            return False
    try:
        target_path.resolve().relative_to(repo_path.resolve())
    except (OSError, ValueError):
        return False
    return True


def match_repo_glob(repo_path, pattern):
    """Safely check a relative repo glob without walking outside repo_path."""
    if not pattern or Path(pattern).is_absolute() or '..' in Path(pattern).parts:
        return False
    try:
        for match in repo_path.glob(pattern):
            if is_safe_repo_target(repo_path, match) and match.exists():
                return True
    except OSError:
        return False
    return False


def _default_skills_dirs(extra_dirs=None):
    candidates = []
    for d in (extra_dirs or []):
        if isinstance(d, str) and d.strip():
            candidates.append(Path(d).expanduser())
    env_dirs = os.environ.get('MAUS_SKILLS_DIRS', '').strip()
    if env_dirs:
        for part in env_dirs.split(os.pathsep):
            if part.strip():
                candidates.append(Path(part).expanduser())
    script_path = Path(__file__).resolve()
    if len(script_path.parents) >= 3:
        # Sibling directory where make-a-useful-slop itself is installed (client-neutral)
        candidates.append(script_path.parents[2])
    candidates.append(Path.home() / '.config' / 'skills')
    out = []
    seen = set()
    for c in candidates:
        key = os.path.abspath(str(c))
        if key in seen:
            continue
        seen.add(key)
        if c.is_dir():
            out.append(c)
    return out


def run_probe(catalog, category, host_mcps_csv='', repo_dir='.', custom_tools_path=None, skills_dirs=None):
    if category not in VALID_CATEGORIES:
        raise ValueError(f'Invalid category "{category}". Choose from: {", ".join(VALID_CATEGORIES)}')
    repo_path = Path(repo_dir).resolve()
    host_tokens = [tok.lower() for tok in split_csv(host_mcps_csv)]
    scan_skill_roots = _default_skills_dirs(skills_dirs)

    detected = []
    detected_ids = set()
    detected_skills = []
    for tool in catalog.get('tools', []):
        via = []
        mcp_kws = [str(kw).lower() for kw in tool.get('probe_mcp_keywords', [])]
        if host_tokens and any(kw in tok for tok in host_tokens for kw in mcp_kws):
            via.append('host-mcp')
        for bin_name in tool.get('probe_bins', []):
            if isinstance(bin_name, str) and bin_name and shutil.which(bin_name):
                via.append(f'cli-bin:{bin_name}')
        if repo_path.is_dir():
            for pat in tool.get('probe_repo_globs', []):
                if match_repo_glob(repo_path, pat):
                    via.append(f'repo-file:{pat}')
        matched_skills = []
        for sname in tool.get('probe_skill_names', []):
            if not isinstance(sname, str) or not sname.strip():
                continue
            for sroot in scan_skill_roots:
                cand_dir = sroot / sname
                if cand_dir.is_dir():
                    via.append(f'host-skill:{sname}')
                    matched_skills.append(sname)
                    break
        if via:
            entry = dict(tool)
            entry['detected_via'] = via
            if matched_skills:
                entry['matched_skills'] = matched_skills
                entry['is_pro'] = any(s.endswith('-pro') for s in matched_skills)
                detected_skills.append({
                    'id': tool['id'],
                    'name': tool['name'],
                    'skills': matched_skills,
                    'is_pro': entry['is_pro'],
                })
            detected.append(entry)
            detected_ids.add(tool['id'])

    custom_tools = []
    for ctool in load_custom_tools(custom_tools_path):
        via = []
        mcp_kws = [str(kw).lower() for kw in ctool.get('probe_mcp_keywords', []) if isinstance(kw, str)]
        if host_tokens and any(kw in tok for tok in host_tokens for kw in mcp_kws):
            via.append('host-mcp')
        for bin_name in ctool.get('probe_bins', []):
            if isinstance(bin_name, str) and bin_name and shutil.which(bin_name):
                via.append(f'cli-bin:{bin_name}')
        entry = {
            'id': str(ctool.get('id', '')),
            'name': str(ctool.get('name', ctool.get('id', ''))),
            'category': str(ctool.get('category', 'other')),
            'pricing': str(ctool.get('pricing', 'custom')),
            'capabilities': ctool.get('capabilities', []) if isinstance(ctool.get('capabilities'), list) else [],
            'quick_prompts': ctool.get('quick_prompts', []) if isinstance(ctool.get('quick_prompts'), list) else [],
            'onboarding_hint': str(ctool.get('onboarding_hint', '')),
            'official_url': str(ctool.get('official_url', '')),
            'source': 'custom',
            'detected_via': via,
        }
        custom_tools.append(entry)
        if via and entry['id'] not in detected_ids:
            detected.append(entry)
            detected_ids.add(entry['id'])

    ref_guide = catalog.get('reference_sources', {}).get(category, {})
    tool_by_id = {t['id']: t for t in catalog.get('tools', [])}
    ordered_rec_ids = list(ref_guide.get('recommended_tools', []))
    for tool in catalog.get('tools', []):
        if category in tool.get('categories', []) and tool['id'] not in ordered_rec_ids:
            ordered_rec_ids.append(tool['id'])

    recommended = []
    for tid in ordered_rec_ids:
        if tid in detected_ids:
            continue
        t = tool_by_id.get(tid)
        if not t or t.get('pricing') == 'host-built-in':
            continue
        rec = dict(t)
        rec['requires_confirmation'] = True
        recommended.append(rec)
        if len(recommended) >= 2:
            break

    artifacts_ignored = check_artifacts_ignored(repo_path) if repo_path.is_dir() else False
    workspace_status = {
        'has_brief': (repo_path / 'docs' / 'design' / 'brief.md').is_file() if repo_path.is_dir() else False,
        'has_pack': (repo_path / 'docs' / 'spec' / '03-frontend-pack.md').is_file() if repo_path.is_dir() else False,
        'artifacts_ignored': artifacts_ignored,
        'profile_summary': read_profile_summary(repo_path) if repo_path.is_dir() else '',
    }

    return {
        'category': category,
        'detected_tools': detected,
        'detected_skills': detected_skills,
        'recommended_tools': recommended,
        'custom_tools': custom_tools,
        'reference_guide': ref_guide,
        'taste_tournament': catalog.get('taste_tournament', []),
        'runtime_bins': {
            'node': bool(shutil.which('node')),
            'npx': bool(shutil.which('npx')),
        },
        'workspace_status': workspace_status,
    }


def load_matching_personal_packs(store_dir, category):
    if not store_dir:
        return []
    packs_dir = Path(store_dir) / 'packs'
    if not packs_dir.is_dir():
        return []
    matches = []
    try:
        entries = sorted(packs_dir.iterdir())
    except OSError:
        return []
    for d in entries:
        mf = d / 'manifest.json'
        if not (d.is_dir() and mf.is_file()):
            continue
        try:
            item = json.loads(mf.read_text(encoding='utf-8'))
        except (OSError, ValueError, TypeError):
            continue
        if not isinstance(item, dict):
            continue
        raw_tags = item.get('tags')
        tags = raw_tags if isinstance(raw_tags, dict) else {}
        raw_cats = tags.get('category')
        cats = raw_cats if isinstance(raw_cats, list) else []
        if category in cats:
            matches.append({
                'id': item.get('id', d.name),
                'name': item.get('name', d.name),
                'has_dossier': (d / 'DESIGN.md').is_file() and (d / 'specimen.html').is_file(),
            })
    return matches


def cmd_catalog(args):
    try:
        catalog = load_catalog(args.catalog)
    except (OSError, ValueError) as exc:
        print(f'[ui-brief] {exc}', file=sys.stderr)
        return 1
    if args.category:
        if args.category not in VALID_CATEGORIES:
            print(f'[ui-brief] Invalid category "{args.category}"', file=sys.stderr)
            return 1
        out = {
            'schema': catalog['schema'],
            'category': args.category,
            'tools': [t for t in catalog['tools'] if args.category in t.get('categories', [])],
            'reference_guide': catalog.get('reference_sources', {}).get(args.category, {}),
            'taste_tournament': catalog.get('taste_tournament', []),
        }
    else:
        out = catalog
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


def cmd_probe(args):
    try:
        catalog = load_catalog(args.catalog)
        result = run_probe(
            catalog,
            args.category,
            host_mcps_csv=args.host_mcps or '',
            repo_dir=args.repo,
            custom_tools_path=args.custom_tools,
            skills_dirs=args.skills_dir,
        )
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f'[ui-brief] {exc}', file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def cmd_init(args):
    if args.surface not in VALID_SURFACES:
        print(f'[ui-brief] Invalid surface "{args.surface}". Choose from: {", ".join(VALID_SURFACES)}', file=sys.stderr)
        return 1
    if args.mode not in VALID_MODES:
        print(f'[ui-brief] Invalid mode "{args.mode}". Choose from: standard, creative', file=sys.stderr)
        return 1
    if args.draft_count < 1 or args.draft_count > 30:
        print('[ui-brief] --draft-count must be between 1 and 30.', file=sys.stderr)
        return 1

    repo_path = Path(args.repo).resolve()
    if not repo_path.is_dir():
        print(f'[ui-brief] Repo directory not found: {repo_path}', file=sys.stderr)
        return 1

    try:
        catalog = load_catalog(args.catalog)
        probe_res = run_probe(
            catalog,
            args.category,
            host_mcps_csv=args.host_mcps or '',
            repo_dir=str(repo_path),
            custom_tools_path=args.custom_tools,
            skills_dirs=args.skills_dir,
        )
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f'[ui-brief] {exc}', file=sys.stderr)
        return 1

    design_dir = repo_path / 'docs' / 'design'
    refs_dir = design_dir / 'references'
    assets_dir = design_dir / 'assets'
    brief_path = design_dir / 'brief.md'
    for target in (design_dir, refs_dir, assets_dir, brief_path):
        if not is_safe_repo_target(repo_path, target):
            print(f'[ui-brief] Refusing symlink or path escaping repo: {target}', file=sys.stderr)
            return 1
    if (brief_path.exists() or brief_path.is_symlink()) and not args.force:
        print(f'[ui-brief] Brief already exists: {brief_path} (pass --force to overwrite)', file=sys.stderr)
        return 1

    design_dir.mkdir(parents=True, exist_ok=True)
    refs_dir.mkdir(parents=True, exist_ok=True)
    assets_dir.mkdir(parents=True, exist_ok=True)
    if not is_safe_repo_target(repo_path, brief_path):
        print(f'[ui-brief] Refusing symlink or path escaping repo: {brief_path}', file=sys.stderr)
        return 1

    package_label = (args.package or '').strip() or probe_res['workspace_status']['profile_summary'] or 'standard (ui)'
    title = (args.title or '').strip() or repo_path.name
    styles = split_csv(args.styles)
    refs = split_csv(args.refs)
    anti_refs = split_csv(args.anti_refs)
    store_dir = Path(args.store) if args.store else default_store_dir()
    personal_packs = load_matching_personal_packs(store_dir, args.category)

    diminishing_note = ''
    if args.draft_count > 10:
        diminishing_note = f'Draft count {args.draft_count} exceeds 10; marginal returns drop quickly above 10 drafts.'

    warnings = []
    if not probe_res['workspace_status']['artifacts_ignored']:
        warnings.append('Ensure artifacts/ is in .gitignore so closed-source screenshots never enter git.')

    detected = probe_res['detected_tools']
    recommended = probe_res['recommended_tools']
    ref_guide = probe_res['reference_guide']

    lines = [
        f'# Design Kickoff Brief — {title}',
        '',
        '## Project & Package',
        f'- Project: {title}',
        f'- MAUS Package: {package_label}',
        f'- Category & Surface: `{args.category}` on `{args.surface}` ({args.mode} mode)',
        f'- Created: {datetime.date.today().isoformat()}',
        '',
        '## Tools & MCP',
        '- Connected (ready to use): ' + (
            ', '.join(f"{t['name']} ({', '.join(t['detected_via'])})" for t in detected)
            if detected else 'None detected yet (using zero-install built-in extraction & artboard workflow)'
        ),
    ]
    if recommended:
        lines.append('- Optional recommendations (install only if user approves):')
        for rec in recommended:
            lines.append(f"  - {rec['name']} [{rec['pricing']}]: {rec['best_for']} — Setup: {rec['install_hint']}")
    else:
        lines.append('- Optional recommendations: Current connected tools already cover this category.')

    lines.extend([
        '',
        '## Reference Sources',
        '- Recommended galleries: ' + ('; '.join(ref_guide.get('recommended_sources', [])) or 'Category-matched live software references'),
        '- Suggested keywords: ' + (', '.join(ref_guide.get('search_keywords', [])) or args.category),
        '- Personal matching packs: ' + (
            ', '.join(f"{p['id']} ({'4-piece dossier' if p['has_dossier'] else 'theme'})" for p in personal_packs)
            if personal_packs else 'None matched in local store yet (use built-in presets or taste tournament)'
        ),
        '- User references: ' + (', '.join(refs) if refs else 'None added yet — share 1-3 URLs, local repos, or screenshots'),
        '',
        '## Anti-References & Boundaries',
        f"- Category pitfall: {ref_guide.get('pitfall_warning', 'Strip third-party logos/copy and validate contrast locally.')}",
        '- User anti-references (avoid): ' + (', '.join(anti_refs) if anti_refs else 'None specified yet (optional: attach 1 example you dislike)'),
        '- Copyright & hygiene: Keep closed-source screenshots in gitignored `artifacts/`; commit only original specs and snapshots in `docs/design/`.',
        '',
        '## Drafting & Asset Plan',
        '- Candidate styles: ' + (', '.join(styles) if styles else 'Confirm 3-round taste tournament or pick 2-5 presets/dossiers'),
        f'- Draft count: {args.draft_count}' + (' (note: >10 has diminishing returns)' if args.draft_count > 10 else ''),
        '- Project folders: `docs/design/references/` (extracted dossiers), `docs/design/assets/` (shipping media), `docs/spec/03-frontend-pack.md` (final contract).',
        '',
        '| Visual Slot | Required Asset or Rationale | Routed Tier / Tool | Target File in `docs/design/assets/` |',
        '| --- | --- | --- | --- |',
        '| Hero visual | Define subject/mood or pure-type rationale | open-assets / host-image-gen / flow | `hero.*` (or `none`) |',
        '| Icons | Single consistent icon set | open-assets (Lucide / Phosphor / Tabler) | package or local SVG |',
        '| Motion / poster | Key transition or static fallback poster | CSS cubic-bezier / flow | `poster.*` (if motion) |',
        '',
    ])

    brief_path.write_text('\n'.join(lines), encoding='utf-8')
    summary = {
        'brief_path': str(brief_path),
        'references_dir': str(refs_dir),
        'assets_dir': str(assets_dir),
        'detected_tools': [t['id'] for t in detected],
        'recommended_tools': [t['id'] for t in recommended],
        'personal_packs': [p['id'] for p in personal_packs],
        'artifacts_ignored': probe_res['workspace_status']['artifacts_ignored'],
        'diminishing_returns_note': diminishing_note,
        'warnings': warnings,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def validate_brief_file(path):
    p = Path(path)
    errors = []
    warnings = []
    if not p.is_file():
        return {'valid': False, 'errors': [f'Brief file not found: {p}'], 'warnings': [], 'lines': 0}

    lines = p.read_text(encoding='utf-8', errors='replace').splitlines()
    if len(lines) > MAX_BRIEF_LINES:
        errors.append(f'Exceeds {MAX_BRIEF_LINES} lines ({len(lines)} lines).')

    sections = {}
    current = None
    for idx, raw in enumerate(lines, start=1):
        stripped = raw.strip()
        if UNRESOLVED_RE.search(stripped):
            errors.append(f'Line {idx} still contains unresolved TODO/TBD marker.')
        matched_heading = None
        for name, pat in REQUIRED_SECTIONS:
            if pat.match(stripped):
                matched_heading = name
                break
        if matched_heading:
            current = matched_heading
            sections.setdefault(current, [])
        elif current and stripped:
            sections[current].append(stripped)

    for name, _ in REQUIRED_SECTIONS:
        if name not in sections:
            errors.append(f'Missing required section: {name}')
        elif not sections[name]:
            errors.append(f'Section "{name}" must not be empty.')

    return {
        'valid': not errors,
        'errors': errors,
        'warnings': warnings,
        'lines': len(lines),
    }


def cmd_validate_brief(args):
    report = validate_brief_file(args.path)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report['valid'] else 1


def build_parser():
    parser = argparse.ArgumentParser(description='MAUS frontend kickoff brief and design-tool probe.')
    sub = parser.add_subparsers(dest='cmd', required=True)

    p_cat = sub.add_parser('catalog', help='Print curated design-tool and category reference catalog.')
    p_cat.add_argument('--category', choices=VALID_CATEGORIES, default=None)
    p_cat.add_argument('--catalog', default=None)

    p_probe = sub.add_parser('probe', help='Safely probe active design MCPs, CLIs, and workspace status.')
    p_probe.add_argument('--category', choices=VALID_CATEGORIES, default='workbench')
    p_probe.add_argument('--host-mcps', default='', help='Comma-separated active MCP server names from host.')
    p_probe.add_argument('--repo', default='.')
    p_probe.add_argument('--catalog', default=None)
    p_probe.add_argument('--custom-tools', default=None)
    p_probe.add_argument('--skills-dir', action='append', default=[], help='Additional skills directory to probe for installed companions')

    p_init = sub.add_parser('init', help='Create docs/design/{brief.md,references/,assets/} kickoff scaffold.')
    p_init.add_argument('--repo', required=True)
    p_init.add_argument('--title', default='')
    p_init.add_argument('--category', choices=VALID_CATEGORIES, default='workbench')
    p_init.add_argument('--surface', choices=VALID_SURFACES, default='desktop-wide')
    p_init.add_argument('--mode', choices=VALID_MODES, default='standard')
    p_init.add_argument('--package', default='')
    p_init.add_argument('--styles', default='')
    p_init.add_argument('--draft-count', type=int, default=3)
    p_init.add_argument('--refs', default='')
    p_init.add_argument('--anti-refs', default='')
    p_init.add_argument('--host-mcps', default='')
    p_init.add_argument('--store', default='')
    p_init.add_argument('--catalog', default=None)
    p_init.add_argument('--custom-tools', default=None)
    p_init.add_argument('--skills-dir', action='append', default=[], help='Additional skills directory to probe for installed companions')
    p_init.add_argument('--force', action='store_true')

    p_val = sub.add_parser('validate-brief', help='Validate a docs/design/brief.md kickoff brief.')
    p_val.add_argument('path')
    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    handlers = {
        'catalog': cmd_catalog,
        'probe': cmd_probe,
        'init': cmd_init,
        'validate-brief': cmd_validate_brief,
    }
    return handlers[args.cmd](args)


if __name__ == '__main__':
    raise SystemExit(main())
