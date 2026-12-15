import assert from 'node:assert/strict';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

import { createMcpAdapter } from './adapters/mcp-app.js';
import { createStandaloneAdapter } from './adapters/standalone.js';
import { createKitRegistry, REQUIRED_VIEWS } from './core/kit-contract.js';
import {
  PRESET_MODULES,
  applyDraftModuleChange,
  applyDraftTier,
  buildSealedChangePrompt,
  createBaseDraft,
  isDraftDirty,
  matchingTier,
} from './core/sealed-draft.js';
import { createStudioStore } from './core/store.js';
import {
  canonicalLearningMode,
  collectHabitTagCounts,
  filterHabits,
  isSafeColor,
  isSafeHttpsUrl,
  parseHabitTags,
  parseSpecimenSlides,
  sanitizeDraftCount,
  stripProjectText,
  uniqueSlug,
  validateCustomTool,
  validateDesignLibrary,
  validateHabit,
} from './core/validators.js';

const here = dirname(fileURLToPath(import.meta.url));

function collectJsFiles(dirPath) {
  const out = [];
  for (const name of readdirSync(dirPath)) {
    const full = join(dirPath, name);
    if (statSync(full).isDirectory()) {
      out.push(...collectJsFiles(full));
    } else if (name.endsWith('.js')) {
      out.push(full);
    }
  }
  return out;
}

test('MIT Independence Axiom: strict unidirectional layer boundaries', () => {
  for (const file of collectJsFiles(resolve(here, 'core'))) {
    const src = readFileSync(file, 'utf8');
    assert.ok(!/\b(document|window|navigator)\b/.test(src), `core must not touch DOM globals: ${file}`);
    assert.ok(!/adapters\/|kits\/|@modelcontextprotocol/.test(src), `core must not import adapters/kits: ${file}`);
  }
  for (const file of collectJsFiles(resolve(here, 'adapters'))) {
    const src = readFileSync(file, 'utf8');
    assert.ok(!/\bdocument\./.test(src), `adapters must not render DOM: ${file}`);
    assert.ok(!/kits\/|core\//.test(src), `adapters must not import kits or core: ${file}`);
  }
  for (const file of collectJsFiles(resolve(here, 'kits'))) {
    const src = readFileSync(file, 'utf8');
    assert.ok(!/adapters\/|@modelcontextprotocol/.test(src), `kits must not import adapters or MCP SDK: ${file}`);
  }
});

test('validators enforce colors, URLs, habits, custom tools, and multi-slide specimens', () => {
  assert.equal(isSafeColor('#d9381e'), true);
  assert.equal(isSafeColor('javascript:alert(1)'), false);
  assert.equal(isSafeHttpsUrl('https://penpot.app'), true);
  assert.equal(isSafeHttpsUrl('http://insecure.example'), false);
  assert.equal(sanitizeDraftCount(99), 30);

  assert.equal(validateHabit({ id: 'bad/id', trigger: 'ui', rule: 'x' }) !== '', true);
  assert.equal(validateHabit({ id: 'forbid-key', trigger: 'report', rule: 'x', interruption: 'never' }) !== '', true);
  assert.equal(validateHabit({ id: 'no-slop', trigger: 'ui', rule: 'No glowing cards' }), '');

  assert.equal(validateCustomTool({ id: 'ok-tool', name: 'Valise', category: 'memory', api_key: '123' }) !== '', true);
  assert.equal(validateCustomTool({ id: 'ok-tool', name: 'Valise', category: 'memory', official_url: 'http://x' }) !== '', true);
  assert.equal(validateCustomTool({ id: 'ok-tool', name: 'Valise', category: 'memory', official_url: 'https://example.org', usage_guide: 'Save lessons' }), '');
  assert.equal(validateCustomTool({ id: 'ok-tool', name: 'Valise', category: 'memory', usage_guide: 123 }) !== '', true);

  const multi = parseSpecimenSlides('<style>.x{color:red}</style><section data-slide="workbench"><section class="inner">A</section><p>tail</p></section><section data-slide="mobile">B</section>');
  assert.equal(multi.mode, 'multi');
  assert.ok(multi.slides.workbench && multi.slides.workbench.includes('tail') && multi.slides.mobile && multi.headCss.includes('.x{color:red}'));
  assert.equal(parseSpecimenSlides('<div>Legacy</div>').mode, 'legacy');
});

test('kit contract enforces all 6 views and mount signature', () => {
  assert.deepEqual(REQUIRED_VIEWS, ['welcome', 'styles', 'styleDetail', 'interaction', 'tools', 'project']);
  const reg = createKitRegistry();
  assert.throws(() => reg.registerKit({ id: 'broken' }));
  reg.registerKit({
    id: 'custom-kit',
    name: 'Custom Kit',
    renderView: () => null,
    mount: () => () => {},
  });
  assert.equal(reg.listKits().length, 1);
});

test('store handles routing, 4-slide stepping, optimistic rollback, sealed lock, and >10 note', async () => {
  const adapter = createStandaloneAdapter();
  const initial = await adapter.connect();
  const store = createStudioStore(adapter);
  await store.actions.init(initial);

  assert.equal(store.getState().route, 'welcome');
  store.actions.navigate('styleDetail', 'kinetic-poster');
  assert.equal(store.getState().slideIndex, 0);
  store.actions.stepSlide(1);
  assert.equal(store.getState().slideIndex, 1);
  store.actions.stepSlide(-2);
  assert.equal(store.getState().slideIndex, 3);

  store.actions.setDraftCount(12);
  assert.ok(store.getState().diminishingReturnsNote.includes('12'));

  const badHabit = await store.actions.saveHabits([{ id: 'BAD', trigger: 'report', rule: 'test' }]);
  assert.equal(badHabit.ok, false);

  // Optimistic rollback on adapter error
  const failAdapter = {
    ...adapter,
    savePrefs: async () => {
      throw new Error('disk read-only');
    },
  };
  const failStore = createStudioStore(failAdapter);
  await failStore.actions.init(initial);
  const res = await failStore.actions.savePrefs({ report: 'technical' });
  assert.equal(res.ok, false);
  assert.equal(failStore.getState().data.prefs.report, 'plain');

  // Sealed lock refuses module mutation
  const sealedInit = JSON.parse(JSON.stringify(initial));
  sealedInit.project.sealed = true;
  sealedInit.project.editable = false;
  const sealedStore = createStudioStore(adapter);
  await sealedStore.actions.init(sealedInit);
  const toggleRes = await sealedStore.actions.toggleProjectModule('ui', false);
  assert.equal(toggleRes.ok, false);
  assert.ok(sealedStore.getState().errorMessage.includes('只读'));

  // Form drafts & drawer state survive validation/server errors and export opens bundle drawer
  store.actions.setUiDraft('customToolForm', { name: 'Valise', officialUrl: 'http://bad' });
  store.actions.setDrawerOpen('bundleDrawer', true);
  const badToolRes = await store.actions.saveCustomTools([{ id: 'valise', name: 'Valise', category: 'memory', official_url: 'http://bad' }], { resetForm: true });
  assert.equal(badToolRes.ok, false);
  assert.equal(store.getState().uiDrafts.customToolForm.name, 'Valise');
  assert.equal(store.getState().uiDrafts.customToolForm.officialUrl, 'http://bad');
  assert.equal(store.getState().openDrawers.bundleDrawer, true);

  store.actions.setDrawerOpen('bundleDrawer', false);
  await store.actions.exportPackBundle('kinetic-poster', 'builtin');
  assert.equal(store.getState().openDrawers.bundleDrawer, true);
  assert.ok(store.getState().uiDrafts.bundleImport.includes('kinetic-poster'));
});

test('store handles late host hydration and deliverPrompt fallback chain', async () => {
  const baseAdapter = createStandaloneAdapter();
  const initial = await baseAdapter.connect();

  // 1. Late ontoolresult payload hydrates host_plugins without wiping drafts
  const lateStore = createStudioStore(baseAdapter);
  lateStore.actions.setUiDraft('customToolForm', { name: 'KeepMe' });
  lateStore.actions.applyHostState({
    ...initial,
    host_plugins: [{ id: 'obsidian-prism', name: 'Obsidian Prism', source: 'host-plugin', description: 'Notes', matched_tool_ids: [] }],
  });
  assert.equal(lateStore.getState().data.host_plugins.length, 1);
  assert.equal(lateStore.getState().data.host_plugins[0].id, 'obsidian-prism');
  assert.equal(lateStore.getState().uiDrafts.customToolForm.name, 'KeepMe');

  // 2. deliverPrompt prefers sendMessage -> copyText -> copyFallbackModal (never faking success)
  let sentMsg = '';
  const hostSendStore = createStudioStore({
    ...baseAdapter,
    sendMessage: async (txt) => {
      sentMsg = txt;
      return { ok: true };
    },
    copyText: async () => false,
  });
  const rHost = await hostSendStore.actions.deliverPrompt('hello figma', 'Figma 接入');
  assert.deepEqual(rHost, { ok: true, method: 'host' });
  assert.equal(sentMsg, 'hello figma');
  assert.equal(hostSendStore.getState().copyFallbackModal, null);

  let copied = '';
  const clipStore = createStudioStore({
    ...baseAdapter,
    sendMessage: async () => ({ ok: false, reason: 'unsupported' }),
    copyText: async (txt) => {
      copied = txt;
      return true;
    },
  });
  const rClip = await clipStore.actions.deliverPrompt('clip prompt', '快捷指令');
  assert.deepEqual(rClip, { ok: true, method: 'clipboard' });
  assert.equal(copied, 'clip prompt');
  assert.equal(clipStore.getState().copyFallbackModal, null);

  const modalStore = createStudioStore({
    ...baseAdapter,
    sendMessage: async () => ({ ok: false, reason: 'blocked' }),
    copyText: async () => false,
  });
  const rModal = await modalStore.actions.deliverPrompt('manual copy text', '接入协议');
  assert.deepEqual(rModal, { ok: false, method: 'modal' });
  assert.equal(modalStore.getState().copyFallbackModal.label, '接入协议');
  assert.equal(modalStore.getState().copyFallbackModal.text, 'manual copy text');
  modalStore.actions.closeCopyFallbackModal();
  assert.equal(modalStore.getState().copyFallbackModal, null);

  // 3. openExternalUrl rejects empty, null/undefined, and non-https URLs without crashing or opening modal
  assert.deepEqual(await modalStore.actions.openExternalUrl(''), { ok: false, method: 'invalid' });
  assert.deepEqual(await modalStore.actions.openExternalUrl(null), { ok: false, method: 'invalid' });
  assert.deepEqual(await modalStore.actions.openExternalUrl(undefined), { ok: false, method: 'invalid' });
  assert.deepEqual(await modalStore.actions.openExternalUrl('http://insecure.example'), { ok: false, method: 'invalid' });
  assert.equal(modalStore.getState().copyFallbackModal, null);
  assert.deepEqual(await modalStore.actions.openExternalUrl('https://figma.com'), { ok: false, method: 'modal' });
  assert.equal(modalStore.getState().copyFallbackModal.text, 'https://figma.com');
  modalStore.actions.closeCopyFallbackModal();

  // 4. specimenTheme isolation, route navigation cleanup, openDrawer, and quickRegisterHostPlugin
  modalStore.actions.setPreviewTheme('light');
  modalStore.actions.setSpecimenTheme('dark');
  assert.equal(modalStore.getState().previewTheme, 'light');
  assert.equal(modalStore.getState().specimenTheme, 'dark');

  modalStore.actions.showToast('stale toast');
  modalStore.actions.navigate('styles', '', { openDrawer: 'bundleDrawer' });
  assert.equal(modalStore.getState().toastText, '');
  assert.equal(modalStore.getState().openDrawers.bundleDrawer, true);

  modalStore.actions.editCustomToolIntoForm({ id: 'figma-custom', name: 'Figma Custom', category: 'design' });
  assert.equal(modalStore.getState().openDrawers.customToolDrawer, true);
  assert.equal(modalStore.getState().pendingScrollTarget, 'custom-tool-form');
  modalStore.actions.clearPendingScroll();
  assert.equal(modalStore.getState().pendingScrollTarget, '');

  const regRes = await modalStore.actions.quickRegisterHostPlugin({
    id: 'chrome-devtools-plugin',
    name: 'chrome-devtools-plugin',
    description: 'Chrome DevTools MCP',
  });
  assert.equal(regRes.ok, true);
  const savedTools = modalStore.getState().data.custom_tools.tools;
  assert.ok(savedTools.some((t) => t.id === 'chrome-devtools-plugin' && t.category === 'testing'));

  // 5. Chinese search query matches localized pack names & in-flight deliverPrompt cancels on navigation
  modalStore.actions.setSearchQuery('冷灰蓝');
  assert.ok(modalStore.getState().filteredPacks.some((p) => p.id === 'maus-soft-plane'));
  let resolveSlow;
  const slowStore = createStudioStore({
    ...baseAdapter,
    sendMessage: () => new Promise((r) => { resolveSlow = r; }),
  });
  await slowStore.actions.init(initial);
  const pSlow = slowStore.actions.deliverPrompt('hello', '慢响应');
  slowStore.actions.navigate('project');
  resolveSlow({ ok: false });
  assert.deepEqual(await pSlow, { ok: false, method: 'cancelled' });
  assert.equal(slowStore.getState().copyFallbackModal, null);

  // 6. Duplicate ID builtin vs personal stays distinct across selection, detail, and deletion
  const dupInit = JSON.parse(JSON.stringify(initial));
  const builtinKp = dupInit.packs.find((p) => p.id === 'kinetic-poster');
  dupInit.packs.push({ ...builtinKp, source: 'personal', name: 'Personal Kinetic Poster' });
  const dupStore = createStudioStore(baseAdapter);
  await dupStore.actions.init(dupInit);
  dupStore.actions.toggleDraftPack('builtin:kinetic-poster');
  dupStore.actions.navigate('styleDetail', 'builtin:kinetic-poster');
  assert.equal(dupStore.getState().selectedPack.source, 'builtin');
  dupStore.actions.toggleDraftPack('builtin:kinetic-poster');
  assert.deepEqual(dupStore.getState().draftPackIds, []);
  dupStore.actions.navigate('styleDetail', 'personal:kinetic-poster');
  assert.equal(dupStore.getState().selectedPack.source, 'personal');
  assert.equal(dupStore.getState().selectedPack.name, 'Personal Kinetic Poster');

  // 7. selectProject & removeProject persist and update saved_projects
  const projRes = await dupStore.actions.selectProject('/Users/demo/second-proj');
  assert.equal(projRes.ok, true);
  assert.equal(dupStore.getState().data.active_workspace, '/Users/demo/second-proj');
  assert.ok(dupStore.getState().data.saved_projects.some((p) => p.workspace_path === '/Users/demo/second-proj'));
  const remRes = await dupStore.actions.removeProject('/Users/demo/second-proj');
  assert.equal(remRes.ok, true);
  assert.equal(dupStore.getState().data.saved_projects.some((p) => p.workspace_path === '/Users/demo/second-proj'), false);
  dupStore.actions.setPreviewTheme('dark', true);
  assert.equal(dupStore.getState().previewTheme, 'dark');
  assert.equal(dupStore.getState().data.prefs.studio_theme, 'dark');

  // 8. removeRegistryTool removes matching registry_file without clobbering manual tools
  let removedRf = '';
  const regStore = createStudioStore({
    ...baseAdapter,
    removeRegistryTool: async (rf) => {
      removedRf = rf;
      return { ok: true, state: { ...initial, custom_tools: { schema: 'maus-custom-tools-1', tools: [] } } };
    },
  });
  const regInit = JSON.parse(JSON.stringify(initial));
  regInit.custom_tools = { schema: 'maus-custom-tools-1', tools: [{ id: 'notion', name: 'Notion', category: 'docs', registry_file: 'notion.json' }] };
  await regStore.actions.init(regInit);
  const delRegRes = await regStore.actions.removeRegistryTool('notion.json');
  assert.equal(delRegRes.ok, true);
  assert.equal(removedRf, 'notion.json');
  assert.equal(regStore.getState().data.custom_tools.tools.length, 0);

  // 9. validateDesignLibrary, saveDesignLibraries, custom pack tags -> allDynamicTags, tagFilter/modeFilter, toggleDraftLibrary
  assert.equal(validateDesignLibrary({ id: 'my-fig', name: 'Brand', tool_id: 'figma-mcp', location: 'https://www.figma.com/design/abc', api_key: 'x' }) !== '', true);
  assert.equal(validateDesignLibrary({ id: 'my-fig', name: 'Brand', tool_id: 'figma-mcp', location: 'http://insecure.example' }) !== '', true);
  assert.equal(validateDesignLibrary({ id: 'my-fig', name: 'Brand', tool_id: 'figma-mcp', location: 'https://www.figma.com/design/abc', tags: ['SaaS官网'] }), '');

  const w2Adapter = createStandaloneAdapter();
  const w2Initial = await w2Adapter.connect();
  const w2Store = createStudioStore(w2Adapter);
  await w2Store.actions.init(w2Initial);
  const libSave = await w2Store.actions.saveDesignLibraries([
    { id: 'brand-fig', name: 'Figma Brand Kit', tool_id: 'figma-mcp', location: 'https://www.figma.com/design/xyz', tags: ['电商大促'] },
  ], { resetForm: true });
  assert.equal(libSave.ok, true);
  assert.ok(w2Store.getState().allDynamicTags.some((t) => t.tag === '电商大促' && t.isCustom === true));

  const tagRes = await w2Store.actions.updatePackTags('studio-bento-sample', ['SaaS Landing', '深色硬核']);
  assert.equal(tagRes.ok, true);
  assert.ok(w2Store.getState().allDynamicTags.some((t) => t.tag === 'SaaS Landing'));
  w2Store.actions.setTagFilter('SaaS Landing');
  assert.deepEqual(w2Store.getState().filteredPacks.map((p) => p.id), ['studio-bento-sample']);
  w2Store.actions.setModeFilter('standard');
  assert.equal(w2Store.getState().filteredPacks.length, 0);
  w2Store.actions.resetFilters();
  assert.equal(w2Store.getState().filteredPacks.length, w2Store.getState().data.packs.length);

  w2Store.actions.toggleDraftLibrary('brand-fig');
  assert.deepEqual(w2Store.getState().draftLibraryIds, ['brand-fig']);
  w2Store.actions.clearDraftSelection();
  assert.deepEqual(w2Store.getState().draftLibraryIds, []);
  assert.deepEqual(w2Store.getState().draftPackIds, []);

  // cloneBuiltinToPersonal creates personal copy & selects it
  const cloneRes = await w2Store.actions.cloneBuiltinToPersonal({ id: 'editorial-paper', source: 'builtin' });
  assert.equal(cloneRes.ok, true);
  assert.equal(w2Store.getState().selectedPackKey, 'personal:editorial-paper');
  const clonedDetail = w2Store.getState().packDetails['personal:editorial-paper'];
  assert.ok(clonedDetail?.specimen_html && clonedDetail.specimen_html.includes('data-slide="showcase"'));

  // 10. uniqueSlug terminates cleanly for >=36-char ASCII prefix collisions (3rd/4th library)
  const longName = 'My Super Long Figma Design System Kit Pro Edition';
  const used = [];
  for (let i = 0; i < 5; i += 1) {
    const nextId = uniqueSlug(longName, 'ext-lib', used);
    assert.equal(used.includes(nextId), false);
    assert.ok(nextId.length <= 40);
    used.push(nextId);
  }

  // 11. Wave 3: stripProjectText, secret key rejection in habits, project-scoped habits & global promotion, spokesperson config
  assert.equal(validateHabit({ id: 'sec-habit', trigger: 'code', rule: 'x', api_key: 'bad' }) !== '', true);
  assert.equal(
    stripProjectText('在 /Users/demo/billing-app/src/calc.js 保留两位小数（billing-app专用）', '/Users/demo/billing-app'),
    '在 src/calc.js 保留两位小数（当前项目专用）',
  );
  assert.equal(
    stripProjectText('修改 /var/folders/39/tmp/my-demo-app/calc.py 运行检查', '/private/var/folders/39/tmp/my-demo-app'),
    '修改 calc.py 运行检查',
  );

  const w3Adapter = createStandaloneAdapter();
  const w3Initial = await w3Adapter.connect();
  const w3Store = createStudioStore(w3Adapter);
  await w3Store.actions.init(w3Initial);

  const cfgRes = await w3Store.actions.saveSpokespersonConfig({
    preference_learning: 'enabled',
    memory_provider: { mode: 'external', tool_id: 'valise-memo', tool_name: 'ValiseMemo' },
  });
  assert.equal(cfgRes.ok, true);
  assert.equal(w3Store.getState().data.spokesperson.preference_learning, 'enabled');
  assert.equal(w3Store.getState().data.spokesperson.memory_provider.tool_id, 'valise-memo');

  w3Store.actions.setSpokespersonScope('project');
  assert.equal(w3Store.getState().spokespersonScope, 'project');
  const saveProjRes = await w3Store.actions.saveProjectHabits([
    { id: 'proj-round', trigger: 'code', rule: '在 /workspace/MakeAUsefulSlop/app.js 里保持整数', user_phrase_hint: 'MakeAUsefulSlop 规则', enabled: true, source: 'manual' },
  ]);
  assert.equal(saveProjRes.ok, true);
  assert.equal(w3Store.getState().data.project_habits.habits.length, 1);

  w3Store.actions.startPromoteProjectHabit(w3Store.getState().data.project_habits.habits[0]);
  assert.ok(w3Store.getState().uiDrafts.promoteDraft);
  assert.equal(w3Store.getState().uiDrafts.promoteDraft.rule.includes('/workspace/MakeAUsefulSlop'), false);
  w3Store.actions.setUiDraft('promoteDraft', { removeFromProject: true });
  const promRes = await w3Store.actions.confirmPromoteProjectHabit();
  assert.equal(promRes.ok, true);
  assert.equal(w3Store.getState().data.project_habits.habits.length, 0);
  assert.ok(w3Store.getState().data.habits.habits.some((h) => h.source === 'promoted_from_project'));

  // 12. Wave 3 reviewer fixes: draftCountRaw editing, preserveToast on navigate, stale habitForm cleared on project switch/delete
  w3Store.actions.setUiDraft('draftCountRaw', '');
  assert.equal(w3Store.getState().uiDrafts.draftCountRaw, '');
  w3Store.actions.setDraftCount('12');
  assert.equal(w3Store.getState().draftCount, 12);
  assert.equal(w3Store.getState().uiDrafts.draftCountRaw, '12');

  w3Store.actions.showToast('keep me across nav');
  w3Store.actions.navigate('styles', '', { preserveToast: true });
  assert.equal(w3Store.getState().toastText, 'keep me across nav');

  w3Store.actions.editHabitIntoForm(w3Store.getState().data.habits.habits[0], 'global');
  assert.ok(w3Store.getState().uiDrafts.habitForm.editingId);
  await w3Store.actions.saveHabits([]);
  assert.equal(w3Store.getState().uiDrafts.habitForm.editingId, '');
  w3Store.actions.editHabitIntoForm({ id: 'tmp-h', trigger: 'report', rule: 'r' }, 'project');
  await w3Store.actions.selectProject('/Users/demo/other-proj');
  assert.equal(w3Store.getState().uiDrafts.habitForm.editingId, '');

  // 13. Detail (i) info drawer starts closed and resets on navigation
  w3Store.actions.navigate('styleDetail', 'builtin:editorial-paper');
  assert.equal(w3Store.getState().openDrawers.detailInfoDrawer, false);
  w3Store.actions.toggleDrawer('detailInfoDrawer');
  assert.equal(w3Store.getState().openDrawers.detailInfoDrawer, true);
  w3Store.actions.navigate('styles');
  assert.equal(w3Store.getState().openDrawers.detailInfoDrawer, false);

  // 14. deliverPrompt quick-mode prefers launchQuickChat -> sendMessage(new) -> sendMessage(current) -> clipboard
  const flags = { quick: true, sendNew: true, sendCurrent: true };
  const baseQuick = createStandaloneAdapter();
  const quickAdapter = {
    ...baseQuick,
    isStandalone: false,
    getCapabilities: () => ({ message: true, openLinks: true }),
    async connect() {
      return { ...w3Initial, quick_chat_backend: 'conversation_service' };
    },
    async launchQuickChat() {
      if (flags.quick) return { ok: true, conversation_id: 'conv-quick-1' };
      return { ok: false, available: false };
    },
    async sendMessage(_text, opts) {
      if (opts?.target === 'new' && flags.sendNew) return { ok: true, target: 'new', conversationId: 'conv-new-2' };
      if (opts?.target === 'current' && flags.sendCurrent) return { ok: true, target: 'current' };
      return { ok: false, reason: 'unavailable' };
    },
    async copyText() {
      return true;
    },
  };
  const qStore = createStudioStore(quickAdapter);
  await qStore.actions.init({ ...w3Initial, quick_chat_backend: 'conversation_service' });
  const r1 = await qStore.actions.deliverPrompt('/maus-new-style a', '收录风格', { mode: 'quick', title: 'Test Quick' });
  assert.equal(r1.method, 'quick-conversation');
  flags.quick = false;
  const r2 = await qStore.actions.deliverPrompt('/maus-new-style b', '收录风格', { mode: 'quick' });
  assert.equal(r2.method, 'host-new');
  flags.sendNew = false;
  const r3 = await qStore.actions.deliverPrompt('/maus-new-style c', '收录风格', { mode: 'quick' });
  assert.equal(r3.method, 'host');
  flags.sendCurrent = false;
  const r4 = await qStore.actions.deliverPrompt('/maus-new-style d', '收录风格', { mode: 'quick' });
  assert.equal(r4.method, 'clipboard');

  // 15. hostCapabilities tracking, recentQuickChats recording, bindLiveSession & updateProject (rename/note/pin)
  assert.equal(qStore.getState().hostCapabilities.message, true);
  assert.equal(qStore.getState().recentQuickChats.length, 2);
  assert.equal(qStore.getState().recentQuickChats[0].method, 'host-new');
  assert.equal(qStore.getState().recentQuickChats[1].method, 'quick-conversation');

  const bindRes = await qStore.actions.bindLiveSession();
  assert.equal(bindRes.ok, true);
  assert.equal(qStore.getState().data.live_session.is_registered, true);
  assert.equal(qStore.getState().data.project.workspace_path, '/workspace/demo-next-app');

  const updRes = await qStore.actions.updateProject({
    workspace_path: '/workspace/MakeAUsefulSlop',
    name: 'MAUS 主仓',
    note: '核心技能与门禁',
    pinned: true,
  });
  assert.equal(updRes.ok, true);
  const pinnedFirst = qStore.getState().data.saved_projects[0];
  assert.equal(pinnedFirst.workspace_path, '/workspace/MakeAUsefulSlop');
  assert.equal(pinnedFirst.name, 'MAUS 主仓');
  assert.equal(pinnedFirst.pinned, true);

  // 16. renamePersonalPack, setAutoFollow, and silent syncStudioState
  const renameRes = await qStore.actions.renamePersonalPack('studio-bento-sample', 'Silv Glass Reproducted');
  assert.equal(renameRes.ok, true);
  assert.equal(
    qStore.getState().data.packs.find((p) => p.id === 'studio-bento-sample' && p.source === 'personal')?.name,
    'Silv Glass Reproducted',
  );
  const emptyRenameRes = await qStore.actions.renamePersonalPack('studio-bento-sample', '   ');
  assert.equal(emptyRenameRes.ok, false);

  const afRes = await qStore.actions.setAutoFollow(true);
  assert.equal(afRes.ok, true);
  assert.equal(qStore.getState().data.auto_follow_session, true);

  let syncRequestedWs = 'unset';
  const silentAdapter = {
    ...createStandaloneAdapter(),
    async getState(ws) {
      syncRequestedWs = ws;
      return {
        ok: true,
        state: {
          ...w3Initial,
          auto_follow_session: true,
          auto_followed: true,
          project: { ...w3Initial.project, loaded: true, workspace_path: '/workspace/auto-followed-app' },
        },
      };
    },
  };
  const silentStore = createStudioStore(silentAdapter);
  await silentStore.actions.init(w3Initial);
  silentStore.actions.setUiDraft('customToolForm', { name: 'DraftKept' });
  const sRes = await silentStore.actions.syncStudioState({ silent: true });
  assert.equal(sRes.ok, true);
  assert.equal(syncRequestedWs, '');
  assert.equal(silentStore.getState().data.project.workspace_path, '/workspace/auto-followed-app');
  assert.equal(silentStore.getState().uiDrafts.customToolForm.name, 'DraftKept');

  // 17. extraction_mode persists through saveTasteProfile
  const extModeRes = await silentStore.actions.saveTasteProfile({
    default_mode: 'creative',
    whitespace_pref: 'balanced',
    studio_skin: 'editorial',
    extraction_mode: 'maus_light',
  });
  assert.equal(extModeRes.ok, true);
  assert.equal(silentStore.getState().data.taste_profile.extraction_mode, 'maus_light');

  // 18. Background polling skips no-op emits, switches cleanly on focused_conversation change, and forwards expectedConversationId
  let pollStep = 0;
  let capturedToggleCall = null;
  let capturedHabitsCall = null;
  let capturedPromoteCall = null;
  const pollStateA = {
    ...w3Initial,
    focused_conversation: {
      conversation_id: 'conv-focus-1',
      title: 'Alpha Discussion',
      workspace_path: '/workspace/alpha',
      has_project: true,
      in_index: true,
      source: 'host_meta',
    },
    live_session: {
      workspace_path: '/workspace/alpha',
      name: 'alpha',
      title: 'Alpha Discussion',
      conversation_id: 'conv-focus-1',
      source: 'host_meta',
    },
    auto_follow_session: true,
    auto_followed: true,
    project: {
      ...w3Initial.project,
      loaded: true,
      workspace_path: '/workspace/alpha',
      preset: 'medium',
      editable: true,
      sealed: false,
      modules: ['review'],
    },
  };
  const pollAdapter = {
    ...createStandaloneAdapter(),
    async getState() {
      pollStep += 1;
      if (pollStep === 1) {
        return { ok: true, state: JSON.parse(JSON.stringify(pollStateA)) };
      }
      return {
        ok: true,
        state: {
          ...JSON.parse(JSON.stringify(pollStateA)),
          focused_conversation: {
            conversation_id: 'conv-focus-scratch',
            title: 'No-Project Quick Chat',
            workspace_path: '',
            has_project: false,
            in_index: true,
            source: 'host_meta',
          },
          live_session: {},
          project: { ...w3Initial.project, loaded: false, workspace_path: '', package_label: '未加载项目' },
        },
      };
    },
    async toggleProjectModule(ws, mod, enabled, expectedConvId) {
      capturedToggleCall = { ws, mod, enabled, expectedConvId };
      return { ok: true, state: pollStateA };
    },
    async saveProjectHabits(ws, habits, expectedConvId) {
      capturedHabitsCall = { ws, habits, expectedConvId };
      return { ok: true, state: pollStateA };
    },
    async promoteProjectHabit(payload) {
      capturedPromoteCall = payload;
      return { ok: true, promoted_id: 'h-global', state: pollStateA };
    },
  };
  const pollStore = createStudioStore(pollAdapter);
  await pollStore.actions.init(pollStateA);
  pollStore.actions.setUiDraft('customToolForm', { name: 'KeepDraftAcrossPoll' });
  let pollEmits = 0;
  const unsubPoll = pollStore.actions.subscribe(() => {
    pollEmits += 1;
  });

  // 18a: identical state returned on background poll -> no emit!
  const samePollRes = await pollStore.actions.syncStudioState({ silent: true, background: true });
  assert.equal(samePollRes.ok, true);
  assert.equal(samePollRes.unchanged, true);
  assert.equal(pollEmits, 0);

  // 18b: project-scoped mutations while conv-focus-1 is active forward expected_conversation_id
  await pollStore.actions.toggleProjectModule('ui', true);
  assert.deepEqual(capturedToggleCall, { ws: '/workspace/alpha', mod: 'ui', enabled: true, expectedConvId: 'conv-focus-1' });
  await pollStore.actions.saveProjectHabits([{ id: 'h-alpha', trigger: 'ui', rule: 'Compact toolbar' }]);
  assert.equal(capturedHabitsCall.expectedConvId, 'conv-focus-1');
  pollStore.actions.setUiDraft('promoteDraft', { habitId: 'h-alpha', rule: 'Compact toolbar global', hint: '', removeFromProject: false });
  await pollStore.actions.confirmPromoteProjectHabit();
  assert.equal(capturedPromoteCall.expected_conversation_id, 'conv-focus-1');

  // 18c: switching to scratch conversation updates state & clears workspacePath without wiping draft
  const switchPollRes = await pollStore.actions.syncStudioState({ silent: true, background: true });
  assert.equal(switchPollRes.ok, true);
  assert.equal(pollStore.getState().data.project.workspace_path, '');
  assert.equal(pollStore.getState().data.focused_conversation.conversation_id, 'conv-focus-scratch');
  assert.equal(pollStore.getState().uiDrafts.workspacePath, '');
  assert.equal(pollStore.getState().uiDrafts.customToolForm.name, 'KeepDraftAcrossPoll');
  unsubPoll();

  // 19. companion_skill_mode persists through saveTasteProfile
  const compRes = await silentStore.actions.saveTasteProfile({ companion_skill_mode: 'collaborate' });
  assert.equal(compRes.ok, true);
  assert.equal(silentStore.getState().data.taste_profile.companion_skill_mode, 'collaborate');

  // 20. studio_skin defaults to atelier, syncs from state, and persists valid skins
  let savedSkinPayload = null;
  const skinAdapter = {
    ...createStandaloneAdapter(),
    async saveTasteProfile(payload) {
      savedSkinPayload = payload;
      return {
        ok: true,
        state: {
          ...w3Initial,
          taste_profile: { ...w3Initial.taste_profile, studio_skin: payload.studio_skin },
        },
      };
    },
  };
  const skinStore = createStudioStore(skinAdapter);
  assert.equal(skinStore.getState().activeSkin, 'mineral');
  await skinStore.actions.init({
    ...w3Initial,
    taste_profile: { ...w3Initial.taste_profile, studio_skin: 'workbench' },
  });
  assert.equal(skinStore.getState().activeSkin, 'workbench');
  skinStore.actions.setSkin('kinetic');
  await new Promise((r) => setTimeout(r, 10));
  assert.equal(skinStore.getState().activeSkin, 'kinetic');
  assert.equal(savedSkinPayload?.studio_skin, 'kinetic');
  skinStore.actions.setSkin('nonexistent-skin');
  assert.equal(skinStore.getState().activeSkin, 'kinetic');

  // 21. setSkin resists stale in-flight 3s polls and backend persistence rejections
  let resolveSlowPoll = null;
  const raceAdapter = {
    ...createStandaloneAdapter(),
    async getState() {
      if (!resolveSlowPoll) {
        return new Promise((resolve) => {
          resolveSlowPoll = () => resolve({
            ok: true,
            state: {
              ...w3Initial,
              taste_profile: { ...w3Initial.taste_profile, studio_skin: 'mineral' },
            },
          });
        });
      }
      return {
        ok: true,
        state: {
          ...w3Initial,
          taste_profile: { ...w3Initial.taste_profile, studio_skin: 'mineral' },
        },
      };
    },
    async saveTasteProfile() {
      throw new Error('old MCP server rejected kinetic');
    },
  };
  const raceStore = createStudioStore(raceAdapter);
  await raceStore.actions.init({
    ...w3Initial,
    taste_profile: { ...w3Initial.taste_profile, studio_skin: 'mineral' },
  });
  const pendingPoll = raceStore.actions.syncStudioState({ silent: true, background: true });
  raceStore.actions.setSkin('kinetic');
  assert.equal(raceStore.getState().activeSkin, 'kinetic');
  resolveSlowPoll();
  const pollOutcome = await pendingPoll;
  assert.equal(pollOutcome.stale, true);
  await new Promise((r) => setTimeout(r, 10));
  assert.equal(raceStore.getState().activeSkin, 'kinetic');
  assert.ok(raceStore.getState().toastText.includes('皮肤已在当前窗口切换'));
  // Even a subsequent background poll returning old studio_skin:'mineral' will not revert localSkinOverride
  await raceStore.actions.syncStudioState({ silent: true, background: true });
  assert.equal(raceStore.getState().activeSkin, 'kinetic');

  // 22. Wave 4 Step 2: 4 learning modes, tagged habits, candidate resolve, & portable profile export/import
  assert.equal(canonicalLearningMode('enabled'), 'ask');
  assert.equal(canonicalLearningMode('declined'), 'off');
  assert.equal(canonicalLearningMode('silent_promote'), 'silent_promote');
  assert.deepEqual(parseHabitTags('docs, Frontend, docs'), { tags: ['docs', 'frontend'], error: '' });
  assert.notEqual(validateHabit({ id: 'bad-tag', trigger: 'code', rule: 'x', tags: ['BAD TAG!'] }), '');
  assert.notEqual(validateHabit({ id: 'bad-scale', trigger: 'code', rule: 'x', scale: 'huge' }), '');

  const pAdapter = createStandaloneAdapter();
  const pInitial = await pAdapter.connect();
  const pStore = createStudioStore(pAdapter);
  await pStore.actions.init(pInitial);
  const modeRes = await pStore.actions.saveSpokespersonConfig({ preference_learning: 'silent_promote' });
  assert.equal(modeRes.ok, true);
  assert.equal(pStore.getState().data.spokesperson.learning_mode, 'silent_promote');

  const candCountBefore = pStore.getState().data.spokesperson.candidates.length;
  assert.ok(candCountBefore >= 1);
  const acceptRes = await pStore.actions.resolveHabitCandidate('accept', 'concise-readme', { scope: 'global' });
  assert.equal(acceptRes.ok, true);
  assert.equal(pStore.getState().data.spokesperson.candidates.length, candCountBefore - 1);
  assert.ok(pStore.getState().data.habits.habits.some((h) => h.id === 'concise-readme'));

  const expRes = await pStore.actions.exportMausProfile();
  assert.equal(expRes.ok, true);
  assert.ok(expRes.bundle_json.includes('maus-profile-bundle-1'));
  const impPreview = await pStore.actions.importMausProfile(expRes.bundle_json, 'merge', true);
  assert.equal(impPreview.ok, true);
  assert.equal(impPreview.summary.dry_run, true);

  assert.equal(pStore.getState().openDrawers.profileModal, false);
  pStore.actions.setProfileModalOpen(true);
  assert.equal(pStore.getState().openDrawers.profileModal, true);
  pStore.actions.setProfileModalOpen(false);
  assert.equal(pStore.getState().openDrawers.profileModal, false);

  // 23. Habit scaling: filterHabits, collectHabitTagCounts, store filter/pagination & candidatesExpanded
  const bulkHabits = Array.from({ length: 20 }, (_, idx) => ({
    id: `h-${idx + 1}`,
    trigger: idx % 2 === 0 ? 'ui' : 'report',
    enabled: idx % 3 !== 0,
    tags: idx < 5 ? ['frontend', 'docs'] : ['cli'],
    rule: idx === 11 ? 'Keep error copy concrete and jargon-free' : `Rule item #${idx + 1}`,
    user_phrase_hint: idx === 11 ? 'when form fails' : '',
  }));
  assert.equal(filterHabits(bulkHabits, { status: 'enabled' }).length, 13);
  assert.equal(filterHabits(bulkHabits, { status: 'disabled' }).length, 7);
  assert.equal(filterHabits(bulkHabits, { trigger: 'ui' }).length, 10);
  assert.equal(filterHabits(bulkHabits, { tag: 'DOCS' }).length, 5);
  assert.equal(filterHabits(bulkHabits, { query: 'jargon-free', trigger: 'report', status: 'enabled', tag: 'cli' }).length, 1);

  const tagSummary = collectHabitTagCounts(bulkHabits);
  assert.equal(tagSummary[0].tag, 'cli');
  assert.equal(tagSummary[0].count, 15);
  assert.equal(tagSummary[1].tag, 'docs');
  assert.equal(tagSummary[2].tag, 'frontend');

  pStore.actions.setHabitFilter({ page: 2 });
  assert.equal(pStore.getState().habitFilters.page, 2);
  pStore.actions.setHabitFilter({ query: 'docs' });
  assert.equal(pStore.getState().habitFilters.page, 1);
  assert.equal(pStore.getState().habitFilters.query, 'docs');

  pStore.actions.setHabitFilter({ tag: 'frontend', page: 3 });
  pStore.actions.setSpokespersonScope('project');
  assert.equal(pStore.getState().habitFilters.tag, '');
  assert.equal(pStore.getState().habitFilters.page, 1);

  pStore.actions.resetHabitFilters();
  assert.deepEqual(pStore.getState().habitFilters, { query: '', trigger: 'all', status: 'all', tag: '', page: 1 });

  assert.equal(pStore.getState().openDrawers.candidatesExpanded, false);
  pStore.actions.toggleDrawer('candidatesExpanded');
  assert.equal(pStore.getState().openDrawers.candidatesExpanded, true);

  assert.equal(pStore.getState().openDrawers.habitsModal, false);
  pStore.actions.setHabitsModalOpen(true, { tag: 'Frontend', openForm: true });
  assert.equal(pStore.getState().openDrawers.habitsModal, true);
  assert.equal(pStore.getState().openDrawers.habitFormOpen, true);
  assert.equal(pStore.getState().habitFilters.tag, 'frontend');

  await pStore.actions.saveHabits([
    ...pStore.getState().data.habits.habits,
    { id: 'modal-added-habit', trigger: 'ui', scale: 'any', tags: ['frontend'], rule: 'Keep modals centered', user_phrase_hint: '', action: 'auto_precheck_rework', enabled: true, source: 'manual' },
  ], { resetForm: true });
  assert.equal(pStore.getState().openDrawers.habitFormOpen, false);

  const addedHabit = pStore.getState().data.habits.habits.find((h) => h.id === 'modal-added-habit');
  assert.ok(addedHabit);
  pStore.actions.setHabitsModalOpen(false);
  assert.equal(pStore.getState().openDrawers.habitsModal, false);

  pStore.actions.editHabitIntoForm(addedHabit, 'global');
  assert.equal(pStore.getState().openDrawers.habitsModal, true);
  assert.equal(pStore.getState().openDrawers.habitFormOpen, true);
  assert.equal(pStore.getState().uiDrafts.habitForm.editingId, 'modal-added-habit');
});

import { blocks, citySVG, layoutDistricts } from './kits/workshop/city.js';

test('city renders real paths safely and keeps a deterministic layout for one to seven districts', () => {
  const files = [{ module: 'A', path: 'src/<b>"|.js', lines: 52 }];
  const s = { districts: [], edges: [], cycles: [] };
  for (const name of 'ABCDEFG') {
    s.districts.push({ name, count: name === 'A' ? 1 : 0, preview: name === 'A' ? [52] : [] });
    const map = citySVG(s, files);
    assert.deepEqual(map.targets, files);
    assert.equal(map.html, citySVG(s, files).html);
    assert.match(map.html, /src\/&lt;b&gt;&quot;\|.js/);
    assert.doesNotMatch(map.html, /NaN|undefined|<b>/);
    assert.doesNotMatch(citySVG(s, [], { mini: true }).html, /data-filename/);
  }
  s.cycles = [['A', 'G']];
  assert.deepEqual(layoutDistricts(s).slice(-2).map(d => d.name).sort(), ['A', 'G']);
});

test('large districts bound the number of blocks and retain all files when drilling in', () => {
  const files = Array.from({ length: 1001 }, (_, i) => ({ module: 'm', path: 'src/' + (i % 40) + '/' + i + '.ts', lines: i }));
  const groups = blocks(files);
  assert.equal(groups.length, 16);
  assert.equal(new Set(groups.flatMap(g => g.files)).size, files.length);
  const s = { districts: [{ name: 'm', count: files.length, preview: [1000] }], edges: [], cycles: [] };
  assert.deepEqual(citySVG(s, files, { focus: 0, page: 27 }).targets.map(f => f.lines).sort(), files.slice(972).map(f => f.lines).sort());
});

import { incompleteReasons, promptAuditToCity } from './kits/workshop/city-page.js';

test('city explains coverage and import blockers separately and escapes project paths', () => {
  const coverage = { source_files: 120, shared: 4, unmapped: 80, unmapped_limit: 0.3, unmapped_ratio: 0.69,
    top_unmapped_dirs: [{ path: '<demo>/', count: 70 }] };
  const report = incompleteReasons({ coverage, unresolved: 2, examples: [{ file: 'a.js', line: 7, import: '<lib>' }] });
  for (const value of ['80 / 116', '69%', '30%', '&lt;demo&gt;/', '70 个', '2 处', 'a.js:7', '&lt;lib&gt;', '.maus/mitignore', '02-arch.md'])
    assert.ok(report.includes(value), value);
  assert.doesNotMatch(incompleteReasons({ unresolved: 1 }), /超过/);
  assert.doesNotMatch(incompleteReasons({ coverage }), /引用未解析/);
});

test('sealed-draft supports tier preview, custom module rules, and specific prompt generation', () => {
  const heavyProj = {
    preset: 'heavy',
    display_tier: 'heavy',
    modules: [...PRESET_MODULES.heavy],
    manual: [],
  };
  const base = createBaseDraft(heavyProj);
  assert.equal(isDraftDirty(heavyProj, base), false);

  const previewMedium = applyDraftTier(base, 'medium');
  assert.equal(previewMedium.tier, 'medium');
  assert.deepEqual(previewMedium.modules, PRESET_MODULES.medium);
  assert.equal(isDraftDirty(heavyProj, previewMedium), true);

  const previewLight = applyDraftTier(previewMedium, 'light');
  assert.equal(previewLight.tier, 'light');
  assert.deepEqual(previewLight.modules, []);
  const lightPrompt = buildSealedChangePrompt({
    workspacePath: '/repo/demo',
    shortcutPrefix: 'maus',
    currentTier: 'heavy',
    baseModules: heavyProj.modules,
    baseManual: [],
    draft: previewLight,
    sealMissing: false,
  });
  assert.match(lightPrompt, /\/maus-onboarding/);
  assert.match(lightPrompt, /preset=light/);
  assert.match(lightPrompt, /轻量档/);
  assert.match(lightPrompt, /已封存/);

  const backToHeavy = applyDraftTier(previewLight, 'heavy');
  assert.equal(isDraftDirty(heavyProj, backToHeavy), false);

  // Customizing from heavy: disable review -> security:full downgrades to security:light; toggle ui manual.
  const noReview = applyDraftModuleChange(base, 'review', false);
  assert.ok(noReview.modules.includes('security:light') && !noReview.modules.includes('security:full'));
  assert.ok(noReview.notes.length >= 1);
  const withUiManual = applyDraftModuleChange(noReview, 'ui', true, 'manual');
  assert.equal(matchingTier(withUiManual.modules, withUiManual.manual), 'custom');

  const customPrompt = buildSealedChangePrompt({
    workspacePath: '/repo/demo',
    shortcutPrefix: 'maus-o',
    currentTier: 'heavy',
    baseModules: heavyProj.modules,
    baseManual: [],
    draft: withUiManual,
    sealMissing: true,
    moduleNames: { review: '独立评审把关', security: '敏感密钥拦截', ui: '前端设计与视觉检查' },
  });
  assert.match(customPrompt, /\/maus-o-onboarding/);
  assert.match(customPrompt, /preset=custom/);
  assert.match(customPrompt, /manual=ui/);
  assert.match(customPrompt, /新增开启：前端设计与视觉检查 \(ui\) \[仅手动\]/);
  assert.match(customPrompt, /关闭移除：独立评审把关 \(review\)/);
  assert.match(customPrompt, /强度调整：敏感密钥拦截 \(security:full -> security:light\)/);
  assert.match(customPrompt, /封条缺失/);
  assert.match(customPrompt, /maus-gate reseal/);
});

test('store handles Phase 3A debug issue generation and clearing', async () => {
  const adapter = createStandaloneAdapter();
  const initial = await adapter.connect();
  const st = createStudioStore({
    ...adapter,
    buildDebugIssue: async (id, ws) => ({
      ok: true,
      entry_id: id,
      title: `[MAUS Debug][perf] demo (${id})`,
      body: `ws=${ws ? '<WORKSPACE>' : ''}`,
      url: 'https://github.com/NazukiMio/make-a-useful-slop/issues/new?title=demo',
    }),
    clearDebugEvents: async () => ({
      ok: true,
      state: { ...initial, debug_log: { enabled: true, open_count: 0, entries: [] } },
    }),
  });
  await st.actions.init({
    ...initial,
    debug_log: {
      enabled: true,
      open_count: 1,
      entries: [{ id: 'dbg-1', category: 'perf', tool_or_hook: 'mcp', summary: 'lag', evidence: '2s' }],
    },
  });
  assert.equal(st.getState().data.debug_log.open_count, 1);
  const iss = await st.actions.buildDebugIssue('dbg-1');
  assert.equal(iss.ok, true);
  assert.ok(iss.url.startsWith('https://github.com/NazukiMio/make-a-useful-slop/issues/new'));
  const clr = await st.actions.clearDebugEvents('dbg-1');
  assert.equal(clr.ok, true);
  assert.equal(st.getState().data.debug_log.open_count, 0);
});

test('store handles Phase 3B-1 runPromptAudit action and prompt_audit_enabled flag', async () => {
  const adapter = createStandaloneAdapter();
  const initial = await adapter.connect();
  const st = createStudioStore(adapter);
  await st.actions.init({ ...initial, project: { ...initial.project, prompt_audit_enabled: true } });
  assert.equal(st.getState().data.project.prompt_audit_enabled, true);
  const res = await st.actions.runPromptAudit();
  assert.equal(res.ok, true);
  assert.equal(res.audit.verdict, 'ordered');
  assert.equal(res.audit.score, 9.5);
  assert.match(res.markdown, /Prompt & Skill Axiomatic Structure Audit/);
});

test('lightweight JSON-RPC 2.0 MCP adapter handles handshake, notifications, tool calls, and ui/message', async () => {
  const listeners = new Map();
  const posted = [];
  const fakeParent = {
    postMessage(msg) {
      posted.push(msg);
      queueMicrotask(() => {
        const dispatch = (payload) => {
          for (const fn of listeners.get('message') || []) {
            fn({ source: fakeParent, data: payload });
          }
        };
        if (msg.method === 'ui/initialize') {
          dispatch({
            jsonrpc: '2.0',
            id: msg.id,
            result: {
              protocolVersion: '2026-01-26',
              hostInfo: { name: 'mock-host', version: '1' },
              hostCapabilities: { serverTools: {}, message: {}, openLinks: {} },
              hostContext: { theme: 'dark', targetChannels: [{ id: 'c1', label: 'Codex' }] },
            },
          });
          dispatch({
            jsonrpc: '2.0',
            method: 'ui/notifications/tool-result',
            params: { structuredContent: { version: '0.8.0-beta', host: { name: 'mock', message_meta_key: 'mock_meta' } } },
          });
        } else if (msg.method === 'tools/call') {
          dispatch({
            jsonrpc: '2.0',
            id: msg.id,
            result: { structuredContent: { state: { active_workspace: '/tmp/ws' } } },
          });
        } else if (msg.method === 'ui/message') {
          dispatch({
            jsonrpc: '2.0',
            id: msg.id,
            result: { _meta: { mock_meta: { conversationId: 'conv-42' } } },
          });
        }
      });
    },
  };
  const fakeWin = {
    parent: fakeParent,
    innerWidth: 800,
    addEventListener(ev, fn) {
      if (!listeners.has(ev)) listeners.set(ev, []);
      listeners.get(ev).push(fn);
    },
    removeEventListener(ev, fn) {
      listeners.set(ev, (listeners.get(ev) || []).filter((f) => f !== fn));
    },
  };
  let seenTheme = '';
  let seenChannels = null;
  const mcp = createMcpAdapter({
    hostWindow: fakeWin,
    onHostTheme: (t) => { seenTheme = t; },
    onTargetChannels: (c) => { seenChannels = c; },
  });
  try {
    const initSc = await mcp.connect();
    assert.equal(seenTheme, 'dark');
    assert.equal(seenChannels?.[0]?.id, 'c1');
    assert.equal(initSc?.version, '0.8.0-beta');
    assert.equal(posted.some((m) => m.method === 'ui/notifications/initialized'), true);
    const st = await mcp.getState('/tmp/ws');
    assert.equal(st.state.active_workspace, '/tmp/ws');
    const msgRes = await mcp.sendMessage('hello', { target: 'new', targetChannelId: 'c1' });
    assert.equal(msgRes.ok, true);
    assert.equal(msgRes.conversationId, 'conv-42');
  } finally {
    mcp.dispose();
  }
});

test('store handles v0.9 Stage B probeHarnesses and saveTaskRouting actions', async () => {
  const adapter = createStandaloneAdapter();
  const initial = await adapter.connect();
  const st = createStudioStore(adapter);
  await st.actions.init(initial);
  const probe = await st.actions.probeHarnesses(true);
  assert.equal(probe.ok, true);
  assert.equal(probe.suggested.slots.backend.harness, 'codex');
  const saved = await st.actions.saveTaskRouting({ enabled: true, slots: probe.suggested.slots });
  assert.equal(saved.ok, true);
  assert.equal(st.getState().data.task_routing.config.enabled, true);
  assert.equal(st.getState().data.task_routing.config.slots.frontend.harness, 'claude');
});

test('promptAuditToCity maps prompt topology onto MIT isometric city safely', () => {
  const converted = promptAuditToCity({
    verdict: 'tangled',
    score: 5.5,
    file_count: 4,
    edge_count: 4,
    total_tokens: 2400,
    max_effective_tokens: 2000,
    ignored_count: 2,
    promptignore_exists: true,
    cycles: [['skills/demo/SKILL.md', 'skills/demo/procedures/a.md']],
    orphans: ['skills/demo/prompts/extra.md'],
    fanout_overload: [{ path: 'skills/demo/SKILL.md', out_degree: 22, limit: 20 }],
    edges: [
      { from: 'skills/demo/SKILL.md', to: 'skills/demo/procedures/a.md' },
      { from: 'skills/demo/procedures/a.md', to: 'skills/demo/SKILL.md' },
      { from: 'skills/demo/procedures/a.md', to: 'skills/demo/agents/rev.md' },
    ],
    nodes: [
      { path: 'skills/demo/SKILL.md', kind: 'entry', tokens: 900, effective_tokens: 2000, in_degree: 1, out_degree: 2 },
      { path: 'skills/demo/procedures/a.md', kind: 'procedure', tokens: 700, effective_tokens: 1800, in_degree: 1, out_degree: 2 },
      { path: 'skills/demo/agents/rev.md', kind: 'agent', tokens: 500, effective_tokens: 500, in_degree: 1, out_degree: 0 },
      { path: 'skills/demo/prompts/extra.md', kind: 'prompt', tokens: 300, effective_tokens: 300, in_degree: 0, out_degree: 0 },
    ],
  }, '# Report', '2026-12-15T20:00:00Z');

  assert.equal(converted.summary.domain, 'prompt');
  assert.equal(converted.summary.unit, 'tokens');
  assert.ok(converted.summary.districts.length <= 7 && converted.summary.districts.length === 4);
  assert.ok(converted.summary.edges.some((e) => e.cycle && e.from === '入口引导' && e.to === '流程规程'));
  assert.equal(converted.files.find((f) => f.path.endsWith('SKILL.md'))?.hot, true);
  assert.equal(converted.files.find((f) => f.path.endsWith('extra.md'))?.hot, false);

  const rendered = citySVG(converted.summary, converted.files);
  assert.ok(rendered.html.includes('T=900'), 'expected token tooltip in citySVG output');
  assert.ok(rendered.html.includes('city-link'), 'expected dependency arc in citySVG output');
});
