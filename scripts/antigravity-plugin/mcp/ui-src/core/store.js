import {
  isSafeHttpsUrl,
  sanitizeDraftCount,
  slugifyInput,
  validateCustomTool,
  validateHabit,
} from './validators.js';
import { REQUIRED_VIEWS } from './kit-contract.js';

const PACK_ZH_SEARCH = {
  'editorial-paper': '刊物账本风 报纸 纸张 记账 阅读 温暖',
  'utilitarian-grid': '高效工作台风 表格 紧凑 工具 后台 效率',
  'warm-studio': '工作室留白风 温和 留白 卡片 清爽',
  'kinetic-poster': '纸墨海报风 海报 粗野 印刷 黑线 朱红 青柠 醒目',
};

export const CATEGORY_LABELS = Object.freeze({
  all: '全部',
  workbench: '工作台 / 配置',
  ledger: '账本 / 工具',
  reading: '阅读 / 文档',
  landing: '展示 / 发布',
  portfolio: '作品集',
  experimental: '实验性',
});

export function createStudioStore(adapter) {
  if (!adapter || typeof adapter.getState !== 'function') {
    throw new Error('createStudioStore requires a valid transport adapter.');
  }

  const listeners = new Set();
  const state = {
    version: '0.8.0-beta',
    title: 'MAUS Studio',
    mode: adapter.isStandalone ? 'standalone' : 'mcp',
    route: 'welcome',
    selectedPackId: '',
    slideIndex: 0,
    categoryFilter: 'all',
    sourceFilter: 'all',
    searchQuery: '',
    draftPackIds: [],
    draftCount: 3,
    previewTheme: 'light',
    specimenTheme: 'light',
    activeSkin: 'kinetic',
    activeKitId: 'kinetic-bento',
    statusText: '就绪',
    errorMessage: '',
    toastText: '',
    copyFallbackModal: null,
    pendingScrollTarget: '',
    busy: false,
    data: {
      prefs: { report: 'plain', ask: 'brief', lang: 'zh', lang_auto: false, updated_at: '' },
      taste_profile: {
        schema: 'ui-taste-1',
        default_mode: 'standard',
        whitespace_pref: 'balanced',
        studio_skin: 'editorial',
        liked_traits: [],
        disliked_traits: [],
        copy_voice: '',
        updated_at: '',
      },
      habits: { schema: 'maus-habits-1', habits: [], updated_at: '' },
      custom_tools: { schema: 'maus-custom-tools-1', tools: [], updated_at: '' },
      tools_registry_dir: '',
      design_tools: [],
      host_plugins: [],
      packs: [],
      saved_projects: [],
      active_workspace: '',
      project: {
        loaded: false,
        workspace_path: '',
        profile_exists: false,
        package_label: '未加载项目',
        preset: '',
        modules: [],
        high_risk_paths: '',
        sealed: false,
        seal_reason: '',
        editable: false,
        frontend_pack: { present: false, path: '', sections: {} },
        design_brief: { present: false, path: '', title: '', sections: {} },
      },
    },
    packDetails: {},
    lastExportBundleJson: '',
    lastExportPackKey: '',
    confirmDeletePackId: '',
    openDrawers: {
      bundleDrawer: false,
      habitsJsonDrawer: false,
      customToolDrawer: false,
      appearanceDrawer: false,
      projectPreviewDrawer: false,
      tokensDrawer: false,
      visualTasteDrawer: false,
    },
    uiDrafts: {
      prefs: null,
      taste: null,
      habitForm: { editingId: '', trigger: 'report', rule: '', user_phrase_hint: '' },
      habitsJson: '',
      bundleImport: '',
      customToolForm: {
        editingId: '',
        id: '',
        name: '',
        category: 'memory',
        pricing: 'custom',
        mcpKeywords: '',
        officialUrl: '',
        quickPrompt: '',
        onboardingHint: '',
      },
      workspacePath: '',
    },
  };

  function emptyHabitForm() {
    return { editingId: '', trigger: 'report', rule: '', user_phrase_hint: '' };
  }

  function emptyCustomToolForm() {
    return {
      editingId: '',
      id: '',
      name: '',
      category: 'memory',
      pricing: '自定义',
      mcpKeywords: '',
      officialUrl: '',
      quickPrompt: '',
      onboardingHint: '',
    };
  }

  function syncInitialDrafts() {
    const p = state.data.prefs || {};
    if (!state.uiDrafts.prefs) {
      state.uiDrafts.prefs = {
        report: p.report || 'plain',
        ask: p.ask || 'brief',
        lang: p.lang_auto ? 'auto' : (p.lang || 'auto'),
      };
    }
    const t = state.data.taste_profile || {};
    if (!state.uiDrafts.taste) {
      state.uiDrafts.taste = {
        default_mode: t.default_mode || 'standard',
        whitespace_pref: t.whitespace_pref || 'balanced',
        copy_voice: t.copy_voice || '',
        newLike: '',
        newDislike: '',
      };
    }
    if (!state.uiDrafts.habitsJson) {
      state.uiDrafts.habitsJson = JSON.stringify(state.data.habits || { schema: 'maus-habits-1', habits: [] }, null, 2);
    }
    if (!state.uiDrafts.workspacePath && state.data.project?.workspace_path) {
      state.uiDrafts.workspacePath = state.data.project.workspace_path;
    }
  }

  function emit() {
    for (const fn of listeners) {
      fn(getSnapshot());
    }
  }

  function getSnapshot() {
    const sel = resolvePack(state.selectedPackId);
    return {
      ...state,
      filteredPacks: computeFilteredPacks(),
      selectedPack: sel,
      selectedPackKey: sel ? packKeyOf(sel) : '',
      diminishingReturnsNote:
        state.draftCount > 10
          ? `当前选择了 ${state.draftCount} 份初稿，通常超过 10 份后边际收益会明显下降。`
          : '',
    };
  }

  function resolvePack(packRef) {
    if (!packRef) return null;
    const ref = String(packRef);
    const list = state.data.packs || [];
    return list.find((p) => packKeyOf(p) === ref) || list.find((p) => p.id === ref) || null;
  }

  let deliverSeq = 0;

  function packKeyOf(pack) {
    if (!pack || !pack.id) return '';
    return `${pack.source || 'builtin'}:${pack.id}`;
  }

  function computeFilteredPacks() {
    const q = state.searchQuery.trim().toLowerCase();
    return (state.data.packs || []).filter((pack) => {
      if (state.sourceFilter !== 'all' && pack.source !== state.sourceFilter) return false;
      if (state.categoryFilter !== 'all') {
        const cats = (pack.tags && Array.isArray(pack.tags.category)) ? pack.tags.category : [];
        if (!cats.includes(state.categoryFilter)) return false;
      }
      if (q) {
        const catsZh = (pack.tags?.category || []).map((c) => CATEGORY_LABELS[c] || c).join(' ');
        const hay = [
          pack.id,
          pack.name,
          pack.plain_summary,
          PACK_ZH_SEARCH[pack.id] || '',
          catsZh,
          ...(pack.tags?.category || []),
          ...(pack.tags?.vibe || []),
        ]
          .join(' ')
          .toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }

  function applyServerState(serverData) {
    if (!serverData || typeof serverData !== 'object') return;
    if (serverData.version) state.version = serverData.version;
    if (serverData.title) state.title = serverData.title;
    state.data = {
      prefs: serverData.prefs || state.data.prefs,
      taste_profile: serverData.taste_profile || state.data.taste_profile,
      habits: serverData.habits || { schema: 'maus-habits-1', habits: [], updated_at: '' },
      custom_tools: serverData.custom_tools || { schema: 'maus-custom-tools-1', tools: [], updated_at: '' },
      tools_registry_dir: serverData.tools_registry_dir || state.data.tools_registry_dir || '',
      design_tools: Array.isArray(serverData.design_tools) ? serverData.design_tools : [],
      host_plugins: Array.isArray(serverData.host_plugins) ? serverData.host_plugins : [],
      packs: Array.isArray(serverData.packs) ? serverData.packs : [],
      saved_projects: Array.isArray(serverData.saved_projects) ? serverData.saved_projects : (state.data.saved_projects || []),
      active_workspace: typeof serverData.active_workspace === 'string' ? serverData.active_workspace : (state.data.active_workspace || ''),
      project: serverData.project || state.data.project,
    };
    if (serverData.prefs?.studio_theme === 'dark' || serverData.prefs?.studio_theme === 'light') {
      state.previewTheme = serverData.prefs.studio_theme;
    }
    if (state.data.project?.workspace_path) {
      state.uiDrafts.workspacePath = state.data.project.workspace_path;
    }
    const validKeys = new Set(state.data.packs.map((p) => packKeyOf(p)));
    const packIds = new Set(state.data.packs.map((p) => p.id));
    state.draftPackIds = state.draftPackIds.filter((k) => validKeys.has(k) || packIds.has(k));
    if (state.selectedPackId && !resolvePack(state.selectedPackId)) {
      state.selectedPackId = '';
      if (state.route === 'styleDetail') state.route = 'styles';
    }
    syncInitialDrafts();
  }

  function cloneData() {
    return JSON.parse(JSON.stringify(state.data));
  }

  async function runOptimistic(optimisticFn, requestFn, successText) {
    const prev = cloneData();
    state.errorMessage = '';
    state.statusText = '保存中…';
    state.busy = true;
    if (optimisticFn) optimisticFn();
    emit();
    try {
      const res = await requestFn();
      if (res && res.state) {
        applyServerState(res.state);
      }
      state.statusText = successText || '已同步';
      state.busy = false;
      emit();
      return { ok: true, result: res };
    } catch (err) {
      state.data = prev;
      state.statusText = '保存失败';
      state.errorMessage = err?.message || '操作失败，已回滚到上一次状态。';
      state.busy = false;
      emit();
      return { ok: false, error: state.errorMessage };
    }
  }

  const actions = {
    subscribe(fn) {
      listeners.add(fn);
      return () => listeners.delete(fn);
    },

    async init(initialState) {
      if (initialState) {
        applyServerState(initialState);
      }
      state.statusText = adapter.isStandalone ? '独立预览' : '已同步';
      emit();
      if (!initialState && typeof adapter.getState === 'function') {
        try {
          const fresh = await adapter.getState(state.data.project.workspace_path || '');
          if (fresh && fresh.state) {
            applyServerState(fresh.state);
            state.statusText = adapter.isStandalone ? '独立预览' : '已同步';
            emit();
          }
        } catch (err) {
          state.errorMessage = err?.message || '初始化刷新失败';
          emit();
        }
      }
    },

    navigate(route, packId = '', opts = {}) {
      if (!REQUIRED_VIEWS.includes(route)) return;
      deliverSeq += 1;
      state.route = route;
      state.errorMessage = '';
      state.toastText = '';
      state.copyFallbackModal = null;
      state.confirmDeletePackId = '';
      if (opts && opts.openDrawer && Object.prototype.hasOwnProperty.call(state.openDrawers, opts.openDrawer)) {
        state.openDrawers[opts.openDrawer] = true;
      }
      if (opts && opts.scrollTo) {
        state.pendingScrollTarget = String(opts.scrollTo);
      } else {
        state.pendingScrollTarget = '__TOP__';
      }
      if (packId) {
        state.selectedPackId = packId;
        state.slideIndex = 0;
      }
      emit();
      if (route === 'styleDetail' && state.selectedPackId) {
        actions.loadPackDetail(state.selectedPackId);
      }
    },

    clearPendingScroll() {
      state.pendingScrollTarget = '';
    },

    setUiDraft(section, patch) {
      if (!Object.prototype.hasOwnProperty.call(state.uiDrafts, section)) return;
      if (typeof patch === 'string') {
        state.uiDrafts[section] = patch;
      } else if (patch && typeof patch === 'object') {
        state.uiDrafts[section] = { ...(state.uiDrafts[section] || {}), ...patch };
      }
    },

    setDrawerOpen(name, open) {
      if (Object.prototype.hasOwnProperty.call(state.openDrawers, name)) {
        state.openDrawers[name] = Boolean(open);
      }
    },

    setConfirmDeletePack(packId) {
      state.confirmDeletePackId = packId || '';
      emit();
    },

    reportValidationError(msg) {
      state.errorMessage = String(msg || '请检查输入内容。');
      emit();
    },

    editHabitIntoForm(habit) {
      if (!habit) {
        state.uiDrafts.habitForm = emptyHabitForm();
        state.pendingScrollTarget = '';
      } else {
        state.uiDrafts.habitForm = {
          editingId: habit.id || '',
          trigger: habit.trigger || 'report',
          rule: habit.rule || '',
          user_phrase_hint: habit.user_phrase_hint || '',
        };
        state.pendingScrollTarget = 'habit-form';
      }
      emit();
    },

    editCustomToolIntoForm(tool) {
      if (!tool) {
        state.uiDrafts.customToolForm = emptyCustomToolForm();
        state.pendingScrollTarget = '';
      } else {
        state.uiDrafts.customToolForm = {
          editingId: tool.id || '',
          id: tool.id || '',
          name: tool.name || '',
          category: tool.category || 'other',
          pricing: tool.pricing || 'custom',
          mcpKeywords: (tool.probe_mcp_keywords || []).join(', '),
          officialUrl: tool.official_url || '',
          quickPrompt: (tool.quick_prompts || [])[0] || '',
          onboardingHint: tool.onboarding_hint || '',
        };
        state.openDrawers.customToolDrawer = true;
        state.pendingScrollTarget = 'custom-tool-form';
      }
      emit();
    },

    setSlideIndex(idx) {
      const clamped = Math.max(0, Math.min(3, Number(idx) || 0));
      state.slideIndex = clamped;
      emit();
    },

    stepSlide(delta) {
      actions.setSlideIndex((state.slideIndex + delta + 4) % 4);
    },

    setPreviewTheme(theme, persist = false) {
      const next = theme === 'dark' ? 'dark' : 'light';
      state.previewTheme = next;
      if (state.data.prefs) {
        state.data.prefs = { ...state.data.prefs, studio_theme: next };
      }
      emit();
      if (persist && typeof adapter.savePrefs === 'function') {
        adapter.savePrefs({
          report: state.data.prefs?.report || 'plain',
          ask: state.data.prefs?.ask || 'brief',
          studio_theme: next,
        }).catch(() => {});
      }
    },

    setSpecimenTheme(theme) {
      state.specimenTheme = theme === 'dark' ? 'dark' : 'light';
      emit();
    },

    setSkin(skin) {
      if (['kinetic', 'editorial', 'workbench'].includes(skin)) {
        state.activeSkin = skin;
        emit();
      }
    },

    setCategoryFilter(cat) {
      state.categoryFilter = cat || 'all';
      emit();
    },

    setSourceFilter(src) {
      state.sourceFilter = src || 'all';
      emit();
    },

    setSearchQuery(q) {
      state.searchQuery = String(q || '');
      emit();
    },

    resetFilters() {
      state.categoryFilter = 'all';
      state.sourceFilter = 'all';
      state.searchQuery = '';
      emit();
    },

    toggleDraftPack(packRef) {
      if (!packRef) return;
      const resolved = resolvePack(packRef);
      const canonKey = resolved ? packKeyOf(resolved) : String(packRef);
      const bareId = resolved ? resolved.id : '';
      const isSelected = state.draftPackIds.includes(canonKey) || (
        !String(packRef).includes(':') && bareId && state.draftPackIds.includes(bareId)
      );
      if (isSelected) {
        state.draftPackIds = state.draftPackIds.filter(
          (k) => k !== canonKey && k !== String(packRef) && (!bareId || k !== bareId),
        );
      } else {
        const cleaned = bareId
          ? state.draftPackIds.filter((k) => k !== bareId && k !== canonKey)
          : state.draftPackIds.filter((k) => k !== canonKey);
        state.draftPackIds = [...cleaned, canonKey];
      }
      emit();
    },

    setDraftCount(rawCount) {
      state.draftCount = sanitizeDraftCount(rawCount);
      emit();
    },

    clearError() {
      state.errorMessage = '';
      emit();
    },

    showToast(msg) {
      state.toastText = String(msg || '');
      emit();
    },

    applyHostState(payload) {
      if (!payload || typeof payload !== 'object') return;
      const next = payload.state && typeof payload.state === 'object' ? payload.state : payload;
      if (!next || typeof next !== 'object') return;
      applyServerState(next);
      state.statusText = adapter.isStandalone ? '独立预览' : '已同步';
      emit();
    },

    closeCopyFallbackModal() {
      state.copyFallbackModal = null;
      emit();
    },

    async deliverPrompt(text, label = '指令') {
      const content = String(text || '').trim();
      if (!content) return { ok: false, method: 'empty' };
      const mySeq = ++deliverSeq;
      state.errorMessage = '';
      if (typeof adapter.sendMessage === 'function') {
        try {
          const hostRes = await adapter.sendMessage(content);
          if (mySeq !== deliverSeq) return { ok: false, method: 'cancelled' };
          if (hostRes && hostRes.ok) {
            state.copyFallbackModal = null;
            state.toastText = `已直接发送「${label}」到当前对话。`;
            emit();
            return { ok: true, method: 'host' };
          }
        } catch {
          if (mySeq !== deliverSeq) return { ok: false, method: 'cancelled' };
        }
      }
      if (typeof adapter.copyText === 'function') {
        try {
          const copied = await adapter.copyText(content);
          if (mySeq !== deliverSeq) return { ok: false, method: 'cancelled' };
          if (copied) {
            state.copyFallbackModal = null;
            state.toastText = `已复制「${label}」，可直接在对话中粘贴发送。`;
            emit();
            return { ok: true, method: 'clipboard' };
          }
        } catch {
          if (mySeq !== deliverSeq) return { ok: false, method: 'cancelled' };
        }
      }
      if (mySeq !== deliverSeq) return { ok: false, method: 'cancelled' };
      state.copyFallbackModal = {
        label: String(label || '指令'),
        text: content,
        reason: '当前面板无法自动发送或写入剪贴板，请复制下方内容发给助手：',
      };
      emit();
      return { ok: false, method: 'modal' };
    },

    async openExternalUrl(url) {
      if (typeof url !== 'string' || !url.trim() || !isSafeHttpsUrl(url)) {
        state.errorMessage = '仅支持打开安全的 https:// 链接。';
        emit();
        return { ok: false, method: 'invalid' };
      }
      if (typeof adapter.openLink === 'function') {
        try {
          const res = await adapter.openLink(url);
          if (res && res.ok) return { ok: true, method: 'host' };
        } catch {
          // Fall back to copy modal
        }
      }
      state.copyFallbackModal = {
        label: '官方链接',
        text: url.trim(),
        reason: '当前窗口无法直接拉起外部浏览器，请复制下方链接打开：',
      };
      emit();
      return { ok: false, method: 'modal' };
    },

    async refreshWorkspace(workspacePath) {
      const targetWs = String(workspacePath ?? state.data.project.workspace_path ?? '').trim();
      state.statusText = '读取中…';
      state.errorMessage = '';
      emit();
      try {
        const res = (targetWs && typeof adapter.selectProject === 'function')
          ? await adapter.selectProject(targetWs)
          : await adapter.getState(targetWs);
        if (res && res.state) applyServerState(res.state);
        state.statusText = adapter.isStandalone ? '独立预览' : '已同步';
        emit();
      } catch (err) {
        state.statusText = '读取失败';
        state.errorMessage = err?.message || '无法读取工作区。';
        emit();
      }
    },

    async selectProject(workspacePath) {
      const targetWs = String(workspacePath || '').trim();
      if (!targetWs) {
        state.errorMessage = '请先选择或填写项目目录。';
        emit();
        return { ok: false, error: state.errorMessage };
      }
      state.statusText = '切换中…';
      state.errorMessage = '';
      emit();
      try {
        const res = typeof adapter.selectProject === 'function'
          ? await adapter.selectProject(targetWs)
          : await adapter.getState(targetWs);
        if (res && res.state) applyServerState(res.state);
        state.uiDrafts.workspacePath = state.data.project?.workspace_path || targetWs;
        state.statusText = adapter.isStandalone ? '独立预览' : '已同步';
        state.toastText = `已切换到项目「${state.data.project?.workspace_path?.split('/').filter(Boolean).pop() || targetWs}」`;
        emit();
        return { ok: true };
      } catch (err) {
        state.statusText = '切换失败';
        state.errorMessage = err?.message || '切换项目失败。';
        emit();
        return { ok: false, error: state.errorMessage };
      }
    },

    async removeProject(workspacePath) {
      const targetWs = String(workspacePath || '').trim();
      if (!targetWs || typeof adapter.removeProject !== 'function') return { ok: false };
      state.statusText = '移除中…';
      state.errorMessage = '';
      emit();
      try {
        const res = await adapter.removeProject(targetWs);
        if (res && res.state) applyServerState(res.state);
        state.uiDrafts.workspacePath = state.data.project?.workspace_path || '';
        state.statusText = adapter.isStandalone ? '独立预览' : '已同步';
        state.toastText = '已从已登记项目列表中移除。';
        emit();
        return { ok: true };
      } catch (err) {
        state.statusText = '移除失败';
        state.errorMessage = err?.message || '移除项目失败。';
        emit();
        return { ok: false, error: state.errorMessage };
      }
    },

    async loadPackDetail(packRef) {
      const pack = resolvePack(packRef);
      if (!pack) return null;
      const k = packKeyOf(pack);
      if (state.packDetails[k]) return state.packDetails[k];
      if (!pack.has_design && !pack.has_specimen) {
        state.packDetails[k] = { design_md: '', specimen_html: '' };
        return state.packDetails[k];
      }
      try {
        const res = await adapter.getPackDetail(pack.id, pack.source);
        state.packDetails[k] = {
          design_md: res?.design_md || '',
          specimen_html: res?.specimen_html || '',
        };
        emit();
        return state.packDetails[k];
      } catch (err) {
        state.errorMessage = err?.message || '读取风格详情失败。';
        emit();
        return null;
      }
    },

    async savePrefs(nextPrefs) {
      const payload = {
        ...nextPrefs,
        workspace_path: state.data.project.workspace_path || '',
      };
      const res = await runOptimistic(
        () => {
          state.data.prefs = { ...state.data.prefs, ...nextPrefs };
        },
        () => adapter.savePrefs(payload),
        '沟通偏好已保存',
      );
      if (res.ok) {
        const p = state.data.prefs;
        state.uiDrafts.prefs = {
          report: p.report || 'plain',
          ask: p.ask || 'brief',
          lang: p.lang_auto ? 'auto' : (p.lang || 'auto'),
        };
        emit();
      }
      return res;
    },

    async saveTasteProfile(nextTaste, { clearTraitField = '' } = {}) {
      const payload = {
        ...nextTaste,
        workspace_path: state.data.project.workspace_path || '',
      };
      const res = await runOptimistic(
        () => {
          state.data.taste_profile = { ...state.data.taste_profile, ...nextTaste };
        },
        () => adapter.saveTasteProfile(payload),
        '视觉品味已保存',
      );
      if (res.ok && state.uiDrafts.taste) {
        if (clearTraitField) {
          state.uiDrafts.taste = { ...state.uiDrafts.taste, [clearTraitField]: '' };
        } else {
          const t = state.data.taste_profile;
          state.uiDrafts.taste = {
            ...state.uiDrafts.taste,
            default_mode: t.default_mode || 'standard',
            whitespace_pref: t.whitespace_pref || 'balanced',
            copy_voice: t.copy_voice || '',
          };
        }
        emit();
      }
      return res;
    },

    async saveHabits(nextHabitsList, { resetForm = false } = {}) {
      for (const h of nextHabitsList) {
        const err = validateHabit(h);
        if (err) {
          state.errorMessage = err;
          emit();
          return { ok: false, error: err };
        }
      }
      const res = await runOptimistic(
        () => {
          state.data.habits = { ...state.data.habits, habits: nextHabitsList };
        },
        () => adapter.saveHabits(nextHabitsList, state.data.project.workspace_path || ''),
        '个人习惯已保存',
      );
      if (res.ok) {
        state.uiDrafts.habitsJson = JSON.stringify(state.data.habits, null, 2);
        if (resetForm) state.uiDrafts.habitForm = emptyHabitForm();
        emit();
      }
      return res;
    },

    async saveCustomTools(nextToolsList, { resetForm = false } = {}) {
      for (const t of nextToolsList) {
        const err = validateCustomTool(t);
        if (err) {
          state.errorMessage = err;
          emit();
          return { ok: false, error: err };
        }
      }
      const res = await runOptimistic(
        () => {
          state.data.custom_tools = { ...state.data.custom_tools, tools: nextToolsList };
        },
        () => adapter.saveCustomTools(nextToolsList, state.data.project.workspace_path || ''),
        '工具已保存到你的清单',
      );
      if (res.ok) {
        state.toastText = '工具已保存，在上方「已安装并可调用的工具」里可直接点击使用。';
        if (resetForm) state.uiDrafts.customToolForm = emptyCustomToolForm();
        emit();
      }
      return res;
    },

    async quickRegisterHostPlugin(plugin) {
      if (!plugin || typeof plugin !== 'object' || !plugin.id) {
        return { ok: false, error: '无效的插件信息。' };
      }
      const rawId = String(plugin.id).trim();
      const id = slugifyInput(rawId, 'host-plugin');
      const name = String(plugin.displayName || plugin.name || rawId).trim().slice(0, 80) || id;
      const lower = `${rawId} ${plugin.name || ''} ${plugin.description || ''}`.toLowerCase();
      let category = 'other';
      if (/devtools|test|playwright|qa|lint/.test(lower)) category = 'testing';
      else if (/memo|memory|valise/.test(lower)) category = 'memory';
      else if (/obsidian|drive|doc|note|notion/.test(lower)) category = 'docs';
      else if (/figma|stitch|penpot|canva|design/.test(lower)) category = 'design';

      const currentTools = (state.data.custom_tools?.tools || []).filter((t) => !t.registry_file);
      if ((state.data.custom_tools?.tools || []).some((t) => t.id === id)) {
        state.toastText = `「${name}」已在工具列表里了。`;
        emit();
        return { ok: true, alreadyRegistered: true };
      }
      const hintText = String(plugin.displayDesc || plugin.description || '').trim().slice(0, 120);
      const entry = {
        id,
        name,
        category,
        pricing: '软件已装扩展',
        probe_mcp_keywords: [rawId.toLowerCase()],
        probe_bins: [],
        capabilities: [category],
        quick_prompts: [`请结合已安装的「${name}」插件来辅助处理当前项目`],
        onboarding_hint: hintText || '已从软件里自动识别，可随时让助手配合调用',
        official_url: '',
      };
      return actions.saveCustomTools([...currentTools, entry]);
    },

    async removeRegistryTool(registryFile) {
      if (!registryFile || typeof adapter.removeRegistryTool !== 'function') return { ok: false };
      return runOptimistic(
        () => {
          state.data.custom_tools = {
            ...state.data.custom_tools,
            tools: (state.data.custom_tools?.tools || []).filter((t) => t.registry_file !== registryFile),
          };
        },
        () => adapter.removeRegistryTool(registryFile, state.data.project.workspace_path || ''),
        '已移除该工具登记',
      );
    },

    async toggleProjectModule(moduleName, enabled) {
      if (state.data.project.sealed) {
        state.errorMessage = '当前项目已启用严格防篡改锁定（只读），不可直接修改。';
        emit();
        return { ok: false, error: state.errorMessage };
      }
      return runOptimistic(
        () => {
          const mods = state.data.project.modules || [];
          if (enabled) {
            const prefix = moduleName.split(':', 1)[0];
            const filtered = mods.filter((m) => m.split(':', 1)[0] !== prefix);
            if (moduleName === 'security:full' && !filtered.includes('review')) {
              filtered.push('review');
            }
            filtered.push(moduleName);
            state.data.project.modules = filtered;
          } else {
            state.data.project.modules = mods.filter((m) => m !== moduleName);
          }
        },
        () => adapter.toggleProjectModule(state.data.project.workspace_path, moduleName, enabled),
        '项目规则已更新',
      );
    },

    async importPackBundle(bundleJson) {
      const res = await runOptimistic(
        null,
        () => adapter.importPackBundle(bundleJson, state.data.project.workspace_path || ''),
        '已存入个人风格库',
      );
      if (res.ok) {
        state.uiDrafts.bundleImport = '';
        state.toastText = '已成功存入个人风格库，点上面「个人收藏」即可看到。';
        emit();
      }
      return res;
    },

    async exportPackBundle(packId, source) {
      state.errorMessage = '';
      state.statusText = '导出中…';
      emit();
      try {
        const res = await adapter.exportPackBundle(packId, source);
        state.lastExportBundleJson = res?.bundle_json || '';
        state.lastExportPackKey = `${source || 'builtin'}:${packId}`;
        state.uiDrafts.bundleImport = state.lastExportBundleJson;
        state.openDrawers.bundleDrawer = true;
        state.pendingScrollTarget = 'bundle-drawer';
        state.statusText = '已导出';
        state.toastText = '已导出风格档案到下方输入框，你可以直接复制或微调后存成个人风格。';
        emit();
        return state.lastExportBundleJson;
      } catch (err) {
        state.statusText = '导出失败';
        state.errorMessage = err?.message || '导出风格档案失败。';
        emit();
        return '';
      }
    },

    async deletePersonalPack(packId) {
      state.confirmDeletePackId = '';
      const delKey = `personal:${packId}`;
      const res = await runOptimistic(
        () => {
          state.data.packs = state.data.packs.filter((p) => !(p.id === packId && p.source === 'personal'));
          state.draftPackIds = state.draftPackIds.filter((k) => k !== delKey);
          delete state.packDetails[delKey];
          if (state.selectedPackId === delKey || !resolvePack(state.selectedPackId)) {
            state.selectedPackId = '';
            if (state.route === 'styleDetail') state.route = 'styles';
          }
        },
        () => adapter.deletePersonalPack(packId, state.data.project.workspace_path || ''),
        '已删除个人风格包',
      );
      if (res.ok) {
        delete state.packDetails[delKey];
        state.toastText = '已从个人风格库永久移除。';
        emit();
      }
      return res;
    },
  };

  return {
    getState: getSnapshot,
    actions,
  };
}
