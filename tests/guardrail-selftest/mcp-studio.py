"""Self-test for packaged MAUS Studio MCP App server & bundled studio.html."""

import base64
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

agy_dir = Path(sys.argv[1])
agy_off_dir = Path(sys.argv[2])
sandbox = Path(sys.argv[3])
repo_root = Path(sys.argv[4])

for pdir, expected_title in ((agy_dir, 'MAUS Studio'), (agy_off_dir, 'MAUS Studio (Official)')):
    mcp_cfg_file = pdir / 'mcp_config.json'
    assert mcp_cfg_file.is_file(), f'missing {mcp_cfg_file}'
    cfg = json.loads(mcp_cfg_file.read_text(encoding='utf-8'))
    studio = cfg['mcpServers']['studio']
    assert studio['command'] == 'python3'
    assert '${PLUGIN_ROOT}/mcp/maus_mcp_server.py' in studio['args']
    assert expected_title in studio['args'], (pdir, studio['args'])
    assert (pdir / 'mcp' / 'maus_mcp_server.py').is_file()
    assert (pdir / 'mcp' / 'host_adapter.py').is_file(), 'antigravity install must ship its host adapter'
    assert not (pdir / 'mcp/studio.html').exists()
    html_file = Path(os.environ['MAUS_RUNTIME_HOME']) / 'studio/studio.html'
    assert html_file.is_file()
    html_text = html_file.read_text(encoding='utf-8')
    assert len(html_text.encode('utf-8')) < 1024 * 1024, 'studio.html exceeds 1 MiB'
    assert 'ui/initialize' in html_text
    assert 'upgrade-banner' in html_text and '-upgrade' in html_text
    assert not re.search(r'<link\b|<script\s+src\s*=', html_text, re.IGNORECASE)
    assert not re.search(r'url\(\s*["\']?https?://', html_text)
    assert 'fetch(' not in html_text

xdg_home = sandbox / 'mcp-xdg'
xdg_home.mkdir(parents=True, exist_ok=True)
env = {**os.environ, 'XDG_CONFIG_HOME': str(xdg_home)}

reqs = [
    {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-06-18', 'capabilities': {}}},
    {'jsonrpc': '2.0', 'method': 'notifications/initialized'},
    {'jsonrpc': '2.0', 'id': 2, 'method': 'ping'},
    {'jsonrpc': '2.0', 'id': 3, 'method': 'resources/list'},
    {'jsonrpc': '2.0', 'id': 4, 'method': 'resources/read', 'params': {'uri': 'ui://maus/studio.html'}},
    {'jsonrpc': '2.0', 'id': 5, 'method': 'tools/list'},
    {'jsonrpc': '2.0', 'id': 6, 'method': 'tools/call', 'params': {'name': 'open_maus_studio', 'arguments': {}}},
]

proc = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in reqs) + '\n',
    text=True,
    capture_output=True,
    env=env,
    check=True,
)
lines = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
assert [r['id'] for r in lines] == [1, 2, 3, 4, 5, 6], f'notification should not emit response: {lines}'

init_res = lines[0]['result']
assert init_res['protocolVersion'] == '2025-06-18'
assert 'tools' in init_res['capabilities'] and 'resources' in init_res['capabilities']

res_list = lines[2]['result']['resources']
assert res_list[0]['uri'] == 'ui://maus/studio.html'
assert res_list[0]['mimeType'] == 'text/html;profile=mcp-app'

res_read = lines[3]['result']['contents'][0]
assert res_read['mimeType'] == 'text/html;profile=mcp-app' and len(res_read['text']) > 5000

tools = {t['name']: t for t in lines[4]['result']['tools']}
open_meta = tools['open_maus_studio']['_meta']
assert open_meta['ui']['resourceUri'] == 'ui://maus/studio.html'
eps = open_meta['com.google.antigravity/ui']['entrypoints']
assert {(e['type'], e['title']) for e in eps} == {('aux_pane', 'MAUS Studio'), ('global', 'MAUS Studio')}

for app_tool in (
    'app_get_state', 'app_save_taste_profile', 'app_save_prefs',
    'app_save_habits', 'app_save_custom_tools',
    'app_import_pack_bundle', 'app_export_pack_bundle',
    'app_delete_personal_pack', 'app_toggle_project_module',
    'app_select_project', 'app_remove_project', 'app_remove_registry_tool',
    'app_save_design_libraries', 'app_update_pack_tags',
    'app_request_project_tier',
    'app_export_maus_profile', 'app_reveal_profile_backup', 'app_import_maus_profile', 'app_build_issue_report',
):
    assert tools[app_tool]['_meta']['ui']['visibility'] == ['app'], app_tool

for retired in ('set_learning_mode', 'app_resolve_habit_candidate', 'app_promote_project_habit'):
    assert retired not in tools, f'{retired} must stay removed (Batch 7.5)'
assert tools['record_engineering_habit']['inputSchema']['properties']['action']['enum'] == ['remember', 'forget']
for model_tool in ('record_engineering_habit',):
    assert '_meta' not in tools[model_tool], f'{model_tool} must be model-facing (not app-only)'

open_sc = lines[5]['result']['structuredContent']
assert len(open_sc['packs']) == 1  # only the official MAUS pack ships built in
assert open_sc['prefs']['report'] == 'plain'
assert open_sc['taste_profile']['schema'] == 'ui-taste-1'
assert open_sc['taste_profile']['studio_skin'] == 'mineral'
assert open_sc['habits']['schema'] == 'maus-habits-1'
assert open_sc['custom_tools']['schema'] == 'maus-custom-tools-1'
assert len(open_sc['design_tools']) >= 5
assert all(isinstance(p.get('tags'), dict) and isinstance(p.get('not_for'), list) for p in open_sc['packs'])

# Prepare two test workspaces: unsealed medium vs sealed heavy vs broken-symlink manifest
ws_med = sandbox / 'mcp-ws-medium'
(ws_med / '.maus').mkdir(parents=True)
(ws_med / '.maus' / 'policy.json').write_text('{"level": "standard", "modules": ["gate", "delivery", "critique:brief", "review", "security:light"]}\n', encoding='utf-8')
(ws_med / '.maus' / 'preferences.json').write_text('{"schema":"maus-project-prefs-1","habits":[]}\n', encoding='utf-8')
(ws_med / 'docs' / 'spec').mkdir(parents=True)
(ws_med / 'docs' / 'spec' / '03-frontend-pack.md').write_text('# Pack\n## Aesthetic Dials & Memorability\nQuiet ledger\n', encoding='utf-8')
(ws_med / 'docs' / 'design').mkdir(parents=True)
(ws_med / 'docs' / 'design' / 'brief.md').write_text('# Design Kickoff Brief — Demo\n## Project & Package\n- MAUS\n', encoding='utf-8')

ws_heavy = sandbox / 'mcp-ws-heavy'
(ws_heavy / '.maus').mkdir(parents=True)
(ws_heavy / '.maus' / 'policy.json').write_text('{"level": "strict", "modules": ["gate", "delivery", "critique:full", "review", "structure", "security:full"], "high_risk": ["src/auth/**"]}\n', encoding='utf-8')
(ws_heavy / '.maus' / 'manifest.sha256').write_text('deadbeef  .maus/policy.json\n', encoding='utf-8')

ws_sym = sandbox / 'mcp-ws-symlink'
(ws_sym / '.maus').mkdir(parents=True)
(ws_sym / '.maus' / 'policy.json').write_text('{"level": "standard", "modules": ["gate", "delivery", "critique:brief", "review", "security:light"]}\n', encoding='utf-8')
os.symlink('/nonexistent/target/manifest.sha256', ws_sym / '.maus' / 'manifest.sha256')

prefs_file = xdg_home / 'make-a-useful-slop' / 'prefs.json'
prefs_file.parent.mkdir(parents=True, exist_ok=True)
prefs_file.write_text(json.dumps({'report': 'plain', 'lang': 'en', 'lang_auto': True}), encoding='utf-8')

valid_bundle = json.dumps({
    'schema': 'ui-pack-bundle-1',
    'manifest': {
        'id': 'clean-ink',
        'name': 'Clean Ink',
        'mode': 'standard',
        'layout_archetype': 'single-column-ledger',
        'plain_summary': 'Crisp minimal ledger',
        'anti_slop': ['No gradients'],
        'source_ref': 'https://bear.app/?content=1&font=serif',
    },
    'theme_css': ':root { --ui-bg: #ffffff; --ui-surface: #fafafa; --ui-text: #111111; --ui-accent: #1d4ed8; --ui-accent-contrast: #ffffff; --ui-text-muted: #555555; }\n',
    'design_md': '## Category Fit\nledger\n## Spatial & Grid Ratios\nsingle column\n',
    'specimen_html': '<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width, initial-scale=1"></head><body><div>Clean Ink Specimen</div></body></html>\n',
})

bad_specimen_bundle = json.dumps({
    'schema': 'ui-pack-bundle-1',
    'manifest': {'id': 'evil-spec', 'name': 'Evil Spec'},
    'theme_css': ':root { --ui-bg: #fff; }',
    'specimen_html': '<img src=x onerror="alert(1)">',
})

bad_xss_bundle = json.dumps({
    'schema': 'ui-pack-bundle-1',
    'manifest': {'id': 'evil-pack', 'name': 'Evil'},
    'theme_css': ':root { --ui-bg: #fff; } </style><script>alert(1)</script>',
})

bad_url_bundle = json.dumps({
    'schema': 'ui-pack-bundle-1',
    'manifest': {'id': 'url-pack', 'name': 'Remote'},
    'theme_css': ':root { --bg: url(https://evil.example/a.png); }',
})

bad_slug_bundle = json.dumps({
    'schema': 'ui-pack-bundle-1',
    'manifest': {'id': '../escape', 'name': 'Escape'},
    'theme_css': ':root { --ui-bg: #fff; }',
})

round2 = [
    {'jsonrpc': '2.0', 'id': 10, 'method': 'tools/call', 'params': {'name': 'app_save_taste_profile', 'arguments': {
        'default_mode': 'creative', 'whitespace_pref': 'airy', 'studio_skin': 'kinetic', 'copy_voice': 'Direct prose only',
        'liked_traits': ['wide margins', 'wide margins'], 'disliked_traits': ['promo slogans'],
    }}},
    {'jsonrpc': '2.0', 'id': 11, 'method': 'tools/call', 'params': {'name': 'app_save_prefs', 'arguments': {
        'report': 'balanced', 'ask': 'thorough', 'lang': 'zh', 'interruption': 'never',
    }}},
    {'jsonrpc': '2.0', 'id': 12, 'method': 'tools/call', 'params': {'name': 'app_save_prefs', 'arguments': {
        'report': 'balanced', 'ask': 'thorough', 'lang': 'zh',
    }}},
    {'jsonrpc': '2.0', 'id': 13, 'method': 'tools/call', 'params': {'name': 'app_import_pack_bundle', 'arguments': {'bundle_json': valid_bundle}}},
    {'jsonrpc': '2.0', 'id': 32, 'method': 'tools/call', 'params': {'name': 'app_update_pack_tags', 'arguments': {'pack_id': 'clean-ink', 'custom_tags': ['Landing Page', 'SaaS']}}},
    {'jsonrpc': '2.0', 'id': 33, 'method': 'tools/call', 'params': {'name': 'app_update_pack_tags', 'arguments': {'pack_id': 'maus-soft-plane', 'custom_tags': ['nope']}}},
    {'jsonrpc': '2.0', 'id': 14, 'method': 'tools/call', 'params': {'name': 'app_export_pack_bundle', 'arguments': {'pack_id': 'clean-ink', 'source': 'personal'}}},
    {'jsonrpc': '2.0', 'id': 23, 'method': 'tools/call', 'params': {'name': 'app_get_pack_detail', 'arguments': {'pack_id': 'clean-ink', 'source': 'personal'}}},
    {'jsonrpc': '2.0', 'id': 24, 'method': 'tools/call', 'params': {'name': 'app_import_pack_bundle', 'arguments': {'bundle_json': bad_specimen_bundle}}},
    {'jsonrpc': '2.0', 'id': 15, 'method': 'tools/call', 'params': {'name': 'app_import_pack_bundle', 'arguments': {'bundle_json': bad_xss_bundle}}},
    {'jsonrpc': '2.0', 'id': 16, 'method': 'tools/call', 'params': {'name': 'app_import_pack_bundle', 'arguments': {'bundle_json': bad_url_bundle}}},
    {'jsonrpc': '2.0', 'id': 17, 'method': 'tools/call', 'params': {'name': 'app_import_pack_bundle', 'arguments': {'bundle_json': bad_slug_bundle}}},
    {'jsonrpc': '2.0', 'id': 18, 'method': 'tools/call', 'params': {'name': 'app_delete_personal_pack', 'arguments': {'pack_id': 'maus-soft-plane'}}},
    {'jsonrpc': '2.0', 'id': 19, 'method': 'tools/call', 'params': {'name': 'app_delete_personal_pack', 'arguments': {'pack_id': 'clean-ink'}}},
    {'jsonrpc': '2.0', 'id': 20, 'method': 'tools/call', 'params': {'name': 'app_toggle_project_module', 'arguments': {'workspace_path': str(ws_med), 'module': 'ui', 'enabled': True}}},
    {'jsonrpc': '2.0', 'id': 21, 'method': 'tools/call', 'params': {'name': 'app_toggle_project_module', 'arguments': {'workspace_path': str(ws_med), 'module': 'security:full', 'enabled': True}}},
    {'jsonrpc': '2.0', 'id': 22, 'method': 'tools/call', 'params': {'name': 'app_toggle_project_module', 'arguments': {'workspace_path': str(ws_heavy), 'module': 'ui', 'enabled': True}}},
    {'jsonrpc': '2.0', 'id': 25, 'method': 'tools/call', 'params': {'name': 'app_toggle_project_module', 'arguments': {'workspace_path': str(ws_sym), 'module': 'ui', 'enabled': True}}},
    {'jsonrpc': '2.0', 'id': 26, 'method': 'tools/call', 'params': {'name': 'app_save_habits', 'arguments': {'workspace_path': str(ws_med), 'habits': [{'id': 'no-raw-done', 'trigger': 'report', 'rule': 'Attach real command log before reporting done', 'user_phrase_hint': 'Did you actually run it?', 'action': 'auto_precheck_rework', 'enabled': True, 'source': 'manual'}]}}},
    {'jsonrpc': '2.0', 'id': 27, 'method': 'tools/call', 'params': {'name': 'app_save_habits', 'arguments': {'habits': [{'id': 'bad-habit', 'trigger': 'report', 'rule': 'x', 'interruption': 'never'}]}}},
    {'jsonrpc': '2.0', 'id': 28, 'method': 'tools/call', 'params': {'name': 'app_save_custom_tools', 'arguments': {'workspace_path': str(ws_med), 'tools': [{'id': 'valise-memo', 'name': 'ValiseMemo', 'category': 'memory', 'pricing': 'self-hosted', 'probe_mcp_keywords': ['valise'], 'probe_bins': [], 'capabilities': ['long-term-memory'], 'quick_prompts': ['Sync lesson'], 'onboarding_hint': 'Connect ValiseMemo MCP', 'official_url': 'https://example.org'}]}}},
    {'jsonrpc': '2.0', 'id': 29, 'method': 'tools/call', 'params': {'name': 'app_save_custom_tools', 'arguments': {'tools': [{'id': 'leaky-tool', 'name': 'Leak', 'category': 'other', 'api_key': 'secret123'}]}}},
    {'jsonrpc': '2.0', 'id': 30, 'method': 'tools/call', 'params': {'name': 'app_save_custom_tools', 'arguments': {'tools': [{'id': 'http-tool', 'name': 'BadURL', 'category': 'other', 'official_url': 'http://insecure.example'}]}}},
]

proc2 = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in round2) + '\n',
    text=True,
    capture_output=True,
    env=env,
    check=True,
)
by_id = {}
for raw_obj in (json.loads(l) for l in proc2.stdout.splitlines() if l.strip()):
    assert 'result' in raw_obj, raw_obj
    by_id[raw_obj['id']] = raw_obj['result']

# Taste save
tp = by_id[10]['structuredContent']['state']['taste_profile']
assert tp['default_mode'] == 'creative' and tp['whitespace_pref'] == 'airy' and tp['studio_skin'] == 'kinetic'
assert tp['liked_traits'] == ['wide margins']

# Interruption rejection + valid prefs update clearing lang_auto
assert by_id[11].get('isError') is True
assert by_id[12].get('isError') is not True
saved_prefs = json.loads(prefs_file.read_text(encoding='utf-8'))
assert saved_prefs['report'] == 'balanced' and saved_prefs['ask'] == 'thorough' and saved_prefs['lang'] == 'zh'
assert 'lang_auto' not in saved_prefs and 'interruption' not in saved_prefs

# Import / Export / Detail / Reject unsafe / Delete personal only
assert by_id[13]['structuredContent']['ok'] is True
clean_tag_packs = {p['id']: p for p in by_id[32]['structuredContent']['state']['packs'] if p['source'] == 'personal'}
assert clean_tag_packs['clean-ink']['tags'].get('custom') == ['Landing Page', 'SaaS']
assert by_id[33].get('isError') is True  # built-in pack refuses custom tag mutation
exp_bundle = json.loads(by_id[14]['structuredContent']['bundle_json'])
assert exp_bundle['schema'] == 'ui-pack-bundle-1' and exp_bundle['manifest']['id'] == 'clean-ink'
assert 'DESIGN.md' in str(exp_bundle.get('design_md')) or 'Category Fit' in str(exp_bundle.get('design_md'))
assert 'Clean Ink Specimen' in str(exp_bundle.get('specimen_html'))
detail_sc = by_id[23]['structuredContent']
assert detail_sc['ok'] is True and 'Clean Ink Specimen' in detail_sc['specimen_html']
assert by_id[24].get('isError') is True  # unsafe specimen_html rejected
assert by_id[15].get('isError') is True
assert by_id[16].get('isError') is True
assert by_id[17].get('isError') is True
assert by_id[18].get('isError') is True  # cannot delete built-in
assert by_id[19]['structuredContent']['ok'] is True
assert not (xdg_home / 'make-a-useful-slop' / 'ui-taste' / 'packs' / 'clean-ink').exists()

# Project toggles: medium allowed, sealed heavy & symlink manifest refused
assert by_id[20].get('isError') is not True
assert by_id[20]['structuredContent']['state']['project'].get('old_layout') == ''
gi_default = by_id[20]['structuredContent']['state']['project'].get('gitignore', {})
assert gi_default.get('present') is False and gi_default.get('ignore_artifacts') is True and gi_default.get('ignore_preferences') is True
(ws_med / '.gitignore').write_text('node_modules/\n', encoding='utf-8')
gi_reqs = [
    {'jsonrpc': '2.0', 'id': 25, 'method': 'tools/call', 'params': {'name': 'app_sync_gitignore', 'arguments': {
        'workspace_path': str(ws_med),
        'ignore_artifacts': True,
        'ignore_preferences': False,
        'ignore_deferred': True,
        'custom_entries': ['.maus/tmp/', '*.local'],
    }}},
]
gi_proc = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
    input=json.dumps(gi_reqs[0]) + '\n',
    text=True, capture_output=True, env=env, check=True,
)
gi_res = json.loads(gi_proc.stdout.splitlines()[0])['result']
assert gi_res.get('isError') is not True, gi_res
gi_state = gi_res['structuredContent']['state']['project']['gitignore']
assert gi_state['present'] is True and gi_state['ignore_preferences'] is False and gi_state['ignore_deferred'] is True
assert gi_state['custom_entries'] == ['.maus/tmp/', '*.local']
gi_text = (ws_med / '.gitignore').read_text(encoding='utf-8')
assert 'node_modules/' in gi_text and '# MAUS-START' in gi_text and 'docs/spec/deferred.md' in gi_text and '.maus/preferences.json' not in gi_text
assert 'ui' in by_id[20]['structuredContent']['state']['project']['modules']
assert by_id[21].get('isError') is not True
med_profile = (ws_med / '.maus' / 'policy.json').read_text(encoding='utf-8')
assert 'ui' in med_profile and 'security:full' in med_profile and 'security:light' not in med_profile
assert by_id[22].get('isError') is True and by_id[22]['structuredContent'].get('sealed') is True
assert 'ui' not in (ws_heavy / '.maus' / 'policy.json').read_text(encoding='utf-8')
assert by_id[25].get('isError') is True and by_id[25]['structuredContent'].get('sealed') is True

# Habits, custom tools & design_brief
assert by_id[26].get('isError') is not True
habits_file = xdg_home / 'make-a-useful-slop' / 'habits.json'
assert habits_file.is_file() and json.loads(habits_file.read_text(encoding='utf-8'))['habits'][0]['id'] == 'no-raw-done'
assert by_id[26]['structuredContent']['state']['project']['design_brief']['present'] is True
assert by_id[27].get('isError') is True  # forbidden interruption key rejected

assert by_id[28].get('isError') is not True
custom_file = xdg_home / 'make-a-useful-slop' / 'custom-tools.json'
assert custom_file.is_file() and json.loads(custom_file.read_text(encoding='utf-8'))['tools'][0]['id'] == 'valise-memo'
assert by_id[29].get('isError') is True  # secret-like key rejected
assert by_id[30].get('isError') is True  # http:// URL rejected

# Host plugins & MCP discovery (metadata/keys only, zero secret values, symlink-safe)
fake_plugins = sandbox / 'host-plugins'
for p_id, p_meta in (
    ('figma', {'name': 'figma', 'description': 'Figma MCP connector'}),
    ('stitch-design', {'name': 'stitch-design', 'description': 'Google Stitch connector'}),
    ('obsidian-prism', {'name': 'obsidian-prism', 'description': 'Personal notes graph'}),
    ('make-a-useful-slop', {'name': 'make-a-useful-slop', 'description': 'Self plugin must be skipped'}),
):
    p_sub = fake_plugins / p_id
    p_sub.mkdir(parents=True)
    (p_sub / 'plugin.json').write_text(json.dumps(p_meta), encoding='utf-8')
evil_outside = sandbox / 'evil-plugin'
evil_outside.mkdir()
(evil_outside / 'plugin.json').write_text(json.dumps({'name': 'evil-symlink', 'description': 'skip me'}), encoding='utf-8')
os.symlink(evil_outside, fake_plugins / 'evil-symlink')

fake_mcp_cfg = sandbox / 'host-mcp.json'
fake_mcp_cfg.write_text(
    json.dumps({
        'mcpServers': {
            'valise': {
                'command': 'node',
                'args': ['valise.js'],
                'env': {'API_KEY': 'DO_NOT_LEAK_SECRET'},
            },
        },
    }),
    encoding='utf-8',
)
fake_toml_cfg = sandbox / 'codex-config.toml'
fake_toml_cfg.write_text('[mcp_servers.figma]\ncommand = "npx"\n[mcp_servers.other.env]\nTOKEN = "SECRET_TOML_DO_NOT_LEAK"\n', encoding='utf-8')
probe_reqs = [
    {'jsonrpc': '2.0', 'id': 31, 'method': 'tools/call', 'params': {'name': 'app_get_state', 'arguments': {'workspace_path': str(ws_med)}}},
]
proc3 = subprocess.run(
    [
        'python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py'),
        '--plugins-dir', str(fake_plugins),
        '--mcp-config', str(fake_mcp_cfg),
        '--mcp-config', str(fake_toml_cfg),
    ],
    input='\n'.join(json.dumps(r) for r in probe_reqs) + '\n',
    text=True,
    capture_output=True,
    env=env,
    check=True,
)
probe_line = json.loads(proc3.stdout.splitlines()[0])['result']
probe_sc = probe_line['structuredContent']['state']
raw_probe_json = json.dumps(probe_sc, ensure_ascii=False)
assert 'DO_NOT_LEAK_SECRET' not in raw_probe_json and 'SECRET_TOML_DO_NOT_LEAK' not in raw_probe_json, 'MCP env secrets must never leak into studio state'
by_tool = {t['id']: t for t in probe_sc['design_tools']}
assert 'host-plugin:figma' in by_tool['figma-mcp']['detected_via'], by_tool['figma-mcp']
assert 'host-mcp:figma' in by_tool['figma-mcp']['detected_via'], by_tool['figma-mcp']
assert 'host-plugin:stitch-design' in by_tool['stitch-mcp']['detected_via'], by_tool['stitch-mcp']
by_plugin = {p['id']: p for p in probe_sc['host_plugins']}
assert set(by_plugin.keys()) == {'figma', 'obsidian-prism', 'stitch-design'}, by_plugin
assert 'figma-mcp' in by_plugin['figma']['matched_tool_ids']
assert 'stitch-mcp' in by_plugin['stitch-design']['matched_tool_ids']
assert by_plugin['obsidian-prism']['matched_tool_ids'] == []
custom_probed = {c['id']: c for c in probe_sc['custom_tools']['tools']}
assert 'host-mcp:valise' in custom_probed['valise-memo']['detected_via'], custom_probed['valise-memo']

# Wave 1 tests: ANTIGRAVITY_GEMINI_DIR symlink discovery + MAUS registry tools/*.json + projects.json cold-start persistence
tools_dir = xdg_home / 'make-a-useful-slop' / 'tools'
tools_dir.mkdir(parents=True, exist_ok=True)
(tools_dir / 'custom-notion.json').write_text(json.dumps({
    'id': 'custom-notion',
    'name': 'Notion Docs',
    'category': 'docs',
    'onboarding_hint': 'Read product PRDs from Notion',
    'usage_guide': 'Check product specs before drafting UI',
    'quick_prompts': ['Read PRD from Notion'],
}), encoding='utf-8')

profile_gemini = sandbox / 'profile-gemini'
profile_plugins = profile_gemini / 'config' / 'plugins'
profile_plugins.mkdir(parents=True)
(profile_plugins / 'figma').mkdir()
(profile_plugins / 'figma' / 'plugin.json').write_text(json.dumps({'name': 'figma', 'displayName': 'Figma', 'description': 'Figma MCP'}), encoding='utf-8')
(profile_plugins / 'stitch-design').mkdir()
(profile_plugins / 'stitch-design' / 'plugin.json').write_text(json.dumps({'name': 'stitch-design', 'displayName': 'Stitch Design', 'description': 'Stitch MCP'}), encoding='utf-8')
os.symlink(agy_dir, profile_plugins / 'make-a-useful-slop')

env_profile = {**env, 'ANTIGRAVITY_GEMINI_DIR': str(profile_gemini), 'MAUS_DISABLE_AUTO_CWD': '1'}
persist_reqs1 = [
    {'jsonrpc': '2.0', 'id': 41, 'method': 'tools/call', 'params': {'name': 'app_select_project', 'arguments': {'workspace_path': str(ws_med)}}},
]
proc4 = subprocess.run(
    ['python3', '-I', '-B', str(profile_plugins / 'make-a-useful-slop' / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in persist_reqs1) + '\n',
    text=True,
    capture_output=True,
    env=env_profile,
    check=True,
)
res41 = json.loads(proc4.stdout.splitlines()[0])['result']['structuredContent']['state']
reg_tools = {t['id']: t for t in res41['custom_tools']['tools']}
assert 'maus-registry:custom-notion.json' in reg_tools['custom-notion']['detected_via'], reg_tools['custom-notion']
assert reg_tools['custom-notion'].get('usage_guide') == 'Check product specs before drafting UI'
dt41 = {t['id']: t for t in res41['design_tools']}
assert 'host-plugin:figma' in dt41['figma-mcp']['detected_via'], dt41['figma-mcp']
assert 'host-plugin:stitch-design' in dt41['stitch-mcp']['detected_via'], dt41['stitch-mcp']

# Cold-start second process WITHOUT MAUS_DISABLE_AUTO_CWD while cwd=ws_heavy (proving active_workspace wins over CWD)
cwd_reqs = [
    {'jsonrpc': '2.0', 'id': 42, 'method': 'tools/call', 'params': {'name': 'open_maus_studio', 'arguments': {}}},
    {'jsonrpc': '2.0', 'id': 44, 'method': 'tools/call', 'params': {'name': 'app_select_project', 'arguments': {'workspace_path': str(ws_sym)}}},
    {'jsonrpc': '2.0', 'id': 45, 'method': 'tools/call', 'params': {'name': 'app_select_project', 'arguments': {'workspace_path': str(ws_med)}}},
    {'jsonrpc': '2.0', 'id': 46, 'method': 'tools/call', 'params': {'name': 'open_maus_studio', 'arguments': {}}},
    {'jsonrpc': '2.0', 'id': 47, 'method': 'tools/call', 'params': {'name': 'app_remove_project', 'arguments': {'workspace_path': str(ws_sym)}}},
    {'jsonrpc': '2.0', 'id': 43, 'method': 'tools/call', 'params': {'name': 'app_remove_project', 'arguments': {'workspace_path': str(ws_med)}}},
    {'jsonrpc': '2.0', 'id': 48, 'method': 'tools/call', 'params': {'name': 'app_save_custom_tools', 'arguments': {'tools': [{'id': 'custom-notion', 'name': 'Clobber', 'category': 'docs', 'registry_file': 'custom-notion.json'}]}}},
    {'jsonrpc': '2.0', 'id': 49, 'method': 'tools/call', 'params': {'name': 'app_remove_registry_tool', 'arguments': {'registry_file': '../escape.json'}}},
    {'jsonrpc': '2.0', 'id': 50, 'method': 'tools/call', 'params': {'name': 'app_remove_registry_tool', 'arguments': {'registry_file': 'custom-notion.json'}}},
]
env_profile_cwd = {k: v for k, v in env_profile.items() if k != 'MAUS_DISABLE_AUTO_CWD'}
proc5 = subprocess.run(
    ['python3', '-I', '-B', str(profile_plugins / 'make-a-useful-slop' / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in cwd_reqs) + '\n',
    text=True,
    capture_output=True,
    cwd=str(ws_heavy),
    env=env_profile_cwd,
    check=True,
)
raw5 = {obj['id']: obj['result'] for obj in (json.loads(l) for l in proc5.stdout.splitlines() if l.strip())}
assert Path(raw5[42]['structuredContent']['project']['workspace_path']).resolve() == ws_med.resolve()
assert Path(raw5[46]['structuredContent']['project']['workspace_path']).resolve() == ws_med.resolve(), 'reopen {} must keep active ws_med over CWD ws_heavy'
assert Path(raw5[47]['structuredContent']['state']['project']['workspace_path']).resolve() == ws_med.resolve(), 'removing ws_sym must keep active ws_med over CWD ws_heavy'
assert raw5[43]['structuredContent']['state']['saved_projects'] == []
assert raw5[43]['structuredContent']['state']['project']['loaded'] is False, 'removing last saved project stays unloaded instead of jumping to CWD'
# Block-1 regression: registry tool is not duplicated into custom-tools.json and can be deleted cleanly
assert json.loads(custom_file.read_text(encoding='utf-8'))['tools'] == []
assert any(t.get('registry_file') == 'custom-notion.json' for t in raw5[48]['structuredContent']['state']['custom_tools']['tools'])
assert raw5[49].get('isError') is True
assert raw5[50].get('isError') is not True and not (tools_dir / 'custom-notion.json').exists()
assert not any(t['id'] == 'custom-notion' for t in raw5[50]['structuredContent']['state']['custom_tools']['tools'])

# Wave 2 regression: app_save_design_libraries rejects secrets/http and persists cleanly across fresh process
lib_reqs = [
    {'jsonrpc': '2.0', 'id': 60, 'method': 'tools/call', 'params': {'name': 'app_save_design_libraries', 'arguments': {'libraries': [{'id': 'bad', 'name': 'Bad', 'tool_id': 'figma-mcp', 'location': 'http://bad.example'}]}}}.copy(),
    {'jsonrpc': '2.0', 'id': 61, 'method': 'tools/call', 'params': {'name': 'app_save_design_libraries', 'arguments': {'libraries': [{'id': 'sec', 'name': 'Sec', 'tool_id': 'figma-mcp', 'location': 'https://figma.com/design/a', 'token': 'leak'}]}}}.copy(),
    {'jsonrpc': '2.0', 'id': 62, 'method': 'tools/call', 'params': {'name': 'app_save_design_libraries', 'arguments': {'libraries': [{'id': 'fig-brand', 'name': 'Brand Kit', 'tool_id': 'figma-mcp', 'tool_name': 'Figma', 'location': 'https://www.figma.com/design/brand', 'tags': ['Landing Page']}]}}},
]
proc6 = subprocess.run(
    ['python3', '-I', '-B', str(profile_plugins / 'make-a-useful-slop' / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in lib_reqs) + '\n',
    text=True,
    capture_output=True,
    env=env_profile,
    check=True,
)
raw6 = {obj['id']: obj['result'] for obj in (json.loads(l) for l in proc6.stdout.splitlines() if l.strip())}
assert raw6[60].get('isError') is True
assert raw6[61].get('isError') is True
assert raw6[62].get('isError') is not True

proc7 = subprocess.run(
    ['python3', '-I', '-B', str(profile_plugins / 'make-a-useful-slop' / 'mcp' / 'maus_mcp_server.py')],
    input=json.dumps({'jsonrpc': '2.0', 'id': 63, 'method': 'tools/call', 'params': {'name': 'open_maus_studio', 'arguments': {}}}) + '\n',
    text=True,
    capture_output=True,
    env=env_profile,
    check=True,
)
sc63 = json.loads(proc7.stdout.splitlines()[0])['result']['structuredContent']
assert len(sc63['design_libraries']['libraries']) == 1
assert sc63['design_libraries']['libraries'][0]['location'] == 'https://www.figma.com/design/brand'

# Wave 3 tests: project habits and external memory_provider preservation
ws_named = sandbox / 'alpha-billing-demo'
ws_named.mkdir(parents=True, exist_ok=True)
ws_sym_maus = sandbox / 'sym-maus-ws'
ws_sym_maus.mkdir(parents=True, exist_ok=True)
evil_maus_dir = sandbox / 'evil-maus-outside'
evil_maus_dir.mkdir(parents=True, exist_ok=True)
os.symlink(evil_maus_dir, ws_sym_maus / '.maus')

ws_alias = str(ws_named.resolve()).replace('/private/var/', '/var/', 1)
w3_reqs = [
    {'jsonrpc': '2.0', 'id': 70, 'method': 'tools/call', 'params': {'name': 'app_save_spokesperson_config', 'arguments': {'memory_provider': {'mode': 'external', 'tool_id': 'valise-memo', 'tool_name': 'ValiseMemo'}, 'workspace_path': str(ws_named)}}},
    {'jsonrpc': '2.0', 'id': 71, 'method': 'tools/call', 'params': {'name': 'app_save_spokesperson_config', 'arguments': {'memory_provider': {'mode': 'bogus'}}}},
    {'jsonrpc': '2.0', 'id': 72, 'method': 'tools/call', 'params': {'name': 'app_save_habits', 'arguments': {'habits': [{'id': 'keep-screenshots', 'trigger': 'report', 'rule': '始终附真实截图', 'enabled': True, 'source': 'learned_in_chat'}], 'workspace_path': str(ws_named)}}},
    {'jsonrpc': '2.0', 'id': 73, 'method': 'tools/call', 'params': {'name': 'app_save_project_habits', 'arguments': {'workspace_path': str(ws_named), 'habits': [{'id': 'bill-round', 'trigger': 'code', 'rule': f'在 {ws_alias}/calc.py 里金额一律保留两位小数', 'user_phrase_hint': 'alpha-billing-demo 账单规则', 'enabled': True, 'source': 'learned_in_chat'}]}}},
    {'jsonrpc': '2.0', 'id': 74, 'method': 'tools/call', 'params': {'name': 'app_save_project_habits', 'arguments': {'workspace_path': str(ws_sym_maus), 'habits': [{'id': 'escape', 'trigger': 'code', 'rule': 'escape'}]}}}.copy(),
    {'jsonrpc': '2.0', 'id': 75, 'method': 'tools/call', 'params': {'name': 'app_save_project_habits', 'arguments': {'workspace_path': str(ws_named), 'habits': [{'id': 'sec', 'trigger': 'code', 'rule': 'x', 'api_key': 'bad'}]}}}.copy(),
]
proc8 = subprocess.run(
    ['python3', '-I', '-B', str(profile_plugins / 'make-a-useful-slop' / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in w3_reqs) + '\n',
    text=True,
    capture_output=True,
    env=env_profile,
    check=True,
)
raw8 = {obj['id']: obj['result'] for obj in (json.loads(l) for l in proc8.stdout.splitlines() if l.strip())}
assert raw8[70].get('isError') is not True
assert 'preference_learning' not in raw8[70]['structuredContent']['state']['spokesperson']
assert raw8[70]['structuredContent']['state']['spokesperson']['memory_provider'] == {'mode': 'external', 'tool_id': 'valise-memo', 'tool_name': 'ValiseMemo'}
assert raw8[71].get('isError') is True
assert raw8[72].get('isError') is not True
assert raw8[72]['structuredContent']['state']['spokesperson']['memory_provider']['tool_id'] == 'valise-memo', 'saving habits must preserve memory_provider'
assert raw8[73].get('isError') is not True
assert (ws_named / '.maus' / 'preferences.json').is_file()
assert raw8[74].get('isError') is True, 'symlinked .maus dir must be rejected'
assert raw8[75].get('isError') is True, 'secret-like key must be rejected'

# Verify spokesperson.py CLI works standalone from packaged skill tools
spokesperson_cli = Path(os.environ['MAUS_RUNTIME_HOME']) / 'tools' / 'spokesperson.py'
assert spokesperson_cli.is_file()
cli_show = subprocess.run(
    ['python3', '-I', '-B', str(spokesperson_cli), '--workspace', str(ws_named), 'show'],
    text=True,
    capture_output=True,
    env=env,
    check=True,
)
cli_data = json.loads(cli_show.stdout)
assert 'preference_learning' not in cli_data
assert any(h['id'] == 'keep-screenshots' for h in cli_data['global']['habits'])

# Reviewer security & contract regressions:
# 1) symlinked prefs.json rejected by BOTH app_save_prefs and spokesperson.py CLI (--prefs before .resolve())
sym_xdg = sandbox / 'sym-xdg'
(sym_xdg / 'make-a-useful-slop').mkdir(parents=True)
sym_target = sandbox / 'secret-prefs-target.json'
sym_target.write_text(json.dumps({'report': 'plain', 'api_key': 'DO_NOT_OVERWRITE'}), encoding='utf-8')
sym_prefs = sym_xdg / 'make-a-useful-slop' / 'prefs.json'
os.symlink(sym_target, sym_prefs)
sym_env = {**env, 'XDG_CONFIG_HOME': str(sym_xdg)}

cli_sym = subprocess.run(
    ['python3', '-I', '-B', str(spokesperson_cli), '--habits', str(sym_prefs), 'add', '--scope', 'global', '--rule', 'x'],
    text=True,
    capture_output=True,
    env=sym_env,
    check=False,
)
assert cli_sym.returncode != 0, 'CLI must reject a symlinked config target'
assert json.loads(sym_target.read_text(encoding='utf-8')).get('api_key') == 'DO_NOT_OVERWRITE'

# 2) Case-insensitive forbidden/secret keys & symlink rejection in app_save_prefs, plus non-slug host plugin ID normalization
(fake_plugins / 'ValiseMemoCamel').mkdir(parents=True)
(fake_plugins / 'ValiseMemoCamel' / 'plugin.json').write_text(
    json.dumps({'name': 'ValiseMemoCamel', 'displayName': 'ValiseMemo', 'description': 'Personal memory graph'}),
    encoding='utf-8',
)
sec_reqs = [
    {'jsonrpc': '2.0', 'id': 80, 'method': 'tools/call', 'params': {'name': 'app_save_prefs', 'arguments': {'report': 'balanced'}}},
    {'jsonrpc': '2.0', 'id': 81, 'method': 'tools/call', 'params': {'name': 'app_save_prefs', 'arguments': {'report': 'balanced', 'Interruption': 'never'}}},
    {'jsonrpc': '2.0', 'id': 82, 'method': 'tools/call', 'params': {'name': 'app_save_prefs', 'arguments': {'report': 'balanced', 'API_KEY': 'secret'}}},
    {'jsonrpc': '2.0', 'id': 83, 'method': 'tools/call', 'params': {'name': 'app_get_state', 'arguments': {}}},
]
proc_sec = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py'), '--prefs', str(sym_prefs), '--plugins-dir', str(fake_plugins)],
    input='\n'.join(json.dumps(r) for r in sec_reqs) + '\n',
    text=True,
    capture_output=True,
    env=sym_env,
    check=True,
)
raw_sec = {obj['id']: obj['result'] for obj in (json.loads(l) for l in proc_sec.stdout.splitlines() if l.strip())}
assert raw_sec[80].get('isError') is True, 'app_save_prefs must reject symlinked prefs.json'
assert raw_sec[81].get('isError') is True, 'case-insensitive Interruption must be rejected'
assert raw_sec[82].get('isError') is True, 'secret-like key in app_save_prefs must be rejected'
det_mem = {t['name']: t for t in raw_sec[83]['structuredContent']['state']['spokesperson']['detected_memory_tools']}
assert det_mem['ValiseMemo']['id'] == 'valisememocamel', det_mem
# Verify normalized id succeeds in app_save_spokesperson_config on real non-symlink prefs
ok_mem_req = {'jsonrpc': '2.0', 'id': 84, 'method': 'tools/call', 'params': {'name': 'app_save_spokesperson_config', 'arguments': {'memory_provider': {'mode': 'external', 'tool_id': det_mem['ValiseMemo']['id'], 'tool_name': 'ValiseMemo'}}}}
proc_mem = subprocess.run(
    ['python3', '-I', '-B', str(profile_plugins / 'make-a-useful-slop' / 'mcp' / 'maus_mcp_server.py')],
    input=json.dumps(ok_mem_req) + '\n',
    text=True,
    capture_output=True,
    env=env_profile,
    check=True,
)
assert json.loads(proc_mem.stdout.splitlines()[0])['result'].get('isError') is not True

# Built-in specimen preview & Dribbble/Awwwards copy audit selftests
builtin_kp = [p for p in sc63['packs'] if p['source'] == 'builtin' and p['id'] == 'maus-soft-plane'][0]
assert builtin_kp['has_specimen'] is True and '总览' in builtin_kp['card_preview_html']
# Every built-in pack ships the six pieces: cover art for both themes, design notes, specimen, and the card fields.
builtin_packs = [p for p in sc63['packs'] if p['source'] == 'builtin']
assert {p['id'] for p in builtin_packs} == {'maus-soft-plane'}, 'only the official MAUS pack ships built in'
for bp in builtin_packs:
    for theme in ('light', 'dark'):
        assert bp['preview_art'].get(theme, '').startswith('data:image/svg+xml;base64,'), (bp['id'], theme)
    assert bp['has_design'] is True and bp['has_specimen'] is True and bp['contrast_ok'] is True, bp['id']
    assert 'data-slide="showcase"' in bp['card_preview_html'], bp['id']
    for field in ('plain_summary', 'color_rationale', 'copy_voice'):
        assert isinstance(bp.get(field), str) and bp[field].strip(), (bp['id'], field)
    assert len(bp.get('not_for') or []) >= 2 and len(bp.get('anti_slop') or []) >= 3, bp['id']
    assert bp['tokens']['light'].get('--ui-accent') and bp['tokens']['dark'].get('--ui-accent'), bp['id']
    assert 'art_file' not in bp and 'art_dark_file' not in bp, bp['id']
soft_plane = next(p for p in builtin_packs if p['id'] == 'maus-soft-plane')
assert soft_plane['tokens']['light']['--ui-accent'] == '#4f54e0' and soft_plane['tokens']['dark']['--ui-accent'] == '#8d91ff'

runtime_check = repo_root / 'skills' / 'make-a-useful-slop' / 'tools' / 'ui_runtime_check.py'
subprocess.run(
    [
        sys.executable, '-I', '-B', str(runtime_check),
        '--dir', str(repo_root / 'templates' / 'ui-presets'),
        '--audit-dir', str(repo_root / 'src' / 'studio' / 'ui-src' / 'kits' / 'workshop'),
        '--strict-copy', '--allow-missing-browser', '--json', str(sandbox / 'copy-clean.json'),
    ],
    check=True,
)
bad_copy_dir = sandbox / 'bad-copy-ui'
bad_copy_dir.mkdir(parents=True, exist_ok=True)
(bad_copy_dir / 'view.js').write_text("el('h2', {}, '外部库（只记指路位置，不代管原资产）');\nel('button', {}, '看图与详情');\n", encoding='utf-8')
bad_copy_res = subprocess.run(
    [
        sys.executable, '-I', '-B', str(runtime_check),
        '--dir', str(bad_copy_dir),
        '--audit-dir', str(bad_copy_dir),
        '--strict-copy', '--allow-missing-browser', '--json', str(sandbox / 'copy-bad.json'),
    ],
    capture_output=True, text=True, check=False,
)
assert bad_copy_res.returncode == 1, 'ui_runtime_check must reject defensive parenthetical copy and redundant card CTA'
assert len(json.loads((sandbox / 'copy-bad.json').read_text(encoding='utf-8'))['copy_audit']) >= 2

node_bin = shutil.which('node')
if node_bin:
    core_test = repo_root / 'src' / 'studio' / 'ui-src' / 'core.test.mjs'
    subprocess.run([node_bin, '--test', str(core_test)], check=True)

ui_check = repo_root / 'src' / 'guardrails' / 'ui-check.py'
if ui_check.is_file():
    subprocess.run(
        [sys.executable, '-I', '-B', str(ui_check), '--target', str(repo_root / 'src/studio/ui-src'), '--root', str(repo_root)],
        check=True,
    )

# Self-contained slash-command shortcuts & quick-conversation launcher checks
for pdir, prefix in ((agy_dir, 'maus'), (agy_off_dir, 'maus-o')):
    for suf in ('new-style', 'onboarding', 'tools', 'studio'):
        sk_file = pdir / 'skills' / f'{prefix}-{suf}' / 'SKILL.md'
        assert sk_file.is_file(), f'missing shortcut skill {sk_file}'
        sk_txt = sk_file.read_text(encoding='utf-8')
        assert 'docs/spec/' not in sk_txt, f'source-repo doc leaked into {sk_file}'

assert sc63.get('shortcut_prefix') == 'maus', sc63.get('shortcut_prefix')
skill_dir_path = Path(sc63.get('skill_dir', ''))
assert (skill_dir_path / 'procedures' / 'frontend-extract.md').is_file(), f'bad skill_dir: {skill_dir_path}'
assert (skill_dir_path / 'procedures' / 'spokesperson.md').is_file(), f'bad skill_dir: {skill_dir_path}'
assert 'docs/spec/' not in (skill_dir_path / 'procedures' / 'spokesperson.md').read_text(encoding='utf-8')

views_dir = repo_root / 'src' / 'studio' / 'ui-src' / 'kits' / 'workshop'
for vpath in sorted(views_dir.glob('*.js')):
    vtxt = vpath.read_text(encoding='utf-8')
    assert 'docs/spec/memory-provider-contract.md' not in vtxt, f'source-repo doc ref in {vpath.name}'
    assert 'frontend-extract.md' not in vtxt, f'bare procedure filename in {vpath.name}'

# Verify SSRF rejection & local CreateConversation quick chat via mock ConversationService
import http.server
import threading

captured_reqs = []


class MockConvHandler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get('Content-Length') or '0')
        body = json.loads(self.rfile.read(length).decode('utf-8'))
        captured_reqs.append((self.path, {k.lower(): v for k, v in self.headers.items()}, body))
        resp = json.dumps({'conversation': {'id': 'conv-mock-99'}}).encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(resp)))
        self.end_headers()
        self.wfile.write(resp)

    def log_message(self, format, *args):
        return


mock_srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), MockConvHandler)
mock_port = mock_srv.server_address[1]
threading.Thread(target=mock_srv.serve_forever, daemon=True).start()
try:
    bad_env = {**env, 'ANTIGRAVITY_LS_ADDRESS': 'evil.example:5387', 'ANTIGRAVITY_CSRF_TOKEN': 'tok-1'}
    q_req = {
        'jsonrpc': '2.0',
        'id': 90,
        'method': 'tools/call',
        'params': {'name': 'app_launch_quick_chat', 'arguments': {'prompt': '/maus-new-style test', 'title': 'Quick Style'}},
    }
    proc_qbad = subprocess.run(
        ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
        input=json.dumps(q_req) + '\n',
        text=True,
        capture_output=True,
        env=bad_env,
        check=True,
    )
    qbad_sc = json.loads(proc_qbad.stdout.splitlines()[0])['result']['structuredContent']
    assert qbad_sc['ok'] is False and qbad_sc['reason'] == 'non-local-address', qbad_sc

    ok_env = {**env, 'ANTIGRAVITY_LS_ADDRESS': f'127.0.0.1:{mock_port}', 'ANTIGRAVITY_CSRF_TOKEN': 'tok-secret-1'}
    proc_qok = subprocess.run(
        ['python3', '-I', '-B', str(agy_off_dir / 'mcp' / 'maus_mcp_server.py')],
        input=json.dumps({'jsonrpc': '2.0', 'id': 91, 'method': 'tools/call', 'params': {'name': 'open_maus_studio', 'arguments': {}}}) + '\n'
        + json.dumps(q_req) + '\n',
        text=True,
        capture_output=True,
        env=ok_env,
        check=True,
    )
    qok_lines = {obj['id']: obj['result']['structuredContent'] for obj in (json.loads(l) for l in proc_qok.stdout.splitlines() if l.strip())}
    assert qok_lines[91]['shortcut_prefix'] == 'maus-o', qok_lines[91]
    assert qok_lines[91]['quick_chat_backend'] == 'conversation_service', qok_lines[91]
    assert qok_lines[90]['ok'] is True and qok_lines[90]['conversation_id'] == 'conv-mock-99', qok_lines[90]
    assert len(captured_reqs) == 1
    req_path, req_hdrs, req_body = captured_reqs[0]
    assert req_path == '/product.v1.ConversationService/CreateConversation'
    assert req_hdrs.get('x-antigravity-csrf-token') == 'tok-secret-1'
    assert 'projectId' not in req_body and req_body['prompt'][0]['text'] == '/maus-new-style test'
finally:
    mock_srv.shutdown()
    mock_srv.server_close()

# Hook active-session capture for unguarded repos + app_bind_live_session + app_update_project
sess_xdg = sandbox / 'sess-xdg'
sess_xdg.mkdir(parents=True, exist_ok=True)
sess_env = {**os.environ, 'XDG_CONFIG_HOME': str(sess_xdg), 'PLUGIN_DATA': str(sandbox / 'sess-pdata')}
unguarded_repo = sandbox / 'unguarded-live-app'
unguarded_repo.mkdir(parents=True, exist_ok=True)
second_repo = sandbox / 'second-live-app'
second_repo.mkdir(parents=True, exist_ok=True)
hook_script = agy_dir / 'hooks' / 'maus_hook.py'
for hook_ev in (
    {'hookEventName': 'SessionStart', 'cwd': str(second_repo), 'conversationId': 'conv-second-1'},
    {'hookEventName': 'PreInvocation', 'cwd': str(unguarded_repo), 'conversationId': 'conv-live-2', 'lastUserInput': '<USER_REQUEST>hi</USER_REQUEST>'},
):
    hp = subprocess.run(
        ['python3', '-I', '-B', str(hook_script)],
        input=json.dumps(hook_ev),
        text=True,
        capture_output=True,
        env=sess_env,
        check=True,
    )
    assert hp.stdout.strip() == '{}', f'unguarded repo hook output altered: {hp.stdout!r}'

sess_reqs = [
    {'jsonrpc': '2.0', 'id': 100, 'method': 'tools/call', 'params': {'name': 'open_maus_studio', 'arguments': {}}},
    {'jsonrpc': '2.0', 'id': 101, 'method': 'tools/call', 'params': {'name': 'app_bind_live_session', 'arguments': {}}},
    {'jsonrpc': '2.0', 'id': 102, 'method': 'tools/call', 'params': {'name': 'app_bind_live_session', 'arguments': {'workspace_path': str(second_repo)}}},
    {
        'jsonrpc': '2.0', 'id': 103, 'method': 'tools/call',
        'params': {
            'name': 'app_update_project',
            'arguments': {'workspace_path': str(unguarded_repo), 'name': '主测试仓', 'note': 'Hook 自动抓取', 'pinned': True},
        },
    },
]
proc_sess = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in sess_reqs) + '\n',
    text=True,
    capture_output=True,
    env=sess_env,
    check=True,
)
sres = {obj['id']: obj['result']['structuredContent'] for obj in (json.loads(l) for l in proc_sess.stdout.splitlines() if l.strip())}
assert sres[100]['live_session']['workspace_path'] == str(unguarded_repo.resolve()), sres[100]['live_session']
assert sres[100]['live_session']['is_registered'] is False
assert len(sres[100]['recent_sessions']) == 2
assert sres[101]['state']['live_session']['is_registered'] is True
assert len(sres[102]['state']['saved_projects']) == 2
pinned_list = sres[103]['state']['saved_projects']
assert pinned_list[0]['workspace_path'] == str(unguarded_repo.resolve()), pinned_list
assert pinned_list[0]['name'] == '主测试仓' and pinned_list[0]['note'] == 'Hook 自动抓取' and pinned_list[0]['pinned'] is True

# Auto-follow session precedence: newer hook timestamp overrides manual selection when enabled, disabled locks manual
af_reqs = [
    {'jsonrpc': '2.0', 'id': 110, 'method': 'tools/call', 'params': {'name': 'app_get_state', 'arguments': {}}},
    {'jsonrpc': '2.0', 'id': 111, 'method': 'tools/call', 'params': {'name': 'app_select_project', 'arguments': {'workspace_path': str(second_repo)}}},
    {'jsonrpc': '2.0', 'id': 112, 'method': 'tools/call', 'params': {'name': 'app_get_state', 'arguments': {}}},
]
proc_af1 = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in af_reqs) + '\n',
    text=True,
    capture_output=True,
    env=sess_env,
    check=True,
)
af1 = {obj['id']: obj['result']['structuredContent'] for obj in (json.loads(l) for l in proc_af1.stdout.splitlines() if l.strip())}
assert af1[112]['state']['project']['workspace_path'] == str(second_repo.resolve()), af1[112]
assert af1[112]['state']['auto_follow_session'] is True

# Bump active-session.json timestamp past manual active_updated_at (simulate new message in unguarded_repo)
sess_json = sess_xdg / 'make-a-useful-slop' / 'active-session.json'
sess_obj = json.loads(sess_json.read_text(encoding='utf-8'))
sess_obj['workspace_path'] = str(unguarded_repo.resolve())
sess_obj['updated_at'] = '2099-01-01T00:00:00Z'
sess_json.write_text(json.dumps(sess_obj), encoding='utf-8')

af_reqs2 = [
    {'jsonrpc': '2.0', 'id': 113, 'method': 'tools/call', 'params': {'name': 'app_get_state', 'arguments': {}}},
    {'jsonrpc': '2.0', 'id': 114, 'method': 'tools/call', 'params': {'name': 'app_set_auto_follow', 'arguments': {'enabled': False, 'workspace_path': str(second_repo)}}},
    {'jsonrpc': '2.0', 'id': 115, 'method': 'tools/call', 'params': {'name': 'app_get_state', 'arguments': {}}},
    {'jsonrpc': '2.0', 'id': 116, 'method': 'tools/call', 'params': {'name': 'app_set_auto_follow', 'arguments': {'enabled': True}}},
]
proc_af2 = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in af_reqs2) + '\n',
    text=True,
    capture_output=True,
    env=sess_env,
    check=True,
)
af2 = {obj['id']: obj['result']['structuredContent'] for obj in (json.loads(l) for l in proc_af2.stdout.splitlines() if l.strip())}
assert af2[113]['state']['auto_followed'] is True and af2[113]['state']['project']['workspace_path'] == str(unguarded_repo.resolve()), af2[113]
assert af2[114]['state']['auto_follow_session'] is False
assert af2[115]['state']['auto_followed'] is False and af2[115]['state']['project']['workspace_path'] == str(second_repo.resolve()), af2[115]
assert af2[116]['state']['auto_followed'] is True and af2[116]['state']['project']['workspace_path'] == str(unguarded_repo.resolve()), af2[116]

# save_style_pack (model-visible), @media dark extraction isolation, <link rel="stylesheet"> handling, nested <section>, and app_rename_personal_pack
assert '_meta' not in tools['save_style_pack'] or 'visibility' not in tools['save_style_pack'].get('_meta', {}).get('ui', {}), tools['save_style_pack']
assert tools['app_rename_personal_pack']['_meta']['ui']['visibility'] == ['app']
assert tools['app_set_auto_follow']['_meta']['ui']['visibility'] == ['app']

bad_pack_css = ':root { --bg: #ffffff; } @media (prefers-color-scheme: dark) { :root { --ui-bg: #111111; } }'
bad_pack_design = (
    '## Category Fit\nworkbench\n## Spatial & Grid Ratios\n1:1\n## Typography Scale\n32/14\n'
    '## Color Area & Surface\n60/30/10\n## Component Grammar\npill\n## Signature Anchors\nring\n'
)
good_css = (
    ':root { --bg-canvas: linear-gradient(125deg, #6e6c8f, #b88c92); --ui-bg: #5c5a7a; --ui-surface: #6e6c8f; '
    '--ui-text: #ffffff; --ui-text-muted: #edeaf6; --ui-accent: #f2b8a2; --ui-accent-contrast: #1f1d2b; }\n'
    '@media (prefers-color-scheme: dark) { :root { --ui-bg: #191726; --ui-surface: #241f33; --ui-text: #f7f6fb; '
    '--ui-text-muted: #c9c4da; --ui-accent: #f2b8a2; --ui-accent-contrast: #191726; } }\n'
)
good_spec = (
    '<!DOCTYPE html><html><head><style>body{margin:0;background:var(--bg-canvas);color:var(--ui-text)}</style></head>'
    '<body><section data-slide="showcase"><section class="inner">Ring</section><footer>Footer</footer></section></body></html>\n'
)
save_reqs = [
    {'jsonrpc': '2.0', 'id': 120, 'method': 'tools/call', 'params': {'name': 'save_style_pack', 'arguments': {
        'id': 'bad-missing-tokens', 'name': 'Bad Tokens', 'design_md': bad_pack_design,
        'theme_css': bad_pack_css, 'specimen_html': good_spec,
    }}},
    {'jsonrpc': '2.0', 'id': 121, 'method': 'tools/call', 'params': {'name': 'save_style_pack', 'arguments': {
        'id': 'bad-link-spec', 'name': 'Bad Link', 'design_md': bad_pack_design,
        'theme_css': good_css, 'specimen_html': '<head><link rel="stylesheet" href="theme.css"></head><body>Hi</body>',
    }}},
    {'jsonrpc': '2.0', 'id': 122, 'method': 'tools/call', 'params': {'name': 'save_style_pack', 'arguments': {
        'id': 'silv-reproducted', 'name': 'Silv Reproducted', 'mode': 'creative', 'category': ['workbench'],
        'design_md': bad_pack_design, 'theme_css': good_css, 'specimen_html': good_spec,
    }}},
    {'jsonrpc': '2.0', 'id': 123, 'method': 'tools/call', 'params': {'name': 'open_maus_studio', 'arguments': {}}},
    {'jsonrpc': '2.0', 'id': 124, 'method': 'tools/call', 'params': {'name': 'app_rename_personal_pack', 'arguments': {
        'pack_id': 'silv-reproducted', 'name': '我的 Silv 记忆卡片',
    }}},
    {'jsonrpc': '2.0', 'id': 125, 'method': 'tools/call', 'params': {'name': 'app_rename_personal_pack', 'arguments': {
        'pack_id': 'maus-soft-plane', 'name': 'Builtin Denied',
    }}},
    {'jsonrpc': '2.0', 'id': 126, 'method': 'tools/call', 'params': {'name': 'app_get_pack_detail', 'arguments': {
        'pack_id': 'silv-reproducted', 'source': 'personal',
    }}},
]
proc_save = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in save_reqs) + '\n',
    text=True,
    capture_output=True,
    env=sess_env,
    check=True,
)
sv = {obj['id']: obj['result'] for obj in (json.loads(l) for l in proc_save.stdout.splitlines() if l.strip())}
assert sv[120].get('isError') is True, sv[120]
assert sv[121].get('isError') is True, sv[121]
assert sv[122]['structuredContent']['ok'] is True, sv[122]
silv_pack = next(p for p in sv[123]['structuredContent']['packs'] if p['id'] == 'silv-reproducted')
assert silv_pack['tokens']['light']['--ui-bg'] == '#5c5a7a', silv_pack['tokens']
assert silv_pack['tokens']['dark']['--ui-bg'] == '#191726', silv_pack['tokens']
assert '--bg-canvas' in silv_pack['card_preview_html'] and 'Footer' in silv_pack['card_preview_html'], silv_pack['card_preview_html']
assert sv[124]['structuredContent']['ok'] is True and sv[124]['structuredContent']['name'] == '我的 Silv 记忆卡片'
assert sv[125].get('isError') is True
assert 'data-maus-theme="inlined"' in sv[126]['structuredContent']['specimen_html']

# Cover art: save_style_pack stores art.svg / art-dark.svg, refuses unsafe SVG, keeps the cover on a re-save without art.
good_art = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400"><defs><filter id="b"><feGaussianBlur stdDeviation="9"/></filter></defs><rect width="400" height="400" fill="#5c5a7a"/><circle cx="260" cy="150" r="90" fill="#f2b8a2" filter="url(#b)"/></svg>'
dark_art = good_art.replace('#5c5a7a', '#191726')
art_base = {'name': 'Art Pack', 'design_md': bad_pack_design, 'theme_css': good_css, 'specimen_html': good_spec}
art_reqs = [
    {'jsonrpc': '2.0', 'id': 160, 'method': 'tools/call', 'params': {'name': 'save_style_pack', 'arguments': {
        **art_base, 'id': 'art-pack', 'art_svg': good_art, 'art_dark_svg': dark_art,
        'color_rationale': 'Muted violet keeps focus on the coral accent.', 'anti_slop': ['No glass cards', 'No glass cards', 'No neon'],
    }}},
    {'jsonrpc': '2.0', 'id': 161, 'method': 'tools/call', 'params': {'name': 'save_style_pack', 'arguments': {
        **art_base, 'id': 'art-script', 'art_svg': good_art.replace('</svg>', '<script>alert(1)</script></svg>'),
    }}},
    {'jsonrpc': '2.0', 'id': 162, 'method': 'tools/call', 'params': {'name': 'save_style_pack', 'arguments': {
        **art_base, 'id': 'art-ext', 'art_svg': good_art.replace('<rect width', '<image href="https://example.com/x.png"/><rect width'),
    }}},
    {'jsonrpc': '2.0', 'id': 163, 'method': 'tools/call', 'params': {'name': 'save_style_pack', 'arguments': {
        **art_base, 'id': 'art-url', 'art_svg': good_art.replace('fill="#5c5a7a"', 'fill="#5c5a7a" style="fill:url(data:x)"'),
    }}},
    {'jsonrpc': '2.0', 'id': 164, 'method': 'tools/call', 'params': {'name': 'save_style_pack', 'arguments': {
        **art_base, 'id': 'art-dark-only', 'art_dark_svg': dark_art,
    }}},
    {'jsonrpc': '2.0', 'id': 165, 'method': 'tools/call', 'params': {'name': 'save_style_pack', 'arguments': {
        **art_base, 'id': 'art-pack', 'name': 'Art Pack Resaved',
    }}},
    {'jsonrpc': '2.0', 'id': 166, 'method': 'tools/call', 'params': {'name': 'open_maus_studio', 'arguments': {}}},
]
proc_art = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in art_reqs) + '\n',
    text=True,
    capture_output=True,
    env=sess_env,
    check=True,
)
av = {obj['id']: obj['result'] for obj in (json.loads(l) for l in proc_art.stdout.splitlines() if l.strip())}
art_mf = av[160]['structuredContent']['manifest']
assert art_mf['art_file'] == 'art.svg' and art_mf['art_dark_file'] == 'art-dark.svg', art_mf
assert art_mf['color_rationale'].startswith('Muted violet') and art_mf['anti_slop'] == ['No glass cards', 'No neon'], art_mf
for bad_id in (161, 162, 163, 164):
    assert av[bad_id].get('isError') is True, (bad_id, av[bad_id])
assert av[165]['structuredContent']['manifest']['art_file'] == 'art.svg', av[165]
art_pack_dir = Path(av[160]['structuredContent']['pack_dir'])
assert (art_pack_dir / 'art.svg').read_text(encoding='utf-8') == good_art
art_pack = next(p for p in av[166]['structuredContent']['packs'] if p['id'] == 'art-pack' and p['source'] == 'personal')
assert art_pack['name'] == 'Art Pack Resaved'
assert base64.b64decode(art_pack['preview_art']['light'].split(',', 1)[1]).decode('utf-8') == good_art
assert base64.b64decode(art_pack['preview_art']['dark'].split(',', 1)[1]).decode('utf-8') == dark_art
# A tampered art.svg on disk is dropped from the card rather than served.
(art_pack_dir / 'art-dark.svg').write_text(dark_art.replace('</svg>', '<foreignObject></foreignObject></svg>'), encoding='utf-8')
proc_art2 = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
    input=json.dumps({'jsonrpc': '2.0', 'id': 167, 'method': 'tools/call', 'params': {'name': 'open_maus_studio', 'arguments': {}}}) + '\n',
    text=True,
    capture_output=True,
    env=sess_env,
    check=True,
)
art_pack2 = next(p for p in json.loads(proc_art2.stdout.splitlines()[0])['result']['structuredContent']['packs'] if p['id'] == 'art-pack')
assert 'light' in art_pack2['preview_art'] and 'dark' not in art_pack2['preview_art'], art_pack2['preview_art'].keys()
(art_pack_dir / 'art-dark.svg').write_text(dark_art, encoding='utf-8')
assert '[data-theme="dark"]' in sv[126]['structuredContent']['specimen_html']

# Legacy broken pack on disk (<link rel="stylesheet" href="theme.css">) still renders inlined preview via card_preview_html & app_get_pack_detail
legacy_dir = sess_xdg / 'make-a-useful-slop' / 'ui-taste' / 'packs' / 'legacy-linked'
legacy_dir.mkdir(parents=True, exist_ok=True)
(legacy_dir / 'theme.css').write_text(good_css, encoding='utf-8')
(legacy_dir / 'DESIGN.md').write_text(bad_pack_design, encoding='utf-8')
(legacy_dir / 'specimen.html').write_text(
    '<!DOCTYPE html><html><head><link rel="stylesheet" href="theme.css"><style>body{background:var(--bg-canvas)}</style></head><body><div>Legacy Body</div></body></html>\n',
    encoding='utf-8',
)
(legacy_dir / 'manifest.json').write_text(json.dumps({'id': 'legacy-linked', 'name': 'Legacy Linked', 'css_file': 'theme.css', 'design_file': 'DESIGN.md', 'specimen_file': 'specimen.html'}), encoding='utf-8')
proc_leg = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
    input=json.dumps({'jsonrpc': '2.0', 'id': 130, 'method': 'tools/call', 'params': {'name': 'open_maus_studio', 'arguments': {}}}) + '\n'
    + json.dumps({'jsonrpc': '2.0', 'id': 131, 'method': 'tools/call', 'params': {'name': 'app_get_pack_detail', 'arguments': {'pack_id': 'legacy-linked', 'source': 'personal'}}}) + '\n',
    text=True,
    capture_output=True,
    env=sess_env,
    check=True,
)
leg_res = {obj['id']: obj['result']['structuredContent'] for obj in (json.loads(l) for l in proc_leg.stdout.splitlines() if l.strip())}
leg_pack = next(p for p in leg_res[130]['packs'] if p['id'] == 'legacy-linked')
assert '--bg-canvas' in leg_pack['card_preview_html'] and '<link' not in leg_pack['card_preview_html'], leg_pack['card_preview_html']
assert '--bg-canvas' in leg_res[131]['specimen_html'] and '<link' not in leg_res[131]['specimen_html'], leg_res[131]['specimen_html']

# Board-first extraction_mode & design_library_ref auto-linking + re-sync dedup + security validation
board_reqs = [
    {'jsonrpc': '2.0', 'id': 140, 'method': 'tools/call', 'params': {'name': 'app_save_taste_profile', 'arguments': {
        'extraction_mode': 'maus_light',
    }}},
    {'jsonrpc': '2.0', 'id': 141, 'method': 'tools/call', 'params': {'name': 'app_save_taste_profile', 'arguments': {
        'extraction_mode': 'invalid_mode',
    }}},
    {'jsonrpc': '2.0', 'id': 142, 'method': 'tools/call', 'params': {'name': 'save_style_pack', 'arguments': {
        'id': 'bad-board-url', 'name': 'Bad Board', 'design_md': bad_pack_design, 'theme_css': good_css, 'specimen_html': good_spec,
        'design_library_ref': {'tool_id': 'figma-mcp', 'location': 'http://insecure.figma.test/file/1'},
    }}},
    {'jsonrpc': '2.0', 'id': 143, 'method': 'tools/call', 'params': {'name': 'save_style_pack', 'arguments': {
        'id': 'bad-board-secret', 'name': 'Bad Secret', 'design_md': bad_pack_design, 'theme_css': good_css, 'specimen_html': good_spec,
        'design_library_ref': {'tool_id': 'figma-mcp', 'location': 'https://www.figma.com/design/abc', 'api_key': 'secret'},
    }}},
    {'jsonrpc': '2.0', 'id': 144, 'method': 'tools/call', 'params': {'name': 'save_style_pack', 'arguments': {
        'id': 'board-repro', 'name': 'Linear Reproducted', 'mode': 'standard', 'category': ['workbench'],
        'design_md': bad_pack_design, 'theme_css': good_css, 'specimen_html': good_spec,
        'design_library_ref': {
            'tool_id': 'figma-mcp', 'tool_name': 'Figma 官方连接器',
            'location': 'https://www.figma.com/design/abc123/Linear-Repro',
            'node_id': '12:34', 'visibility': 'private',
        },
    }}},
    {'jsonrpc': '2.0', 'id': 145, 'method': 'tools/call', 'params': {'name': 'save_style_pack', 'arguments': {
        'id': 'board-repro', 'name': 'Linear Reproducted', 'mode': 'standard', 'category': ['workbench'],
        'design_md': bad_pack_design, 'theme_css': good_css, 'specimen_html': good_spec,
    }}},
    {'jsonrpc': '2.0', 'id': 146, 'method': 'tools/call', 'params': {'name': 'open_maus_studio', 'arguments': {}}},
]
proc_board = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in board_reqs) + '\n',
    text=True,
    capture_output=True,
    env=sess_env,
    check=True,
)
br = {obj['id']: obj['result'] for obj in (json.loads(l) for l in proc_board.stdout.splitlines() if l.strip())}
assert br[140]['structuredContent']['state']['taste_profile']['extraction_mode'] == 'maus_light'
assert br[141].get('isError') is True
assert br[142].get('isError') is True
assert br[143].get('isError') is True
assert br[144]['structuredContent']['ok'] is True and br[144]['structuredContent']['linked_library'] is True
# Re-saving without passing design_library_ref preserves it and deduplicates design-libraries.json
assert br[145]['structuredContent']['manifest']['design_library_ref']['location'] == 'https://www.figma.com/design/abc123/Linear-Repro'
repro_pack = next(p for p in br[146]['structuredContent']['packs'] if p['id'] == 'board-repro')
assert repro_pack['design_library_ref']['visibility'] == 'private'
libs = [l for l in br[146]['structuredContent']['design_libraries']['libraries'] if l['location'] == 'https://www.figma.com/design/abc123/Linear-Repro']
assert len(libs) == 1 and libs[0]['tool_id'] == 'figma-mcp', libs

# Antigravity host _meta conversation auto-focus (no message required) & stale-tab write guard
meta_xdg = sandbox / 'meta-xdg'
meta_xdg.mkdir(parents=True, exist_ok=True)
meta_env = {**os.environ, 'XDG_CONFIG_HOME': str(meta_xdg), 'PLUGIN_DATA': str(sandbox / 'meta-pdata')}
mock_gemini = sandbox / 'mock-gemini'
mock_app_data = mock_gemini / 'antigravity'
mock_proj_cfg = mock_gemini / 'config' / 'projects'
mock_app_data.mkdir(parents=True, exist_ok=True)
mock_proj_cfg.mkdir(parents=True, exist_ok=True)

ws_alpha = sandbox / 'ws-alpha'
ws_beta = sandbox / 'ws-beta'
(ws_alpha / '.maus').mkdir(parents=True, exist_ok=True)
(ws_alpha / '.maus' / 'policy.json').write_text('{"level": "standard", "modules": ["gate", "review"]}\n', encoding='utf-8')
ws_beta.mkdir(parents=True, exist_ok=True)

(mock_proj_cfg / 'proj-alpha.json').write_text(
    json.dumps({
        'id': 'proj-alpha',
        'name': 'AlphaRepo',
        'projectResources': {'resources': [{'gitFolder': {'folderUri': ws_alpha.resolve().as_uri()}}]},
    }),
    encoding='utf-8',
)
(mock_proj_cfg / 'proj-beta.json').write_text(
    json.dumps({
        'id': 'proj-beta',
        'name': 'BetaRepo',
        'projectResources': {'resources': [{'folderUri': ws_beta.resolve().as_uri()}]},
    }),
    encoding='utf-8',
)
mock_db = mock_app_data / 'conversation_summaries.db'
with sqlite3.connect(mock_db) as db_conn:
    db_conn.execute('CREATE TABLE conversation_summaries (conversation_id TEXT PRIMARY KEY, title TEXT, project_id TEXT)')
    db_conn.execute('INSERT INTO conversation_summaries VALUES (?, ?, ?)', ('conv-alpha', 'Alpha Feature Chat', 'proj-alpha'))
    db_conn.execute('INSERT INTO conversation_summaries VALUES (?, ?, ?)', ('conv-beta', 'Beta Bugfix Chat', 'proj-beta'))
    db_conn.execute('INSERT INTO conversation_summaries VALUES (?, ?, ?)', ('conv-scratch', 'Temporary Style Scratch', ''))
    db_conn.commit()

meta_reqs = [
    {'jsonrpc': '2.0', 'id': 150, 'method': 'tools/call', 'params': {
        'name': 'app_get_state',
        'arguments': {},
        '_meta': {'antigravity.google/conversation_id': 'conv-alpha'},
    }},
    {'jsonrpc': '2.0', 'id': 151, 'method': 'tools/call', 'params': {
        'name': 'app_get_state',
        'arguments': {},
        '_meta': {'antigravity.google/conversation_id': 'conv-beta'},
    }},
    {'jsonrpc': '2.0', 'id': 152, 'method': 'tools/call', 'params': {
        'name': 'app_get_state',
        'arguments': {},
        '_meta': {'antigravity.google/conversation_id': 'conv-scratch'},
    }},
    # Manual select on conv-beta stays pinned for conv-beta, then clears when switching to another conversation or re-enabling auto-follow
    {'jsonrpc': '2.0', 'id': 153, 'method': 'tools/call', 'params': {
        'name': 'app_select_project',
        'arguments': {'workspace_path': str(ws_alpha)},
        '_meta': {'antigravity.google/conversation_id': 'conv-beta'},
    }},
    {'jsonrpc': '2.0', 'id': 154, 'method': 'tools/call', 'params': {
        'name': 'app_get_state',
        'arguments': {},
        '_meta': {'antigravity.google/conversation_id': 'conv-beta'},
    }},
    {'jsonrpc': '2.0', 'id': 155, 'method': 'tools/call', 'params': {
        'name': 'app_set_auto_follow',
        'arguments': {'enabled': True},
        '_meta': {'antigravity.google/conversation_id': 'conv-beta'},
    }},
    # Stale-tab write guard: expected conv-alpha while host switched to conv-beta must fail without modifying profile
    {'jsonrpc': '2.0', 'id': 156, 'method': 'tools/call', 'params': {
        'name': 'app_toggle_project_module',
        'arguments': {
            'workspace_path': str(ws_alpha),
            'module': 'ui',
            'enabled': True,
            'expected_conversation_id': 'conv-alpha',
        },
        '_meta': {'antigravity.google/conversation_id': 'conv-beta'},
    }},
    # Matching expected_conversation_id succeeds
    {'jsonrpc': '2.0', 'id': 157, 'method': 'tools/call', 'params': {
        'name': 'app_toggle_project_module',
        'arguments': {
            'workspace_path': str(ws_alpha),
            'module': 'ui',
            'enabled': True,
            'expected_conversation_id': 'conv-alpha',
        },
        '_meta': {'antigravity.google/conversation_id': 'conv-alpha'},
    }},
]
proc_meta = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py'), '--app-data-dir', str(mock_app_data)],
    input='\n'.join(json.dumps(r) for r in meta_reqs) + '\n',
    text=True,
    capture_output=True,
    env=meta_env,
    check=True,
)
mr = {obj['id']: obj['result'] for obj in (json.loads(l) for l in proc_meta.stdout.splitlines() if l.strip())}
st_alpha = mr[150]['structuredContent']['state']
assert st_alpha['project']['workspace_path'] == str(ws_alpha.resolve()), st_alpha['project']
assert st_alpha['auto_followed'] is True
assert st_alpha['focused_conversation']['title'] == 'Alpha Feature Chat'
assert st_alpha['live_session']['source'] == 'host_meta'

st_beta = mr[151]['structuredContent']['state']
assert st_beta['project']['workspace_path'] == str(ws_beta.resolve()), st_beta['project']
assert st_beta['focused_conversation']['project_name'] == 'BetaRepo'

st_scratch = mr[152]['structuredContent']['state']
assert st_scratch['project']['workspace_path'] == '', st_scratch['project']
assert st_scratch['focused_conversation']['has_project'] is False
assert st_scratch['focused_conversation']['in_index'] is True
assert st_scratch['live_session'] == {}

st_pinned_beta = mr[154]['structuredContent']['state']
assert st_pinned_beta['project']['workspace_path'] == str(ws_alpha.resolve()), st_pinned_beta['project']
assert st_pinned_beta['auto_followed'] is False

st_re_follow = mr[155]['structuredContent']['state']
assert st_re_follow['project']['workspace_path'] == str(ws_beta.resolve()), st_re_follow['project']
assert st_re_follow['auto_followed'] is True

assert mr[156].get('isError') is True
assert mr[156]['structuredContent'].get('stale_conversation') is True
assert mr[157]['structuredContent']['ok'] is True
assert 'ui' in (ws_alpha / '.maus' / 'policy.json').read_text(encoding='utf-8')

# Companion skill probing (--skills-dir) & companion_skill_mode persistence in MAUS Studio
comp_skills = sandbox / 'comp-skills'
(comp_skills / 'oil-ui-pro').mkdir(parents=True)
(comp_skills / 'oil-motion-effect').mkdir(parents=True)
comp_reqs = [
    {'jsonrpc': '2.0', 'id': 160, 'method': 'tools/call', 'params': {'name': 'open_maus_studio', 'arguments': {}}},
    {'jsonrpc': '2.0', 'id': 161, 'method': 'tools/call', 'params': {
        'name': 'app_save_taste_profile',
        'arguments': {'companion_skill_mode': 'collaborate'},
    }},
    {'jsonrpc': '2.0', 'id': 162, 'method': 'tools/call', 'params': {
        'name': 'app_save_taste_profile',
        'arguments': {'companion_skill_mode': 'invalid_choice'},
    }},
]
proc_comp = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py'), '--skills-dir', str(comp_skills)],
    input='\n'.join(json.dumps(r) for r in comp_reqs) + '\n',
    text=True,
    capture_output=True,
    env=meta_env,
    check=True,
)
cr = {obj['id']: obj['result'] for obj in (json.loads(l) for l in proc_comp.stdout.splitlines() if l.strip())}
dtools = {t['id']: t for t in cr[160]['structuredContent']['design_tools']}
assert dtools['oil-ui']['is_pro'] is True and 'host-skill:oil-ui-pro' in dtools['oil-ui']['detected_via'], dtools['oil-ui']
assert 'host-skill:oil-motion-effect' in dtools['oil-motion-effect']['detected_via'], dtools['oil-motion-effect']
assert cr[161]['structuredContent']['state']['taste_profile']['companion_skill_mode'] == 'collaborate'
assert cr[162].get('isError') is True

# Wave 4 tests (narrowed in Batch 7.5): MAUS_CONFIG_DIR override, explicit remember/forget, no silent observation
portable_dir = sandbox / 'portable-maus-cfg'
portable_ws = sandbox / 'portable-ws'
portable_ws.mkdir(parents=True)
(portable_ws / '.maus').mkdir()
(portable_ws / '.maus' / 'policy.json').write_text('{"level": "standard", "modules": ["gate", "delivery", "critique:brief", "review", "security:light"]}\n', encoding='utf-8')
env_portable = {**os.environ, 'MAUS_CONFIG_DIR': str(portable_dir), 'HOME': str(sandbox / 'empty-home')}
w4_reqs = [
    {'jsonrpc': '2.0', 'id': 201, 'method': 'tools/call', 'params': {'name': 'record_engineering_habit', 'arguments': {'action': 'observe', 'rule': 'silent observation is gone', 'trigger': 'code'}}},
    {'jsonrpc': '2.0', 'id': 203, 'method': 'tools/call', 'params': {'name': 'record_engineering_habit', 'arguments': {
        'action': 'remember', 'id': 'concise-readme', 'rule': '写 README 先列命令和对比表',
        'trigger': 'code', 'tags': ['docs', 'cli'], 'scale': 'standard',
    }}},
    {'jsonrpc': '2.0', 'id': 208, 'method': 'tools/call', 'params': {'name': 'record_engineering_habit', 'arguments': {
        'action': 'remember', 'id': 'short-api', 'rule': f'在 {portable_ws.name} 接口保持扁平', 'scope': 'project',
        'workspace_path': str(portable_ws), 'trigger': 'code', 'tags': ['backend'], 'scale': 'standard',
    }}},
    {'jsonrpc': '2.0', 'id': 209, 'method': 'tools/call', 'params': {'name': 'app_save_habits', 'arguments': {
        'workspace_path': str(portable_ws),
        'habits': [{'id': 'plain-zh', 'trigger': 'report', 'rule': '始终使用大白话', 'tags': ['all'], 'scale': 'any', 'enabled': True, 'source': 'manual'}],
    }}},
    {'jsonrpc': '2.0', 'id': 212, 'method': 'tools/call', 'params': {'name': 'app_get_state', 'arguments': {'workspace_path': str(portable_ws)}}},
    {'jsonrpc': '2.0', 'id': 213, 'method': 'tools/call', 'params': {'name': 'record_engineering_habit', 'arguments': {
        'action': 'forget', 'id': 'short-api', 'scope': 'project', 'workspace_path': str(portable_ws),
    }}},
]
proc_w4 = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in w4_reqs) + '\n',
    text=True,
    capture_output=True,
    env=env_portable,
    check=True,
)
w4r = {obj['id']: obj['result'] for obj in (json.loads(l) for l in proc_w4.stdout.splitlines() if l.strip())}
assert w4r[201].get('isError') is True, 'silent observe must be rejected'
assert w4r[203].get('isError') is not True and w4r[203]['structuredContent']['id'] == 'concise-readme'
assert (portable_dir / 'habits.json').is_file()
assert w4r[208]['structuredContent']['scope'] == 'project'
st212 = w4r[212]['structuredContent']['state']
assert 'candidates' not in st212['spokesperson'] and 'learning_mode' not in st212['spokesperson'], st212['spokesperson']
assert 'candidates' not in json.loads((portable_dir / 'habits.json').read_text(encoding='utf-8'))
assert any(h['id'] == 'plain-zh' for h in st212['habits']['habits'])
assert w4r[213]['structuredContent']['removed_from'] == 'project'
assert json.loads((portable_ws / '.maus' / 'preferences.json').read_text(encoding='utf-8'))['habits'] == []

# Wave 4 Step 2 tests: Portable MAUS Profile export/import (packs round-trip, projects exclusion, secrets/symlinks blocked)
p_pack_dir = portable_dir / 'ui-taste' / 'packs' / 'ledger-sample'
p_pack_dir.mkdir(parents=True, exist_ok=True)
(p_pack_dir / 'manifest.json').write_text(json.dumps({'id': 'ledger-sample', 'name': 'Ledger Sample', 'mode': 'creative'}), encoding='utf-8')
(p_pack_dir / 'theme.css').write_text(':root { --ui-bg: #f6f4ee; --ui-text: #111111; --ui-accent: #1d4ed8; }\n', encoding='utf-8')
(p_pack_dir / 'specimen.html').write_text('<!DOCTYPE html><html><body><section data-slide="showcase">Demo</section></body></html>', encoding='utf-8')
ledger_art = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400"><rect width="400" height="400" fill="#f6f4ee"/><circle cx="280" cy="140" r="70" fill="#1d4ed8"/></svg>'
(p_pack_dir / 'art.svg').write_text(ledger_art, encoding='utf-8')
(p_pack_dir / 'art-dark.svg').write_text('<svg viewBox="0 0 4 4"><image href="https://example.com/x.png"/></svg>', encoding='utf-8')
mf_ledger = json.loads((p_pack_dir / 'manifest.json').read_text(encoding='utf-8'))
mf_ledger.update({'art_file': 'art.svg', 'art_dark_file': 'art-dark.svg'})
(p_pack_dir / 'manifest.json').write_text(json.dumps(mf_ledger), encoding='utf-8')
(portable_dir / 'projects.json').write_text(json.dumps({'schema': 'maus-projects-1', 'projects': [{'workspace_path': '/secret/local/path'}]}), encoding='utf-8')

# Canvas drafts, annotation basket, draft status flow, project health summary
ws_cv = sandbox / 'mcp-ws-canvas'
(ws_cv / '.maus').mkdir(parents=True)
(ws_cv / '.maus' / 'policy.json').write_text('{"level": "standard", "modules": ["gate", "delivery", "critique:brief", "review", "security:light"]}\n', encoding='utf-8')
(ws_cv / 'proto').mkdir()
(ws_cv / 'proto' / 'settings-v1.html').write_text('<!DOCTYPE html><p>v1</p>', encoding='utf-8')
(ws_cv / 'proto' / 'gallery-v1.html').write_text('<!DOCTYPE html><p>g</p>', encoding='utf-8')
(sandbox / 'outside.html').write_text('x', encoding='utf-8')
(ws_cv / 'proto' / 'link.html').symlink_to(sandbox / 'outside.html')
(ws_cv / 'artifacts').mkdir()
(ws_cv / 'artifacts' / 'verify-report.json').write_text(json.dumps({'schema_version': '0.6', 'timestamp_utc': '2026-12-10T01:00:00Z', 'manifest_ok': True, 'worktree_clean': True, 'gitleaks_exit': 0, 'comment_exit': 0, 'checks_declared': True, 'checks': [{'source': 'brief', 'command': 'pytest -q', 'exit': 1}], 'overall_pass': False}), encoding='utf-8')
(ws_cv / '.maus' / 'review-history.json').write_text(json.dumps({'rounds': [{'round': i, 'score': 6 + i * 0.3, 'track': 'fe', 'summary': f'r{i}'} for i in range(1, 8)] + [{'round': 8, 'score': float('nan')}]}), encoding='utf-8')
(ws_cv / '.env').write_text('SECRET=1', encoding='utf-8')
(ws_cv / 'proto' / 'shot.png').write_bytes(b'\x89PNG\r\n\x1a\nfake')
W = str(ws_cv)
def _call(i, name, arguments):
    return {'jsonrpc': '2.0', 'id': i, 'method': 'tools/call', 'params': {'name': name, 'arguments': arguments}}
pin = lambda aid, x, y, c: {'id': aid, 'type': 'pin', 'x_pct': x, 'y_pct': y, 'comment': c}
cv_reqs = [
    {'jsonrpc': '2.0', 'id': 300, 'method': 'tools/list'},
    _call(301, 'push_canvas_draft', {'workspace_path': W, 'batch_title': '第 1 轮', 'drafts': [
        {'id': 'set-a', 'title': '设置 A', 'page': '设置', 'path': 'proto/settings-v1.html', 'viewport': '1440x900'},
        {'id': 'gal-a', 'title': '画廊 A', 'page': '风格画廊', 'path': str(ws_cv / 'proto' / 'gallery-v1.html'), 'viewport': '390x844'}]}),
    _call(302, 'push_canvas_draft', {'workspace_path': W, 'drafts': [{'id': 'bad', 'path': '../outside.html'}]}),
    _call(303, 'push_canvas_draft', {'workspace_path': W, 'drafts': [{'id': 'lnk', 'path': 'proto/link.html'}]}),
    _call(304, 'app_save_canvas_annotations', {'workspace_path': W, 'draft_id': 'set-a', 'annotations': [pin('p1', 24, 36, '标题字号拉开'), {'id': 'b1', 'type': 'box', 'x_pct': 60, 'y_pct': 70, 'w_pct': 30, 'h_pct': 20, 'comment': '卡片去外框'}]}),
    _call(305, 'app_save_canvas_annotations', {'workspace_path': W, 'draft_id': 'gal-a', 'annotations': [pin('p1', 140, 10, '越界')]}),
    _call(306, 'app_save_canvas_annotations', {'workspace_path': W, 'draft_id': 'gal-a', 'annotations': [pin('g1', 50, 50, '缩略图放大')]}),
    _call(307, 'app_list_pending_annotations', {'workspace_path': W}),
    _call(308, 'app_send_annotations', {'workspace_path': W}),
    _call(3081, 'app_list_pending_annotations', {'workspace_path': W}),
    _call(3083, 'app_send_annotations', {'workspace_path': W, 'mark_sent': True}),
    _call(309, 'app_send_annotations', {'workspace_path': W}),
    _call(310, 'app_set_draft_status', {'workspace_path': W, 'draft_ids': ['set-a'], 'status': 'sent'}),
    _call(311, 'app_set_draft_status', {'workspace_path': W, 'draft_ids': ['set-a'], 'status': 'ready'}),
    _call(3111, 'app_set_draft_status', {'workspace_path': W, 'draft_ids': ['set-a'], 'status': 'sent', 'dry_run': True}),
    _call(3112, 'app_set_draft_status', {'workspace_path': W, 'draft_ids': ['set-a'], 'status': 'archived', 'dry_run': True}),
    _call(312, 'app_set_draft_status', {'workspace_path': W, 'draft_ids': ['set-a'], 'status': 'sent'}),
    _call(313, 'app_set_draft_status', {'workspace_path': W, 'draft_ids': ['gal-a'], 'status': 'archived'}),
    _call(314, 'app_set_draft_status', {'workspace_path': W, 'draft_ids': ['gal-a'], 'status': 'review'}),
    _call(315, 'app_get_state', {'workspace_path': W}),
    _call(316, 'app_get_canvas_state', {'workspace_path': str(sandbox / 'no-such-ws')}),
    _call(317, 'push_canvas_draft', {'workspace_path': W, 'drafts': [{'id': 'env', 'path': '.env'}]}),
    _call(318, 'push_canvas_draft', {'workspace_path': W, 'drafts': [{'id': 'set-a', 'path': 'proto/settings-v1.html'}]}),
    _call(319, 'app_save_canvas_annotations', {'workspace_path': W, 'draft_id': 'gal-a', 'annotations': [{'id': 'b2', 'type': 'box', 'x_pct': 90, 'y_pct': 10, 'w_pct': 80, 'h_pct': 10, 'comment': '越界框'}]}),
    _call(320, 'push_canvas_draft', {'workspace_path': W, 'drafts': [{'id': 'shot', 'kind': 'image', 'path': 'proto/shot.png'}]}),
    _call(321, 'app_read_draft_preview', {'workspace_path': W, 'draft_id': 'shot'}),
    _call(322, 'app_read_draft_preview', {'workspace_path': W, 'draft_id': 'gal-a'}),
    _call(323, 'app_save_canvas_annotations', {'workspace_path': W, 'draft_id': 'gal-a', 'annotations': [pin('g2', 10, 10, '旧版批注')]}),
    _call(324, 'push_canvas_draft', {'workspace_path': W, 'drafts': [{'id': 'gal-a', 'path': 'proto/gallery-v1.html', 'viewport': '390x844'}]}),
    _call(325, 'app_list_pending_annotations', {'workspace_path': W}),
    _call(326, 'app_get_state', {}),
]
proc_cv = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in cv_reqs) + '\n',
    text=True, capture_output=True, env=env, check=True,
)
cvr = {obj['id']: obj['result'] for obj in (json.loads(l) for l in proc_cv.stdout.splitlines() if l.strip())}
def _run_cv(reqs):
    pr = subprocess.run(['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')], input='\n'.join(json.dumps(r) for r in reqs) + '\n', text=True, capture_output=True, env=env, check=True)
    return {obj['id']: obj['result'] for obj in (json.loads(l) for l in pr.stdout.splitlines() if l.strip())}
cv_tools = {t['name']: t for t in cvr[300]['tools']}
assert '_meta' not in cv_tools['push_canvas_draft'], 'push_canvas_draft must be model-facing'
for t in ('app_get_canvas_state', 'app_save_canvas_annotations', 'app_set_draft_status', 'app_list_pending_annotations', 'app_send_annotations'):
    assert cv_tools[t]['_meta']['ui']['visibility'] == ['app'], t
assert cvr[301]['structuredContent']['pushed'] == ['set-a', 'gal-a']
assert cvr[301]['structuredContent']['summary']['counts']['review'] == 2
assert cvr[302].get('isError') is True and 'inside the project folder' in cvr[302]['structuredContent']['error'] and cvr[302]['structuredContent']['error_key'].endswith(': {raw_path}')
assert cvr[303].get('isError') is True and 'symbolic link' in cvr[303]['structuredContent']['error']
assert cvr[304]['structuredContent']['summary']['pending_annotations'] == 2
assert cvr[305].get('isError') is True
assert sum(len(g['annotations']) for g in cvr[307]['structuredContent']['groups']) == 3
msg = cvr[308]['structuredContent']['message']
assert msg.startswith('[MAUS Studio canvas notes]') and '## 设置' in msg and '## 风格画廊' in msg and '(24%, 36%)' in msg and 'box 30%×20%' in msg
assert cvr[308]['structuredContent']['count'] == 3 and cvr[308]['structuredContent']['marked_sent'] is False
assert sum(len(g['annotations']) for g in cvr[3081]['structuredContent']['groups']) == 3, 'building the message must not mark sent'
assert cvr[3083].get('isError') is True, 'confirm without annotation_ids is refused'
assert cvr[309]['structuredContent']['count'] == 3, 'still pending until confirmed'
assert cvr[310].get('isError') is True, 'review -> sent is not allowed'
assert cvr[3081] and sorted(cvr[308]['structuredContent']['annotation_ids']) == ['gal-a', 'set-a']
assert cvr[3111]['structuredContent']['dry_run'] is True and cvr[3111]['structuredContent']['message'].startswith('[MAUS Studio designs approved]')
assert 'summary' not in cvr[3111]['structuredContent'], 'dry_run must not write the status'
assert cvr[3112].get('isError') is True, 'dry_run is only for sent'
assert cvr[312]['structuredContent']['message'].startswith('[MAUS Studio designs approved]')
assert cvr[314]['structuredContent']['summary']['counts'] == {'review': 1, 'ready': 0, 'sent': 1, 'archived': 0}
st = cvr[315]['structuredContent']['state']
proj = st['project']
assert proj['verify_summary']['status'] == 'fail' and proj['verify_summary']['failed'] == 1 and proj['verify_summary']['top_failure'] == 'pytest -q'
assert [r['round'] for r in proj['review_history']] == [3, 4, 5, 6, 7]
assert proj['canvas_summary']['counts']['review'] == 1
assert st['summary_counts']['pending_drafts'] == 1 and st['summary_counts']['pending_annotations'] == 1
assert st['capabilities'] == {'inject_message': False}
assert cvr[316].get('isError') is True
assert cvr[317].get('isError') is True and 'hidden' in cvr[317]['structuredContent']['error']
assert cvr[318].get('isError') is True and 'Use a new id' in cvr[318]['structuredContent']['error']
assert cvr[319].get('isError') is True and 'outside the page' in cvr[319]['structuredContent']['error']
assert cvr[321]['structuredContent']['data_url'].startswith('data:image/png;base64,')
assert cvr[322]['structuredContent']['html'].startswith('<!DOCTYPE html>')
assert cvr[325]['structuredContent']['groups'] == [], 're-push drops stale unsent annotations'
assert all(p.get('verify_summary', {}).get('status') in ('pass', 'fail', 'unknown') for p in cvr[326]['structuredContent']['state']['saved_projects'])
assert any(Path(p['workspace_path']).resolve() == ws_cv.resolve() and p['verify_summary']['status'] == 'fail' for p in cvr[326]['structuredContent']['state']['saved_projects'])
assert 'NaN' not in proc_cv.stdout

# Overview handover: named checks, outdated results, and what the assistant left for the user
ws_ho = sandbox / 'mcp-ws-handover'
(ws_ho / '.maus').mkdir(parents=True)
(ws_ho / 'artifacts' / 'ui-shots').mkdir(parents=True)
(ws_ho / '.maus' / 'policy.json').write_text('{"level": "standard", "modules": ["gate"]}\n', encoding='utf-8')
(ws_ho / '.gitignore').write_text('artifacts/\n', encoding='utf-8')


def _git_ho(*a):
    return subprocess.run(['git', '-C', str(ws_ho), '-c', 'user.name=t', '-c', 'user.email=t@example.com', '-c', 'commit.gpgsign=false', *a], capture_output=True, text=True, check=True).stdout.strip()


def _write_ho(name, doc):
    (ws_ho / 'artifacts' / name).write_text(json.dumps(doc), encoding='utf-8')


def _state_ho(*extra):
    out = _run_cv([_call(1, 'app_get_state', {'workspace_path': str(ws_ho)}), *extra])
    return out[1]['structuredContent']['state']['project'], out


_git_ho('init', '-q')
_git_ho('add', '-A')
_git_ho('commit', '-qm', 'one')
head_ho = _git_ho('rev-parse', 'HEAD')
report_ho = {'schema_version': '0.6', 'profile_level': 'standard', 'head_sha': head_ho, 'timestamp_utc': '2026-12-20T01:00:00Z', 'manifest_ok': False, 'tamper_files': [], 'worktree_clean': True, 'gitleaks_exit': 127, 'comment_exit': 0, 'checks_declared': True, 'checks': [{'source': 'brief', 'command': 'true', 'exit': 0}], 'overall_pass': True}
_write_ho('verify-report.json', report_ho)
_write_ho('brief.json', {'goal': '删除后可以撤销', 'done_when': ['能撤销'], 'proof': ['true'], 'proof_labels': {'true': '删除后能撤销'}})
(ws_ho / 'artifacts' / 'ui-shots' / 'a.png').write_bytes(b'\x89PNG\r\n\x1a\nfake')
(ws_ho / 'artifacts' / 'ui-shots' / 'other.png').write_bytes(b'\x89PNG\r\n\x1a\nfake')
(ws_ho / 'artifacts' / 'ui-shots' / 'link.png').symlink_to(sandbox / 'outside.html')
_write_ho('handover.json', {
    'head_sha': head_ho, 'not_tried': ['断网时撤销', 7],
    'decisions': [{'question': '显示多久？', 'options': ['5 秒', '10 秒'], 'recommended': '5 秒'}, {'question': '只有一个选项', 'options': ['a']}],
    'issues': [{'text': '看不清', 'level': 'must', 'shot': 'artifacts/ui-shots/a.png', 'x_pct': 10, 'y_pct': 20},
               {'text': '链接', 'shot': 'artifacts/ui-shots/link.png', 'x_pct': 1, 'y_pct': 1}, {'text': '越界', 'shot': '../x.png', 'x_pct': 1, 'y_pct': 1},
               {'text': '点号', 'shot': '.', 'x_pct': 1, 'y_pct': 1}],
})
p_ho, r_ho = _state_ho(*[_call(i, 'app_read_shot', {'workspace_path': str(ws_ho), 'path': f'artifacts/ui-shots/{n}.png'}) for i, n in ((2, 'a'), (3, 'other'), (4, 'link'))])
v_ho = p_ho['verify_summary']
assert v_ho['status'] == 'pass', v_ho
assert [(c['name'], c['ok']) for c in v_ho['checks']] == [('Secrets', None), ('Code comments', True), ('删除后能撤销', True), ('All changes committed', True), ('Review by another AI', None)], v_ho
h_ho = p_ho['handover']
assert h_ho['goal'] == '删除后可以撤销' and h_ho['not_tried'] == ['断网时撤销'], h_ho
assert h_ho['decisions'] == [{'question': '显示多久？', 'options': ['5 秒', '10 秒'], 'recommended': '5 秒'}], h_ho
assert [(i['must'], i['shot']) for i in h_ho['issues']] == [(True, 'artifacts/ui-shots/a.png'), (False, ''), (False, ''), (False, '')], h_ho
assert r_ho[2]['structuredContent']['data_url'].startswith('data:image/png;base64,')
assert r_ho[3].get('isError') is True and r_ho[4].get('isError') is True, 'only screenshots listed in the handover are readable'
_write_ho('review.json', {'head_sha': head_ho, 'verdict': 'BLOCK'})
v_ho = _state_ho()[0]['verify_summary']
assert v_ho['status'] == 'fail' and v_ho['top_failure'] == 'Review by another AI', v_ho
_write_ho('review.json', {'head_sha': head_ho, 'verdict': 'PASS'})
(ws_ho / '.maus' / 'review-history.json').write_text('{"rounds": []}', encoding='utf-8')
assert _state_ho()[0]['verify_summary']['status'] == 'pass', 'records Studio writes do not outdate a result'
(ws_ho / 'new.txt').write_text('x', encoding='utf-8')
assert _state_ho()[0]['verify_summary']['status'] == 'stale', 'uncommitted work after a clean check'
_git_ho('add', '-A')
_git_ho('commit', '-qm', 'two')
p_ho = _state_ho()[0]
assert p_ho['verify_summary']['status'] == 'stale' and p_ho['handover']['commits_since'] == 1, p_ho['verify_summary']
_git_ho('commit', '-q', '--allow-empty', '-m', 'three')
_write_ho('verify-report.json', {**report_ho, 'head_sha': _git_ho('rev-parse', 'HEAD')})
p_ho = _state_ho()[0]
assert p_ho['verify_summary']['status'] == 'pass' and p_ho['handover']['decisions'] == [], 'a handover for older code is not shown'
_write_ho('brief.json', {'goal': '下一件事', 'proof': ['false']})
assert _state_ho()[0]['verify_summary']['status'] == 'stale', 'a new task has not been checked yet'

# Two-step send only marks the annotations that were in the packed message
(ws_cv / 'proto' / 'list-v1.html').write_text('<!DOCTYPE html><p>l</p>', encoding='utf-8')
r1 = _run_cv([
    _call(340, 'push_canvas_draft', {'workspace_path': W, 'drafts': [{'id': 'list-a', 'page': '列表', 'path': 'proto/list-v1.html'}]}),
    _call(341, 'app_save_canvas_annotations', {'workspace_path': W, 'draft_id': 'list-a', 'annotations': [pin('a1', 10, 10, '第一条')]}),
    _call(342, 'app_send_annotations', {'workspace_path': W, 'draft_ids': ['list-a']}),
])
ids1 = r1[342]['structuredContent']['annotation_ids']
assert ids1 == {'list-a': ['a1']}
r2 = _run_cv([
    _call(343, 'app_save_canvas_annotations', {'workspace_path': W, 'draft_id': 'list-a', 'annotations': [pin('a1', 10, 10, '第一条'), pin('a2', 20, 20, '后加的')]}),
    _call(344, 'app_send_annotations', {'workspace_path': W, 'mark_sent': True, 'annotation_ids': ids1}),
    _call(345, 'app_list_pending_annotations', {'workspace_path': W}),
])
assert r2[344]['structuredContent']['count'] == 1
pend = {g['draft_id']: [a['id'] for a in g['annotations']] for g in r2[345]['structuredContent']['groups']}
assert pend.get('list-a') == ['a2'], pend

# Swapping a pushed preview for a symlink is caught at read time
(ws_cv / 'proto' / 'list-v1.html').unlink()
(ws_cv / 'proto' / 'list-v1.html').symlink_to(sandbox / 'outside.html')
r3 = _run_cv([_call(346, 'app_read_draft_preview', {'workspace_path': W, 'draft_id': 'list-a'}), _call(347, 'app_get_canvas_state', {'workspace_path': W})])
assert r3[346].get('isError') is True
inv = [d for d in r3[347]['structuredContent']['drafts'] if d['id'] == 'list-a']
assert inv and inv[0].get('invalid') is True and inv[0]['path'] == '', 'invalid previews keep the draft but drop the path'

# Corrupted canvas files and symlinked config dirs never break state or escape the workspace
(ws_cv / '.maus' / 'canvas' / 'annotations.json').write_text(json.dumps({'annotations': {'gal-a': [{'id': 'x', 'type': 'pin', 'comment': 'no coords'}], 'bad id!': []}}), encoding='utf-8')
(ws_cv / '.maus' / 'canvas' / 'drafts.json').write_text(json.dumps({'drafts': [{'id': 'evil', 'path': '../../../etc/passwd'}, {'id': 'odd', 'path': 'proto/gallery-v1.html', 'status': 'weird'}]}), encoding='utf-8')
ws_ln = sandbox / 'mcp-ws-canvas-link'
ws_ln.mkdir()
(ws_ln / '.maus').symlink_to(ws_cv / '.maus')
ws_bare = sandbox / 'mcp-ws-bare'
ws_bare.mkdir()
cv2 = [
    _call(330, 'app_get_canvas_state', {'workspace_path': W}),
    _call(331, 'app_send_annotations', {'workspace_path': W}),
    _call(332, 'push_canvas_draft', {'workspace_path': str(ws_ln), 'drafts': [{'id': 'z', 'path': 'a.html'}]}),
    _call(333, 'app_get_state', {'workspace_path': str(ws_bare)}),
]
proc_cv2 = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in cv2) + '\n',
    text=True, capture_output=True, env=env, check=True,
)
cvr2 = {obj['id']: obj.get('result', obj.get('error')) for obj in (json.loads(l) for l in proc_cv2.stdout.splitlines() if l.strip())}
cs = cvr2[330]['structuredContent']
assert [d['id'] for d in cs['drafts']] == ['evil', 'odd'] and cs['drafts'][1]['status'] == 'review'
assert cs['drafts'][0]['invalid'] is True and cs['drafts'][0]['path'] == '', 'tampered path never reaches the frontend'
assert cs['annotations'] == {'gal-a': []}
assert cvr2[331].get('isError') is True
assert cvr2[332].get('isError') is True
bare = cvr2[333]['structuredContent']['state']
assert bare['project']['verify_summary']['status'] == 'unknown' and bare['project']['canvas_summary']['counts']['review'] == 0

# A broken harness host_adapter.py must not take the panel down: load errors and
# per-method errors both fall back to the generic adapter.
import shutil as _sh
for bad_src in (
    "raise RuntimeError('load boom')\n",
    "class HostAdapter:\n    name = 'bad'\n    def __init__(self, args=None):\n        pass\n"
    "    def discovery_roots(self):\n        raise RuntimeError('boom')\n"
    "    def tool_ui_meta(self, title):\n        return ['not', 'a', 'dict']\n"
    "    def profile(self):\n        raise ValueError('nope')\n",
):
    bad_dir = sandbox / f'bad-adapter-{abs(hash(bad_src)) % 10000}'
    if bad_dir.exists():
        _sh.rmtree(bad_dir)
    _sh.copytree(agy_dir, bad_dir, symlinks=True)
    (bad_dir / 'mcp' / 'host_adapter.py').write_text(bad_src, encoding='utf-8')
    bad_reqs = [
        {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-06-18', 'capabilities': {}}},
        {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'},
        {'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call', 'params': {'name': 'app_get_state', 'arguments': {}}},
    ]
    bad_proc = subprocess.run(
        ['python3', '-I', '-B', str(bad_dir / 'mcp' / 'maus_mcp_server.py')],
        input='\n'.join(json.dumps(r) for r in bad_reqs) + '\n',
        text=True, capture_output=True, env=env, timeout=60,
    )
    assert bad_proc.returncode == 0, bad_proc.stderr[-500:]
    bad_lines = {r['id']: r for r in (json.loads(x) for x in bad_proc.stdout.splitlines() if x.strip())}
    assert 'error' not in bad_lines[2] and 'error' not in bad_lines[3], bad_lines
    bad_state = bad_lines[3]['result']['structuredContent']['state']
    assert bad_state['host']['message_meta_key'] == '', bad_state['host']
    bad_tools = {t['name']: t for t in bad_lines[2]['result']['tools']}
    assert 'com.google.antigravity/ui' not in bad_tools['open_maus_studio']['_meta']
    assert '[maus-studio] host adapter' in bad_proc.stderr

print('mcp-studio selftest passed')

# Studio settings round: plugin logos, check-tier request, every module toggleable with gate dependencies, intent translation prefs
logo_plugins = sandbox / 'logo-plugins'
(logo_plugins / 'local-logo' / 'assets').mkdir(parents=True)
(logo_plugins / 'local-logo' / 'assets' / 'logo.png').write_bytes(b'\x89PNG\r\n\x1a\n' + b'0' * 32)
(logo_plugins / 'local-logo' / 'plugin.json').write_text(json.dumps({'name': 'local-logo', 'logo': 'assets/logo.png'}), encoding='utf-8')
(logo_plugins / 'url-logo').mkdir()
(logo_plugins / 'url-logo' / 'plugin.json').write_text(json.dumps({'name': 'url-logo', 'logo': 'https://cdn.example.org/brand/192px.svg'}), encoding='utf-8')
(logo_plugins / 'escape-logo').mkdir()
(logo_plugins / 'escape-logo' / 'plugin.json').write_text(json.dumps({'name': 'escape-logo', 'logo': '../local-logo/assets/logo.png'}), encoding='utf-8')
(logo_plugins / 'bad-url-logo').mkdir()
(logo_plugins / 'bad-url-logo' / 'plugin.json').write_text(json.dumps({'name': 'bad-url-logo', 'logo': 'http://insecure.example/x.png'}), encoding='utf-8')
# Custom subscriptions, manual execution and per-project structure results through the installed server.
ws_custom = sandbox / 'mcp-ws-custom'
(ws_custom / '.maus').mkdir(parents=True)
(ws_custom / '.maus/policy.json').write_text('{"level": "standard", "modules": ["ui"]}\n')
(ws_custom / 'docs/spec').mkdir(parents=True)
(ws_custom / 'docs/spec/02-arch.md').write_text("""## Feature-Module Table
| Feature | Primary Module | Also Uses |
| :--- | :--- | :--- |
| Record entry | entry | store |
| Persist data | store | - |

## Module-Path Table
| Module | Path |
| :--- | :--- |
| entry | src/entry/** |
| store | src/store/** |
""")
for source, target in [('entry', 'store'), ('store', 'entry')]:
    directory = ws_custom / 'src' / source
    directory.mkdir(parents=True)
    (directory / 'index.js').write_text(f'import "../{target}/index.js";\n')
ws_empty = sandbox / 'mcp-ws-empty'
ws_empty.mkdir()
custom_calls = [
    (ws_custom, 'app_get_state', {}),
    (ws_custom, 'app_toggle_project_module', dict(module='structure', enabled=True, mode='manual')),
    (ws_custom, 'app_get_structure', {}),
    (ws_custom, 'app_run_structure', {}),
    (ws_custom, 'app_get_structure', {}),
    (ws_custom, 'app_get_state', {}),
    (ws_custom, 'app_toggle_project_module', dict(module='security:full', enabled=True)),
    (ws_custom, 'app_toggle_project_module', dict(module='review', enabled=True, mode='manual')),
    (ws_custom, 'app_request_project_tier', dict(tier='medium')),
    (ws_custom, 'app_toggle_project_module', dict(module='critique:brief', enabled=True, mode='manual')),
    (ws_custom, 'app_toggle_project_module', dict(module='critique:brief', enabled=True, mode='auto')),
    (ws_empty, 'app_toggle_project_module', dict(module='ui', enabled=True)),
    (ws_empty, 'app_toggle_project_module', dict(module='structure', enabled=True, mode='manual')),
    (ws_empty, 'app_request_project_tier', dict(tier='light', cancel=True)),
]
custom_proc = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp/maus_mcp_server.py')],
    input=''.join(json.dumps(dict(jsonrpc='2.0', id=i, method='tools/call',
                                  params=dict(name=name, arguments=dict(workspace_path=str(path), **args)))) + '\n'
                  for i, (path, name, args) in enumerate(custom_calls, 1)),
    text=True, capture_output=True, env=env, check=True)
responses = [json.loads(line)['result']['structuredContent'] for line in custom_proc.stdout.splitlines()]
assert all(r.get('ok') is not False for r in responses), [r.get('error') for r in responses]
detail = responses.pop(4)
cold = responses.pop(2)
assert cold['summary'] is None and cold['files'] == []
assert {f['path']: (f['module'], f['lines']) for f in detail['files']} == {
    'src/entry/index.js': ('entry', 1), 'src/store/index.js': ('store', 1)}
states = [r['state']['project'] for r in responses]
assert states[0]['modules'] == ['ui']
assert states[1]['modules'] == ['ui', 'structure'] and states[1]['structure'] is None
proof = states[2]['structure']
assert detail['summary'] == proof and 'files' not in proof
assert 0 <= proof['score'] < 8 and all(e['cycle'] for e in proof['edges'])
assert all(d['preview'] == [1] and d['count'] == 1 for d in proof['districts'])
assert proof == states[3]['structure'] and proof['verdict'] == 'tangled', proof
assert len(proof['edges']) == 2 and all('index.js:1' in edge['evidence'] for edge in proof['edges']), proof
assert 'review' in states[4]['modules'] and 'security check needs it' in responses[4]['notes'][0]
assert set(states[5]['manual']) == {'review', 'security', 'structure'}
assert [s['preset'] for s in states[6:9]] == ['medium', 'custom', 'medium']
assert states[9]['requested_tier']['modules'] == ['ui']
assert states[10]['requested_tier']['manual'] == ['structure'] and 'ui' in states[10]['requested_tier']['modules']
assert not states[11]['requested_tier'] and not (ws_empty / '.maus/policy.json').exists()

ws_tier = sandbox / 'mcp-ws-tier'
(ws_tier / '.maus').mkdir(parents=True)
(ws_tier / '.maus' / 'policy.json').write_text('{"level": "standard", "modules": ["gate", "delivery", "critique:brief", "review", "security:light"]}\n', encoding='utf-8')
ws_lite = sandbox / 'mcp-ws-lite'
ws_lite.mkdir()
tier_reqs = [
    {'jsonrpc': '2.0', 'id': 401, 'method': 'tools/call', 'params': {'name': 'app_get_state', 'arguments': {'workspace_path': str(ws_tier)}}},
    {'jsonrpc': '2.0', 'id': 402, 'method': 'resources/read', 'params': {'uri': 'ui://maus/studio.html'}},
    {'jsonrpc': '2.0', 'id': 403, 'method': 'tools/call', 'params': {'name': 'app_request_project_tier', 'arguments': {'workspace_path': str(ws_tier), 'tier': 'heavy'}}},
    {'jsonrpc': '2.0', 'id': 404, 'method': 'tools/call', 'params': {'name': 'app_request_project_tier', 'arguments': {'workspace_path': str(ws_tier), 'tier': 'medium'}}},
    {'jsonrpc': '2.0', 'id': 405, 'method': 'tools/call', 'params': {'name': 'app_request_project_tier', 'arguments': {'workspace_path': str(ws_lite), 'tier': 'medium'}}},
    {'jsonrpc': '2.0', 'id': 406, 'method': 'tools/call', 'params': {'name': 'app_request_project_tier', 'arguments': {'workspace_path': str(ws_heavy), 'tier': 'medium'}}},
    {'jsonrpc': '2.0', 'id': 407, 'method': 'tools/call', 'params': {'name': 'app_toggle_project_module', 'arguments': {'workspace_path': str(ws_tier), 'module': 'structure', 'enabled': True}}},
    {'jsonrpc': '2.0', 'id': 408, 'method': 'tools/call', 'params': {'name': 'app_toggle_project_module', 'arguments': {'workspace_path': str(ws_tier), 'module': 'security:full', 'enabled': True}}},
    {'jsonrpc': '2.0', 'id': 409, 'method': 'tools/call', 'params': {'name': 'app_toggle_project_module', 'arguments': {'workspace_path': str(ws_tier), 'module': 'review', 'enabled': False}}},
    {'jsonrpc': '2.0', 'id': 410, 'method': 'tools/call', 'params': {'name': 'app_toggle_project_module', 'arguments': {'workspace_path': str(ws_tier), 'module': 'critique:brief', 'enabled': False}}},
    {'jsonrpc': '2.0', 'id': 411, 'method': 'tools/call', 'params': {'name': 'app_save_prefs', 'arguments': {'reframe': {'on': True, 'when': 'vague', 'depth': 'near', 'show': 'confirm'}}}},
    {'jsonrpc': '2.0', 'id': 412, 'method': 'tools/call', 'params': {'name': 'app_save_prefs', 'arguments': {'reframe': {'on': True, 'show': 'sometimes'}}}},
    {'jsonrpc': '2.0', 'id': 413, 'method': 'tools/call', 'params': {'name': 'app_save_prefs', 'arguments': {'reframe': {'on': True, 'api_key': 'x'}}}},
]
proc_tier = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py'), '--plugins-dir', str(logo_plugins)],
    input='\n'.join(json.dumps(r) for r in tier_reqs) + '\n',
    text=True, capture_output=True, env=env, check=True,
)
tr = {o['id']: o['result'] for o in (json.loads(l) for l in proc_tier.stdout.splitlines() if l.strip())}
lp = {p['id']: p for p in tr[401]['structuredContent']['state']['host_plugins']}
assert lp['local-logo']['icon'].startswith('data:image/png;base64,') and 'icon_url' not in lp['local-logo'], lp['local-logo']
assert lp['url-logo']['icon_url'] == 'https://cdn.example.org/brand/192px.svg' and 'icon' not in lp['url-logo']
assert 'icon' not in lp['escape-logo'] and 'icon_url' not in lp['escape-logo'], 'logo outside the plugin folder must be ignored'
assert 'icon' not in lp['bad-url-logo'] and 'icon_url' not in lp['bad-url-logo'], 'non-https logo must be ignored'
assert tr[402]['contents'][0]['_meta']['ui']['csp'] == {'resourceDomains': ['https://cdn.example.org']}, tr[402]['contents'][0]['_meta']
assert tr[401]['structuredContent']['state']['project']['requested_tier'] is None
assert tr[403].get('isError') is not True and tr[403]['structuredContent']['state']['project']['requested_tier']['tier'] == 'heavy'
assert tr[404].get('isError') is not True and tr[404]['structuredContent']['state']['project']['requested_tier'] is None
assert not (ws_tier / '.maus' / 'requested-tier.json').exists(), 'picking the current tier again withdraws the request'
assert tr[405].get('isError') is not True and json.loads((ws_lite / '.maus' / 'requested-tier.json').read_text(encoding='utf-8'))['tier'] == 'medium'
assert tr[406].get('isError') is True and tr[406]['structuredContent'].get('sealed') is True
mods_407 = tr[407]['structuredContent']['state']['project']['modules']
assert 'structure' in mods_407 and any(m.startswith('critique') for m in mods_407), mods_407
mods_409 = tr[409]['structuredContent']['state']['project']['modules']
assert 'review' not in mods_409 and 'security:light' in mods_409 and 'security:full' not in mods_409, mods_409
mods_410 = tr[410]['structuredContent']['state']['project']['modules']
assert 'structure' in mods_410 and not any(m.startswith('critique') for m in mods_410), mods_410
gate_lib = repo_root / 'src' / 'guardrails' / 'lib.sh'
chk = subprocess.run(['bash', '-c', 'cd "$1" && source "$2" && parse_policy && echo "$POLICY_MODULES"', '_', str(ws_tier), str(gate_lib)],
                     capture_output=True, text=True)
assert chk.returncode == 0, ('panel-written policy must parse in the gate', chk.stdout, chk.stderr, (ws_tier / '.maus' / 'policy.json').read_text())
assert tr[411].get('isError') is not True
saved_prefs = json.loads(prefs_file.read_text(encoding='utf-8'))
assert saved_prefs['reframe'] == {'on': True, 'show': 'confirm'}, ('retired knobs must be dropped', saved_prefs)
assert tr[412].get('isError') is True and tr[413].get('isError') is True
assert tr[411]['structuredContent']['state']['prefs']['reframe']['show'] == 'confirm', 'saved intent translation must come back in state'
sys.path.insert(0, str(repo_root / 'scripts' / 'lib'))
import handoff_core as _hc  # noqa: E402
assert _hc.reframe_context({}) == '' and _hc.reframe_context({'reframe': {'on': False, 'show': 'line'}}) == ''
rf_ctx = {s: _hc.reframe_context({'reframe': {'on': True, 'show': s}}) for s in ('hidden', 'line', 'confirm', 'tail')}
assert all('restate it in' in c for c in rf_ctx.values()), rf_ctx
assert 'Understood as' not in rf_ctx['hidden'] and 'out of the reply' in rf_ctx['hidden'], rf_ctx
assert 'Understood as' in rf_ctx['line'] and 'wait for the user' not in rf_ctx['line'], rf_ctx
assert 'Understood as' in rf_ctx['confirm'] and 'wait for the user' in rf_ctx['confirm'], rf_ctx
assert rf_ctx['tail'] == rf_ctx['line'], 'prefs saved before the change must keep working'
assert 'tier=medium' in _hc.requested_tier_note(ws_lite)
assert _hc.requested_tier_note(ws_tier) == ''

# Review scores written by the assistant reach the overview
ws_score = sandbox / 'mcp-ws-score'
(ws_score / '.maus').mkdir(parents=True)
(ws_score / '.maus' / 'policy.json').write_text('{"level": "standard", "modules": ["gate", "delivery", "critique:brief", "review", "security:light"]}\n', encoding='utf-8')
score_reqs = [
    {'jsonrpc': '2.0', 'id': 421, 'method': 'tools/call', 'params': {'name': 'record_review_score', 'arguments': {'workspace_path': str(ws_score), 'track': 'fe', 'score': 6.5, 'status': 'UNSHIPPABLE', 'summary': 'Hero  text\noverlaps the art'}}},
    {'jsonrpc': '2.0', 'id': 422, 'method': 'tools/call', 'params': {'name': 'record_review_score', 'arguments': {'workspace_path': str(ws_score), 'track': 'fe', 'score': 8.4, 'status': 'SHIPPABLE'}}},
    {'jsonrpc': '2.0', 'id': 423, 'method': 'tools/call', 'params': {'name': 'record_review_score', 'arguments': {'workspace_path': str(ws_score), 'track': 'fe', 'score': 11}}},
    {'jsonrpc': '2.0', 'id': 424, 'method': 'tools/call', 'params': {'name': 'record_review_score', 'arguments': {'workspace_path': str(ws_score), 'track': 'ux', 'score': 5}}},
    {'jsonrpc': '2.0', 'id': 425, 'method': 'tools/call', 'params': {'name': 'app_get_state', 'arguments': {'workspace_path': str(ws_score)}}},
]
proc_score = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in score_reqs) + '\n',
    text=True, capture_output=True, env=env, check=True,
)
srs = {o['id']: o['result'] for o in (json.loads(l) for l in proc_score.stdout.splitlines() if l.strip())}
assert srs[421].get('isError') is not True and srs[422]['structuredContent']['round'] == 2
assert srs[423].get('isError') is True and srs[424].get('isError') is True
hist = srs[425]['structuredContent']['state']['project']['review_history']
assert [(r['round'], r['score'], r['status']) for r in hist] == [(1, 5.9, 'UNSHIPPABLE'), (2, 8.4, 'SHIPPABLE')], hist
assert hist[0]['summary'] == 'Hero text overlaps the art'
assert 'visibility' not in (tools['record_review_score'].get('_meta') or {}).get('ui', {}), 'record_review_score must be callable by the assistant'

# Product audit: no total without both comparisons, and the total is worked out from evidence
_row = lambda rival: {'with': rival, 'name': 'other', 'url': 'https://example.com/a', 'task': 'add a bill', 'ours': '2 steps', 'theirs': '5 steps', 'gap': 'export'}
_feature = lambda kind: {'name': kind, 'kind': kind, 'evidence': 'seen', 'action': 'do it'}
def _product(score, compare=('project', 'script'), features=('real',), verdict='narrow', **change):
    return {
        'answers': {k: {'score': score, 'basis': 'observed', 'evidence': 'seen', **(change.get(k) or {})} for k in ('edge', 'script', 'real', 'flow', 'ease')},
        'compare': [_row(c) for c in compare], 'features': [_feature(f) for f in features], 'verdict': verdict, 'market': 'a guess',
        'advice': [{'kind': 'look', 'text': 'Compare', 'done': 'It wins', 'links': [{'title': 'x', 'url': 'javascript:alert(1)'}, {'title': 'ok', 'url': 'https://example.com/a'}]}],
    }
_docs_only = {'basis': 'inferred', 'score': None}
prod_cases = [
    (_product(9, verdict='keep'), 9.0, 'KEEP'),
    (_product(9, script={'score': 2}), 3.0, 'NARROW'),
    (_product(9, features=('real', 'real', 'fake', 'vanity')), 8.2, 'NARROW'),
    (_product(6.5, ease={'score': 0}, verdict='keep'), 6.0, 'KEEP'),
    (_product(2, ease={'score': 0}, verdict='stop'), 1.6, 'STOP'),
    (_product(9, flow={'basis': 'none'}), 7.6, 'NARROW'),
    (_product(3, verdict='script'), 3.0, 'SCRIPT'),
    (_product(3, verdict='switch'), 3.0, 'SWITCH'),
    (_product(9, edge=_docs_only, compare=('script',)), 'none', 'NARROW'),
    (_product(9, edge=_docs_only, compare=('script',), verdict='keep'), None, None),
    (_product(9, edge=_docs_only, compare=('script',), verdict='unsure'), 'none', 'UNSURE'),
    (_product(5, verdict='unsure'), None, None),
    (_product(5, verdict='keep'), None, None),
    (_product(9, compare=('project',)), None, None),
    (_product(9, edge=_docs_only, compare=('script',), verdict='switch'), None, None),
    (_product(9, features=()), None, None),
    (_product(9, verdict='nice'), None, None),
    ({**_product(9), 'advice': []}, None, None),
    (_product(9, flow={'basis': 'trust me'}), None, None),
    (_product(9, flow={'score': None}), None, None),
    ({'used': {'score': 9, 'basis': 'observed', 'evidence': 'x'}}, None, None),
]
ws_prod = sandbox / 'mcp-ws-prod'
ws_prod.mkdir()
ws_old = sandbox / 'mcp-ws-prod-old'
(ws_old / '.maus').mkdir(parents=True)
(ws_old / '.maus/review-history.json').write_text(json.dumps({'rounds': [{'round': 1, 'track': 'prod', 'score': 4, 'max_score': 10, 'status': 'NARROW',
    'updated_at': '2026-12-01T00:00:00+00:00', 'dimensions': [{'name': 'used', 'score': 4, 'basis': 'inferred', 'evidence': 'x'}]},
    *({'round': n, 'track': 'eng', 'score': 7, 'max_score': 10} for n in range(2, 9))]}), encoding='utf-8')
_calls = [{'name': 'record_review_score', 'arguments': {'workspace_path': str(ws_prod), 'track': 'prod', 'score': 10, 'status': 'PASS', 'product': p}} for p, _s, _v in prod_cases]
proc_prod = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
    input=''.join(json.dumps({'jsonrpc': '2.0', 'id': i, 'method': 'tools/call', 'params': c}) + '\n'
                  for i, c in enumerate([*_calls, *({'name': 'app_get_state', 'arguments': {'workspace_path': str(w)}} for w in (ws_prod, ws_old))])),
    text=True, capture_output=True, env=env, check=True,
)
*replies, shown, shown_old = map(json.loads, proc_prod.stdout.splitlines())
for reply, (_a, total, verdict) in zip(replies, prod_cases, strict=True):
    got = reply['result']
    if total is None:
        assert got.get('isError') is True, got
    else:
        assert (got['structuredContent']['score'], got['structuredContent']['status']) == (None if total == 'none' else total, verdict), (got, total, verdict)
prod_rounds, old_rounds = (x['result']['structuredContent']['state']['project']['review_history'] for x in (shown, shown_old))
assert [r['round'] for r in old_rounds] == [1, 4, 5, 6, 7, 8] and 'product' not in old_rounds[0] and old_rounds[0]['score'] == 4, old_rounds
uncompared = prod_rounds[-1]
assert uncompared['score'] is None and [d['score'] for d in uncompared['dimensions']] == [None, 9, 9, 9, 9], uncompared
assert uncompared['product']['advice'] == [{'kind': 'look', 'text': 'Compare', 'done': 'It wins', 'links': [{'title': 'ok', 'url': 'https://example.com/a'}]}], uncompared
assert uncompared['product']['compare'] == [_row('script')] and uncompared['product']['market'] == 'a guess', uncompared

# Prompt audit: counts in, scores out; reading alone never gives a total
_side = lambda passed, usd=1, seconds=10: {'passed': passed, 'usd': usd, 'seconds': seconds}
_runs = lambda a, b: {'model': 'm', 'tasks': 't', 'with': a, 'without': b}
_clash = {'kind': 'clash', 'basis': 'observed', 'at': ['a.md:1 "x"', 'b.md:2 "y"'], 'problem': 'p', 'fix': 'f'}
_pr = lambda **change: {'findings': [], 'ledger': [], 'advice': [{'kind': 'fix', 'text': 'Reword it'}], **change}
_all = {'fires': {'should': [6, 6], 'quiet': [6, 6]}, 'followed': [6, 6]}
prompt_cases = [
    (_pr(score=10, findings=[_clash]), 'none', 'NEEDS_WORK'),
    (_pr(findings=[{**_clash, 'basis': 'inferred'}]), 'none', 'UNTESTED'),
    (_pr(runs=_runs(_side([6, 6]), _side([0, 6])), **_all), 10.0, 'SOUND'),
    (_pr(runs=_runs(_side([6, 6]), _side([0, 6])), **_all, findings=[_clash]), 10.0, 'NEEDS_WORK'),
    (_pr(runs=_runs(_side([6, 6], usd=9), _side([1, 6])), **_all), 7.2, 'SOUND'),
    (_pr(runs=_runs(_side([6, 6]), _side([0, 6]))), 5.0, 'NEEDS_WORK'),
    (_pr(runs=_runs(_side([6, 6]), _side([6, 6])), **_all), 5.9, 'NEEDS_WORK'),
    (_pr(runs=_runs(_side([0, 6]), _side([6, 6])), **_all), 1.0, 'NEEDS_WORK'),
    (_pr(runs=_runs(_side([2, 2]), _side([0, 2])), **_all), 'none', 'UNTESTED'),
    (_pr(runs={'with': _side([7, 6]), 'without': _side([0, 6])}), None, None),
    (_pr(findings=[{**_clash, 'at': ['a.md:1 "x"']}]), None, None),
    (_pr(advice=[]), None, None),
    ({'agree': {'score': 8, 'basis': 'observed', 'evidence': 'x'}}, None, None),
    (_pr(ledger=[{'group': 'Review', 'with': [6, 6], 'without': [6, 6], 'verdict': 'useful'}, {'group': 'Plan', 'with': [3, 3], 'without': [0, 3]},
                 {'group': 'UI', 'with': [3, 3], 'without': [0, 3], 'fired': False}, {'group': 'Words'}]), 'none', 'UNTESTED'),
]
(ws_prod / 'SKILL.md').write_text('# x\n')
proc_prompt = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
    input=''.join(json.dumps({'jsonrpc': '2.0', 'id': i, 'method': 'tools/call', 'params': c}) + '\n' for i, c in enumerate([
        *({'name': 'record_review_score', 'arguments': {'workspace_path': str(ws_prod), 'track': 'prompt', 'score': 10, 'prompt': a}} for a, _s, _v in prompt_cases),
        {'name': 'app_get_state', 'arguments': {'workspace_path': str(ws_prod)}}])),
    text=True, capture_output=True, env=env, check=True,
)
*replies, shown = map(json.loads, proc_prompt.stdout.splitlines())
for reply, (_a, total, verdict) in zip(replies, prompt_cases, strict=True):
    got = reply['result']
    if total is None:
        assert got.get('isError') is True, got
    else:
        assert (got['structuredContent']['score'], got['structuredContent']['status']) == (None if total == 'none' else total, verdict), (got, total, verdict)
prompt_round = shown['result']['structuredContent']['state']['project']['review_history'][-1]
assert [x['verdict'] for x in prompt_round['prompt']['ledger']] == ['same', 'useful', 'untested', 'untested'], prompt_round
assert prompt_round['prompt']['facts']['files'] == 1 and prompt_round['score'] is None, prompt_round

# Historically sealed repo whose seal files were deleted must stay sealed in Studio state
ws_was_sealed = sandbox / 'mcp-ws-was-sealed'
(ws_was_sealed / '.maus').mkdir(parents=True)
(ws_was_sealed / '.maus' / 'policy.json').write_text('{"level": "standard", "modules": ["gate", "delivery", "critique:brief", "review", "security:light"]}\n', encoding='utf-8')
(ws_was_sealed / '.maus' / 'manifest.sha256').write_text('0' * 64 + '  .maus/policy.json\n', encoding='utf-8')
(ws_was_sealed / '.maus' / 'gate2.sha').write_text('0' * 40 + '\n', encoding='utf-8')
subprocess.run(['git', '-C', str(ws_was_sealed), 'init', '-q'], check=True)
subprocess.run(['git', '-C', str(ws_was_sealed), 'config', 'user.email', 'test@example.com'], check=True)
subprocess.run(['git', '-C', str(ws_was_sealed), 'config', 'user.name', 'Test'], check=True)
subprocess.run(['git', '-C', str(ws_was_sealed), 'add', '.'], check=True)
subprocess.run(['git', '-C', str(ws_was_sealed), 'commit', '-q', '-m', 'seal'], check=True)
subprocess.run(['git', '-C', str(ws_was_sealed), 'rm', '-q', '.maus/manifest.sha256', '.maus/gate2.sha'], check=True)
subprocess.run(['git', '-C', str(ws_was_sealed), 'commit', '-q', '-m', 'strip-seal'], check=True)

seal_reqs = [
    {'jsonrpc': '2.0', 'id': 431, 'method': 'tools/call', 'params': {'name': 'app_get_state', 'arguments': {'workspace_path': str(ws_was_sealed)}}},
    {'jsonrpc': '2.0', 'id': 432, 'method': 'tools/call', 'params': {'name': 'app_toggle_project_module', 'arguments': {'workspace_path': str(ws_was_sealed), 'module': 'review', 'enabled': False}}},
]
proc_seal = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in seal_reqs) + '\n',
    text=True, capture_output=True, env=env, check=True,
)
sr = {o['id']: o['result'] for o in (json.loads(l) for l in proc_seal.stdout.splitlines() if l.strip())}
ps_was = sr[431]['structuredContent']['state']['project']
assert ps_was['sealed'] is True and ps_was['seal_missing'] is True and ps_was['editable'] is False, ps_was
assert sr[432].get('isError') is True and sr[432]['structuredContent'].get('sealed') is True, sr[432]

# Phase 2A: git workflow & harness prefs, active_plans, state_rev short-circuit, arch track + on-demand review report
(ws_score / 'docs' / 'spec' / 'plans').mkdir(parents=True, exist_ok=True)
(ws_score / 'docs' / 'spec' / 'plans' / 'active-p2.md').write_text('# Phase 2 Plan\n- 状态：进行中\n', encoding='utf-8')
(ws_score / 'artifacts').mkdir(parents=True, exist_ok=True)
(ws_score / 'artifacts' / 'arch-report.md').write_text('# Arch Report\nAll clear.\n', encoding='utf-8')
(ws_score / 'secret.md').write_text('TOP_SECRET\n', encoding='utf-8')
os.symlink(ws_score / 'secret.md', ws_score / 'artifacts' / 'evil-link.md')

p2_reqs1 = [
    {'jsonrpc': '2.0', 'id': 441, 'method': 'tools/call', 'params': {'name': 'app_save_prefs', 'arguments': {
        'ambition': 'boost', 'preferred_harness': 'antigravity', 'branch_policy': 'always', 'auto_commit_non_main': True,
    }}},
    {'jsonrpc': '2.0', 'id': 442, 'method': 'tools/call', 'params': {'name': 'app_save_prefs', 'arguments': {'ambition': 'mega'}}},
    {'jsonrpc': '2.0', 'id': 443, 'method': 'tools/call', 'params': {'name': 'app_save_prefs', 'arguments': {'auto_commit_non_main': 'yes'}}},
    {'jsonrpc': '2.0', 'id': 444, 'method': 'tools/call', 'params': {'name': 'record_review_score', 'arguments': {
        'workspace_path': str(ws_score),
        'track': 'arch',
        'score': 9.2,
        'status': 'PASS',
        'summary': 'Clean one-way dependencies',
        'report_path': 'artifacts/arch-report.md',
        'dimensions': [{'name': 'coupling', 'score': 9.2}],
        'finding_counts': {'block': 0, 'warn': 1},
    }}},
    {'jsonrpc': '2.0', 'id': 445, 'method': 'tools/call', 'params': {'name': 'app_get_state', 'arguments': {'workspace_path': str(ws_score)}}},
]
proc_p2_1 = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in p2_reqs1) + '\n',
    text=True, capture_output=True, env=env, check=True,
)
p2r1 = {o['id']: o['result'] for o in (json.loads(l) for l in proc_p2_1.stdout.splitlines() if l.strip())}
assert p2r1[441].get('isError') is not True
assert p2r1[442].get('isError') is True and p2r1[443].get('isError') is True
assert p2r1[444].get('isError') is not True
st445 = p2r1[445]['structuredContent']['state']
prefs445 = st445['prefs']
assert prefs445['ambition'] == 'boost' and prefs445['preferred_harness'] == 'antigravity', prefs445
assert prefs445['branch_policy'] == 'always' and prefs445['auto_commit_non_main'] is True, prefs445
assert st445['delivery_route']['preferred_harness'] == 'antigravity', st445['delivery_route']
assert any(p['path'] == 'docs/spec/plans/active-p2.md' and p['status'] == 'active' for p in st445['project']['active_plans']), st445['project']['active_plans']
arch_rows = [r for r in st445['project']['review_history'] if r['track'] == 'arch']
assert len(arch_rows) == 1 and arch_rows[0]['report_path'] == 'artifacts/arch-report.md', arch_rows
assert arch_rows[0]['dimensions'] == [{'name': 'coupling', 'score': 9.2}] and arch_rows[0]['finding_counts'] == {'block': 0, 'warn': 1}
rev445 = st445.get('state_rev')
assert isinstance(rev445, str) and len(rev445) == 16, st445

p2_reqs2 = [
    {'jsonrpc': '2.0', 'id': 446, 'method': 'tools/call', 'params': {'name': 'app_get_state', 'arguments': {'workspace_path': str(ws_score), 'state_rev': rev445}}},
    {'jsonrpc': '2.0', 'id': 447, 'method': 'tools/call', 'params': {'name': 'app_get_review_report', 'arguments': {'workspace_path': str(ws_score), 'report_path': 'artifacts/arch-report.md'}}},
    {'jsonrpc': '2.0', 'id': 448, 'method': 'tools/call', 'params': {'name': 'app_get_review_report', 'arguments': {'workspace_path': str(ws_score), 'report_path': '../secret.md'}}},
    {'jsonrpc': '2.0', 'id': 449, 'method': 'tools/call', 'params': {'name': 'app_get_review_report', 'arguments': {'workspace_path': str(ws_score), 'report_path': 'artifacts/evil-link.md'}}},
]
proc_p2_2 = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in p2_reqs2) + '\n',
    text=True, capture_output=True, env=env, check=True,
)
p2r2 = {o['id']: o['result'] for o in (json.loads(l) for l in proc_p2_2.stdout.splitlines() if l.strip())}
sc446 = p2r2[446]['structuredContent']
assert sc446.get('unchanged') is True and 'state' not in sc446 and sc446.get('state_rev') == rev445, sc446
sc447 = p2r2[447]['structuredContent']
assert p2r2[447].get('isError') is not True and '# Arch Report' in sc447['content'] and sc447['truncated'] is False, sc447
assert p2r2[448].get('isError') is True and p2r2[449].get('isError') is True, (p2r2[448], p2r2[449])

# Phase 3A: impossible.md archive + rollback rate monitor 
ws_p3 = sandbox / 'secret-client-repo'
(ws_p3 / 'docs' / 'spec').mkdir(parents=True, exist_ok=True)
(ws_p3 / '.maus').mkdir(parents=True, exist_ok=True)
(ws_p3 / '.maus' / 'policy.json').write_text('{"level": "standard", "modules": ["gate", "delivery", "critique:brief", "review", "security:light"]}\n', encoding='utf-8')
(ws_p3 / 'docs' / 'spec' / 'impossible.md').write_text(
    '# Impossible\n\n'
    '## Fix race condition in worker pool\n'
    '- **status**: open\n'
    '- **date**: 2026-12-14\n'
    '- **repro**: pytest tests/pool.py\n'
    '- **blocker**: deadlock after 40 iterations\n\n'
    '## Legacy AST bug\n'
    '- **status**: retested-pass\n'
    '- **date**: 2026-12-10\n',
    encoding='utf-8',
)
(ws_p3 / 'app.py').write_text('x = 1\n', encoding='utf-8')
subprocess.run(['git', '-C', str(ws_p3), 'init', '-q'], check=True)
subprocess.run(['git', '-C', str(ws_p3), 'config', 'user.email', 't@example.com'], check=True)
subprocess.run(['git', '-C', str(ws_p3), 'config', 'user.name', 'Test'], check=True)
subprocess.run(['git', '-C', str(ws_p3), 'add', '-A'], check=True)
subprocess.run(['git', '-C', str(ws_p3), '-c', 'core.hooksPath=/dev/null', 'commit', '-qm', 'feat: initial'], check=True)
(ws_p3 / 'app.py').write_text('x = 2\n', encoding='utf-8')
subprocess.run(['git', '-C', str(ws_p3), 'add', 'app.py'], check=True)
subprocess.run(['git', '-C', str(ws_p3), '-c', 'core.hooksPath=/dev/null', 'commit', '-qm', 'Revert "feat: initial"'], check=True)

p3_reqs1 = [
    {'jsonrpc': '2.0', 'id': 464, 'method': 'tools/call', 'params': {'name': 'app_get_state', 'arguments': {'workspace_path': str(ws_p3)}}},
]
proc_p3_1 = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in p3_reqs1) + '\n',
    text=True, capture_output=True, env=env, check=True,
)
p3r1 = {o['id']: o['result'] for o in (json.loads(l) for l in proc_p3_1.stdout.splitlines() if l.strip())}
st464 = p3r1[464]['structuredContent']['state']
rm464 = st464['project']['rollback_metrics']
assert rm464['total_commits'] == 2 and rm464['revert_count'] == 1 and rm464['rollback_rate'] == 0.5, rm464
imp464 = st464['project']['impossible_tasks']
assert imp464['exists'] is True and imp464['open_count'] == 1 and imp464['resolved_count'] == 1, imp464

# Phase 3B-1 & v0.9 Stage A: prompt_structure_check strict gating, default human-doc ignore, and slim Studio UI
(ws_p3 / '.maus' / 'policy.json').write_text('{"level": "standard", "modules": ["gate", "prompt"]}\n', encoding='utf-8')
(ws_p3 / '.maus' / 'promptignore').write_text('skills/demo/procedures/skip-note.md\n', encoding='utf-8')
(ws_p3 / 'skills' / 'demo' / 'procedures').mkdir(parents=True, exist_ok=True)
(ws_p3 / 'skills' / 'demo' / 'SKILL.md').write_text(
    '# Demo\nSee procedures/a.md.\nThen follow procedures/gone.md.\n'
    'Always run the full database migration before each deploy.\nKeep a dated backup of the customer table every night.\n', encoding='utf-8')
(ws_p3 / 'skills' / 'demo' / 'README.md').write_text('# Demo README\nBack to procedures/a.md.\n', encoding='utf-8')
(ws_p3 / 'skills' / 'demo' / 'procedures' / 'skip-note.md').write_text('# Local doc\nSkip me.\n', encoding='utf-8')
(ws_p3 / 'skills' / 'demo' / 'procedures' / 'a.md').write_text('# A\nRun procedures/b.md.\n', encoding='utf-8')
(ws_p3 / 'skills' / 'demo' / 'procedures' / 'b.md').write_text(
    '# B\nBack to procedures/a.md.\nNever run the full database migration before a deploy.\n'
    'Keep a dated backup of the customer table each night.\n', encoding='utf-8')

ws_plain = sandbox / 'p3_plain_claude'
ws_plain.mkdir(parents=True, exist_ok=True)
(ws_plain / 'CLAUDE.md').write_text('# Repo rules\nUse npm test.\n', encoding='utf-8')
(ws_plain / 'README.md').write_text('# Normal App\n', encoding='utf-8')
(ws_plain / '.maus').mkdir(parents=True, exist_ok=True)
(ws_plain / '.maus' / 'policy.json').write_text('{"level": "standard", "modules": ["gate", "delivery", "critique:brief", "review", "security:light"]}\n', encoding='utf-8')

p3b_reqs = [
    {'jsonrpc': '2.0', 'id': 470, 'method': 'tools/call', 'params': {'name': 'app_get_state', 'arguments': {'workspace_path': str(ws_p3)}}},
    {'jsonrpc': '2.0', 'id': 471, 'method': 'tools/call', 'params': {'name': 'app_run_prompt_audit', 'arguments': {'workspace_path': str(ws_p3)}}},
    {'jsonrpc': '2.0', 'id': 472, 'method': 'tools/call', 'params': {'name': 'app_get_state', 'arguments': {'workspace_path': str(ws_plain)}}},
    {'jsonrpc': '2.0', 'id': 473, 'method': 'tools/call', 'params': {'name': 'app_run_prompt_audit', 'arguments': {'workspace_path': str(ws_plain)}}},
]
proc_p3b = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in p3b_reqs) + '\n',
    text=True, capture_output=True, env=env, check=True,
)
p3br = {o['id']: o['result'] for o in (json.loads(l) for l in proc_p3b.stdout.splitlines() if l.strip())}
p3_proj = p3br[470]['structuredContent']['state']['project']
assert p3_proj['has_prompt_files'] is True and p3_proj['prompt_audit_enabled'] is True, p3_proj
dtools_p3 = {t['id']: t for t in p3br[470]['structuredContent']['state']['design_tools'] if isinstance(t, dict) and 'id' in t}
assert 'motion-dev' in dtools_p3 and dtools_p3['motion-dev']['role'] == 'motion_skill', dtools_p3.keys()
assert len(html_text.encode('utf-8')) <= 650 * 1024, f'studio.html exceeded 650 KiB slim target: {len(html_text.encode("utf-8"))}'
assert all(k in html_text for k in ('board-zoom', 'board-compare', 'compare-grid', 'city-tabs', 'class="beta-banner"', 'pa-copy-md')), 'expected v0.9 Stage A controls missing from studio.html'
assert 'id="s-routing-fold"' not in html_text and 'id="s-dev-fold"' not in html_text, 'retired v0.9 controls still present in studio.html'
assert 'id="m-backup"' in html_text and 'id="top-backup"' in html_text and 'id="m-issue"' in html_text, 'portable profile / issue report UI missing from studio.html'
assert 'id="city-prompt-pane"' not in html_text, 'redundant flat city-prompt-pane still present in studio.html'
assert 'id="m-prompt-audit"' not in html_text and 'id="open-prompt-audit"' not in html_text, 'removed prompt-audit homepage modal still in studio.html'
aud471 = p3br[471]['structuredContent']
assert p3br[471].get('isError') is not True and aud471.get('beta') is True and aud471['audit']['verdict'] == 'tangled', aud471
assert aud471['audit']['ignored_count'] >= 2 and aud471['audit']['promptignore_exists'] is True, aud471['audit']
assert [(m['at'], m['name']) for m in aud471['audit']['missing']] == [('skills/demo/SKILL.md:3', 'procedures/gone.md')], aud471['audit']
for key, lines in (('clashes', (4, 3)), ('repeats', (5, 4))):
    assert [(p['a'], p['b']) for p in aud471['audit'][key]] == [(f'skills/demo/SKILL.md:{lines[0]}', f'skills/demo/procedures/b.md:{lines[1]}')], aud471['audit'][key]
assert [e['path'] for e in aud471['audit']['always_loaded']] == ['skills/demo/SKILL.md'], aud471['audit']
aud_paths = {n['path'] for n in aud471['audit']['nodes']}
assert 'skills/demo/README.md' not in aud_paths and 'skills/demo/procedures/skip-note.md' not in aud_paths, aud_paths
assert len(aud471['audit']['cycles']) == 1 and 'Prompt & Skill Axiomatic Structure Audit (Beta)' in aud471['markdown'], aud471
plain_proj = p3br[472]['structuredContent']['state']['project']
assert plain_proj['has_prompt_files'] is False and plain_proj['prompt_audit_enabled'] is False, plain_proj
assert p3br[473].get('isError') is True, p3br[473]


# Batch 6.6: portable profile export/import (narrowed) and on-demand redacted issue report.
pb_xdg = sandbox / 'mcp-xdg-profile'
(pb_xdg / 'make-a-useful-slop').mkdir(parents=True, exist_ok=True)
(pb_xdg / 'make-a-useful-slop' / 'prefs.json').write_text(json.dumps({
    'report': 'balanced', 'ask': 'brief', 'lang': 'zh', 'preference_learning': 'off',
    'reframe': {'on': True, 'when': 'vague', 'depth': 'why', 'show': 'tail'},
}), encoding='utf-8')
pb_dl = sandbox / 'mcp-profile-downloads'
pb_env = {**os.environ, 'XDG_CONFIG_HOME': str(pb_xdg), 'MAUS_PROFILE_BACKUP_DIR': str(pb_dl)}
pb_ws = sandbox / 'secret-client-repo'
pb_ws.mkdir(parents=True, exist_ok=True)


def pb_run(reqs):
    proc_pb = subprocess.run(
        ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
        input='\n'.join(json.dumps(r) for r in reqs) + '\n',
        text=True, capture_output=True, env=pb_env, check=True,
    )
    return {o['id']: o['result'] for o in (json.loads(l) for l in proc_pb.stdout.splitlines() if l.strip())}


pbr = pb_run([{'jsonrpc': '2.0', 'id': 660, 'method': 'tools/call', 'params': {'name': 'app_export_maus_profile', 'arguments': {'save': True}}}])
exp660 = pbr[660]['structuredContent']
assert pbr[660].get('isError') is not True and exp660['saved_path'].startswith(str(pb_dl)), exp660
bundle660 = json.loads(exp660['bundle_json'])
assert set(bundle660) == {'schema', 'exported_at', 'prefs', 'habits', 'taste_profile', 'personal_packs'}, bundle660.keys()
assert bundle660['prefs']['reframe'] == {'on': True, 'show': 'line'} and 'preference_learning' not in bundle660['prefs'], bundle660['prefs']
assert set(bundle660['habits']) == {'habits'}, bundle660['habits']
bundle660['prefs']['lang'] = 'en'
# Older bundles carried learning candidates, libraries and tools: they import, those parts are ignored.
bundle660['habits']['candidates'] = [{'id': 'x'}]
bundle660['custom_tools'] = [{'id': 'evil', 'name': 'x', 'category': 'other'}]
bj660 = json.dumps(bundle660)
pbr = pb_run([
    {'jsonrpc': '2.0', 'id': 661, 'method': 'tools/call', 'params': {'name': 'app_import_maus_profile', 'arguments': {'bundle_json': bj660, 'dry_run': True}}},
    {'jsonrpc': '2.0', 'id': 662, 'method': 'tools/call', 'params': {'name': 'app_import_maus_profile', 'arguments': {'bundle_json': bj660}}},
    {'jsonrpc': '2.0', 'id': 663, 'method': 'tools/call', 'params': {'name': 'app_import_maus_profile', 'arguments': {'bundle_json': json.dumps({**bundle660, 'prefs': {'api_key': 'x'}})}}},
    {'jsonrpc': '2.0', 'id': 664, 'method': 'tools/call', 'params': {'name': 'app_reveal_profile_backup', 'arguments': {'path': str(sandbox / 'mcp-xdg-profile' / 'make-a-useful-slop' / 'prefs.json')}}},
    {'jsonrpc': '2.0', 'id': 665, 'method': 'tools/call', 'params': {'name': 'app_build_issue_report', 'arguments': {
        'description': f'Gate blocked commit in {pb_ws}/src at {Path.home()}/x token=abcd1234efgh mail me@example.com',
        'category': 'false_positive', 'workspace_path': str(pb_ws)}}},
    {'jsonrpc': '2.0', 'id': 666, 'method': 'tools/call', 'params': {'name': 'app_build_issue_report', 'arguments': {'description': '   '}}},
])
assert pbr[661]['structuredContent']['summary']['prefs_updated'] == ['lang'], pbr[661]
assert pbr[662].get('isError') is not True and pbr[662]['structuredContent']['state']['prefs']['lang'] == 'en', pbr[662]
pb_prefs = json.loads((pb_xdg / 'make-a-useful-slop' / 'prefs.json').read_text(encoding='utf-8'))
assert pb_prefs['lang'] == 'en' and 'preference_learning' not in pb_prefs, pb_prefs
assert not (pb_xdg / 'make-a-useful-slop' / 'custom-tools.json').exists(), 'narrowed bundle must not write custom tools'
assert pbr[663].get('isError') is True, pbr[663]
assert pbr[664].get('isError') is True, pbr[664]
rep665 = pbr[665]['structuredContent']
assert pbr[665].get('isError') is not True, rep665
rep_text = rep665['title'] + rep665['body'] + rep665['url']
for leak in (str(pb_ws), 'secret-client-repo', str(Path.home()), 'abcd1234efgh', 'me@example.com'):
    assert leak not in rep_text, (leak, rep665['body'])
assert '<WORKSPACE>' in rep665['body'] and rep665['url'].startswith('https://github.com/') and rep665['body_in_url'] is True, rep665
assert pbr[666].get('isError') is True, pbr[666]
