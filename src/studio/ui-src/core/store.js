import {
  isSafeHttpsUrl,
  sanitizeDraftCount,
  slugifyInput,
  validateCustomTool,
  validateDesignLibrary,
  validateHabit,
} from './validators.js';
import { mark, tr } from './i18n.js';
import { REQUIRED_VIEWS } from './kit-contract.js';

const PACK_ZH_SEARCH = {
  'maus-soft-plane': '柔面工作台 MAUS 工作台 设置 面板 玻璃 圆角 冷灰蓝 靛蓝 安静',
};

export const CATEGORY_LABELS = Object.freeze({
  all: mark('All'),
  landing: mark('Landing page / showcase'),
  workbench: mark('Workbench / admin'),
  ledger: mark('Tool / ledger'),
  reading: mark('Reading / docs'),
  portfolio: mark('Portfolio'),
  experimental: mark('Experimental'),
});

// The server sends canvas messages in parts, so they can be shown in the user's language.
const messageOf = (res) => (Array.isArray(res?.message_parts)
  ? res.message_parts.map(([key, params]) => tr(key, params)).join('\n') : String(res?.message || ''));

function computeSyncFingerprint(data = {}) {
  try {
    return JSON.stringify({
      focused_conversation: data.focused_conversation || {},
      live_session: data.live_session || {},
      active_workspace: data.active_workspace || '',
      auto_follow_session: data.auto_follow_session !== false,
      auto_followed: Boolean(data.auto_followed),
      project: data.project || {},
      saved_projects: data.saved_projects || [],
      delivery_route: data.delivery_route || {},
      prefs: data.prefs || {},
      taste_profile: data.taste_profile || {},
      habits: data.habits || {},
      project_habits: data.project_habits || {},
      design_libraries: data.design_libraries || {},
      custom_tools: data.custom_tools || {},
      design_tools: data.design_tools || [],
      packs: data.packs || [],
    });
  } catch {
    return '';
  }
}

export function createStudioStore(adapter) {
  if (!adapter || typeof adapter.getState !== 'function') {
    throw new Error('createStudioStore requires a valid transport adapter.');
  }

  let syncInFlight = null;
  let mutationEpoch = 0;
  let lastStateRev = '';
  let localSkinOverride = '';
  let localThemeOverride = '';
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
    modeFilter: 'all',
    tagFilter: '',
    searchQuery: '',
    draftPackIds: [],
    draftLibraryIds: [],
    draftCount: 3,
    previewTheme: 'light',
    specimenTheme: 'light',
    activeSkin: 'mineral',
    activeKitId: 'workshop',
    spokespersonScope: 'global',
    habitFilters: { query: '', trigger: 'all', status: 'all', tag: '', page: 1 },
    statusText: tr('Ready'),
    errorMessage: '',
    toastText: '',
    copyFallbackModal: null,
    pendingScrollTarget: '',
    busy: false,
    hostCapabilities: { message: false, openLinks: true },
    targetChannels: [],
    selectedChannelId: '',
    recentQuickChats: [],
    data: {
      prefs: {
        report: 'plain',
        ask: 'brief',
        ambition: 'base',
        preferred_harness: 'auto',
        branch_policy: 'major',
        auto_commit_non_main: false,
        lang: '',
        lang_auto: false,
        updated_at: '',
      },
      taste_profile: {
        schema: 'ui-taste-1',
        default_mode: 'standard',
        whitespace_pref: 'balanced',
        studio_skin: 'mineral',
        extraction_mode: 'board_first',
        companion_skill_mode: 'maus_only',
        liked_traits: [],
        disliked_traits: [],
        copy_voice: '',
        updated_at: '',
      },
      habits: {
        schema: 'maus-habits-1',
        memory_provider: { mode: 'builtin', tool_id: '', tool_name: '' },
        habits: [],
        updated_at: '',
      },
      project_habits: { schema: 'maus-project-prefs-1', habits: [], updated_at: '' },
      spokesperson: {
        memory_provider: { mode: 'builtin', tool_id: '', tool_name: '' },
        detected_memory_tools: [],
        project_prefs_path: '',
      },
      custom_tools: { schema: 'maus-custom-tools-1', tools: [], updated_at: '' },
      design_libraries: { schema: 'maus-design-libraries-1', libraries: [], updated_at: '' },
      config_dir: '',
      tools_registry_dir: '',
      skill_dir: '',
      shortcut_prefix: 'maus',
      quick_chat_backend: '',
      design_tools: [],
      host_plugins: [],
      packs: [],
      saved_projects: [],
      focused_conversation: {},
      live_session: {},
      recent_sessions: [],
      active_workspace: '',
      auto_follow_session: true,
      auto_followed: false,
      project: {
        loaded: false,
        workspace_path: '',
        profile_exists: false,
        package_label: mark('No project loaded'),
        preset: '',
        modules: [],
        high_risk_paths: '',
        sealed: false,
        seal_missing: false,
        seal_reason: '',
        editable: false,
        gitignore: {
          present: false,
          local_only: false,
          ignore_artifacts: true,
          ignore_preferences: true,
          ignore_deferred: false,
          custom_entries: [],
          entries: ['artifacts/', '.maus/preferences.json'],
        },
        frontend_pack: { present: false, path: '', sections: {} },
        design_brief: { present: false, path: '', title: '', sections: {} },
        active_plans: [],
        rollback_metrics: { total_commits: 0, revert_count: 0, fixup_count: 0, rollback_rate: null, churn_rate: null, status: 'unknown', recent_events: [] },
        impossible_tasks: { exists: false, path: 'docs/spec/impossible.md', open_count: 0, resolved_count: 0, items: [] },
        has_prompt_files: false,
        prompt_audit_enabled: false,
      },
      delivery_route: { launch_host: '', panel_mode: '', preferred_harness: 'auto', active_harnesses: [], direct_ready: false },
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
      advancedFilterDrawer: false,
      addStyleDrawer: false,
      linkLibraryDrawer: false,
      memoryContractDrawer: false,
      habitAdvancedDrawer: false,
      habitFormOpen: false,
      profileBundleDrawer: false,
      profileModal: false,
      habitsModal: false,
      detailInfoDrawer: false,
      compareDrawer: false,
    },
    canvas: { ws: '', drafts: [], annotations: {}, loaded: false },
    uiDrafts: {
      prefs: null,
      taste: null,
      habitForm: { editingId: '', editingScope: '', trigger: 'report', rule: '', user_phrase_hint: '', tags: '', scale: 'any' },
      draftCountRaw: '3',
      habitsJson: '',
      profileBundleJson: '',
      profileImportPreview: null,
      bundleImport: '',
      newStyleUrl: '',
      newPackTag: '',
      libraryForm: { toolId: '', name: '', location: '', tags: '', note: '' },
      customToolForm: {
        editingId: '',
        id: '',
        name: '',
        category: 'memory',
        pricing: tr('Custom'),
        mcpKeywords: '',
        officialUrl: '',
        quickPrompt: '',
        onboardingHint: '',
      },
      workspacePath: '',
      editingProjectPath: '',
      projectEditForm: { name: '', note: '' },
      renamingPackId: '',
      renamePackValue: '',
      gitignoreDraft: null,
    },
  };

  function emptyHabitForm() {
    return { editingId: '', editingScope: '', trigger: 'report', rule: '', user_phrase_hint: '', tags: '', scale: 'any' };
  }

  function emptyCustomToolForm() {
    return {
      editingId: '',
      id: '',
      name: '',
      category: 'memory',
      pricing: tr('Custom'),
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
        extraction_mode: t.extraction_mode === 'maus_light' ? 'maus_light' : 'board_first',
        companion_skill_mode: t.companion_skill_mode === 'collaborate' ? 'collaborate' : 'maus_only',
        copy_voice: t.copy_voice || '',
        newLike: '',
        newDislike: '',
      };
    }
    if (!state.uiDrafts.habitsJson) {
      const activeDoc = state.spokespersonScope === 'project'
        ? (state.data.project_habits || { schema: 'maus-project-prefs-1', habits: [] })
        : (state.data.habits || { schema: 'maus-habits-1', habits: [] });
      state.uiDrafts.habitsJson = JSON.stringify(activeDoc, null, 2);
    }
    if (!state.uiDrafts.workspacePath && state.data.project?.workspace_path) {
      state.uiDrafts.workspacePath = state.data.project.workspace_path;
    }
  }

  let toastTimer = null;
  function setAutoToast(msg) {
    if (toastTimer) {
      clearTimeout(toastTimer);
      toastTimer = null;
    }
    state.toastText = String(msg || '');
    if (state.toastText && !adapter.isTest) {
      const snap = state.toastText;
      toastTimer = setTimeout(() => {
        if (state.toastText === snap) {
          state.toastText = '';
          emit();
        }
      }, 3600);
      if (typeof toastTimer?.unref === 'function') toastTimer.unref();
    }
  }

  function emit() {
    for (const fn of listeners) {
      fn(getSnapshot());
    }
  }

  function getSnapshot() {
    const sel = resolvePack(state.selectedPackId);
    const dynMap = new Map();
    const recordTag = (rawTag, isCustom = false) => {
      const clean = String(rawTag || '').trim();
      if (!clean) return;
      const key = clean.toLowerCase();
      const prev = dynMap.get(key);
      if (prev) {
        prev.count += 1;
        if (isCustom) prev.isCustom = true;
      } else {
        dynMap.set(key, {
          tag: clean,
          label: tr(CATEGORY_LABELS[clean] || clean),
          count: 1,
          isCustom,
        });
      }
    };
    for (const pack of state.data.packs || []) {
      for (const c of (pack.tags?.category || [])) recordTag(c, false);
      for (const v of (pack.tags?.vibe || [])) recordTag(v, false);
      for (const cu of (pack.tags?.custom || [])) recordTag(cu, true);
    }
    for (const lib of (state.data.design_libraries?.libraries || [])) {
      for (const t of (lib.tags || [])) recordTag(t, true);
    }
    const allDynamicTags = [...dynMap.values()].sort((a, b) => Number(b.isCustom) - Number(a.isCustom) || b.count - a.count);

    return {
      ...state,
      filteredPacks: computeFilteredPacks(),
      allDynamicTags,
      selectedPack: sel,
      selectedPackKey: sel ? packKeyOf(sel) : '',
      diminishingReturnsNote:
        state.draftCount > 10
          ? tr('You chose {draftCount} drafts. Beyond 10, each extra one usually adds little.', { draftCount: state.draftCount })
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
  let canvasSeq = 0;
  const previewCache = new Map();
  const expectedConv = () => {
    const cid = state.data.focused_conversation?.conversation_id || '';
    return cid ? { expected_conversation_id: cid } : {};
  };

  function packKeyOf(pack) {
    if (!pack || !pack.id) return '';
    return `${pack.source || 'builtin'}:${pack.id}`;
  }

  function computeFilteredPacks() {
    const q = state.searchQuery.trim().toLowerCase();
    const tf = state.tagFilter.trim().toLowerCase();
    return (state.data.packs || []).filter((pack) => {
      if (state.sourceFilter !== 'all' && pack.source !== state.sourceFilter) return false;
      if (state.modeFilter !== 'all' && pack.mode !== state.modeFilter) return false;
      if (state.categoryFilter !== 'all') {
        const cats = (pack.tags && Array.isArray(pack.tags.category)) ? pack.tags.category : [];
        if (!cats.includes(state.categoryFilter)) return false;
      }
      if (tf) {
        const allTags = [
          ...(pack.tags?.category || []),
          ...(pack.tags?.vibe || []),
          ...(pack.tags?.custom || []),
          ...(pack.tags?.category || []).map((c) => tr(CATEGORY_LABELS[c] || c)),
        ].map((t) => String(t).toLowerCase());
        if (!allTags.some((t) => t === tf || t.includes(tf))) return false;
      }
      if (q) {
        const catsZh = (pack.tags?.category || []).map((c) => tr(CATEGORY_LABELS[c] || c)).join(' ');
        const hay = [
          pack.id,
          pack.name,
          pack.plain_summary,
          PACK_ZH_SEARCH[pack.id] || '',
          catsZh,
          ...(pack.tags?.category || []),
          ...(pack.tags?.vibe || []),
          ...(pack.tags?.custom || []),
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
    if (typeof serverData.state_rev === 'string') lastStateRev = serverData.state_rev;
    if (serverData.version) state.version = serverData.version;
    if (serverData.title) state.title = serverData.title;
    const habitsDoc = serverData.habits || {
      schema: 'maus-habits-1',
      memory_provider: { mode: 'builtin', tool_id: '', tool_name: '' },
      habits: [],
      updated_at: '',
    };
    const prefsDoc = serverData.prefs || state.data.prefs;
    state.data = {
      prefs: prefsDoc,
      taste_profile: serverData.taste_profile || state.data.taste_profile,
      habits: habitsDoc,
      project_habits: serverData.project_habits || state.data.project_habits || { schema: 'maus-project-prefs-1', habits: [], updated_at: '' },
      spokesperson: serverData.spokesperson || {
        memory_provider: habitsDoc?.memory_provider || state.data.spokesperson?.memory_provider || { mode: 'builtin', tool_id: '', tool_name: '' },
        detected_memory_tools: state.data.spokesperson?.detected_memory_tools || [],
        project_prefs_path: state.data.spokesperson?.project_prefs_path || '',
      },
      custom_tools: serverData.custom_tools || { schema: 'maus-custom-tools-1', tools: [], updated_at: '' },
      design_libraries: serverData.design_libraries || state.data.design_libraries || { schema: 'maus-design-libraries-1', libraries: [], updated_at: '' },
      config_dir: typeof serverData.config_dir === 'string' ? serverData.config_dir : (state.data.config_dir || ''),
      tools_registry_dir: serverData.tools_registry_dir || state.data.tools_registry_dir || '',
      skill_dir: typeof serverData.skill_dir === 'string' ? serverData.skill_dir : (state.data.skill_dir || ''),
      shortcut_prefix: serverData.shortcut_prefix || state.data.shortcut_prefix || 'maus',
      quick_chat_backend: typeof serverData.quick_chat_backend === 'string' ? serverData.quick_chat_backend : (state.data.quick_chat_backend || ''),
      design_tools: Array.isArray(serverData.design_tools) ? serverData.design_tools : [],
      host_plugins: Array.isArray(serverData.host_plugins) ? serverData.host_plugins : [],
      packs: Array.isArray(serverData.packs) ? serverData.packs : [],
      saved_projects: Array.isArray(serverData.saved_projects) ? serverData.saved_projects : (state.data.saved_projects || []),
      focused_conversation: (serverData.focused_conversation && typeof serverData.focused_conversation === 'object')
        ? serverData.focused_conversation
        : (state.data.focused_conversation || {}),
      live_session: (serverData.live_session && typeof serverData.live_session === 'object')
        ? serverData.live_session
        : (state.data.live_session || {}),
      recent_sessions: Array.isArray(serverData.recent_sessions)
        ? serverData.recent_sessions
        : (state.data.recent_sessions || []),
      active_workspace: typeof serverData.active_workspace === 'string' ? serverData.active_workspace : (state.data.active_workspace || ''),
      auto_follow_session: serverData.auto_follow_session !== undefined
        ? Boolean(serverData.auto_follow_session)
        : (state.data.auto_follow_session !== undefined ? state.data.auto_follow_session : true),
      auto_followed: Boolean(serverData.auto_followed),
      project: serverData.project || state.data.project,
      summary_counts: (serverData.summary_counts && typeof serverData.summary_counts === 'object')
        ? serverData.summary_counts
        : (state.data.summary_counts || {}),
      host: (serverData.host && typeof serverData.host === 'object') ? serverData.host : (state.data.host || {}),
      delivery_route: (serverData.delivery_route && typeof serverData.delivery_route === 'object')
        ? serverData.delivery_route
        : (state.data.delivery_route || { launch_host: '', panel_mode: '', preferred_harness: 'auto', active_harnesses: [], direct_ready: false }),
      capabilities: (serverData.capabilities && typeof serverData.capabilities === 'object')
        ? serverData.capabilities
        : (state.data.capabilities || {}),
    };
    const srvTheme = serverData.prefs?.studio_theme;
    if (srvTheme === 'dark' || srvTheme === 'light') {
      if (!localThemeOverride || srvTheme === localThemeOverride) {
        state.previewTheme = srvTheme;
        localThemeOverride = '';
      } else {
        state.previewTheme = localThemeOverride;
        if (state.data.prefs) {
          state.data.prefs = { ...state.data.prefs, studio_theme: localThemeOverride };
        }
      }
    }
    const srvSkin = serverData.taste_profile?.studio_skin;
    if (['mineral', 'atelier', 'kinetic', 'editorial', 'workbench'].includes(srvSkin)) {
      if (!localSkinOverride || srvSkin === localSkinOverride) {
        state.activeSkin = srvSkin;
        localSkinOverride = '';
      } else {
        state.activeSkin = localSkinOverride;
        if (state.data.taste_profile) {
          state.data.taste_profile = { ...state.data.taste_profile, studio_skin: localSkinOverride };
        }
      }
    }
    if (state.data.project?.workspace_path) {
      state.uiDrafts.workspacePath = state.data.project.workspace_path;
    }
    const validKeys = new Set(state.data.packs.map((p) => packKeyOf(p)));
    const packIds = new Set(state.data.packs.map((p) => p.id));
    state.draftPackIds = state.draftPackIds.filter((k) => validKeys.has(k) || packIds.has(k));
    const validLibs = new Set((state.data.design_libraries?.libraries || []).map((l) => l.id));
    state.draftLibraryIds = state.draftLibraryIds.filter((id) => validLibs.has(id));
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
    mutationEpoch += 1;
    const prev = cloneData();
    state.errorMessage = '';
    state.statusText = tr('Saving…@@status');
    state.busy = true;
    if (optimisticFn) optimisticFn();
    emit();
    try {
      const res = await requestFn();
      if (res && res.state) {
        applyServerState(res.state);
      }
      state.statusText = successText || tr('Synced');
      state.busy = false;
      emit();
      return { ok: true, result: res };
    } catch (err) {
      state.data = prev;
      state.statusText = tr('Could not save');
      state.errorMessage = err?.message || tr('That did not work. Restored the previous state.');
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
      if (typeof adapter.getCapabilities === 'function') {
        const caps = adapter.getCapabilities();
        if (caps && typeof caps === 'object') {
          state.hostCapabilities = {
            message: Boolean(caps.message),
            openLinks: caps.openLinks !== undefined ? Boolean(caps.openLinks) : true,
          };
        }
      }
      if (initialState) {
        applyServerState(initialState);
      }
      state.statusText = adapter.isStandalone ? tr('Standalone preview') : tr('Synced');
      emit();
      if (!initialState && typeof adapter.getState === 'function') {
        try {
          const fresh = await adapter.getState(state.data.project.workspace_path || '');
          if (fresh && fresh.state) {
            applyServerState(fresh.state);
            state.statusText = adapter.isStandalone ? tr('Standalone preview') : tr('Synced');
            emit();
          }
        } catch (err) {
          state.errorMessage = err?.message || tr('Could not refresh on start');
          emit();
        }
      }
    },

    navigate(route, packId = '', opts = {}) {
      if (!REQUIRED_VIEWS.includes(route)) return;
      deliverSeq += 1;
      state.route = route;
      state.errorMessage = '';
      if (!opts?.preserveToast) state.toastText = '';
      state.copyFallbackModal = null;
      state.confirmDeletePackId = '';
      state.uiDrafts.renamingPackId = '';
      state.uiDrafts.renamePackValue = '';
      state.openDrawers.detailInfoDrawer = false;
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

    toggleDrawer(name) {
      if (Object.prototype.hasOwnProperty.call(state.openDrawers, name)) {
        state.openDrawers[name] = !state.openDrawers[name];
        emit();
      }
    },

    setProfileModalOpen(open) {
      state.openDrawers.profileModal = Boolean(open);
      emit();
    },

    setHabitsModalOpen(open, opts = {}) {
      const nextOpen = Boolean(open);
      state.openDrawers.habitsModal = nextOpen;
      if (nextOpen) {
        if (opts.scope === 'project' || opts.scope === 'global') {
          state.spokespersonScope = opts.scope;
          const activeDoc = opts.scope === 'project'
            ? (state.data.project_habits || { schema: 'maus-project-prefs-1', habits: [] })
            : (state.data.habits || { schema: 'maus-habits-1', habits: [] });
          state.uiDrafts.habitsJson = JSON.stringify(activeDoc, null, 2);
        }
        if (opts.resetFilters) {
          state.habitFilters = { query: '', trigger: 'all', status: 'all', tag: '', page: 1 };
        } else if (typeof opts.tag === 'string') {
          state.habitFilters = { ...state.habitFilters, tag: opts.tag.trim().toLowerCase(), page: 1 };
        }
        state.openDrawers.habitFormOpen = Boolean(opts.openForm);
        if (opts.openForm) {
          state.uiDrafts.habitForm = emptyHabitForm();
        }
      } else {
        state.openDrawers.habitFormOpen = false;
        state.uiDrafts.habitForm = emptyHabitForm();
      }
      emit();
    },

    setConfirmDeletePack(packId) {
      state.confirmDeletePackId = packId || '';
      emit();
    },

    reportValidationError(msg) {
      state.errorMessage = String(msg || tr('Check what you entered.'));
      emit();
    },

    editHabitIntoForm(habit, scope = '') {
      if (!habit) {
        state.uiDrafts.habitForm = emptyHabitForm();
        state.openDrawers.habitFormOpen = false;
        state.pendingScrollTarget = '';
      } else {
        state.openDrawers.habitsModal = true;
        state.openDrawers.habitFormOpen = true;
        state.uiDrafts.habitForm = {
          editingId: habit.id || '',
          editingScope: scope || state.spokespersonScope || 'global',
          trigger: habit.trigger || 'report',
          rule: habit.rule || '',
          user_phrase_hint: habit.user_phrase_hint || '',
          tags: Array.isArray(habit.tags) ? habit.tags.join(', ') : '',
          scale: habit.scale || 'any',
        };
        if (habit.user_phrase_hint || (habit.trigger && habit.trigger !== 'report') || (habit.tags || []).length || (habit.scale && habit.scale !== 'any')) {
          state.openDrawers.habitAdvancedDrawer = true;
        }
        state.pendingScrollTarget = 'habit-form';
      }
      emit();
    },

    setSpokespersonScope(scope) {
      const next = scope === 'project' ? 'project' : 'global';
      state.spokespersonScope = next;
      state.habitFilters = { ...state.habitFilters, tag: '', page: 1 };
      state.uiDrafts.habitForm = emptyHabitForm();
      const activeDoc = next === 'project'
        ? (state.data.project_habits || { schema: 'maus-project-prefs-1', habits: [] })
        : (state.data.habits || { schema: 'maus-habits-1', habits: [] });
      state.uiDrafts.habitsJson = JSON.stringify(activeDoc, null, 2);
      emit();
    },

    setHabitFilter(patch) {
      if (!patch || typeof patch !== 'object') return;
      const resetsPage = ('query' in patch) || ('trigger' in patch) || ('status' in patch) || ('tag' in patch);
      state.habitFilters = {
        ...state.habitFilters,
        ...patch,
        page: resetsPage ? 1 : Math.max(1, Number(patch.page) || state.habitFilters.page || 1),
      };
      emit();
    },

    resetHabitFilters() {
      state.habitFilters = { query: '', trigger: 'all', status: 'all', tag: '', page: 1 };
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

    setSlideIndex(idx, total = 4) {
      const cap = Math.max(1, Number(total) || 4);
      const clamped = Math.max(0, Math.min(cap - 1, Number(idx) || 0));
      state.slideIndex = clamped;
      emit();
    },

    stepSlide(delta, total = 4) {
      const cap = Math.max(1, Number(total) || 4);
      actions.setSlideIndex((state.slideIndex + delta + cap) % cap, cap);
    },

    setPreviewTheme(theme, persist = false) {
      const next = theme === 'dark' ? 'dark' : 'light';
      const myEpoch = ++mutationEpoch;
      state.previewTheme = next;
      if (persist) localThemeOverride = next;
      if (state.data.prefs) {
        state.data.prefs = { ...state.data.prefs, studio_theme: next };
      }
      emit();
      if (persist && typeof adapter.savePrefs === 'function') {
        adapter.savePrefs({
          report: state.data.prefs?.report || 'plain',
          ask: state.data.prefs?.ask || 'brief',
          studio_theme: next,
        }).then(() => {
          if (mutationEpoch === myEpoch) localThemeOverride = '';
        }).catch(() => {
          if (mutationEpoch === myEpoch) localThemeOverride = next;
        });
      }
    },

    setSpecimenTheme(theme) {
      state.specimenTheme = theme === 'dark' ? 'dark' : 'light';
      emit();
    },

    setSkin(skin, persist = true) {
      if (['mineral', 'atelier', 'kinetic', 'editorial', 'workbench'].includes(skin)) {
        const myEpoch = ++mutationEpoch;
        state.activeSkin = skin;
        localSkinOverride = skin;
        if (state.data.taste_profile) {
          state.data.taste_profile = { ...state.data.taste_profile, studio_skin: skin };
        }
        emit();
        if (persist && typeof adapter.saveTasteProfile === 'function') {
          adapter.saveTasteProfile({
            studio_skin: skin,
            workspace_path: state.data.project?.workspace_path || '',
          }).then((res) => {
            if (mutationEpoch !== myEpoch) return;
            localSkinOverride = '';
            if (res && res.state) {
              applyServerState(res.state);
              emit();
            }
          }).catch(() => {
            if (mutationEpoch !== myEpoch) return;
            localSkinOverride = skin;
            setAutoToast(tr('Theme changed for now. If it is not remembered after a restart, reload the panel or restart the plugin service.'));
            emit();
          });
        }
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

    setModeFilter(mode) {
      state.modeFilter = mode || 'all';
      emit();
    },

    setTagFilter(tag) {
      const next = String(tag || '').trim();
      state.tagFilter = state.tagFilter === next ? '' : next;
      if (state.tagFilter) {
        state.categoryFilter = 'all';
      }
      emit();
    },

    setSearchQuery(q) {
      state.searchQuery = String(q || '');
      emit();
    },

    resetFilters() {
      state.categoryFilter = 'all';
      state.sourceFilter = 'all';
      state.modeFilter = 'all';
      state.tagFilter = '';
      state.searchQuery = '';
      emit();
    },

    toggleDraftLibrary(libId) {
      if (!libId) return;
      if (state.draftLibraryIds.includes(libId)) {
        state.draftLibraryIds = state.draftLibraryIds.filter((x) => x !== libId);
      } else {
        state.draftLibraryIds = [...state.draftLibraryIds, libId];
      }
      emit();
    },

    clearDraftSelection() {
      state.draftPackIds = [];
      state.draftLibraryIds = [];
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
      state.uiDrafts.draftCountRaw = String(state.draftCount);
      emit();
    },

    clearError() {
      state.errorMessage = '';
      emit();
    },

    showToast(msg) {
      setAutoToast(msg);
      emit();
    },

    applyHostState(payload) {
      if (!payload || typeof payload !== 'object') return;
      const next = payload.state && typeof payload.state === 'object' ? payload.state : payload;
      if (!next || typeof next !== 'object') return;
      applyServerState(next);
      state.statusText = adapter.isStandalone ? tr('Standalone preview') : tr('Synced');
      emit();
    },

    closeCopyFallbackModal() {
      state.copyFallbackModal = null;
      emit();
    },

    async deliverPrompt(text, label = tr('command'), opts = {}) {
      const content = String(text || '').trim();
      if (!content) return { ok: false, method: 'empty' };
      const mySeq = ++deliverSeq;
      const isQuick = opts?.mode === 'quick';
      state.errorMessage = '';

      if (isQuick && state.data.quick_chat_backend === 'conversation_service' && typeof adapter.launchQuickChat === 'function') {
        try {
          const title = String(opts.title || label || tr('MAUS quick task')).slice(0, 80);
          const extraTags = Array.isArray(opts.tags) ? opts.tags.filter((t) => typeof t === 'string' && t.trim()) : [];
          const quickRes = await adapter.launchQuickChat({
            prompt: content,
            title,
            tags: ['maus-quick', ...extraTags].slice(0, 8),
            model: opts.model || 'flash',
          });
          if (mySeq !== deliverSeq) return { ok: false, method: 'cancelled' };
          if (quickRes && quickRes.ok) {
            state.copyFallbackModal = null;
            state.recentQuickChats = [
              {
                title,
                label: String(label || title),
                method: 'quick-conversation',
                conversationId: quickRes.conversation_id || '',
                at: new Date().toTimeString().slice(0, 5),
              },
              ...state.recentQuickChats,
            ].slice(0, 5);
            setAutoToast(tr('Started a separate chat “{title}” in the background. Close it once the result is saved.', { title }));
            emit();
            return {
              ok: true,
              method: 'quick-conversation',
              ...(quickRes.conversation_id ? { conversationId: quickRes.conversation_id } : {}),
            };
          }
        } catch {
          if (mySeq !== deliverSeq) return { ok: false, method: 'cancelled' };
        }
      }

      if (typeof adapter.sendMessage === 'function') {
        const sendTargets = isQuick ? ['new', 'current'] : ['current'];
        const chosenCh = (state.targetChannels || []).find((c) => c.id === state.selectedChannelId && c.drain_ready);
        for (const target of sendTargets) {
          try {
            const hostRes = await adapter.sendMessage(content, { target, targetChannelId: chosenCh ? chosenCh.id : '' });
            if (mySeq !== deliverSeq) return { ok: false, method: 'cancelled' };
            if (hostRes && hostRes.ok) {
              state.copyFallbackModal = null;
              if (target === 'new') {
                const title = String(opts.title || label || tr('Separate chat')).slice(0, 80);
                state.recentQuickChats = [
                  {
                    title,
                    label: String(label || title),
                    method: 'host-new',
                    conversationId: hostRes.conversationId || '',
                    at: new Date().toTimeString().slice(0, 5),
                  },
                  ...state.recentQuickChats,
                ].slice(0, 5);
              }
              const chHint = chosenCh && !chosenCh.is_self ? tr(' (delivered to {host})', { host: chosenCh.host }) : '';
              setAutoToast(
                target === 'new'
                  ? tr('Started “{label}” in a separate chat, without touching this one.', { label })
                  : tr('Sent “{label}” to the current chat{chHint}.', { label, chHint }),
              );
              emit();
              return {
                ok: true,
                method: target === 'new' ? 'host-new' : 'host',
                ...(hostRes.conversationId ? { conversationId: hostRes.conversationId } : {}),
              };
            }
          } catch {
            if (mySeq !== deliverSeq) return { ok: false, method: 'cancelled' };
          }
        }
      }

      if (typeof adapter.copyText === 'function') {
        try {
          const copied = await adapter.copyText(content);
          if (mySeq !== deliverSeq) return { ok: false, method: 'cancelled' };
          if (copied) {
            state.copyFallbackModal = null;
            const prefH = state.data.prefs?.preferred_harness || 'auto';
            const targetHint = { claude: 'Claude Code', codex: 'Codex', antigravity: 'Antigravity' }[prefH] || '';
            setAutoToast(
              isQuick
                ? tr('Copied “{label}”. Start a new chat (no project needed), paste and send; the result is saved to Studio.', { label })
                : tr('Copied “{label}”{x2}. Paste it into the chat to send.', { label, x2: targetHint ? tr(' (for {targetHint})', { targetHint }) : '' }),
            );
            emit();
            return { ok: true, method: 'clipboard' };
          }
        } catch {
          if (mySeq !== deliverSeq) return { ok: false, method: 'cancelled' };
        }
      }
      if (mySeq !== deliverSeq) return { ok: false, method: 'cancelled' };
      const prefH = state.data.prefs?.preferred_harness || 'auto';
      const targetHint = { claude: 'Claude Code', codex: 'Codex', antigravity: 'Antigravity' }[prefH] || tr('the assistant');
      state.copyFallbackModal = {
        label: String(label || tr('command')),
        text: content,
        reason: isQuick
          ? tr('This side view cannot send messages. Copy the text below, start a new chat (no project needed), paste and send:')
          : tr('Not connected to a chat. Copy the text below and send it to {targetHint}:', { targetHint }),
      };
      emit();
      return { ok: false, method: 'modal' };
    },

    async openExternalUrl(url) {
      if (typeof url !== 'string' || !url.trim() || !isSafeHttpsUrl(url)) {
        state.errorMessage = tr('Only safe https:// links can be opened.');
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
        label: tr('Official link'),
        text: url.trim(),
        reason: tr('A browser cannot be opened from here. Copy the link below:'),
      };
      emit();
      return { ok: false, method: 'modal' };
    },

    async refreshWorkspace(workspacePath) {
      const targetWs = String(workspacePath ?? state.data.project.workspace_path ?? '').trim();
      state.statusText = tr('Loading…');
      state.errorMessage = '';
      emit();
      try {
        const res = (targetWs && typeof adapter.selectProject === 'function')
          ? await adapter.selectProject(targetWs)
          : await adapter.getState(targetWs);
        if (res && res.state) applyServerState(res.state);
        state.statusText = adapter.isStandalone ? tr('Standalone preview') : tr('Synced');
        emit();
      } catch (err) {
        state.statusText = tr('Could not read');
        state.errorMessage = err?.message || tr('Could not read the workspace.');
        emit();
      }
    },

    async selectProject(workspacePath) {
      const targetWs = String(workspacePath || '').trim();
      if (!targetWs) {
        state.errorMessage = tr('Select or enter a project folder first.');
        emit();
        return { ok: false, error: state.errorMessage };
      }
      state.statusText = tr('Switching…');
      state.errorMessage = '';
      emit();
      try {
        const res = typeof adapter.selectProject === 'function'
          ? await adapter.selectProject(targetWs)
          : await adapter.getState(targetWs);
        if (res && res.state) applyServerState(res.state);
        state.uiDrafts.workspacePath = state.data.project?.workspace_path || targetWs;
        state.uiDrafts.habitForm = emptyHabitForm();
        state.uiDrafts.habitsJson = '';
        state.uiDrafts.gitignoreDraft = null;
        state.statusText = adapter.isStandalone ? tr('Standalone preview') : tr('Synced');
        setAutoToast(tr('Switched to project “{x1}”', { x1: state.data.project?.workspace_path?.split('/').filter(Boolean).pop() || targetWs }));
        emit();
        return { ok: true };
      } catch (err) {
        state.statusText = tr('Could not switch');
        state.errorMessage = err?.message || tr('Could not switch projects.');
        emit();
        return { ok: false, error: state.errorMessage };
      }
    },

    async removeProject(workspacePath) {
      const targetWs = String(workspacePath || '').trim();
      if (!targetWs || typeof adapter.removeProject !== 'function') return { ok: false };
      state.statusText = tr('Removing…');
      state.errorMessage = '';
      emit();
      try {
        const res = await adapter.removeProject(targetWs);
        if (res && res.state) applyServerState(res.state);
        state.uiDrafts.workspacePath = state.data.project?.workspace_path || '';
        state.uiDrafts.habitForm = emptyHabitForm();
        state.uiDrafts.habitsJson = '';
        state.uiDrafts.gitignoreDraft = null;
        state.statusText = adapter.isStandalone ? tr('Standalone preview') : tr('Synced');
        setAutoToast(tr('Removed from your projects.'));
        emit();
        return { ok: true };
      } catch (err) {
        state.statusText = tr('Could not remove');
        state.errorMessage = err?.message || tr('Could not remove the project.');
        emit();
        return { ok: false, error: state.errorMessage };
      }
    },

    async bindLiveSession(workspacePath = '') {
      if (typeof adapter.bindLiveSession !== 'function') return { ok: false };
      state.statusText = tr('Adding…');
      state.errorMessage = '';
      emit();
      try {
        const res = await adapter.bindLiveSession(workspacePath);
        if (res && res.state) applyServerState(res.state);
        state.uiDrafts.editingProjectPath = '';
        state.uiDrafts.workspacePath = state.data.project?.workspace_path || workspacePath || '';
        const name = state.data.project?.workspace_path?.split('/').filter(Boolean).pop() || tr('Current project');
        state.statusText = adapter.isStandalone ? tr('Standalone preview') : tr('Added@@project');
        setAutoToast(tr('Added the current chat’s project “{name}”.', { name }));
        emit();
        return { ok: true };
      } catch (err) {
        state.statusText = tr('Could not add');
        state.errorMessage = err?.message || tr('Could not add the current chat’s project.');
        emit();
        return { ok: false, error: state.errorMessage };
      }
    },

    async syncStudioState(opts = {}) {
      if (typeof adapter.getState !== 'function') return { ok: false };
      const silent = Boolean(opts?.silent);
      const background = Boolean(opts?.background);
      if (syncInFlight) {
        if (background) return syncInFlight;
        try {
          await syncInFlight;
        } catch {
          // Proceed with explicit sync after in-flight background poll settles.
        }
      }
      const prevWs = state.data.project?.workspace_path || '';
      const prevFp = computeSyncFingerprint(state.data);
      if (!silent) {
        state.statusText = tr('Syncing…');
        state.errorMessage = '';
        emit();
      }
      const task = (async () => {
        const startEpoch = mutationEpoch;
        try {
          const res = await adapter.getState('', silent && background ? lastStateRev : '');
          if (mutationEpoch !== startEpoch) {
            return { ok: true, stale: true };
          }
          if (res && res.unchanged) {
            if (typeof res.state_rev === 'string') lastStateRev = res.state_rev;
            return { ok: true, unchanged: true };
          }
          if (res && res.state) {
            if (silent && background && computeSyncFingerprint(res.state) === prevFp) {
              return { ok: true, unchanged: true };
            }
            applyServerState(res.state);
          }
          state.statusText = adapter.isStandalone ? tr('Standalone preview') : tr('Synced');
          const nextWs = state.data.project?.workspace_path || '';
          const focused = state.data.focused_conversation || {};
          if (nextWs && nextWs !== prevWs) {
            state.uiDrafts.workspacePath = nextWs;
            const shortName = nextWs.split('/').filter(Boolean).pop() || nextWs;
            setAutoToast(tr('Switched to the active chat’s project “{shortName}”.', { shortName }));
          } else if (!nextWs && prevWs && focused.in_index && !focused.has_project) {
            state.uiDrafts.workspacePath = '';
            const titleHint = focused.title ? ` “${focused.title}”` : '';
            setAutoToast(tr('Switched to a chat without a project{titleHint}.', { titleHint }));
          } else if (!silent) {
            setAutoToast(
              state.data.live_session?.workspace_path
                ? tr('Found the active chat’s project “{name}”.', { name: state.data.live_session.name || state.data.live_session.workspace_path })
                : tr('State synced.'),
            );
          }
          emit();
          return { ok: true };
        } catch (err) {
          if (!silent) {
            state.statusText = tr('Could not sync');
            state.errorMessage = err?.message || tr('Could not refresh the chat state.');
            emit();
          }
          return { ok: false, error: err?.message || tr('Could not refresh the chat state.') };
        }
      })();
      syncInFlight = task;
      try {
        return await task;
      } finally {
        if (syncInFlight === task) syncInFlight = null;
      }
    },

    async setAutoFollow(enabled) {
      if (typeof adapter.setAutoFollow !== 'function') return { ok: false };
      const flag = Boolean(enabled);
      return runOptimistic(
        () => {
          state.data.auto_follow_session = flag;
        },
        () => adapter.setAutoFollow(flag, state.data.project?.workspace_path || ''),
        flag ? tr('Auto-follow on') : tr('Pinned to this project'),
      ).then((res) => {
        if (res.ok) {
          setAutoToast(flag ? tr('On: the panel follows your latest active chat.') : tr('Off: the panel stays on the selected project.'));
          emit();
        }
        return res;
      });
    },

    startRenamePack(pack) {
      if (!pack || pack.source !== 'personal') return;
      state.uiDrafts.renamingPackId = pack.id;
      state.uiDrafts.renamePackValue = pack.name || '';
      emit();
    },

    cancelRenamePack() {
      state.uiDrafts.renamingPackId = '';
      state.uiDrafts.renamePackValue = '';
      emit();
    },

    async renamePersonalPack(packId, newName) {
      const cleanName = String(newName || '').replace(/[\r\n\t]+/g, ' ').trim().slice(0, 80);
      if (!cleanName) {
        state.errorMessage = tr('Enter a new style name first.');
        emit();
        return { ok: false, error: state.errorMessage };
      }
      if (typeof adapter.renamePersonalPack !== 'function') return { ok: false };
      const res = await runOptimistic(
        () => {
          state.data.packs = (state.data.packs || []).map((p) => (
            (p.id === packId && p.source === 'personal') ? { ...p, name: cleanName } : p
          ));
        },
        () => adapter.renamePersonalPack(packId, cleanName, state.data.project?.workspace_path || ''),
        tr('Style renamed'),
      );
      if (res.ok) {
        state.uiDrafts.renamingPackId = '';
        state.uiDrafts.renamePackValue = '';
        setAutoToast(tr('Style renamed to “{cleanName}”.', { cleanName }));
        emit();
      }
      return res;
    },

    startEditProject(proj) {
      if (!proj?.workspace_path) return;
      state.uiDrafts.editingProjectPath = proj.workspace_path;
      state.uiDrafts.projectEditForm = {
        name: proj.name || '',
        note: proj.note || '',
      };
      emit();
    },

    cancelEditProject() {
      state.uiDrafts.editingProjectPath = '';
      state.uiDrafts.projectEditForm = { name: '', note: '' };
      emit();
    },

    async updateProject(payload) {
      if (typeof adapter.updateProject !== 'function') return { ok: false };
      return runOptimistic(
        null,
        () => adapter.updateProject(payload),
        tr('Projects updated'),
      ).then((res) => {
        if (res.ok) {
          state.uiDrafts.editingProjectPath = '';
          state.uiDrafts.projectEditForm = { name: '', note: '' };
          setAutoToast(tr('Project name or pin saved.'));
          emit();
        }
        return res;
      });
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
        state.errorMessage = err?.message || tr('Could not read the style details.');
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
        tr('Communication preferences saved'),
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

    async saveTasteProfile(nextTaste, { clearTraitField = '', statusText = tr('Taste saved') } = {}) {
      const payload = {
        ...nextTaste,
        workspace_path: state.data.project.workspace_path || '',
      };
      const res = await runOptimistic(
        () => {
          state.data.taste_profile = { ...state.data.taste_profile, ...nextTaste };
        },
        () => adapter.saveTasteProfile(payload),
        statusText,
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
            extraction_mode: t.extraction_mode === 'maus_light' ? 'maus_light' : 'board_first',
            companion_skill_mode: t.companion_skill_mode === 'collaborate' ? 'collaborate' : 'maus_only',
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
        tr('Habits saved'),
      );
      if (res.ok) {
        state.uiDrafts.habitsJson = JSON.stringify(state.data.habits, null, 2);
        if (resetForm || (state.uiDrafts.habitForm.editingId && !nextHabitsList.some((x) => x.id === state.uiDrafts.habitForm.editingId))) {
          state.uiDrafts.habitForm = emptyHabitForm();
          state.openDrawers.habitFormOpen = false;
        }
        emit();
      }
      return res;
    },

    async saveProjectHabits(nextHabitsList, { resetForm = false } = {}) {
      const ws = state.data.project?.workspace_path || '';
      if (!ws) {
        state.errorMessage = tr('Choose a workspace under “Current project” before saving project habits.');
        emit();
        return { ok: false, error: state.errorMessage };
      }
      for (const h of nextHabitsList) {
        const err = validateHabit(h);
        if (err) {
          state.errorMessage = err;
          emit();
          return { ok: false, error: err };
        }
      }
      const expectedConvId = state.data.focused_conversation?.conversation_id || '';
      const res = await runOptimistic(
        () => {
          state.data.project_habits = { ...state.data.project_habits, habits: nextHabitsList };
        },
        () => adapter.saveProjectHabits(ws, nextHabitsList, expectedConvId),
        tr('Project habits saved'),
      );
      if (res.ok) {
        state.uiDrafts.habitsJson = JSON.stringify(state.data.project_habits, null, 2);
        if (resetForm || (state.uiDrafts.habitForm.editingId && !nextHabitsList.some((x) => x.id === state.uiDrafts.habitForm.editingId))) {
          state.uiDrafts.habitForm = emptyHabitForm();
          state.openDrawers.habitFormOpen = false;
        }
        emit();
      }
      return res;
    },

    async saveSpokespersonConfig(patch = {}) {
      if (typeof adapter.saveSpokespersonConfig !== 'function') return { ok: false };
      const payload = {
        ...patch,
        workspace_path: state.data.project?.workspace_path || '',
      };
      const res = await runOptimistic(
        () => {
          if (patch.memory_provider) {
            state.data.habits = { ...state.data.habits, memory_provider: patch.memory_provider };
            state.data.spokesperson = { ...state.data.spokesperson, memory_provider: patch.memory_provider };
          }
        },
        () => adapter.saveSpokespersonConfig(payload),
        tr('Memory settings updated'),
      );
      if (res.ok) {
        setAutoToast(tr('Settings saved.'));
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
        tr('Tool saved to your list'),
      );
      if (res.ok) {
        setAutoToast(tr('Tool saved to your list. You can use it from the installed tools above.'));
        if (resetForm) state.uiDrafts.customToolForm = emptyCustomToolForm();
        emit();
      }
      return res;
    },

    async quickRegisterHostPlugin(plugin) {
      if (!plugin || typeof plugin !== 'object' || !plugin.id) {
        return { ok: false, error: tr('Invalid plugin information.') };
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
        setAutoToast(tr('“{name}” is already in your tools.', { name }));
        emit();
        return { ok: true, alreadyRegistered: true };
      }
      const hintText = String(plugin.displayDesc || plugin.description || '').trim().slice(0, 120);
      const entry = {
        id,
        name,
        category,
        pricing: tr('Installed extension'),
        probe_mcp_keywords: [rawId.toLowerCase()],
        probe_bins: [],
        capabilities: [category],
        quick_prompts: [tr('Please use the installed “{name}” plugin to help with the current project', { name })],
        onboarding_hint: hintText || tr('Detected automatically; the assistant can use it any time'),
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
        tr('Tool entry removed'),
      );
    },

    async saveDesignLibraries(nextLibs, { resetForm = false } = {}) {
      for (const lib of nextLibs) {
        const err = validateDesignLibrary(lib);
        if (err) {
          state.errorMessage = err;
          emit();
          return { ok: false, error: err };
        }
      }
      const res = await runOptimistic(
        () => {
          state.data.design_libraries = { ...state.data.design_libraries, libraries: nextLibs };
        },
        () => adapter.saveDesignLibraries(nextLibs, state.data.project.workspace_path || ''),
        tr('Design libraries saved'),
      );
      if (res.ok) {
        if (resetForm) {
          state.uiDrafts.libraryForm = { toolId: '', name: '', location: '', tags: '', note: '' };
          state.openDrawers.linkLibraryDrawer = false;
        }
        setAutoToast(tr('Design library saved. The assistant reads it directly when designing; your files are not copied.'));
        emit();
      }
      return res;
    },

    async updatePackTags(packId, nextCustomTags) {
      if (!packId || typeof adapter.updatePackTags !== 'function') return { ok: false };
      const cleanTags = [];
      const seen = new Set();
      for (const raw of (nextCustomTags || [])) {
        const t = String(raw || '').trim().slice(0, 24);
        if (t && !seen.has(t.toLowerCase())) {
          seen.add(t.toLowerCase());
          cleanTags.push(t);
        }
      }
      const res = await runOptimistic(
        () => {
          state.data.packs = (state.data.packs || []).map((p) => {
            if (p.id === packId && p.source === 'personal') {
              return { ...p, tags: { ...(p.tags || {}), custom: cleanTags } };
            }
            return p;
          });
        },
        () => adapter.updatePackTags(packId, cleanTags, state.data.project.workspace_path || ''),
        tr('Tags updated'),
      );
      if (res.ok) {
        state.uiDrafts.newPackTag = '';
        setAutoToast(tr('Style tags updated, along with the style filters.'));
        emit();
      }
      return res;
    },

    async cloneBuiltinToPersonal(pack) {
      if (!pack || !pack.id) return { ok: false };
      state.errorMessage = '';
      state.statusText = tr('Saving to your styles…');
      emit();
      try {
        const prevKey = packKeyOf(pack);
        const prevDetail = state.packDetails[prevKey] || state.packDetails[pack.id] || null;
        const exp = await adapter.exportPackBundle(pack.id, pack.source || 'builtin');
        if (!exp?.bundle_json) throw new Error(tr('Could not read the preset.'));
        let exportedBundle = {};
        try {
          exportedBundle = JSON.parse(exp.bundle_json) || {};
        } catch {
          exportedBundle = {};
        }
        const imp = await adapter.importPackBundle(exp.bundle_json, state.data.project.workspace_path || '');
        if (imp && imp.state) applyServerState(imp.state);
        const personalKey = `personal:${pack.id}`;
        const seededDesign = exportedBundle.design_md || prevDetail?.design_md || '';
        const seededSpecimen = exportedBundle.specimen_html || prevDetail?.specimen_html || '';
        if (seededDesign || seededSpecimen) {
          state.packDetails[personalKey] = {
            design_md: seededDesign,
            specimen_html: seededSpecimen,
          };
        } else {
          delete state.packDetails[personalKey];
        }
        state.selectedPackId = personalKey;
        if (!state.packDetails[personalKey]) {
          await actions.loadPackDetail(personalKey);
        }
        state.statusText = adapter.isStandalone ? tr('Standalone preview') : tr('Saved to your styles');
        setAutoToast(tr('Saved to your personal styles. You can now add tags below.'));
        emit();
        return { ok: true };
      } catch (err) {
        state.statusText = tr('That did not work');
        state.errorMessage = err?.message || tr('Could not save to your styles.');
        emit();
        return { ok: false, error: state.errorMessage };
      }
    },

    async getStructure() {
      const ws = state.data.project.workspace_path;
      const result = await adapter.getStructure(ws);
      return ws === state.data.project.workspace_path ? result : null;
    },

    async runStructure() {
      if (!adapter.runStructure) return { ok: false, error: tr('Run checks from a Studio connected to a project') };
      return runOptimistic(null, () => adapter.runStructure(state.data.project.workspace_path), tr('Structure check updated'));
    },

    async toggleProjectModule(moduleName, enabled, mode) {
      if (state.data.project.sealed) {
        state.errorMessage = tr('This project is sealed (read-only) and cannot be changed directly.');
        emit();
        return { ok: false, error: state.errorMessage };
      }
      const expectedConvId = state.data.focused_conversation?.conversation_id || '';
      return runOptimistic(null,
        () => adapter.toggleProjectModule(state.data.project.workspace_path, moduleName, enabled, expectedConvId, mode),
        tr('Project rules updated'));
    },

    async requestProjectTier(tier, cancel = false) {
      const ws = state.data.project?.workspace_path || '';
      if (!ws || typeof adapter.requestProjectTier !== 'function') return { ok: false };
      try {
        const res = await adapter.requestProjectTier(ws, tier, state.data.focused_conversation?.conversation_id || '', cancel);
        if (res?.state) applyServerState(res.state);
        emit();
        return { ok: true };
      } catch (err) {
        state.errorMessage = err?.message || tr('Could not save the level.');
        emit();
        return { ok: false, error: state.errorMessage };
      }
    },

    async syncGitignore({ ignore_artifacts, ignore_preferences, ignore_deferred, custom_entries = [] } = {}) {
      const ws = state.data.project?.workspace_path || '';
      if (!ws) {
        state.errorMessage = tr('Select or open a project folder first.');
        emit();
        return { ok: false, error: state.errorMessage };
      }
      if (typeof adapter.syncGitignore !== 'function') {
        state.errorMessage = tr('This connection cannot sync .gitignore directly.');
        emit();
        return { ok: false, error: state.errorMessage };
      }
      const res = await runMutation(
        () => {},
        () => adapter.syncGitignore({
          workspace_path: ws,
          ignore_artifacts: Boolean(ignore_artifacts),
          ignore_preferences: Boolean(ignore_preferences),
          ignore_deferred: Boolean(ignore_deferred),
          custom_entries: Array.isArray(custom_entries) ? custom_entries : [],
        }),
        tr('MAUS ignore rules in .gitignore synced'),
      );
      if (res?.ok) {
        state.uiDrafts.gitignoreDraft = null;
        emit();
      }
      return res;
    },

    async importPackBundle(bundleJson) {
      const res = await runOptimistic(
        null,
        () => adapter.importPackBundle(bundleJson, state.data.project.workspace_path || ''),
        tr('Saved to personal styles'),
      );
      if (res.ok) {
        if (res.pack_id) delete state.packDetails[`personal:${res.pack_id}`];
        state.uiDrafts.bundleImport = '';
        setAutoToast(tr('Saved to your personal styles. Find it under Personal.'));
        emit();
      }
      return res;
    },

    async exportMausProfile({ save = false } = {}) {
      if (typeof adapter.exportMausProfile !== 'function') return { ok: false, error: tr('Portable profiles cannot be exported here.') };
      try {
        const res = await adapter.exportMausProfile(save ? { save: true } : {});
        if (!res?.bundle_json) return { ok: false, error: tr('Could not export the portable profile.') };
        return { ok: true, bundle_json: res.bundle_json, summary: res.summary || {}, saved_path: typeof res.saved_path === 'string' ? res.saved_path : '' };
      } catch (err) {
        return { ok: false, error: err?.message || tr('Could not export the portable profile.') };
      }
    },

    canRevealProfileBackup() {
      return typeof adapter.revealProfileBackup === 'function';
    },

    async revealProfileBackup(path) {
      if (typeof adapter.revealProfileBackup !== 'function') return { ok: false };
      try {
        await adapter.revealProfileBackup(path);
        return { ok: true };
      } catch (err) {
        return { ok: false, error: err?.message || tr('Could not open the file manager.') };
      }
    },

    async importMausProfile(bundleJson, mode = 'merge', dryRun = false) {
      if (typeof adapter.importMausProfile !== 'function') return { ok: false, error: tr('Portable profiles cannot be imported here.') };
      const text = String(bundleJson ?? '').trim();
      if (!text) return { ok: false, error: tr('Choose or paste a portable profile first.') };
      try {
        const res = await adapter.importMausProfile({
          bundle_json: text,
          mode,
          dry_run: Boolean(dryRun),
          workspace_path: state.data.project?.workspace_path || '',
        });
        if (res?.state) {
          applyServerState(res.state);
          emit();
        }
        return { ok: true, summary: res?.summary || null };
      } catch (err) {
        return { ok: false, error: err?.message || tr('Could not import the portable profile.') };
      }
    },

    async buildIssueReport(description, category = 'other') {
      if (typeof adapter.buildIssueReport !== 'function') return { ok: false, error: tr('Issue reports cannot be generated here.') };
      const text = String(description ?? '').trim();
      if (!text) return { ok: false, error: tr('Describe the problem in a sentence first.') };
      try {
        const res = await adapter.buildIssueReport({
          description: text,
          category,
          workspace_path: state.data.project?.workspace_path || '',
        });
        if (!res?.body) return { ok: false, error: tr('Could not generate the issue report.') };
        return { ok: true, title: res.title, body: res.body, url: res.url, body_in_url: res.body_in_url !== false };
      } catch (err) {
        return { ok: false, error: err?.message || tr('Could not generate the issue report.') };
      }
    },

    async exportPackBundle(packId, source) {
      state.errorMessage = '';
      state.statusText = tr('Exporting…');
      emit();
      try {
        const res = await adapter.exportPackBundle(packId, source);
        state.lastExportBundleJson = res?.bundle_json || '';
        state.lastExportPackKey = `${source || 'builtin'}:${packId}`;
        state.uiDrafts.bundleImport = state.lastExportBundleJson;
        state.openDrawers.bundleDrawer = true;
        state.pendingScrollTarget = 'bundle-drawer';
        state.statusText = tr('Exported');
        setAutoToast(tr('Style exported to the box below. Copy it, or adjust it and save it as your own.'));
        emit();
        return state.lastExportBundleJson;
      } catch (err) {
        state.statusText = tr('Could not export');
        state.errorMessage = err?.message || tr('Could not export the style.');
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
        tr('Personal style deleted'),
      );
      if (res.ok) {
        delete state.packDetails[delKey];
        setAutoToast(tr('Permanently removed from your personal styles.'));
        emit();
      }
      return res;
    },

    async loadCanvas() {
      const ws = state.data.project?.workspace_path || '';
      if (!ws || typeof adapter.getCanvasState !== 'function') {
        state.canvas = { ws, drafts: [], annotations: {}, loaded: Boolean(ws) };
        emit();
        return { ok: false };
      }
      const seq = ++canvasSeq;
      try {
        const res = await adapter.getCanvasState(ws);
        if (seq !== canvasSeq) return { ok: false, method: 'cancelled' };
        state.canvas = {
          ws,
          drafts: Array.isArray(res?.drafts) ? res.drafts : [],
          annotations: (res?.annotations && typeof res.annotations === 'object') ? res.annotations : {},
          loaded: true,
        };
        emit();
        return { ok: true };
      } catch (err) {
        if (seq !== canvasSeq) return { ok: false, method: 'cancelled' };
        state.canvas = { ...state.canvas, ws, loaded: true };
        state.errorMessage = err?.message || tr('Could not read the canvas.');
        emit();
        return { ok: false, error: state.errorMessage };
      }
    },

    async readDraftPreview(draftId) {
      const ws = state.canvas.ws || state.data.project?.workspace_path || '';
      const draft = state.canvas.drafts.find((d) => d.id === draftId);
      if (!ws || !draft || typeof adapter.readDraftPreview !== 'function') return null;
      const key = `${ws}|${draftId}|${draft.updated_at || ''}`;
      if (previewCache.has(key)) return previewCache.get(key);
      try {
        const res = await adapter.readDraftPreview(ws, draftId);
        const out = res?.kind === 'image' && typeof res.data_url === 'string' && /^data:image\/(png|jpeg|webp|gif|svg\+xml);base64,[A-Za-z0-9+/=]+$/.test(res.data_url)
          ? { kind: 'image', dataUrl: res.data_url }
          : (typeof res?.html === 'string' ? { kind: 'html', html: res.html } : null);
        if (out) previewCache.set(key, out);
        return out;
      } catch (err) {
        return { kind: 'error', message: err?.message || tr('Could not read the preview.') };
      }
    },

    async readShot(path) {
      const ws = state.data.project?.workspace_path || '';
      if (!ws || typeof adapter.readShot !== 'function') return '';
      try {
        const res = await adapter.readShot(ws, path);
        return /^data:image\/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+$/.test(res?.data_url || '') ? res.data_url : '';
      } catch {
        return '';
      }
    },

    // target pins the save to the workspace/viewport the editor was opened on, so a project switch
    // in the middle of an edit cannot redirect the note onto another project's draft.
    async saveCanvasAnnotations(draftId, annotations, target = null) {
      const ws = target?.workspacePath || state.canvas.ws;
      if (ws !== state.canvas.ws) {
        if (!ws || !target?.viewport || typeof adapter.saveCanvasAnnotations !== 'function') return { ok: false };
        try {
          await adapter.saveCanvasAnnotations({ workspace_path: ws, draft_id: draftId, viewport: target.viewport, annotations });
          return { ok: true };
        } catch (err) {
          state.errorMessage = err?.message || tr('Could not save the notes.');
          emit();
          return { ok: false, error: state.errorMessage };
        }
      }
      const draft = state.canvas.drafts.find((d) => d.id === draftId);
      if (!ws || !draft || typeof adapter.saveCanvasAnnotations !== 'function') return { ok: false };
      const prev = state.canvas.annotations[draftId] || [];
      const sent = prev.filter((a) => a.sent);
      state.canvas.annotations = { ...state.canvas.annotations, [draftId]: [...sent, ...annotations.map((a) => ({ ...a, sent: false }))] };
      emit();
      try {
        const res = await adapter.saveCanvasAnnotations({
          workspace_path: ws,
          draft_id: draftId,
          viewport: draft.viewport,
          annotations,
          ...expectedConv(),
        });
        if (Array.isArray(res?.annotations)) {
          state.canvas.annotations = { ...state.canvas.annotations, [draftId]: res.annotations };
        }
        if (res?.summary && state.data.project) state.data.project = { ...state.data.project, canvas_summary: res.summary };
        emit();
        return { ok: true };
      } catch (err) {
        state.canvas.annotations = { ...state.canvas.annotations, [draftId]: prev };
        state.errorMessage = err?.message || tr('Could not save the notes.');
        emit();
        return { ok: false, error: state.errorMessage };
      }
    },

    async setDraftStatus(draftIds, status) {
      const ws = state.canvas.ws;
      if (!ws || !draftIds.length || typeof adapter.setDraftStatus !== 'function') return { ok: false };
      try {
        // Sending is two-step, like annotations: get the message, deliver it, and only then mark the drafts sent.
        if (status === 'sent') {
          const pre = await adapter.setDraftStatus({ workspace_path: ws, draft_ids: draftIds, status, dry_run: true, ...expectedConv() });
          const msg = messageOf(pre).trim();
          if (!msg) return { ok: false };
          const sent = await actions.deliverPrompt(msg, draftIds.length > 1 ? tr('{n} {n|design|designs}', { n: draftIds.length }) : tr('design'));
          if (!sent || !sent.ok) return { ok: false, delivered: false };
        }
        const res = await adapter.setDraftStatus({ workspace_path: ws, draft_ids: draftIds, status, ...expectedConv() });
        const now = new Date().toISOString();
        state.canvas.drafts = state.canvas.drafts.map((d) => (draftIds.includes(d.id) ? { ...d, status, updated_at: now } : d));
        if (res?.summary && state.data.project) state.data.project = { ...state.data.project, canvas_summary: res.summary };
        emit();
        return { ok: true };
      } catch (err) {
        state.errorMessage = err?.message || tr('Could not update the draft.');
        emit();
        return { ok: false, error: state.errorMessage };
      }
    },

    async sendAnnotations(draftIds = null) {
      const ws = state.canvas.ws;
      if (!ws || typeof adapter.sendAnnotations !== 'function') return { ok: false };
      const base = { workspace_path: ws, ...(draftIds ? { draft_ids: draftIds } : {}), ...expectedConv() };
      try {
        const pack = await adapter.sendAnnotations(base);
        if (!messageOf(pack)) return { ok: false };
        const sent = await actions.deliverPrompt(messageOf(pack), tr('{count} {count|note|notes}', { count: pack.count || '' }));
        if (!sent?.ok) return { ok: false, delivered: false };
        const res = await adapter.sendAnnotations({ ...base, mark_sent: true, annotation_ids: pack.annotation_ids });
        if (res?.summary && state.data.project) state.data.project = { ...state.data.project, canvas_summary: res.summary };
        await actions.loadCanvas();
        return { ok: true, count: res?.count || 0 };
      } catch (err) {
        state.errorMessage = err?.message || tr('Could not send the notes.');
        emit();
        return { ok: false, error: state.errorMessage };
      }
    },

    setTargetChannels(list) {
      const clean = Array.isArray(list)
        ? list.filter((c) => c && typeof c.id === 'string' && c.id).map((c) => ({
          id: c.id,
          host: String(c.host || 'standalone'),
          workspace: String(c.workspace || ''),
          drain_ready: Boolean(c.drain_ready),
          is_self: Boolean(c.is_self),
        }))
        : [];
      const ready = clean.filter((c) => c.drain_ready);
      const ws = state.data.project?.workspace_path || '';
      let nextSel = state.selectedChannelId;
      if (!ready.some((c) => c.id === nextSel)) {
        const prefH = state.data.prefs?.preferred_harness || 'auto';
        const match = (ws && ready.find((c) => c.workspace === ws && (prefH === 'auto' || c.host === prefH)))
          || (ws && ready.find((c) => c.workspace === ws))
          || (prefH !== 'auto' && ready.find((c) => c.host === prefH))
          || ready[0];
        nextSel = match ? match.id : '';
      }
      const sig = JSON.stringify({ clean, nextSel });
      if (sig === JSON.stringify({ clean: state.targetChannels, nextSel: state.selectedChannelId })) return;
      state.targetChannels = clean;
      state.selectedChannelId = nextSel;
      emit();
    },

    selectTargetChannel(channelId) {
      const clean = String(channelId || '');
      if (clean === state.selectedChannelId) return;
      state.selectedChannelId = clean;
      emit();
    },

    async getReviewReport(reportPath) {
      const ws = state.data.project?.workspace_path || '';
      if (!ws || !reportPath || typeof adapter.getReviewReport !== 'function') {
        return { ok: false, error: tr('No project loaded, or the report path is missing.') };
      }
      try {
        return await adapter.getReviewReport(ws, reportPath);
      } catch (err) {
        return { ok: false, error: err?.message || tr('Could not read the review report.') };
      }
    },

    async runPromptAudit() {
      const ws = state.data.project?.workspace_path || '';
      if (!ws || typeof adapter.runPromptAudit !== 'function') {
        return { ok: false, error: tr('No project loaded, or prompt audits are not supported.') };
      }
      try {
        return await adapter.runPromptAudit(ws);
      } catch (err) {
        return { ok: false, error: err?.message || tr('Prompt audit failed.') };
      }
    },
  };

  return {
    getState: getSnapshot,
    actions,
  };
}
