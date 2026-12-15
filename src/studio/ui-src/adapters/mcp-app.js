const PROTOCOL_VERSION = '2026-01-26';

export function createMcpAdapter({ onHostTheme, onHostStyles, onToolResult, onTargetChannels, hostWindow } = {}) {
  const win = hostWindow || (typeof window !== 'undefined' ? window : null);
  const parentWin = win && win.parent ? win.parent : null;
  let initialStructured = null;
  let canSendMessage = true;
  let canOpenLink = true;
  let hostProfile = null;
  let nextId = 1;
  let listenerAttached = false;
  const pending = new Map();

  const rememberHost = (sc) => {
    if (!sc || typeof sc !== 'object') return;
    const host = sc.host && typeof sc.host === 'object' ? sc.host : sc.state?.host;
    if (host && typeof host === 'object') hostProfile = host;
  };

  const post = (msg) => {
    if (!parentWin || typeof parentWin.postMessage !== 'function') {
      throw new Error('MCP host transport unavailable');
    }
    parentWin.postMessage({ jsonrpc: '2.0', ...msg }, '*');
  };

  const applyContext = (ctx) => {
    if (!ctx || typeof ctx !== 'object') return;
    if (ctx.theme && onHostTheme) onHostTheme(ctx.theme);
    if (ctx.styles?.variables && onHostStyles) onHostStyles(ctx.styles.variables);
    if (Array.isArray(ctx.targetChannels) && onTargetChannels) {
      onTargetChannels(ctx.targetChannels);
    }
  };

  const handleMessage = (event) => {
    if (parentWin && event?.source && event.source !== parentWin) return;
    const msg = event?.data;
    if (!msg || typeof msg !== 'object' || msg.jsonrpc !== '2.0') return;
    if (msg.id !== undefined && msg.method === undefined && pending.has(msg.id)) {
      const entry = pending.get(msg.id);
      pending.delete(msg.id);
      clearTimeout(entry.timer);
      if (msg.error) entry.reject(new Error(msg.error?.message || `JSON-RPC error ${msg.error?.code ?? ''}`.trim()));
      else entry.resolve(msg.result);
      return;
    }
    if (msg.method === 'ui/notifications/tool-result') {
      const sc = msg.params?.structuredContent;
      if (sc && typeof sc === 'object') {
        initialStructured = sc;
        rememberHost(initialStructured);
        if (onToolResult) onToolResult(initialStructured);
      }
      return;
    }
    if (msg.method === 'ui/notifications/host-context-changed') {
      applyContext(msg.params);
      return;
    }
    if (msg.id !== undefined && typeof msg.method === 'string') {
      try { post({ id: msg.id, result: {} }); } catch { /* ignore post errors on teardown */ }
    }
  };

  const request = (method, params = {}, timeoutMs = 30000) => {
    const id = nextId++;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        pending.delete(id);
        reject(new Error(`${method} timeout`));
      }, timeoutMs);
      pending.set(id, { resolve, reject, timer });
      try {
        post({ id, method, params });
      } catch (err) {
        clearTimeout(timer);
        pending.delete(id);
        reject(err);
      }
    });
  };

  async function callTool(name, args = {}) {
    const res = await request('tools/call', { name, arguments: args });
    const sc = res?.structuredContent;
    if (res?.isError) {
      throw new Error(sc?.error || res?.content?.[0]?.text || `工具调用失败: ${name}`);
    }
    rememberHost(sc);
    return sc || {};
  }

  return {
    isStandalone: false,
    async connect() {
      if (win && !listenerAttached && typeof win.addEventListener === 'function') {
        win.addEventListener('message', handleMessage);
        listenerAttached = true;
      }
      const res = await request('ui/initialize', {
        protocolVersion: PROTOCOL_VERSION,
        appInfo: { name: 'MAUS Studio', version: '0.8.0-beta' },
        appCapabilities: {},
      }, 2500);
      if (!res || typeof res !== 'object') {
        throw new Error('Invalid ui/initialize response');
      }
      const caps = res.hostCapabilities;
      if (caps && typeof caps === 'object') {
        canSendMessage = caps.message !== undefined ? Boolean(caps.message) : false;
        canOpenLink = caps.openLinks !== undefined ? Boolean(caps.openLinks) : true;
      }
      post({ method: 'ui/notifications/initialized', params: {} });
      applyContext(res.hostContext);
      return initialStructured;
    },
    sendSizeChanged(width, height) {
      try { post({ method: 'ui/notifications/size-changed', params: { width, height } }); } catch { /* ignore */ }
    },
    dispose() {
      if (win && listenerAttached && typeof win.removeEventListener === 'function') {
        win.removeEventListener('message', handleMessage);
        listenerAttached = false;
      }
      for (const entry of pending.values()) clearTimeout(entry.timer);
      pending.clear();
    },
    getState: (workspacePath = '', stateRev = '') => {
      const args = {};
      if (workspacePath) args.workspace_path = workspacePath;
      if (stateRev) args.state_rev = stateRev;
      return callTool('app_get_state', args);
    },
    getReviewReport: (workspacePath, reportPath) =>
      callTool('app_get_review_report', { workspace_path: workspacePath, report_path: reportPath }),
    buildDebugIssue: (entryId, workspacePath = '') =>
      callTool('app_build_debug_issue', { entry_id: entryId, workspace_path: workspacePath }),
    clearDebugEvents: (entryId = '', workspacePath = '') =>
      callTool('app_clear_debug_events', { entry_id: entryId, workspace_path: workspacePath }),
    runPromptAudit: (workspacePath) =>
      callTool('app_run_prompt_audit', { workspace_path: workspacePath }),
    probeHarnesses: (workspacePath = '', draft = false) =>
      callTool('app_probe_harnesses', {
        ...(workspacePath ? { workspace_path: workspacePath } : {}),
        draft: Boolean(draft),
      }),
    saveTaskRouting: (payload) => callTool('app_save_task_routing', payload),
    savePrefs: (payload) => callTool('app_save_prefs', payload),
    saveTasteProfile: (payload) => callTool('app_save_taste_profile', payload),
    saveHabits: (habits, workspacePath = '') => callTool('app_save_habits', { habits, workspace_path: workspacePath }),
    saveCustomTools: (tools, workspacePath = '') => callTool('app_save_custom_tools', { tools, workspace_path: workspacePath }),
    importPackBundle: (bundleJson, workspacePath = '') =>
      callTool('app_import_pack_bundle', { bundle_json: bundleJson, workspace_path: workspacePath }),
    exportPackBundle: (packId, source) => callTool('app_export_pack_bundle', { pack_id: packId, source }),
    getPackDetail: (packId, source) => callTool('app_get_pack_detail', { pack_id: packId, source }),
    deletePersonalPack: (packId, workspacePath = '') =>
      callTool('app_delete_personal_pack', { pack_id: packId, workspace_path: workspacePath }),
    getStructure: (workspace_path) => callTool('app_get_structure', { workspace_path }),
    runStructure: (workspace_path) => callTool('app_run_structure', { workspace_path }),
    toggleProjectModule: (workspace_path, module, enabled, expected_conversation_id = '', mode) =>
      callTool('app_toggle_project_module', { workspace_path, module, enabled,
        ...(mode ? { mode } : {}), ...(expected_conversation_id ? { expected_conversation_id } : {}) }),
    requestProjectTier: (workspace_path, tier, expected_conversation_id = '', cancel = false) =>
      callTool('app_request_project_tier', { workspace_path, tier,
        ...(cancel ? { cancel } : {}), ...(expected_conversation_id ? { expected_conversation_id } : {}) }),
    selectProject: (workspacePath) => callTool('app_select_project', { workspace_path: workspacePath }),
    syncGitignore: (payload) => callTool('app_sync_gitignore', payload),
    removeProject: (workspacePath) => callTool('app_remove_project', { workspace_path: workspacePath }),
    bindLiveSession: (workspacePath = '') =>
      callTool('app_bind_live_session', workspacePath ? { workspace_path: workspacePath } : {}),
    updateProject: (payload) => callTool('app_update_project', payload),
    getCapabilities: () => ({ message: canSendMessage, openLinks: canOpenLink }),
    removeRegistryTool: (registryFile, workspacePath = '') =>
      callTool('app_remove_registry_tool', { registry_file: registryFile, workspace_path: workspacePath }),
    saveDesignLibraries: (libraries, workspacePath = '') =>
      callTool('app_save_design_libraries', { libraries, workspace_path: workspacePath }),
    updatePackTags: (packId, customTags, workspacePath = '') =>
      callTool('app_update_pack_tags', { pack_id: packId, custom_tags: customTags, workspace_path: workspacePath }),
    renamePersonalPack: (packId, name, workspacePath = '') =>
      callTool('app_rename_personal_pack', { pack_id: packId, name, workspace_path: workspacePath }),
    setAutoFollow: (enabled, workspacePath = '') =>
      callTool('app_set_auto_follow', { enabled: Boolean(enabled), workspace_path: workspacePath }),
    saveProjectHabits: (workspacePath, habits, expectedConversationId = '') =>
      callTool(
        'app_save_project_habits',
        expectedConversationId
          ? { workspace_path: workspacePath, habits, expected_conversation_id: expectedConversationId }
          : { workspace_path: workspacePath, habits },
      ),
    promoteProjectHabit: (payload) => callTool('app_promote_project_habit', payload),
    saveSpokespersonConfig: (payload) => callTool('app_save_spokesperson_config', payload),
    resolveHabitCandidate: (payload) => callTool('app_resolve_habit_candidate', payload),
    exportMausProfile: (payload = {}) => callTool('app_export_maus_profile', payload),
    revealProfileBackup: (path) => callTool('app_reveal_profile_backup', { path }),
    importMausProfile: (payload) => callTool('app_import_maus_profile', payload),
    launchQuickChat: (payload) => callTool('app_launch_quick_chat', payload),
    getCanvasState: (workspacePath) => callTool('app_get_canvas_state', { workspace_path: workspacePath }),
    saveCanvasAnnotations: (payload) => callTool('app_save_canvas_annotations', payload),
    setDraftStatus: (payload) => callTool('app_set_draft_status', payload),
    readDraftPreview: (workspacePath, draftId) =>
      callTool('app_read_draft_preview', { workspace_path: workspacePath, draft_id: draftId }),
    sendAnnotations: (payload) => callTool('app_send_annotations', payload),
    async sendMessage(text, opts = {}) {
      const targetChannelId = typeof opts?.targetChannelId === 'string' ? opts.targetChannelId : '';
      if (!canSendMessage && !targetChannelId) {
        return { ok: false, reason: 'host-no-conversation' };
      }
      const target = opts?.target === 'new' ? 'new' : 'current';
      const metaKey = typeof hostProfile?.message_meta_key === 'string' ? hostProfile.message_meta_key : '';
      if (target === 'new' && !metaKey) {
        return { ok: false, reason: 'host-no-new-conversation' };
      }
      const payload = {
        role: 'user',
        content: [{ type: 'text', text: String(text || '') }],
      };
      if (target === 'new') {
        payload._meta = { [metaKey]: { target: 'new' } };
      }
      if (targetChannelId) {
        payload._meta = { ...(payload._meta || {}), targetChannelId };
      }
      const timeoutMs = target === 'new' ? 3500 : 1200;
      try {
        const res = await request('ui/message', payload, timeoutMs);
        if (!res || res.isError) {
          return { ok: false, reason: 'host-rejected' };
        }
        return {
          ok: true,
          target,
          conversationId: (metaKey && res?._meta?.[metaKey]?.conversationId) || '',
        };
      } catch (err) {
        const msg = err?.message || '';
        return { ok: false, reason: msg.includes('timeout') ? 'host-timeout' : (msg || 'host-error') };
      }
    },
    async copyText(text) {
      try {
        if (typeof navigator !== 'undefined' && navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
          await navigator.clipboard.writeText(String(text || ''));
          return true;
        }
      } catch {
        // Blocked by Permissions Policy in sandboxed iframe
      }
      return false;
    },
    async openLink(url) {
      if (typeof url !== 'string' || !/^https:\/\/[^\s<>"']+$/i.test(url.trim())) {
        return { ok: false, reason: 'invalid-url' };
      }
      if (!canOpenLink) {
        return { ok: false, reason: 'host-unsupported' };
      }
      try {
        const res = await request('ui/open-link', { url: url.trim() }, 250);
        if (!res || res.isError) {
          return { ok: false, reason: 'host-rejected' };
        }
        return { ok: true };
      } catch (err) {
        const msg = err?.message || '';
        return { ok: false, reason: msg.includes('timeout') ? 'host-timeout' : (msg || 'host-error') };
      }
    },
  };
}
