import {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
} from '@modelcontextprotocol/ext-apps/app-with-deps';

export function createMcpAdapter({ onHostTheme, onToolResult, onTargetChannels } = {}) {
  const app = new App({ name: 'MAUS Studio', version: '0.8.0-beta' });
  let initialStructured = null;
  let canSendMessage = true;
  let canOpenLink = true;
  // Host profile comes from the backend's state.host (set by the harness host_adapter.py).
  let hostProfile = null;
  const rememberHost = (sc) => {
    if (!sc || typeof sc !== 'object') return;
    const host = sc.host && typeof sc.host === 'object' ? sc.host : sc.state?.host;
    if (host && typeof host === 'object') hostProfile = host;
  };

  app.ontoolresult = (result) => {
    if (result?.structuredContent && typeof result.structuredContent === 'object') {
      initialStructured = result.structuredContent;
      rememberHost(initialStructured);
      if (onToolResult) onToolResult(initialStructured);
    }
  };

  app.onhostcontextchanged = (ctx) => {
    if (ctx?.theme) {
      applyDocumentTheme(ctx.theme);
      if (onHostTheme) onHostTheme(ctx.theme);
    }
    if (ctx?.styles?.variables) {
      applyHostStyleVariables(ctx.styles.variables);
    }
    if (Array.isArray(ctx?.targetChannels) && onTargetChannels) {
      onTargetChannels(ctx.targetChannels);
    }
  };

  async function callTool(name, args = {}) {
    const res = await app.callServerTool({ name, arguments: args });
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
      await app.connect();
      const caps = typeof app.getHostCapabilities === 'function' ? app.getHostCapabilities() : null;
      if (caps && typeof caps === 'object') {
        canSendMessage = caps.message !== undefined ? Boolean(caps.message) : false;
        canOpenLink = caps.openLinks !== undefined ? Boolean(caps.openLinks) : true;
      }
      const ctx = app.getHostContext();
      if (ctx?.theme) {
        applyDocumentTheme(ctx.theme);
        if (onHostTheme) onHostTheme(ctx.theme);
      }
      if (ctx?.styles?.variables) {
        applyHostStyleVariables(ctx.styles.variables);
      }
      return initialStructured;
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
      if (typeof app.sendMessage !== 'function') {
        return { ok: false, reason: 'host-unsupported' };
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
        const res = await Promise.race([
          app.sendMessage(payload),
          new Promise((resolve) => setTimeout(() => resolve({ __timeout: true }), timeoutMs)),
        ]);
        if (!res || res.__timeout || res.isError) {
          return { ok: false, reason: res?.__timeout ? 'host-timeout' : 'host-rejected' };
        }
        return {
          ok: true,
          target,
          conversationId: (metaKey && res?._meta?.[metaKey]?.conversationId) || '',
        };
      } catch (err) {
        return { ok: false, reason: err?.message || 'host-error' };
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
      if (!canOpenLink || typeof app.openLink !== 'function') {
        return { ok: false, reason: 'host-unsupported' };
      }
      try {
        const res = await Promise.race([
          app.openLink({ url: url.trim() }),
          new Promise((resolve) => setTimeout(() => resolve({ __timeout: true }), 250)),
        ]);
        if (!res || res.__timeout || res.isError) {
          return { ok: false, reason: res?.__timeout ? 'host-timeout' : 'host-rejected' };
        }
        return { ok: true };
      } catch (err) {
        return { ok: false, reason: err?.message || 'host-error' };
      }
    },
  };
}
