"""Zero-dependency stdio MCP App server for MAUS Studio (Antigravity plugin)."""

import argparse
import datetime
import importlib.util
import json
import os
import re
import shutil
import sys
from pathlib import Path

sys.dont_write_bytecode = True

SUPPORTED_TOOLS = ('ui', 'prompt', 'security:light', 'security:full')
FORBIDDEN_PREF_KEYS = frozenset({
    'interruption',
    'interrupt',
    'interrupt_mode',
    'cadence',
    'sleep_mode',
    'unattended',
    'quiet_mode',
})
LANG_RE = re.compile(r'^[a-zA-Z]{2,8}(?:-[a-zA-Z0-9]{2,8})?$')
PACK_META_KEYS = (
    'id', 'name', 'mode', 'layout_archetype', 'plain_summary',
    'color_rationale', 'copy_voice', 'anti_slop', 'tension_hint',
    'whitespace_budget', 'dials', 'craft_limits', 'tags', 'not_for',
    'source_ref', 'css_file', 'design_file', 'specimen_file',
    'saved_at', 'imported_at',
)


def _find_repo_or_plugin_root():
    here = Path(__file__).resolve()
    plugin_root = here.parents[1]
    if (plugin_root / 'skills').is_dir():
        return plugin_root, None
    repo_root = here.parents[3]
    return None, repo_root


def _load_ui_taste():
    plugin_root, repo_root = _find_repo_or_plugin_root()
    candidates = []
    if plugin_root is not None:
        for skill_dir in sorted((plugin_root / 'skills').glob('make-a-useful-slop*')):
            candidates.append(skill_dir / 'tools' / 'ui_taste.py')
    if repo_root is not None:
        candidates.append(repo_root / 'skills' / 'make-a-useful-slop' / 'tools' / 'ui_taste.py')
    for path in candidates:
        if path.is_file():
            spec = importlib.util.spec_from_file_location('maus_ui_taste', str(path))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    raise FileNotFoundError('Could not locate skills/make-a-useful-slop/tools/ui_taste.py')


UI_TASTE = _load_ui_taste()


def _resolve_builtin_dir(explicit):
    if explicit:
        return Path(explicit).expanduser().resolve()
    plugin_root, repo_root = _find_repo_or_plugin_root()
    if plugin_root is not None:
        for skill_dir in sorted((plugin_root / 'skills').glob('make-a-useful-slop*')):
            cand = skill_dir / 'resources' / 'templates' / 'ui-presets'
            if (cand / 'manifest.json').is_file():
                return cand
    if repo_root is not None:
        for cand in (
            repo_root / 'templates' / 'ui-presets',
            repo_root / 'skills' / 'make-a-useful-slop' / 'resources' / 'templates' / 'ui-presets',
        ):
            if (cand / 'manifest.json').is_file():
                return cand
    return UI_TASTE.default_builtin_dir()


def _resolve_version():
    plugin_root, repo_root = _find_repo_or_plugin_root()
    candidates = []
    if plugin_root is not None:
        for skill_dir in sorted((plugin_root / 'skills').glob('make-a-useful-slop*')):
            candidates.append(skill_dir / 'resources' / '.guardrails' / 'VERSION')
    if repo_root is not None:
        candidates.append(repo_root / '.guardrails' / 'VERSION')
    for path in candidates:
        if path.is_file():
            return path.read_text(encoding='utf-8').strip() or '0.8.0-beta'
    return '0.8.0-beta'


def _default_prefs_path():
    cfg_home = os.environ.get('XDG_CONFIG_HOME') or str(Path.home() / '.config')
    return Path(cfg_home) / 'make-a-useful-slop' / 'prefs.json'


def _atomic_write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f'.{path.name}.{os.getpid()}.tmp')
    try:
        tmp.write_text(text, encoding='utf-8')
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def _read_prefs(prefs_path):
    base = {'report': 'plain', 'ask': 'brief', 'lang': '', 'lang_auto': False, 'updated_at': ''}
    if not prefs_path.is_file():
        return base
    try:
        data = json.loads(prefs_path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return base
    if not isinstance(data, dict):
        return base
    out = dict(base)
    if data.get('report') in ('plain', 'balanced', 'technical'):
        out['report'] = data['report']
    if data.get('ask') in ('brief', 'thorough'):
        out['ask'] = data['ask']
    if isinstance(data.get('lang'), str):
        out['lang'] = data['lang']
    out['lang_auto'] = data.get('lang_auto') is True
    if isinstance(data.get('updated_at'), str):
        out['updated_at'] = data['updated_at']
    return out


def _extract_css_tokens(css_text):
    light_vars, dark_vars = {}, {}
    for match in UI_TASTE.THEME_BLOCK_RE.finditer(css_text):
        target = dark_vars if 'dark' in match.group(1).lower() else light_vars
        for key, val in UI_TASTE.PROP_RE.findall(match.group(2)):
            clean_val = val.strip()
            if not UI_TASTE.EXTERNAL_URL_RE.search(clean_val) and not UI_TASTE.UNSAFE_CSS_RE.search(clean_val):
                target[key.strip()] = clean_val
    return light_vars, dark_vars


def _enrich_pack(item, base_dir, source):
    pack = {k: item[k] for k in PACK_META_KEYS if k in item}
    pack['id'] = str(pack.get('id', ''))
    pack['name'] = str(pack.get('name') or pack['id'])
    pack['mode'] = pack.get('mode') if pack.get('mode') in ('standard', 'creative') else 'standard'
    pack['source'] = source
    pack['tags'] = pack.get('tags') if isinstance(pack.get('tags'), dict) else {}
    pack['not_for'] = pack.get('not_for') if isinstance(pack.get('not_for'), list) else []
    pack['tokens'] = {'light': {}, 'dark': {}}
    pack['contrast_ok'] = True
    pack['contrast_issues'] = []

    css_rel = str(pack.get('css_file') or ('theme.css' if source == 'personal' else f"{pack['id']}.css"))
    base_resolved = base_dir.resolve()
    css_path = (base_resolved / css_rel).resolve()
    if base_resolved in css_path.parents and css_path.is_file():
        css_text = css_path.read_text(encoding='utf-8', errors='replace')
        light_vars, dark_vars = _extract_css_tokens(css_text)
        issues = UI_TASTE.check_theme_contrast(light_vars, dark_vars)
        pack['tokens'] = {'light': light_vars, 'dark': dark_vars}
        pack['contrast_ok'] = len(issues) == 0
        pack['contrast_issues'] = issues

    design_rel = str(pack.get('design_file') or 'DESIGN.md')
    specimen_rel = str(pack.get('specimen_file') or 'specimen.html')
    design_path = (base_resolved / design_rel).resolve()
    specimen_path = (base_resolved / specimen_rel).resolve()
    pack['has_design'] = (base_resolved in design_path.parents and design_path.is_file())
    pack['has_specimen'] = (base_resolved in specimen_path.parents and specimen_path.is_file())
    return pack


def _collect_packs(store_dir, builtin_dir):
    packs = []
    if builtin_dir and (builtin_dir / 'manifest.json').is_file():
        try:
            data = json.loads((builtin_dir / 'manifest.json').read_text(encoding='utf-8'))
            for item in data.get('presets', []):
                if isinstance(item, dict) and UI_TASTE.SLUG_RE.fullmatch(str(item.get('id', ''))):
                    packs.append(_enrich_pack(item, builtin_dir, 'builtin'))
        except (OSError, json.JSONDecodeError):
            pass

    packs_dir = store_dir / 'packs'
    if packs_dir.is_dir():
        for entry in sorted(packs_dir.iterdir()):
            mf = entry / 'manifest.json'
            if not entry.is_dir() or not mf.is_file():
                continue
            if not UI_TASTE.SLUG_RE.fullmatch(entry.name):
                continue
            try:
                item = json.loads(mf.read_text(encoding='utf-8'))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(item, dict):
                item.setdefault('id', entry.name)
                packs.append(_enrich_pack(item, entry, 'personal'))
    return packs


def _parse_profile_file(profile_path):
    preset = ''
    modules_raw = None
    high_risk_paths = ''
    for raw in profile_path.read_text(encoding='utf-8', errors='replace').splitlines():
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        if line.startswith('preset='):
            preset = line.split('=', 1)[1].strip()
        elif line.startswith('modules='):
            modules_raw = line.split('=', 1)[1].strip()
        elif line.startswith('high_risk_paths='):
            high_risk_paths = line.split('=', 1)[1].strip()
    if modules_raw is None:
        if preset in ('heavy', 'strict'):
            modules = ['delivery', 'critique:full', 'review', 'structure', 'security:full']
        elif preset in ('medium', 'standard'):
            modules = ['delivery', 'critique:brief', 'review', 'security:light']
        else:
            modules = []
    else:
        modules = [m.strip() for m in modules_raw.split(',') if m.strip()]
    return preset, modules, high_risk_paths, (modules_raw is not None)


def _summarize_frontend_pack(repo_root):
    pack_path = repo_root / 'docs' / 'spec' / '03-frontend-pack.md'
    if not pack_path.is_file():
        return {'present': False, 'path': str(pack_path), 'sections': {}}
    sections = {}
    current = ''
    for raw in pack_path.read_text(encoding='utf-8', errors='replace').splitlines():
        line = raw.strip()
        if line.startswith('#'):
            current = line.lstrip('# ').strip()
            continue
        if current and line and current not in sections:
            sections[current] = line.lstrip('-*0123456789. ').strip()[:180]
    return {'present': True, 'path': str(pack_path), 'sections': sections}


def _read_project_state(workspace_path):
    if not workspace_path or not isinstance(workspace_path, str):
        return {
            'loaded': False,
            'workspace_path': '',
            'profile_exists': False,
            'package_label': '未加载项目',
            'preset': '',
            'modules': [],
            'high_risk_paths': '',
            'sealed': False,
            'seal_reason': '',
            'editable': False,
            'frontend_pack': {'present': False, 'path': '', 'sections': {}},
        }
    ws = Path(workspace_path).expanduser().resolve()
    if not ws.is_dir():
        return {
            'loaded': False,
            'workspace_path': str(ws),
            'error': '目录不存在，请检查工作区路径。',
            'profile_exists': False,
            'package_label': '路径无效',
            'preset': '',
            'modules': [],
            'high_risk_paths': '',
            'sealed': False,
            'seal_reason': '',
            'editable': False,
            'frontend_pack': {'present': False, 'path': '', 'sections': {}},
        }
    profile_path = ws / '.guardrails' / 'profile'
    manifest_path = ws / '.guardrails' / 'manifest.sha256'
    manifest_exists = manifest_path.exists() or manifest_path.is_symlink()
    frontend_pack = _summarize_frontend_pack(ws)
    if not profile_path.is_file() or profile_path.is_symlink():
        return {
            'loaded': True,
            'workspace_path': str(ws),
            'profile_exists': False,
            'package_label': '轻量或未初始化',
            'preset': '',
            'modules': [],
            'high_risk_paths': '',
            'sealed': manifest_exists,
            'seal_reason': '检测到安全防篡改清单' if manifest_exists else '',
            'editable': False,
            'frontend_pack': frontend_pack,
        }
    preset, modules, high_risk_paths, _ = _parse_profile_file(profile_path)
    sealed = preset in ('heavy', 'strict') or bool(high_risk_paths) or manifest_exists
    reasons = []
    if preset in ('heavy', 'strict'):
        reasons.append('严格档项目')
    if high_risk_paths:
        reasons.append('已配置高风险路径')
    if manifest_exists:
        reasons.append('存在防篡改密封清单')
    pkg_label = '严格' if preset in ('heavy', 'strict') else ('标准' if preset in ('medium', 'standard') else '未识别')
    return {
        'loaded': True,
        'workspace_path': str(ws),
        'profile_exists': True,
        'package_label': pkg_label,
        'preset': preset,
        'modules': modules,
        'high_risk_paths': high_risk_paths,
        'sealed': sealed,
        'seal_reason': ' / '.join(reasons),
        'editable': (not sealed) and (preset in ('medium', 'standard')),
        'frontend_pack': frontend_pack,
    }


def _clean_traits(values):
    if not isinstance(values, list):
        return []
    out, seen = [], set()
    for raw in values:
        if not isinstance(raw, str):
            continue
        item = re.sub(r'[\r\n\t]+', ' ', raw).strip()[:80]
        if item and item not in seen:
            seen.add(item)
            out.append(item)
        if len(out) >= 30:
            break
    return out


class MausStudioServer:
    def __init__(self, args):
        self.title = args.title
        self.store_dir = Path(args.store).expanduser().resolve() if args.store else UI_TASTE.default_store_dir()
        self.prefs_path = Path(args.prefs).expanduser().resolve() if args.prefs else _default_prefs_path()
        self.builtin_dir = _resolve_builtin_dir(args.builtin_dir)
        self.html_override = Path(args.html).expanduser().resolve() if args.html else None
        self.version = _resolve_version()

    def resolve_html_path(self):
        env_html = os.environ.get('MAUS_STUDIO_HTML', '').strip()
        if env_html:
            return Path(env_html).expanduser().resolve()
        if self.html_override is not None:
            return self.html_override
        return Path(__file__).resolve().parent / 'studio.html'

    def build_state(self, workspace_path=''):
        try:
            taste_profile = UI_TASTE.load_profile(self.store_dir)
        except (OSError, json.JSONDecodeError):
            taste_profile = UI_TASTE.empty_profile()
        return {
            'version': self.version,
            'title': self.title,
            'prefs': _read_prefs(self.prefs_path),
            'taste_profile': taste_profile,
            'packs': _collect_packs(self.store_dir, self.builtin_dir),
            'project': _read_project_state(workspace_path),
        }

    def tool_definitions(self):
        app_only = {'ui': {'visibility': ['app']}}
        return [
            {
                'name': 'open_maus_studio',
                'title': self.title,
                'description': 'Open MAUS Studio to inspect or adjust UI taste, style packs, reporting preferences, and project guardrail status.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'workspace_path': {
                            'type': 'string',
                            'description': 'Optional repository path to inspect project guardrails and 03-frontend-pack.md.',
                        },
                    },
                    'additionalProperties': False,
                },
                '_meta': {
                    'ui': {'resourceUri': 'ui://maus/studio.html'},
                    'com.google.antigravity/ui': {
                        'entrypoints': [
                            {'type': 'aux_pane', 'title': self.title},
                            {'type': 'global', 'title': self.title},
                        ],
                    },
                },
            },
            {
                'name': 'app_get_state',
                'description': 'Load current MAUS taste profile, packs, user preferences, and optional project state.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {'workspace_path': {'type': 'string'}},
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_save_taste_profile',
                'description': 'Save personal ui-taste-1 profile traits.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'default_mode': {'type': 'string', 'enum': ['standard', 'creative']},
                        'whitespace_pref': {'type': 'string', 'enum': ['airy', 'balanced', 'dense']},
                        'studio_skin': {'type': 'string', 'enum': ['editorial', 'workbench', 'atelier']},
                        'copy_voice': {'type': 'string'},
                        'liked_traits': {'type': 'array', 'items': {'type': 'string'}},
                        'disliked_traits': {'type': 'array', 'items': {'type': 'string'}},
                        'workspace_path': {'type': 'string'},
                    },
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_save_prefs',
                'description': 'Save user prefs.json (report tier, question depth, and language only).',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'report': {'type': 'string', 'enum': ['plain', 'balanced', 'technical']},
                        'ask': {'type': 'string', 'enum': ['brief', 'thorough']},
                        'lang': {'type': 'string'},
                        'workspace_path': {'type': 'string'},
                    },
                    'additionalProperties': True,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_import_pack_bundle',
                'description': 'Import a validated ui-pack-bundle-1 JSON string into personal packs.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'bundle_json': {'type': 'string'},
                        'workspace_path': {'type': 'string'},
                    },
                    'required': ['bundle_json'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_export_pack_bundle',
                'description': 'Export a built-in or personal pack as a ui-pack-bundle-1 JSON string.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'pack_id': {'type': 'string'},
                        'source': {'type': 'string', 'enum': ['personal', 'builtin']},
                    },
                    'required': ['pack_id'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_get_pack_detail',
                'description': 'Fetch extracted DESIGN.md and sanitized specimen.html for a dossier.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'pack_id': {'type': 'string'},
                        'source': {'type': 'string', 'enum': ['personal', 'builtin']},
                    },
                    'required': ['pack_id'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_delete_personal_pack',
                'description': 'Delete a saved personal style pack by id.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'pack_id': {'type': 'string'},
                        'workspace_path': {'type': 'string'},
                    },
                    'required': ['pack_id'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_toggle_project_module',
                'description': 'Toggle a safe module on an unsealed Standard project profile.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'workspace_path': {'type': 'string'},
                        'module': {'type': 'string', 'enum': list(SUPPORTED_TOOLS)},
                        'enabled': {'type': 'boolean'},
                    },
                    'required': ['workspace_path', 'module', 'enabled'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
        ]

    def _ok(self, text, payload):
        return {
            'content': [{'type': 'text', 'text': text}],
            'structuredContent': payload,
        }

    def _err(self, text, extra=None):
        payload = {'ok': False, 'error': text}
        if extra:
            payload.update(extra)
        return {
            'isError': True,
            'content': [{'type': 'text', 'text': text}],
            'structuredContent': payload,
        }

    def call_tool(self, name, args):
        args = args if isinstance(args, dict) else {}
        ws = args.get('workspace_path', '')
        if not isinstance(ws, str):
            ws = ''

        if name == 'open_maus_studio':
            state = self.build_state(ws)
            n_packs = len(state['packs'])
            return self._ok(
                f"已打开 {self.title}（已加载 {n_packs} 套风格包，汇报档位为 {state['prefs']['report']}）。",
                state,
            )

        if name == 'app_get_state':
            state = self.build_state(ws)
            return self._ok('已刷新状态。', {'ok': True, 'state': state})

        if name == 'app_save_taste_profile':
            try:
                profile = UI_TASTE.load_profile(self.store_dir)
            except (OSError, json.JSONDecodeError):
                profile = UI_TASTE.empty_profile()
            mode = args.get('default_mode', profile['default_mode'])
            whitespace = args.get('whitespace_pref', profile['whitespace_pref'])
            skin = args.get('studio_skin', profile.get('studio_skin', 'editorial'))
            if mode not in ('standard', 'creative') or whitespace not in ('airy', 'balanced', 'dense') or skin not in UI_TASTE.STUDIO_SKINS:
                return self._err('无效的默认模式、留白偏好或工作室主题。')
            voice = args.get('copy_voice', profile.get('copy_voice', ''))
            if not isinstance(voice, str):
                return self._err('文案语气必须是字符串。')
            profile['default_mode'] = mode
            profile['whitespace_pref'] = whitespace
            profile['studio_skin'] = skin
            profile['copy_voice'] = re.sub(r'[\r\n]+', ' ', voice).strip()[:300]
            if 'liked_traits' in args:
                profile['liked_traits'] = _clean_traits(args['liked_traits'])
            if 'disliked_traits' in args:
                profile['disliked_traits'] = _clean_traits(args['disliked_traits'])
            profile['updated_at'] = datetime.date.today().isoformat()
            _atomic_write_text(self.store_dir / 'profile.json', json.dumps(profile, ensure_ascii=False, indent=2) + '\n')
            return self._ok('个人视觉品味已保存。', {'ok': True, 'state': self.build_state(ws)})

        if name == 'app_save_prefs':
            bad_keys = [k for k in args if k in FORBIDDEN_PREF_KEYS]
            if bad_keys:
                return self._err(f'禁止持久化会话中断策略字段: {", ".join(sorted(bad_keys))}')
            raw_existing = {}
            if self.prefs_path.is_file():
                try:
                    loaded = json.loads(self.prefs_path.read_text(encoding='utf-8'))
                    if isinstance(loaded, dict):
                        raw_existing = {k: v for k, v in loaded.items() if k not in FORBIDDEN_PREF_KEYS}
                except (OSError, json.JSONDecodeError):
                    raw_existing = {}
            report = args.get('report', raw_existing.get('report', 'plain'))
            ask = args.get('ask', raw_existing.get('ask', 'brief'))
            if report not in ('plain', 'balanced', 'technical') or ask not in ('brief', 'thorough'):
                return self._err('无效的汇报深度或提问预算设置。')
            raw_existing['report'] = report
            raw_existing['ask'] = ask
            if 'lang' in args:
                lang_val = args.get('lang')
                if not isinstance(lang_val, str):
                    return self._err('语言设置必须是字符串。')
                clean_lang = lang_val.strip()
                if not clean_lang or clean_lang.lower() == 'auto':
                    raw_existing.pop('lang', None)
                    raw_existing.pop('lang_auto', None)
                elif LANG_RE.fullmatch(clean_lang):
                    raw_existing['lang'] = clean_lang
                    raw_existing.pop('lang_auto', None)
                else:
                    return self._err('语言代码格式无效（示例: zh, zh-CN, en）。')
            raw_existing['updated_at'] = datetime.date.today().isoformat()
            _atomic_write_text(self.prefs_path, json.dumps(raw_existing, ensure_ascii=False, indent=2) + '\n')
            return self._ok('通用偏好已保存。', {'ok': True, 'state': self.build_state(ws)})

        if name == 'app_import_pack_bundle':
            raw_json = args.get('bundle_json', '')
            if not isinstance(raw_json, str) or not raw_json.strip():
                return self._err('请提供风格包 JSON 内容。')
            try:
                bundle = json.loads(raw_json)
            except json.JSONDecodeError as exc:
                return self._err(f'风格包 JSON 解析失败: {exc}')
            if not isinstance(bundle, dict) or bundle.get('schema') != 'ui-pack-bundle-1':
                return self._err('风格包格式不匹配（需要 ui-pack-bundle-1）。')
            manifest = bundle.get('manifest')
            theme_css = bundle.get('theme_css')
            if not isinstance(manifest, dict) or not isinstance(theme_css, str):
                return self._err('风格包缺少 manifest 对象或 theme_css 字符串。')
            pack_id = str(manifest.get('id', ''))
            if not UI_TASTE.SLUG_RE.fullmatch(pack_id):
                return self._err(f'风格包 ID "{pack_id}" 不合法，仅允许小写字母、数字和连字符。')
            manifest_no_ref = {k: v for k, v in manifest.items() if k != 'source_ref'}
            manifest_no_ref_str = json.dumps(manifest_no_ref, ensure_ascii=False)
            if UI_TASTE.EXTERNAL_URL_RE.search(theme_css) or UI_TASTE.EXTERNAL_URL_RE.search(manifest_no_ref_str):
                return self._err('拒绝导入包含外部 http/https 链接的风格包。')
            if UI_TASTE.UNSAFE_CSS_RE.search(theme_css) or UI_TASTE.UNSAFE_SPECIMEN_RE.search(manifest_no_ref_str):
                return self._err('拒绝导入包含 </style> 或 <script> 标签的内容。')
            design_md = bundle.get('design_md')
            specimen_html = bundle.get('specimen_html')
            if specimen_html is not None:
                if not isinstance(specimen_html, str):
                    return self._err('specimen_html 必须是字符串。')
                spec_errs = UI_TASTE.validate_specimen_html(specimen_html)
                if spec_errs:
                    return self._err(f'拒绝不安全的标本页面: {"; ".join(spec_errs)}')
            packs_root = (self.store_dir / 'packs').resolve()
            pack_dir = (packs_root / pack_id).resolve()
            if pack_dir.parent != packs_root:
                return self._err('非法的目标路径。')
            clean_manifest = dict(manifest)
            clean_manifest['id'] = pack_id
            clean_manifest['css_file'] = 'theme.css'
            clean_manifest['imported_at'] = datetime.date.today().isoformat()
            pack_dir.mkdir(parents=True, exist_ok=True)
            _atomic_write_text(pack_dir / 'theme.css', theme_css)
            if isinstance(design_md, str) and design_md.strip():
                _atomic_write_text(pack_dir / 'DESIGN.md', design_md)
                clean_manifest['design_file'] = 'DESIGN.md'
            if isinstance(specimen_html, str) and specimen_html.strip():
                _atomic_write_text(pack_dir / 'specimen.html', specimen_html)
                clean_manifest['specimen_file'] = 'specimen.html'
            _atomic_write_text(pack_dir / 'manifest.json', json.dumps(clean_manifest, ensure_ascii=False, indent=2) + '\n')
            light_vars, dark_vars = _extract_css_tokens(theme_css)
            contrast_issues = UI_TASTE.check_theme_contrast(light_vars, dark_vars)
            return self._ok(
                f'已导入风格包 {pack_id}。',
                {'ok': True, 'pack_id': pack_id, 'contrast_issues': contrast_issues, 'state': self.build_state(ws)},
            )

        if name == 'app_export_pack_bundle':
            pack_id = str(args.get('pack_id', ''))
            if not UI_TASTE.SLUG_RE.fullmatch(pack_id):
                return self._err(f'非法的风格包 ID "{pack_id}"。')
            source = args.get('source', '')
            bundle_obj = self._find_pack_bundle(pack_id, source)
            if bundle_obj is None:
                return self._err(f'未找到风格包 "{pack_id}"。')
            return self._ok(
                f'已导出风格包 {pack_id}。',
                {
                    'ok': True,
                    'pack_id': pack_id,
                    'bundle': bundle_obj,
                    'bundle_json': json.dumps(bundle_obj, ensure_ascii=False, indent=2),
                },
            )

        if name == 'app_get_pack_detail':
            pack_id = str(args.get('pack_id', ''))
            if not UI_TASTE.SLUG_RE.fullmatch(pack_id):
                return self._err(f'非法的风格包 ID "{pack_id}"。')
            source = args.get('source', '')
            bundle_obj = self._find_pack_bundle(pack_id, source)
            if bundle_obj is None:
                return self._err(f'未找到风格包 "{pack_id}"。')
            spec_html = bundle_obj.get('specimen_html', '')
            if spec_html and UI_TASTE.validate_specimen_html(spec_html):
                spec_html = ''
            return self._ok(
                f'已加载 {pack_id} 档案详情。',
                {
                    'ok': True,
                    'pack_id': pack_id,
                    'design_md': bundle_obj.get('design_md', ''),
                    'specimen_html': spec_html,
                },
            )

        if name == 'app_delete_personal_pack':
            pack_id = str(args.get('pack_id', ''))
            if not UI_TASTE.SLUG_RE.fullmatch(pack_id):
                return self._err(f'非法的风格包 ID "{pack_id}"。')
            packs_root = (self.store_dir / 'packs').resolve()
            target_dir = (packs_root / pack_id).resolve()
            if target_dir.parent != packs_root or not target_dir.is_dir():
                return self._err(f'未找到个人收藏风格包 "{pack_id}"（内置预设不可删除）。')
            shutil.rmtree(target_dir)
            return self._ok(f'已删除个人风格包 {pack_id}。', {'ok': True, 'state': self.build_state(ws)})

        if name == 'app_toggle_project_module':
            module = args.get('module', '')
            enabled = args.get('enabled')
            if module not in SUPPORTED_TOOLS or not isinstance(enabled, bool):
                return self._err('不支持的功能开关或参数类型错误。')
            if not ws:
                return self._err('请先填写项目工作区路径。')
            repo = Path(ws).expanduser().resolve()
            if not repo.is_dir():
                return self._err('工作区路径不存在。')
            profile_path = repo / '.guardrails' / 'profile'
            if not profile_path.is_file() or profile_path.is_symlink():
                return self._err('该项目缺少可编辑的 .guardrails/profile，请先在对话中初始化。')
            preset, modules, high_risk_paths, _ = _parse_profile_file(profile_path)
            manifest_path = repo / '.guardrails' / 'manifest.sha256'
            manifest_exists = manifest_path.exists() or manifest_path.is_symlink()
            if preset in ('heavy', 'strict') or bool(high_risk_paths) or manifest_exists:
                return self._err(
                    '该项目已启用严格防篡改锁定（存在密封清单、高风险路径或严格档），面板只读，不可直接修改模块。',
                    extra={'sealed': True},
                )
            if preset not in ('medium', 'standard'):
                return self._err(f'当前套餐 "{preset or "unknown"}" 不支持通过面板自动切换模块。')

            if enabled:
                mod_prefix = module.split(':', 1)[0]
                filtered = [m for m in modules if m.split(':', 1)[0] != mod_prefix]
                if module == 'security:full' and 'review' not in [m.split(':', 1)[0] for m in filtered]:
                    filtered.append('review')
                filtered.append(module)
            else:
                filtered = [m for m in modules if m != module]

            new_text = f"preset={preset}\nmodules={','.join(filtered)}\n"
            _atomic_write_text(profile_path, new_text)
            return self._ok(
                f"已{'开启' if enabled else '关闭'} {module}。",
                {'ok': True, 'state': self.build_state(str(repo))},
            )

        return self._err(f'未知工具: {name}')

    def _find_pack_bundle(self, pack_id, preferred_source=''):
        if preferred_source != 'builtin':
            packs_root = (self.store_dir / 'packs').resolve()
            pdir = (packs_root / pack_id).resolve()
            if pdir.parent == packs_root and (pdir / 'manifest.json').is_file() and (pdir / 'theme.css').is_file():
                manifest = json.loads((pdir / 'manifest.json').read_text(encoding='utf-8'))
                manifest['id'] = pack_id
                manifest['css_file'] = 'theme.css'
                bundle = {
                    'schema': 'ui-pack-bundle-1',
                    'manifest': manifest,
                    'theme_css': (pdir / 'theme.css').read_text(encoding='utf-8'),
                }
                df = (pdir / str(manifest.get('design_file') or 'DESIGN.md')).resolve()
                sf = (pdir / str(manifest.get('specimen_file') or 'specimen.html')).resolve()
                if df.parent == pdir and df.is_file():
                    bundle['design_md'] = df.read_text(encoding='utf-8')
                if sf.parent == pdir and sf.is_file():
                    bundle['specimen_html'] = sf.read_text(encoding='utf-8')
                return bundle
        if preferred_source != 'personal' and self.builtin_dir and (self.builtin_dir / 'manifest.json').is_file():
            data = json.loads((self.builtin_dir / 'manifest.json').read_text(encoding='utf-8'))
            for item in data.get('presets', []):
                if item.get('id') == pack_id:
                    css_rel = str(item.get('css_file') or f'{pack_id}.css')
                    b_resolved = self.builtin_dir.resolve()
                    css_path = (b_resolved / css_rel).resolve()
                    if b_resolved in css_path.parents and css_path.is_file():
                        clean = {k: item[k] for k in item if k != 'source'}
                        clean['css_file'] = 'theme.css'
                        return {
                            'schema': 'ui-pack-bundle-1',
                            'manifest': clean,
                            'theme_css': css_path.read_text(encoding='utf-8'),
                        }
        return None

    def handle_request(self, msg):
        method = msg.get('method')
        req_id = msg.get('id')
        params = msg.get('params') or {}

        if req_id is None:
            return None

        if method == 'initialize':
            client_proto = params.get('protocolVersion') or '2025-06-18'
            result = {
                'protocolVersion': client_proto,
                'capabilities': {'tools': {}, 'resources': {}},
                'serverInfo': {'name': 'maus-studio', 'version': self.version},
            }
            return {'jsonrpc': '2.0', 'id': req_id, 'result': result}

        if method == 'ping':
            return {'jsonrpc': '2.0', 'id': req_id, 'result': {}}

        if method == 'resources/list':
            return {
                'jsonrpc': '2.0',
                'id': req_id,
                'result': {
                    'resources': [
                        {
                            'uri': 'ui://maus/studio.html',
                            'name': self.title,
                            'description': 'Interactive MAUS configuration panel for UI taste, general prefs, and project state.',
                            'mimeType': 'text/html;profile=mcp-app',
                            '_meta': {'ui': {'prefersBorder': False}},
                        }
                    ]
                },
            }

        if method == 'resources/read':
            uri = params.get('uri')
            if uri != 'ui://maus/studio.html':
                return {'jsonrpc': '2.0', 'id': req_id, 'error': {'code': -32002, 'message': f'Unknown resource: {uri}'}}
            html_path = self.resolve_html_path()
            if not html_path.is_file():
                return {'jsonrpc': '2.0', 'id': req_id, 'error': {'code': -32603, 'message': f'Missing studio HTML at {html_path}'}}
            html_text = html_path.read_text(encoding='utf-8')
            return {
                'jsonrpc': '2.0',
                'id': req_id,
                'result': {
                    'contents': [
                        {
                            'uri': 'ui://maus/studio.html',
                            'mimeType': 'text/html;profile=mcp-app',
                            'text': html_text,
                            '_meta': {'ui': {'prefersBorder': False}},
                        }
                    ]
                },
            }

        if method == 'tools/list':
            return {'jsonrpc': '2.0', 'id': req_id, 'result': {'tools': self.tool_definitions()}}

        if method == 'tools/call':
            t_name = params.get('name', '')
            t_args = params.get('arguments') or {}
            return {'jsonrpc': '2.0', 'id': req_id, 'result': self.call_tool(t_name, t_args)}

        return {'jsonrpc': '2.0', 'id': req_id, 'error': {'code': -32601, 'message': f'Method not found: {method}'}}

    def serve(self):
        for raw_line in sys.stdin:
            line = raw_line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError as exc:
                resp = {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': f'Parse error: {exc}'}}
                sys.stdout.write(json.dumps(resp, ensure_ascii=False) + '\n')
                sys.stdout.flush()
                continue
            if not isinstance(msg, dict):
                continue
            try:
                resp = self.handle_request(msg)
            except (OSError, ValueError, RuntimeError, KeyError, TypeError, LookupError) as exc:
                sys.stderr.write(f'[maus-mcp] unhandled error: {exc}\n')
                sys.stderr.flush()
                req_id = msg.get('id')
                resp = {'jsonrpc': '2.0', 'id': req_id, 'error': {'code': -32603, 'message': str(exc)}} if req_id is not None else None
            if resp is not None:
                sys.stdout.write(json.dumps(resp, ensure_ascii=False) + '\n')
                sys.stdout.flush()


def main(argv=None):
    parser = argparse.ArgumentParser(description='MAUS Studio stdio MCP App server')
    parser.add_argument('--title', default='MAUS Studio', help='Display title for UI entrypoints')
    parser.add_argument('--store', default=None, help='Override ui-taste directory')
    parser.add_argument('--prefs', default=None, help='Override prefs.json path')
    parser.add_argument('--builtin-dir', default=None, help='Override built-in ui-presets directory')
    parser.add_argument('--html', default=None, help='Override path to bundled studio.html')
    args = parser.parse_args(argv)
    MausStudioServer(args).serve()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
