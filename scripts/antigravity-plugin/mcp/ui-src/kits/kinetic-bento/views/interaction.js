import {
  canonicalLearningMode,
  collectHabitTagCounts,
  filterHabits,
  HABIT_SCALES,
  HABIT_TRIGGERS,
  parseHabitTags,
  uniqueSlug,
} from '../../../core/validators.js';
import { deliverAction, el } from '../dom.js';

const HABIT_PAGE_SIZE = 8;
const CANDIDATE_PREVIEW_LIMIT = 2;

const DIST_TRIGGER_LABELS = {
  ui: '界面',
  report: '汇报',
  code: '代码',
  scope: '范围',
  other: '通用',
};

function buildCandidateBox(state, actions, candidates, activeScope, learningStatus) {
  const sortedCandidates = [...candidates].sort((a, b) => (b.seen_count || 1) - (a.seen_count || 1));
  if (sortedCandidates.length === 0 && learningStatus !== 'silent_promote' && learningStatus !== 'silent_wait') {
    return null;
  }
  const candidatesExpanded = Boolean(state.openDrawers?.candidatesExpanded);
  const visibleCandidates = candidatesExpanded ? sortedCandidates : sortedCandidates.slice(0, CANDIDATE_PREVIEW_LIMIT);

  return el(
    'div',
    { className: 'candidate-box' },
    el(
      'div',
      { className: 'card-head-row' },
      el('strong', {}, '待确认观察池'),
      el(
        'div',
        { className: 'btn-row' },
        el('span', { className: 'badge metric-num' }, `${sortedCandidates.length} 条待观察`),
        sortedCandidates.length > CANDIDATE_PREVIEW_LIMIT
          ? el(
              'button',
              {
                type: 'button',
                className: 'btn btn-outline btn-compact',
                onClick: () => actions.toggleDrawer('candidatesExpanded'),
              },
              candidatesExpanded ? '收起' : '更多…',
            )
          : null,
      ),
    ),
    sortedCandidates.length === 0
      ? el('p', { className: 'help-note' }, '当前还没有待观察候选；遇到纠偏或你手动修改文件后会自动累计。')
      : el(
          'div',
          { className: `habit-list ${candidatesExpanded && sortedCandidates.length > CANDIDATE_PREVIEW_LIMIT ? 'candidate-list-scroll' : ''}` },
          ...visibleCandidates.map((c) => {
            const evLast = Array.isArray(c.evidence) && c.evidence.length ? c.evidence[c.evidence.length - 1] : '';
            return el(
              'div',
              { className: 'habit-row' },
              el(
                'div',
                { className: 'habit-main' },
                el(
                  'div',
                  { className: 'btn-row' },
                  el('span', { className: 'badge chip-warn metric-num' }, `观察 ${c.seen_count || 1}/3`),
                  el('span', { className: 'badge badge-ink' }, TRIGGER_LABELS[c.trigger] || c.trigger || 'code'),
                  c.scale && c.scale !== 'any'
                    ? el('span', { className: 'badge' }, SCALE_LABELS[c.scale] || c.scale)
                    : null,
                  ...(Array.isArray(c.tags) ? c.tags.slice(0, 4).map((tg) => el('span', { className: 'badge' }, `#${tg}`)) : []),
                ),
                el('p', { className: 'habit-rule-text' }, c.rule),
                evLast ? el('p', { className: 'help-note' }, `最近线索：${evLast}`) : null,
              ),
              el(
                'div',
                { className: 'habit-actions' },
                el(
                  'button',
                  {
                    type: 'button',
                    className: 'btn btn-primary btn-compact',
                    onClick: () => actions.resolveHabitCandidate('accept', c.id, { scope: activeScope }),
                  },
                  '采纳生效',
                ),
                el(
                  'button',
                  {
                    type: 'button',
                    className: 'btn btn-outline btn-compact',
                    onClick: () => actions.resolveHabitCandidate('dismiss', c.id),
                  },
                  '忽略',
                ),
              ),
            );
          }),
        ),
  );
}

const REPORT_SAMPLES = {
  plain: '大白话示例：删掉一条记录后直接没了，手滑点错就得重填。建议加个 5 秒“撤销删除”，要加上吗？',
  balanced: '均衡示例：列表页删除操作暂无撤销窗口（影响日常误触恢复）。建议增加 5 秒撤销提示条，要加上吗？',
  technical: '技术向示例：DELETE /records/:id 直接硬删除且无软删恢复窗口；建议补充 soft-delete + 撤销提示。',
};

const TRIGGER_LABELS = {
  report: '汇报前检查',
  ui: '前端样式',
  code: '写代码时',
  scope: '改范围前',
};

const SCALE_LABELS = {
  any: '不限量级',
  light: '轻度脚本',
  standard: '日常项目',
  strict: '严控核心',
};

const SOURCE_LABELS = {
  manual: '手动记下',
  captured_from_rejection: '改稿沉淀',
  learned_in_chat: '对话学习',
  promoted_from_project: '项目升级',
  auto_promoted: '自动习得',
};

const LEARNING_LABELS = {
  unset: '待选择',
  off: '完全不学习',
  ask: '主动提问',
  silent_promote: '静默自动升级',
  silent_wait: '静默待确认',
};

const LEARNING_DESCS = {
  unset: '新会话收尾时会轻问你选这 4 档中的一档，也可以现在直接选定。',
  off: '完全不观察对话与手改，仅在你手动增删改规则时生效。',
  ask: '察觉你纠偏或手改文件后，办完当前事轻问一句要不要记住，点头才写库。',
  silent_promote: '零提问打扰；同类工程习惯静默累计命中 3 次后自动生效，随时可删改。',
  silent_wait: '零提问打扰；先静默放进下方待确认池，等你逛面板时决定采纳或忽略。',
};

export function renderInteractionView(state, actions) {
  const {
    prefs = {},
    taste_profile: taste = {},
    habits: habitsDoc,
    project_habits: projectHabitsDoc,
    spokesperson: spkMeta,
    project = {},
    config_dir: configDir = '',
    tools_registry_dir: registryDir = '',
    shortcut_prefix: cmdPrefix = 'maus',
  } = state.data;
  const regDirDisplay = registryDir || '~/.config/make-a-useful-slop/tools';
  const cfgDirDisplay = configDir || '~/.config/make-a-useful-slop';

  const globalHabits = habitsDoc?.habits || [];
  const projectHabits = projectHabitsDoc?.habits || [];
  const candidates = spkMeta?.candidates || habitsDoc?.candidates || [];
  const activeScope = state.spokespersonScope === 'project' ? 'project' : 'global';
  const enabledCount = globalHabits.filter((h) => h.enabled !== false).length + projectHabits.filter((h) => h.enabled !== false).length;

  const learningStatus = canonicalLearningMode(
    spkMeta?.learning_mode || spkMeta?.preference_learning || prefs?.preference_learning || 'unset',
  );
  const memProv = spkMeta?.memory_provider || habitsDoc?.memory_provider || { mode: 'builtin', tool_id: '', tool_name: '' };
  const detectedMemoryTools = spkMeta?.detected_memory_tools || [];

  const prefsDraft = state.uiDrafts?.prefs || {
    report: prefs.report || 'plain',
    ask: prefs.ask || 'brief',
    lang: prefs.lang_auto ? 'auto' : (prefs.lang || 'auto'),
  };
  const tasteDraft = state.uiDrafts?.taste || {
    default_mode: taste.default_mode || 'standard',
    whitespace_pref: taste.whitespace_pref || 'balanced',
    copy_voice: taste.copy_voice || '',
    newLike: '',
    newDislike: '',
  };
  const habitDraft = state.uiDrafts?.habitForm || {
    editingId: '',
    editingScope: '',
    trigger: 'report',
    rule: '',
    user_phrase_hint: '',
    tags: '',
    scale: 'any',
  };
  const promoteDraft = state.uiDrafts?.promoteDraft || null;

  // Left Ledger Column: 1. Communication & Prefs
  const sampleBox = el('div', { className: 'sample-callout' }, REPORT_SAMPLES[prefsDraft.report] || REPORT_SAMPLES.plain);
  const reportSegments = [
    ['plain', '大白话（推荐）'],
    ['balanced', '均衡'],
    ['technical', '技术术语'],
  ].map(([val, label]) =>
    el(
      'button',
      {
        type: 'button',
        className: `seg-btn ${prefsDraft.report === val ? 'active' : ''}`,
        'aria-pressed': prefsDraft.report === val ? 'true' : 'false',
        onClick: () => {
          actions.setUiDraft('prefs', { report: val });
          actions.showToast('');
          sampleBox.textContent = REPORT_SAMPLES[val] || '';
          const row = sampleBox.previousElementSibling;
          if (row) {
            for (const btn of row.querySelectorAll('.seg-btn')) {
              const isAct = btn.dataset.val === val;
              btn.classList.toggle('active', isAct);
              btn.setAttribute('aria-pressed', isAct ? 'true' : 'false');
            }
          }
        },
        'data-val': val,
      },
      label,
    ),
  );

  let askSelectEl;
  let langInputEl;
  let voiceInputEl;
  const prefsCol = el(
    'section',
    { className: 'ledger-panel' },
    el(
      'div',
      { className: 'block-head' },
      el('h3', { className: 'section-heading' }, '1. 助手怎么跟你说话'),
      el('span', { className: 'badge' }, '全局通用'),
    ),
    el('div', { className: 'field-label' }, el('span', {}, '汇报表达方式'), el('div', { className: 'segmented-group' }, ...reportSegments)),
    sampleBox,
    el(
      'div',
      { className: 'form-grid-2' },
      el(
        'label',
        { className: 'field-label' },
        el('span', {}, '开工前怎么提问'),
        (askSelectEl = el(
          'select',
          {
            className: 'input-field',
            'data-focus-key': 'prefs-ask',
            value: prefsDraft.ask,
            onChange: (e) => actions.setUiDraft('prefs', { ask: e.target.value }),
          },
          el('option', { value: 'brief', selected: prefsDraft.ask === 'brief' }, '最多 3 个问题（先推进再对齐）'),
          el('option', { value: 'thorough', selected: prefsDraft.ask === 'thorough' }, '先一次问清楚所有细节再动手'),
        )),
      ),
      el(
        'label',
        { className: 'field-label' },
        el('span', {}, '常用沟通语言'),
        (langInputEl = el(
          'select',
          {
            className: 'input-field',
            'data-focus-key': 'prefs-lang',
            value: prefsDraft.lang || 'auto',
            onChange: (e) => actions.setUiDraft('prefs', { lang: e.target.value }),
          },
          el('option', { value: 'auto', selected: !prefsDraft.lang || prefsDraft.lang === 'auto' }, '跟随对话语言（自动）'),
          el('option', { value: 'zh', selected: prefsDraft.lang === 'zh' }, '中文（始终用中文汇报）'),
          el('option', { value: 'en', selected: prefsDraft.lang === 'en' }, 'English（英文汇报）'),
          (prefsDraft.lang && !['auto', 'zh', 'en'].includes(prefsDraft.lang))
            ? el('option', { value: prefsDraft.lang, selected: true }, `保留当前设置（${prefsDraft.lang}）`)
            : null,
        )),
      ),
    ),
    el(
      'label',
      { className: 'field-label' },
      el('span', {}, '界面提示语与报错文字风格'),
      (voiceInputEl = el('input', {
        type: 'text',
        className: 'input-field',
        'data-focus-key': 'taste-voice',
        value: tasteDraft.copy_voice,
        placeholder: '例如：大白话交代事实与下一步，不写空口号',
        onInput: (e) => actions.setUiDraft('taste', { copy_voice: e.target.value }),
      })),
    ),
    el(
      'div',
      { className: 'btn-row' },
      el(
        'button',
        {
          type: 'button',
          className: 'btn btn-primary',
          onClick: async () => {
            const activeSeg = sampleBox.previousElementSibling?.querySelector('.seg-btn.active');
            const selectedReport = activeSeg?.dataset?.val || state.uiDrafts?.prefs?.report || prefsDraft.report;
            const prefsRes = await actions.savePrefs({
              report: selectedReport,
              ask: askSelectEl.value,
              lang: langInputEl.value.trim() || 'auto',
            });
            if (!prefsRes?.ok) return;
            await actions.saveTasteProfile({ copy_voice: voiceInputEl.value.trim() }, { statusText: '开发沟通风格已保存' });
          },
        },
        '保存沟通风格',
      ),
    ),
  );

  // Right Ledger Column: 2. Get to Know You
  const learningModeBtns = [
    ['off', '完全不学习'],
    ['ask', '主动提问'],
    ['silent_promote', '静默自动升级'],
    ['silent_wait', '静默待确认'],
  ].map(([modeVal, modeLabel]) =>
    el(
      'button',
      {
        type: 'button',
        className: `seg-btn ${learningStatus === modeVal ? 'active' : ''}`,
        'aria-pressed': learningStatus === modeVal ? 'true' : 'false',
        onClick: () => actions.saveSpokespersonConfig({ preference_learning: modeVal }),
      },
      modeLabel,
    ),
  );

  const controlsStrip = el(
    'div',
    { className: 'spokesperson-controls' },
    el(
      'div',
      { className: 'spk-control-row' },
      el(
        'div',
        { className: 'spk-control-meta' },
        el('strong', {}, '习惯学习模式'),
        el('span', { className: `badge ${learningStatus === 'silent_promote' || learningStatus === 'ask' ? 'chip-ok' : ''}` }, LEARNING_LABELS[learningStatus] || LEARNING_LABELS.unset),
      ),
      el('div', { className: 'segmented-group segmented-wrap', role: 'group', 'aria-label': '选择学习模式' }, ...learningModeBtns),
    ),
    el('p', { className: 'help-note' }, LEARNING_DESCS[learningStatus] || LEARNING_DESCS.unset),
    el(
      'div',
      { className: 'spk-control-row' },
      el(
        'div',
        { className: 'spk-control-meta' },
        el('strong', {}, '偏好记忆载体'),
        el(
          'span',
          { className: `badge ${memProv.mode === 'external' ? 'chip-ok' : ''}` },
          memProv.mode === 'external' ? `外接：${memProv.tool_name || memProv.tool_id}` : 'MAUS 内置记忆',
        ),
      ),
      el(
        'div',
        { className: 'btn-row' },
        el(
          'button',
          {
            type: 'button',
            className: `btn btn-compact ${memProv.mode !== 'external' ? 'btn-ink' : 'btn-outline'}`,
            onClick: () => actions.saveSpokespersonConfig({ memory_provider: { mode: 'builtin', tool_id: '', tool_name: '' } }),
          },
          '内置记忆',
        ),
        detectedMemoryTools.length > 0
          ? (() => {
              const chosen = detectedMemoryTools.find((t) => t.id === memProv.tool_id) || detectedMemoryTools[0];
              return el(
                'button',
                {
                  type: 'button',
                  className: `btn btn-compact ${memProv.mode === 'external' ? 'btn-ink' : 'btn-outline'}`,
                  onClick: () =>
                    actions.saveSpokespersonConfig({
                      memory_provider: { mode: 'external', tool_id: chosen.id, tool_name: chosen.name },
                    }),
                },
                `外接 ${chosen.name}`,
              );
            })()
          : el(
              'button',
              {
                type: 'button',
                className: 'btn btn-compact btn-outline',
                onClick: () => actions.navigate('tools', '', { openDrawer: 'customToolDrawer', scrollTo: 'custom-tool-form' }),
              },
              '接入外接记忆（如 ValiseMemo）',
            ),
      ),
      memProv.mode === 'external' && detectedMemoryTools.length > 1
        ? el(
            'select',
            {
              className: 'input-field',
              'aria-label': '选择外接记忆插件',
              value: memProv.tool_id,
              onChange: (e) => {
                const pick = detectedMemoryTools.find((t) => t.id === e.target.value);
                if (pick) {
                  actions.saveSpokespersonConfig({
                    memory_provider: { mode: 'external', tool_id: pick.id, tool_name: pick.name },
                  });
                }
              },
            },
            ...detectedMemoryTools.map((t) => el('option', { value: t.id, selected: t.id === memProv.tool_id }, t.name)),
          )
        : null,
    ),
    el(
      'details',
      {
        className: 'disclosure-inline',
        open: Boolean(state.openDrawers?.memoryContractDrawer),
        onToggle: (e) => actions.setDrawerOpen('memoryContractDrawer', e.target.open),
      },
      el('summary', {}, '外接记忆插件（如 ValiseMemo）接入规范'),
      el(
        'div',
        { className: 'disclosure-body' },
        el(
          'p',
          { className: 'help-note' },
          '在「工具接入」登记为「长期记忆（memory）」即可自动识别；全局条目存 ~/.config/make-a-useful-slop/habits.json，项目专属条目存 .maus/preferences.json。外接离线时自动回退内置存储。',
        ),
        el(
          'button',
          {
            type: 'button',
            className: 'btn btn-outline btn-compact',
            style: { alignSelf: 'flex-start' },
            onClick: () =>
              deliverAction(
                `/${cmdPrefix}-tools 请帮我把外接记忆插件（如 ValiseMemo）按 category="memory" 登记到 MAUS 专属目录「${regDirDisplay}/<provider-id>.json」（严禁包含密钥或 Token）。`,
                '记忆插件接入指引',
                actions,
                { mode: 'quick', title: 'MAUS · 接入记忆插件', tags: ['maus-tools'] },
              ),
          },
          '让助手接入外接记忆插件',
        ),
      ),
    ),
  );

  const allHabits = [...globalHabits, ...projectHabits];
  const disabledCount = allHabits.length - enabledCount;
  const enabledHabits = allHabits.filter((h) => h.enabled !== false);
  const triggerCounts = {};
  for (const h of enabledHabits) {
    const key = DIST_TRIGGER_LABELS[h.trigger] ? h.trigger : 'other';
    triggerCounts[key] = (triggerCounts[key] || 0) + 1;
  }
  const distEntries = Object.entries(triggerCounts).sort((a, b) => b[1] - a[1]);
  const peakKey = distEntries.length ? distEntries[0][0] : '';
  const summaryTags = collectHabitTagCounts(allHabits).slice(0, 8);
  const globalTagSet = new Set(collectHabitTagCounts(globalHabits).map((t) => t.tag));
  const projectReady = Boolean(project?.loaded && project?.workspace_path);

  const summaryCard = el(
    'div',
    { className: 'habit-summary-card' },
    el(
      'div',
      { className: 'habit-summary-head' },
      el(
        'div',
        { className: 'habit-summary-nums' },
        el(
          'div',
          { className: 'ops-tel-num-row' },
          el('strong', { className: 'ops-datum-sm metric-num' }, String(enabledCount)),
          el('span', { className: 'ops-unit' }, '条习惯已生效'),
        ),
        el(
          'p',
          { className: 'ops-tel-sub metric-num' },
          `全局 ${globalHabits.length} · 项目 ${projectHabits.length} · 已停用 ${disabledCount}`,
        ),
      ),
      el(
        'div',
        { className: 'habit-summary-actions' },
        el(
          'button',
          {
            type: 'button',
            id: 'open-habits-explorer',
            'data-focus-key': 'open-habits-explorer',
            'aria-haspopup': 'dialog',
            className: 'btn btn-primary btn-compact',
            onClick: () => actions.setHabitsModalOpen(true),
          },
          '检索与管理偏好 ↗',
        ),
        el(
          'button',
          {
            type: 'button',
            id: 'open-habits-add',
            'data-focus-key': 'open-habits-add',
            'aria-haspopup': 'dialog',
            className: 'btn btn-outline btn-compact',
            onClick: () => actions.setHabitsModalOpen(true, { scope: 'global', openForm: true }),
          },
          '+ 新增一条',
        ),
      ),
    ),
    distEntries.length > 0
      ? el(
          'div',
          { className: 'ops-dist-wrap' },
          el(
            'div',
            { className: 'ops-dist-bar', 'aria-label': '已生效习惯触发场景分布' },
            ...distEntries.map(([key, count]) =>
              el('span', {
                className: `ops-dist-seg ops-bar-fill ${key === peakKey ? 'is-peak' : ''}`,
                style: { flexGrow: String(count), '--bar-target': '1' },
                title: `${DIST_TRIGGER_LABELS[key] || key}: ${count}`,
              }),
            ),
          ),
          el(
            'div',
            { className: 'ops-dist-legend metric-num' },
            distEntries.map(([key, count]) => `${DIST_TRIGGER_LABELS[key] || key} ${count}`).join(' · '),
          ),
        )
      : el('p', { className: 'help-note' }, '还没有偏好条目，点「+ 新增一条」或在下方观察池采纳。'),
    summaryTags.length > 0
      ? el(
          'div',
          { className: 'habit-quick-tags', role: 'group', 'aria-label': '高频标签快捷筛选' },
          ...summaryTags.map(({ tag, count }) =>
            el(
              'button',
              {
                type: 'button',
                'data-focus-key': `quick-tag-${tag}`,
                'aria-haspopup': 'dialog',
                className: 'habit-tag-chip',
                onClick: () => {
                  const targetScope = !globalTagSet.has(tag) && projectReady ? 'project' : 'global';
                  actions.setHabitsModalOpen(true, { scope: targetScope, tag });
                },
              },
              el('span', {}, `#${tag}`),
              el('span', { className: 'metric-num' }, String(count)),
            ),
          ),
        )
      : null,
  );

  const candidateBox = buildCandidateBox(state, actions, candidates, activeScope, learningStatus);

  const habitsCol = el(
    'section',
    { className: 'ledger-panel' },
    el(
      'div',
      { className: 'block-head' },
      el('h3', { className: 'section-heading' }, '2. 让 MAUS 更了解你'),
      el('span', { className: 'mono-sm metric-num' }, `全局 ${globalHabits.length} · 项目 ${projectHabits.length}`),
    ),
    controlsStrip,
    summaryCard,
    candidateBox,
  );

  const portablePanel = el(
    'section',
    { className: 'ledger-panel portable-profile-strip' },
    el(
      'div',
      { className: 'block-head' },
      el(
        'div',
        {},
        el('h3', { className: 'section-heading' }, '3. 全局便携档案与跨设备迁移'),
        el('p', { className: 'help-note' }, `涵盖全部习惯、画板、工具与风格配置，存放于 ${cfgDirDisplay}`),
      ),
      el(
        'button',
        {
          type: 'button',
          id: 'open-portable-archive-from-interaction',
          'data-focus-key': 'open-portable-archive-from-interaction',
          'aria-haspopup': 'dialog',
          className: 'btn btn-outline',
          onClick: () => actions.setProfileModalOpen(true),
        },
        '打开便携档案 ↗',
      ),
    ),
  );

  const pageHeader = el(
    'div',
    { className: 'page-header-strip' },
    el(
      'div',
      {},
      el('h2', { className: 'page-title' }, '开发风格与习惯档案'),
      el('p', { className: 'page-desc' }, '设置助手怎么跟你说话、MAUS 如何学习你的工程习惯，以及一键导出迁移个人配置与风格画板。'),
    ),
    el('span', { className: 'badge metric-num' }, `${enabledCount} 条已启用 · ${LEARNING_LABELS[learningStatus] || '待选择'}`),
  );

  return el('div', { className: 'stack-view', 'data-interaction-view': '1' }, pageHeader, el('div', { className: 'two-col-form' }, prefsCol, habitsCol), portablePanel);
}

export function renderHabitsModal(state, actions, requestClose, { isEntering = false } = {}) {
  const {
    habits: habitsDoc,
    project_habits: projectHabitsDoc,
    project = {},
  } = state.data || {};
  const globalHabits = habitsDoc?.habits || [];
  const projectHabits = projectHabitsDoc?.habits || [];
  const activeScope = state.spokespersonScope === 'project' ? 'project' : 'global';
  const currentHabits = activeScope === 'project' ? projectHabits : globalHabits;
  const projectReady = Boolean(project?.loaded && project?.workspace_path);
  const filterLocked = activeScope === 'project' && !projectReady;

  const habitDraft = state.uiDrafts?.habitForm || {
    editingId: '',
    editingScope: '',
    trigger: 'report',
    rule: '',
    user_phrase_hint: '',
    tags: '',
    scale: 'any',
  };
  const promoteDraft = state.uiDrafts?.promoteDraft || null;
  const isEditingCurrent = Boolean(habitDraft.editingId && (!habitDraft.editingScope || habitDraft.editingScope === activeScope));
  const formOpen = !filterLocked && (Boolean(state.openDrawers?.habitFormOpen) || isEditingCurrent);

  const saveTargetHabits = (nextList, opts = {}) =>
    (activeScope === 'project' ? actions.saveProjectHabits(nextList, opts) : actions.saveHabits(nextList, opts));

  const habitFilters = state.habitFilters || { query: '', trigger: 'all', status: 'all', tag: '', page: 1 };
  const activeTag = String(habitFilters.tag || '').trim().toLowerCase();
  const tagCounts = collectHabitTagCounts(currentHabits);
  const filteredHabits = filterHabits(currentHabits, habitFilters);
  const totalPages = Math.max(1, Math.ceil(filteredHabits.length / HABIT_PAGE_SIZE));
  const safePage = Math.max(1, Math.min(totalPages, Number(habitFilters.page) || 1));
  const pageItems = filteredHabits.slice((safePage - 1) * HABIT_PAGE_SIZE, safePage * HABIT_PAGE_SIZE);
  const hasActiveFilter = Boolean(
    String(habitFilters.query || '').trim()
    || (habitFilters.trigger && habitFilters.trigger !== 'all')
    || (habitFilters.status && habitFilters.status !== 'all')
    || activeTag,
  );

  const scopeTabs = el(
    'div',
    { className: 'habit-scope-bar' },
    el(
      'div',
      { className: 'segmented-group', role: 'tablist', 'aria-label': '偏好作用域' },
      el(
        'button',
        {
          type: 'button',
          role: 'tab',
          'aria-selected': activeScope === 'global' ? 'true' : 'false',
          className: `seg-btn ${activeScope === 'global' ? 'active' : ''}`,
          onClick: () => actions.setSpokespersonScope('global'),
        },
        `全局通用 ${globalHabits.length}`,
      ),
      el(
        'button',
        {
          type: 'button',
          role: 'tab',
          'aria-selected': activeScope === 'project' ? 'true' : 'false',
          className: `seg-btn ${activeScope === 'project' ? 'active' : ''}`,
          onClick: () => actions.setSpokespersonScope('project'),
        },
        `当前项目 ${projectHabits.length}`,
      ),
    ),
    !filterLocked
      ? el(
          'button',
          {
            type: 'button',
            className: `btn btn-compact ${formOpen ? 'btn-ink' : 'btn-outline'}`,
            onClick: () => {
              if (isEditingCurrent) {
                actions.editHabitIntoForm(null);
              } else {
                actions.toggleDrawer('habitFormOpen');
              }
            },
          },
          formOpen ? '收起录入' : '+ 新增规则',
        )
      : null,
  );

  const habitFilterBar = filterLocked
    ? null
    : el(
        'div',
        { className: 'habit-filter-bar' },
        el(
          'div',
          { className: 'habit-filter-controls' },
          el('input', {
            type: 'search',
            className: 'input-field habit-search-input',
            'data-focus-key': 'habit-search',
            'aria-label': '搜索习惯与偏好规则',
            placeholder: '搜索规则内容、情景或 #标签…',
            value: habitFilters.query || '',
            onInput: (e) => actions.setHabitFilter({ query: e.target.value }),
          }),
          el(
            'select',
            {
              className: 'input-field habit-filter-select',
              'data-focus-key': 'habit-filter-trigger',
              'aria-label': '按阶段筛选',
              value: habitFilters.trigger || 'all',
              onChange: (e) => actions.setHabitFilter({ trigger: e.target.value }),
            },
            el('option', { value: 'all', selected: (habitFilters.trigger || 'all') === 'all' }, '全部阶段'),
            ...HABIT_TRIGGERS.map((tr) =>
              el('option', { value: tr, selected: habitFilters.trigger === tr }, TRIGGER_LABELS[tr] || tr),
            ),
          ),
          el(
            'select',
            {
              className: 'input-field habit-filter-select',
              'data-focus-key': 'habit-filter-status',
              'aria-label': '按状态筛选',
              value: habitFilters.status || 'all',
              onChange: (e) => actions.setHabitFilter({ status: e.target.value }),
            },
            el('option', { value: 'all', selected: (habitFilters.status || 'all') === 'all' }, '全部状态'),
            el('option', { value: 'enabled', selected: habitFilters.status === 'enabled' }, '仅看已启用'),
            el('option', { value: 'disabled', selected: habitFilters.status === 'disabled' }, '仅看已停用'),
          ),
        ),
        tagCounts.length > 0
          ? el(
              'div',
              { className: 'habit-tag-strip', 'data-habit-tags': '1', role: 'group', 'aria-label': '按标签筛选' },
              ...tagCounts.slice(0, 10).map(({ tag, count }) => {
                const isSelected = activeTag === tag;
                return el(
                  'button',
                  {
                    type: 'button',
                    className: `habit-tag-chip ${isSelected ? 'active' : ''}`,
                    'aria-pressed': isSelected ? 'true' : 'false',
                    onClick: () => actions.setHabitFilter({ tag: isSelected ? '' : tag }),
                  },
                  el('span', {}, `#${tag}`),
                  el('span', { className: 'metric-num' }, String(count)),
                );
              }),
            )
          : el('div', { className: 'habit-tag-strip is-empty', 'data-habit-tags': '1' }),
      );

  let promoRuleEl;
  let promoHintEl;
  const promoteBox = promoteDraft
    ? el(
        'div',
        { className: 'promote-box', 'data-scroll-target': 'promote-box' },
        el('div', { className: 'card-head-row' }, el('strong', {}, '升级为全局通用偏好'), el('span', { className: 'badge badge-ink' }, '全局通用')),
        el(
          'label',
          { className: 'field-label' },
          el('span', {}, '全局规则内容'),
          (promoRuleEl = el('textarea', {
            className: 'textarea-code',
            'data-focus-key': 'promote-rule',
            rows: 2,
            value: promoteDraft.rule,
            onInput: (e) => actions.setUiDraft('promoteDraft', { rule: e.target.value }),
          })),
        ),
        el(
          'label',
          { className: 'field-label' },
          el('span', {}, '触发情景或补充说明'),
          (promoHintEl = el('input', {
            type: 'text',
            className: 'input-field',
            'data-focus-key': 'promote-hint',
            value: promoteDraft.hint || '',
            onInput: (e) => actions.setUiDraft('promoteDraft', { hint: e.target.value }),
          })),
        ),
        el(
          'label',
          { className: 'btn-row' },
          el('input', {
            type: 'checkbox',
            checked: Boolean(promoteDraft.removeFromProject),
            onChange: (e) => actions.setUiDraft('promoteDraft', { removeFromProject: e.target.checked }),
          }),
          el('span', {}, '升级后从当前项目列表移除原条目'),
        ),
        el(
          'div',
          { className: 'btn-row' },
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-primary',
              onClick: () => {
                actions.setUiDraft('promoteDraft', { rule: promoRuleEl.value, hint: promoHintEl.value });
                actions.confirmPromoteProjectHabit();
              },
            },
            '确认升级为全局',
          ),
          el('button', { type: 'button', className: 'btn btn-outline', onClick: () => actions.cancelPromoteProjectHabit() }, '取消'),
        ),
      )
    : null;

  let hTriggerEl;
  let hScaleEl;
  let hTagsEl;
  let hHintEl;
  let hRuleEl;
  let hJsonEl;

  const addOrEditBox = !formOpen
    ? null
    : el(
        'div',
        { className: 'subform-box', 'data-scroll-target': 'habit-form' },
        el(
          'strong',
          {},
          isEditingCurrent
            ? `修改${activeScope === 'project' ? '当前项目' : '全局'}偏好规则`
            : activeScope === 'project'
              ? '新增当前项目偏好规则'
              : '新增全局偏好规则',
        ),
        el(
          'div',
          { className: 'form-grid-2' },
          el(
            'label',
            { className: 'field-label' },
            el('span', {}, '检查阶段'),
            (hTriggerEl = el(
              'select',
              {
                className: 'input-field',
                'data-focus-key': 'habit-trigger',
                value: habitDraft.trigger,
                onChange: (e) => actions.setUiDraft('habitForm', { trigger: e.target.value }),
              },
              ...HABIT_TRIGGERS.map((tr) => el('option', { value: tr, selected: habitDraft.trigger === tr }, TRIGGER_LABELS[tr] || tr)),
            )),
          ),
          el(
            'label',
            { className: 'field-label' },
            el('span', {}, '适用量级'),
            (hScaleEl = el(
              'select',
              {
                className: 'input-field',
                'data-focus-key': 'habit-scale',
                value: habitDraft.scale || 'any',
                onChange: (e) => actions.setUiDraft('habitForm', { scale: e.target.value }),
              },
              ...HABIT_SCALES.map((sc) => el('option', { value: sc, selected: (habitDraft.scale || 'any') === sc }, SCALE_LABELS[sc] || sc)),
            )),
          ),
        ),
        el(
          'div',
          { className: 'form-grid-2' },
          el(
            'label',
            { className: 'field-label' },
            el('span', {}, '适用标签'),
            (hTagsEl = el('input', {
              type: 'text',
              className: 'input-field',
              'data-focus-key': 'habit-tags',
              value: habitDraft.tags || '',
              placeholder: '例如：docs, frontend, cli',
              onInput: (e) => actions.setUiDraft('habitForm', { tags: e.target.value }),
            })),
          ),
          el(
            'label',
            { className: 'field-label' },
            el('span', {}, '触发与适用情景'),
            (hHintEl = el('input', {
              type: 'text',
              className: 'input-field',
              'data-focus-key': 'habit-hint',
              value: habitDraft.user_phrase_hint,
              placeholder: '选填：适用情景说明',
              onInput: (e) => actions.setUiDraft('habitForm', { user_phrase_hint: e.target.value }),
            })),
          ),
        ),
        el(
          'div',
          { className: 'inline-add-row' },
          (hRuleEl = el('input', {
            type: 'text',
            className: 'input-field',
            'data-focus-key': 'habit-rule',
            value: habitDraft.rule,
            placeholder: activeScope === 'project'
              ? '例如：当前项目的报表导出日期统一用 YYYY-MM-DD'
              : '例如：写完页面一定要附真实截图再汇报',
            onInput: (e) => actions.setUiDraft('habitForm', { rule: e.target.value }),
          })),
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-ink',
              onClick: () => {
                const ruleText = hRuleEl.value.trim();
                if (!ruleText) {
                  actions.reportValidationError('请先写下要让助手记住的偏好规则。');
                  return;
                }
                const { tags: parsedTags, error: tagErr } = parseHabitTags(hTagsEl ? hTagsEl.value : (habitDraft.tags || ''));
                if (parsedTags === null) {
                  actions.reportValidationError(tagErr);
                  return;
                }
                const chosenTrigger = hTriggerEl?.value || habitDraft.trigger || 'report';
                const chosenScale = hScaleEl?.value || habitDraft.scale || 'any';
                const chosenHint = hHintEl ? hHintEl.value.trim() : (habitDraft.user_phrase_hint || '');
                if (isEditingCurrent) {
                  saveTargetHabits(
                    currentHabits.map((x) => (
                      x.id === habitDraft.editingId
                        ? { ...x, trigger: chosenTrigger, scale: chosenScale, tags: parsedTags, rule: ruleText, user_phrase_hint: chosenHint }
                        : x
                    )),
                    { resetForm: true },
                  );
                  return;
                }
                const baseId = uniqueSlug(`${chosenTrigger}-${currentHabits.length + 1}`, 'habit', currentHabits.map((x) => x.id));
                saveTargetHabits(
                  [
                    ...currentHabits,
                    {
                      id: baseId,
                      trigger: chosenTrigger,
                      scale: chosenScale,
                      tags: parsedTags,
                      rule: ruleText,
                      user_phrase_hint: chosenHint,
                      action: 'auto_precheck_rework',
                      enabled: true,
                      source: 'manual',
                    },
                  ],
                  { resetForm: true },
                );
              },
            },
            isEditingCurrent ? '保存修改' : '记下并生效',
          ),
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-outline',
              onClick: () => {
                if (isEditingCurrent) actions.editHabitIntoForm(null);
                else actions.toggleDrawer('habitFormOpen');
              },
            },
            isEditingCurrent ? '取消编辑' : '取消',
          ),
        ),
      );

  let habitRows;
  if (filterLocked) {
    habitRows = [
      el(
        'div',
        { className: 'empty-ledger-box' },
        el('p', { className: 'help-note' }, '还没有关联当前项目目录，暂时无法读取或保存项目专属偏好。'),
        el(
          'button',
          {
            type: 'button',
            className: 'btn btn-outline btn-compact',
            style: { alignSelf: 'flex-start' },
            onClick: () => {
              actions.setHabitsModalOpen(false);
              actions.navigate('project');
            },
          },
          '去「当前项目」关联目录',
        ),
      ),
    ];
  } else if (currentHabits.length === 0) {
    habitRows = [
      el(
        'div',
        { className: 'empty-ledger-box' },
        el('strong', {}, '0 条已启用，先加 1 条真实习惯'),
        el(
          'p',
          { className: 'help-note' },
          activeScope === 'project'
            ? '当前项目还没有专属偏好。可点右上「+ 新增规则」，或日常修改经你同意后自动记住。'
            : '不拿假规则撑场面。可点右上「+ 新增规则」写一条真实要求，开启日常学习后也会自动沉淀。',
        ),
      ),
    ];
  } else if (filteredHabits.length === 0) {
    habitRows = [
      el(
        'div',
        { className: 'empty-ledger-box' },
        el('strong', {}, '没有找到符合当前条件的规则'),
        el('p', { className: 'help-note' }, '换个关键词、切换阶段/状态，或点下面按钮恢复查看全部习惯。'),
        el('button', { type: 'button', className: 'btn btn-outline btn-compact', style: { alignSelf: 'flex-start' }, onClick: () => actions.resetHabitFilters() }, '清空筛选'),
      ),
    ];
  } else {
    habitRows = pageItems.map((h) =>
      el(
        'div',
        { className: `habit-row ${h.enabled ? '' : 'muted-row'}` },
        el(
          'div',
          { className: 'habit-main' },
          el(
            'div',
            { className: 'btn-row' },
            el('span', { className: 'badge badge-ink' }, TRIGGER_LABELS[h.trigger] || h.trigger),
            el('span', { className: 'badge' }, SOURCE_LABELS[h.source] || '手动记下'),
            h.scale && h.scale !== 'any'
              ? el('span', { className: 'badge' }, SCALE_LABELS[h.scale] || h.scale)
              : null,
            ...(Array.isArray(h.tags)
              ? h.tags.slice(0, 4).map((tg) => {
                  const cleanTg = String(tg || '').trim().toLowerCase();
                  const isActiveTag = activeTag === cleanTg;
                  return el(
                    'button',
                    {
                      type: 'button',
                      className: `badge badge-filter ${isActiveTag ? 'badge-ink' : ''}`,
                      onClick: () => actions.setHabitFilter({ tag: isActiveTag ? '' : cleanTg }),
                    },
                    `#${tg}`,
                  );
                })
              : []),
          ),
          el('p', { className: 'habit-rule-text' }, h.rule),
          h.user_phrase_hint ? el('p', { className: 'help-note' }, h.user_phrase_hint) : null,
        ),
        el(
          'div',
          { className: 'habit-actions' },
          activeScope === 'project'
            ? el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.startPromoteProjectHabit(h) }, '升为全局')
            : null,
          el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.editHabitIntoForm(h, activeScope) }, '编辑'),
          el(
            'button',
            {
              type: 'button',
              className: `btn btn-compact ${h.enabled ? 'btn-outline' : 'btn-ink'}`,
              onClick: () => saveTargetHabits(currentHabits.map((x) => (x.id === h.id ? { ...x, enabled: !x.enabled } : x))),
            },
            h.enabled ? '已启用' : '启用',
          ),
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-danger btn-compact',
              onClick: () => saveTargetHabits(currentHabits.filter((x) => x.id !== h.id)),
            },
            '删除',
          ),
        ),
      ),
    );
  }

  const habitResultsWrap = el(
    'div',
    { 'data-habit-results': '1' },
    !filterLocked
      ? el(
          'div',
          { className: 'habit-result-bar' },
          el(
            'span',
            { className: 'mono-sm metric-num' },
            hasActiveFilter
              ? `命中 ${filteredHabits.length} / 共 ${currentHabits.length} 条`
              : `共 ${currentHabits.length} 条 · ${currentHabits.filter((h) => h.enabled !== false).length} 条已启用`,
          ),
          hasActiveFilter
            ? el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.resetHabitFilters() }, '清空筛选')
            : null,
        )
      : null,
    el('div', { className: 'habit-list' }, ...habitRows),
    totalPages > 1 && !filterLocked
      ? el(
          'div',
          { className: 'habit-pagination' },
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-outline btn-compact',
              disabled: safePage <= 1,
              onClick: () => actions.setHabitFilter({ page: safePage - 1 }),
            },
            '上一页',
          ),
          el('span', { className: 'mono-sm metric-num' }, `第 ${safePage} / ${totalPages} 页`),
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-outline btn-compact',
              disabled: safePage >= totalPages,
              onClick: () => actions.setHabitFilter({ page: safePage + 1 }),
            },
            '下一页',
          ),
        )
      : null,
  );

  const activeFallbackJson = JSON.stringify(
    activeScope === 'project'
      ? (projectHabitsDoc || { schema: 'maus-project-prefs-1', habits: projectHabits })
      : (habitsDoc || { schema: 'maus-habits-1', habits: globalHabits }),
    null,
    2,
  );

  const jsonDrawer = filterLocked
    ? null
    : el(
        'details',
        {
          className: 'disclosure-inline',
          open: Boolean(state.openDrawers?.habitsJsonDrawer),
          onToggle: (e) => actions.setDrawerOpen('habitsJsonDrawer', e.target.open),
        },
        el('summary', {}, activeScope === 'project' ? '导入或导出当前项目规则 JSON' : '导入或导出全局习惯 JSON'),
        el(
          'div',
          { className: 'disclosure-body' },
          (hJsonEl = el('textarea', {
            className: 'textarea-code',
            'data-focus-key': 'habits-json',
            rows: 5,
            value: state.uiDrafts?.habitsJson || activeFallbackJson,
            onInput: (e) => actions.setUiDraft('habitsJson', e.target.value),
          })),
          el(
            'div',
            { className: 'btn-row' },
            el(
              'button',
              {
                type: 'button',
                className: 'btn btn-outline',
                onClick: () => {
                  try {
                    const parsed = JSON.parse(hJsonEl.value);
                    const arr = Array.isArray(parsed) ? parsed : parsed?.habits;
                    if (!Array.isArray(arr)) throw new Error('格式需包含 habits 列表');
                    saveTargetHabits(arr);
                  } catch (err) {
                    actions.reportValidationError(`导入失败：${err.message}`);
                  }
                },
              },
              '按当前文本覆盖导入',
            ),
            el(
              'button',
              {
                type: 'button',
                className: 'btn btn-outline',
                onClick: () => deliverAction(hJsonEl.value, activeScope === 'project' ? '当前项目偏好备份' : '全局习惯规则备份', actions),
              },
              '复制或发送备份',
            ),
          ),
        ),
      );

  const card = el(
    'div',
    {
      className: 'modal-card habits-modal-card',
      role: 'dialog',
      'aria-modal': 'true',
      'aria-labelledby': 'habits-modal-title',
      onClick: (e) => e.stopPropagation(),
    },
    el(
      'div',
      { className: 'modal-head' },
      el(
        'div',
        { className: 'profile-modal-title-group' },
        el('h3', { id: 'habits-modal-title', className: 'modal-title' }, '偏好检索与维护'),
        el('span', { className: 'mono-sm metric-num' }, `全局 ${globalHabits.length} · 项目 ${projectHabits.length}`),
      ),
      el(
        'button',
        {
          type: 'button',
          id: 'close-habits-modal',
          className: 'btn btn-outline btn-compact',
          onClick: () => requestClose(),
        },
        '关闭',
      ),
    ),
    scopeTabs,
    habitFilterBar,
    el(
      'div',
      { className: 'habits-modal-body' },
      promoteBox,
      addOrEditBox,
      habitResultsWrap,
      jsonDrawer,
    ),
  );

  return el(
    'div',
    {
      className: `modal-backdrop habits-modal-backdrop ${isEntering ? 'is-entering' : ''}`,
      onClick: (e) => {
        if (e.target === e.currentTarget) requestClose();
      },
    },
    card,
  );
}
