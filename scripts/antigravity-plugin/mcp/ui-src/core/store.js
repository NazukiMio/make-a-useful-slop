import {
  sanitizeDraftCount,
  validateCustomTool,
  validateHabit,
} from './validators.js';
import { REQUIRED_VIEWS } from './kit-contract.js';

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
    activeSkin: 'kinetic',
    activeKitId: 'kinetic-bento',
    statusText: '就绪',
    errorMessage: '',
    toastText: '',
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
      design_tools: [],
      packs: [],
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
  };

  function emit() {
    for (const fn of listeners) {
      fn(getSnapshot());
    }
  }

  function getSnapshot() {
    return {
      ...state,
      filteredPacks: computeFilteredPacks(),
      selectedPack: state.data.packs.find((p) => p.id === state.selectedPackId) || null,
      diminishingReturnsNote:
        state.draftCount > 10
          ? `当前选择了 ${state.draftCount} 份初稿，通常超过 10 份后边际收益会明显下降。`
          : '',
    };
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
        const hay = [
          pack.id,
          pack.name,
          pack.plain_summary,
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
      design_tools: Array.isArray(serverData.design_tools) ? serverData.design_tools : [],
      packs: Array.isArray(serverData.packs) ? serverData.packs : [],
      project: serverData.project || state.data.project,
    };
    const packIds = new Set(state.data.packs.map((p) => p.id));
    state.draftPackIds = state.draftPackIds.filter((id) => packIds.has(id));
    if (state.selectedPackId && !packIds.has(state.selectedPackId)) {
      state.selectedPackId = '';
      if (state.route === 'styleDetail') state.route = 'styles';
    }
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

    navigate(route, packId = '') {
      if (!REQUIRED_VIEWS.includes(route)) return;
      state.route = route;
      state.errorMessage = '';
      if (packId) {
        state.selectedPackId = packId;
        state.slideIndex = 0;
      }
      emit();
      if (route === 'styleDetail' && state.selectedPackId) {
        actions.loadPackDetail(state.selectedPackId);
      }
    },

    setSlideIndex(idx) {
      const clamped = Math.max(0, Math.min(3, Number(idx) || 0));
      state.slideIndex = clamped;
      emit();
    },

    stepSlide(delta) {
      actions.setSlideIndex((state.slideIndex + delta + 4) % 4);
    },

    setPreviewTheme(theme) {
      state.previewTheme = theme === 'dark' ? 'dark' : 'light';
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

    toggleDraftPack(packId) {
      if (!packId) return;
      if (state.draftPackIds.includes(packId)) {
        state.draftPackIds = state.draftPackIds.filter((id) => id !== packId);
      } else {
        state.draftPackIds = [...state.draftPackIds, packId];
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

    async refreshWorkspace(workspacePath) {
      const targetWs = String(workspacePath ?? state.data.project.workspace_path ?? '').trim();
      state.statusText = '读取中…';
      state.errorMessage = '';
      emit();
      try {
        const res = await adapter.getState(targetWs);
        if (res && res.state) applyServerState(res.state);
        state.statusText = adapter.isStandalone ? '独立预览' : '已同步';
        emit();
      } catch (err) {
        state.statusText = '读取失败';
        state.errorMessage = err?.message || '无法读取工作区。';
        emit();
      }
    },

    async loadPackDetail(packId) {
      const pack = state.data.packs.find((p) => p.id === packId);
      if (!pack) return null;
      if (state.packDetails[packId]) return state.packDetails[packId];
      if (!pack.has_design && !pack.has_specimen) {
        state.packDetails[packId] = { design_md: '', specimen_html: '' };
        return state.packDetails[packId];
      }
      try {
        const res = await adapter.getPackDetail(packId, pack.source);
        state.packDetails[packId] = {
          design_md: res?.design_md || '',
          specimen_html: res?.specimen_html || '',
        };
        emit();
        return state.packDetails[packId];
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
      return runOptimistic(
        () => {
          state.data.prefs = { ...state.data.prefs, ...nextPrefs };
        },
        () => adapter.savePrefs(payload),
        '沟通偏好已保存',
      );
    },

    async saveTasteProfile(nextTaste) {
      const payload = {
        ...nextTaste,
        workspace_path: state.data.project.workspace_path || '',
      };
      return runOptimistic(
        () => {
          state.data.taste_profile = { ...state.data.taste_profile, ...nextTaste };
        },
        () => adapter.saveTasteProfile(payload),
        '视觉品味已保存',
      );
    },

    async saveHabits(nextHabitsList) {
      for (const h of nextHabitsList) {
        const err = validateHabit(h);
        if (err) {
          state.errorMessage = err;
          emit();
          return { ok: false, error: err };
        }
      }
      return runOptimistic(
        () => {
          state.data.habits = { ...state.data.habits, habits: nextHabitsList };
        },
        () => adapter.saveHabits(nextHabitsList, state.data.project.workspace_path || ''),
        '打回底线已保存',
      );
    },

    async saveCustomTools(nextToolsList) {
      for (const t of nextToolsList) {
        const err = validateCustomTool(t);
        if (err) {
          state.errorMessage = err;
          emit();
          return { ok: false, error: err };
        }
      }
      return runOptimistic(
        () => {
          state.data.custom_tools = { ...state.data.custom_tools, tools: nextToolsList };
        },
        () => adapter.saveCustomTools(nextToolsList, state.data.project.workspace_path || ''),
        '自定义工具已保存',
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
      return runOptimistic(
        null,
        () => adapter.importPackBundle(bundleJson, state.data.project.workspace_path || ''),
        '风格包已导入',
      );
    },

    async exportPackBundle(packId, source) {
      state.errorMessage = '';
      state.statusText = '导出中…';
      emit();
      try {
        const res = await adapter.exportPackBundle(packId, source);
        state.lastExportBundleJson = res?.bundle_json || '';
        state.statusText = '已导出 JSON';
        emit();
        return state.lastExportBundleJson;
      } catch (err) {
        state.statusText = '导出失败';
        state.errorMessage = err?.message || '导出风格包失败。';
        emit();
        return '';
      }
    },

    async deletePersonalPack(packId) {
      return runOptimistic(
        () => {
          state.data.packs = state.data.packs.filter((p) => !(p.id === packId && p.source === 'personal'));
        },
        () => adapter.deletePersonalPack(packId, state.data.project.workspace_path || ''),
        '已删除个人风格包',
      );
    },
  };

  return {
    getState: getSnapshot,
    actions,
  };
}
