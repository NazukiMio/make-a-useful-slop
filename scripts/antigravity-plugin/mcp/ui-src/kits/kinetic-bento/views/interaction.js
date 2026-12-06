import { HABIT_TRIGGERS, uniqueSlug } from '../../../core/validators.js';
import { deliverAction, el } from '../dom.js';

const REPORT_SAMPLES = {
  plain: '大白话示例：删掉一条账单后无法找回，手滑点错就得重填上月数据。建议加个「撤销删除」按钮，要加上吗？',
  balanced: '均衡示例：列表页删除操作暂无撤销窗口（影响日常误触恢复）。建议增加 5 秒撤销提示条，要加上吗？',
  technical: '技术向示例：DELETE /records/:id 直接硬删除且无软删恢复窗口；建议补充 soft-delete + 撤销提示。',
};

const TRIGGER_LABELS = {
  report: '汇报前检查',
  ui: '前端样式',
  code: '写代码时',
  scope: '改范围前',
};

const SOURCE_LABELS = {
  manual: '手动记下',
  captured_from_rejection: '改稿沉淀',
  learned_in_chat: '对话学习',
  promoted_from_project: '项目升级',
};

const LEARNING_LABELS = {
  unset: '尚未选择（初始化时询问一次）',
  enabled: '已开启（改稿时询问是否记住）',
  declined: '已静默（不再主动提问）',
};

export function renderInteractionView(state, actions) {
  const {
    prefs,
    taste_profile: taste,
    habits: habitsDoc,
    project_habits: projectHabitsDoc,
    spokesperson: spkMeta,
    project,
    tools_registry_dir: registryDir = '',
    shortcut_prefix: cmdPrefix = 'maus',
  } = state.data;
  const regDirDisplay = registryDir || '~/.config/make-a-useful-slop/tools';

  const globalHabits = habitsDoc?.habits || [];
  const projectHabits = projectHabitsDoc?.habits || [];
  const activeScope = state.spokespersonScope === 'project' ? 'project' : 'global';
  const currentHabits = activeScope === 'project' ? projectHabits : globalHabits;
  const projectReady = Boolean(project?.loaded && project?.workspace_path);

  const learningStatus = spkMeta?.preference_learning || prefs?.preference_learning || 'unset';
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
  };
  const promoteDraft = state.uiDrafts?.promoteDraft || null;

  // 1. Communication Prefs & UI Copy Voice (prefs.json + taste.copy_voice)
  const sampleBox = el('div', { className: 'sample-callout' }, REPORT_SAMPLES[prefsDraft.report] || REPORT_SAMPLES.plain);
  const reportRadios = [
    ['plain', '大白话（推荐）'],
    ['balanced', '均衡'],
    ['technical', '技术术语'],
  ].map(([val, label]) =>
    el(
      'label',
      { className: `radio-pill ${prefsDraft.report === val ? 'active' : ''}` },
      el('input', {
        type: 'radio',
        name: 'prefs-report',
        value: val,
        checked: prefsDraft.report === val,
        onChange: () => {
          actions.setUiDraft('prefs', { report: val });
          sampleBox.textContent = REPORT_SAMPLES[val] || '';
        },
      }),
      el('span', {}, label),
    ),
  );

  let askSelectEl;
  let langInputEl;
  let voiceInputEl;
  const prefsCard = el(
    'article',
    { className: 'panel-box editorial-block' },
    el('div', { className: 'block-head' }, el('h2', {}, '1. 助手怎么跟你说话'), el('span', { className: 'badge' }, '全局通用')),
    el('div', { className: 'radio-row' }, ...reportRadios),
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
        placeholder: '例如：直白说结果，不写空口号',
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
          className: 'btn btn-accent',
          onClick: async () => {
            const prefsRes = await actions.savePrefs({
              report: (state.uiDrafts?.prefs?.report) || prefsDraft.report,
              ask: askSelectEl.value,
              lang: langInputEl.value.trim() || 'auto',
            });
            if (!prefsRes?.ok) return;
            await actions.saveTasteProfile({ copy_voice: voiceInputEl.value.trim() });
          },
        },
        '保存开发沟通风格',
      ),
    ),
  );

  // 2. My Spokesperson (Decoupled Global + Project Preference Memory + External Provider Contract)
  const controlsStrip = el(
    'div',
    { className: 'spokesperson-controls' },
    el(
      'div',
      { className: 'spk-control-row' },
      el(
        'div',
        { className: 'spk-control-meta' },
        el('strong', {}, '日常自动学习偏好'),
        el('span', { className: 'chip' }, LEARNING_LABELS[learningStatus] || LEARNING_LABELS.unset),
      ),
      el(
        'div',
        { className: 'btn-row' },
        el(
          'button',
          {
            type: 'button',
            className: `btn btn-compact ${learningStatus === 'enabled' ? 'btn-ink' : 'btn-outline'}`,
            onClick: () => actions.saveSpokespersonConfig({ preference_learning: 'enabled' }),
          },
          '开启日常学习',
        ),
        el(
          'button',
          {
            type: 'button',
            className: `btn btn-compact ${learningStatus === 'declined' ? 'btn-ink' : 'btn-outline'}`,
            onClick: () => actions.saveSpokespersonConfig({ preference_learning: 'declined' }),
          },
          '静默不打扰',
        ),
      ),
    ),
    el(
      'div',
      { className: 'spk-control-row' },
      el(
        'div',
        { className: 'spk-control-meta' },
        el('strong', {}, '偏好记忆载体'),
        el(
          'span',
          { className: `chip ${memProv.mode === 'external' ? 'chip-ok' : ''}` },
          memProv.mode === 'external'
            ? `外接记忆：${memProv.tool_name || memProv.tool_id}`
            : '内置本地存储（默认）',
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
          '内置本地记忆',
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
              '去登记外接记忆插件（如 ValiseMemo）',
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
      el('summary', {}, '给 ValiseMemo / 记忆插件的接入规范'),
      el(
        'div',
        { className: 'disclosure-body' },
        el(
          'p',
          { className: 'help-note' },
          '在「工具接入」登记、分类选择「长期记忆（memory）」的插件即可被自动识别；全局条目存于 ~/.config/make-a-useful-slop/habits.json，项目专属条目存于当前项目 .maus/preferences.json。外接记忆离线时自动回退本地，绝不阻塞开工。',
        ),
        el(
          'div',
          { className: 'btn-row' },
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-outline btn-compact',
              onClick: () =>
                deliverAction(
                  `/${cmdPrefix}-tools 请帮我把外接记忆插件（如 ValiseMemo）按 category="memory" 登记到 MAUS 专属目录「${regDirDisplay}/<provider-id>.json」（严禁包含密钥或 Token），用于接管「我的代言人」。`,
                  '记忆插件接入指引',
                  actions,
                  {
                    mode: 'quick',
                    title: 'MAUS · 接入记忆插件',
                    tags: ['maus-tools'],
                  },
                ),
            },
            '让助手接入外接记忆插件',
          ),
        ),
      ),
    ),
  );

  // Scope tabs: Global vs Current Project
  const scopeTabs = el(
    'div',
    { className: 'scope-tabs', role: 'tablist', 'aria-label': '偏好作用域' },
    el(
      'button',
      {
        type: 'button',
        role: 'tab',
        'aria-selected': activeScope === 'global' ? 'true' : 'false',
        className: `scope-tab ${activeScope === 'global' ? 'active' : ''}`,
        onClick: () => actions.setSpokespersonScope('global'),
      },
      `全局偏好（${globalHabits.length}）`,
    ),
    el(
      'button',
      {
        type: 'button',
        role: 'tab',
        'aria-selected': activeScope === 'project' ? 'true' : 'false',
        className: `scope-tab ${activeScope === 'project' ? 'active' : ''}`,
        onClick: () => actions.setSpokespersonScope('project'),
      },
      `当前项目（${projectHabits.length}）`,
    ),
  );

  const saveTargetHabits = (nextList, opts = {}) => {
    if (activeScope === 'project') {
      return actions.saveProjectHabits(nextList, opts);
    }
    return actions.saveHabits(nextList, opts);
  };

  let habitRows;
  if (activeScope === 'project' && !projectReady) {
    habitRows = [
      el(
        'div',
        { className: 'sample-callout' },
        el('p', { style: { margin: '0 0 8px' } }, '还没有关联当前项目目录，暂时无法读取或保存项目专属偏好。'),
        el(
          'button',
          {
            type: 'button',
            className: 'btn btn-outline btn-compact',
            onClick: () => actions.navigate('project'),
          },
          '去「当前项目」关联目录',
        ),
      ),
    ];
  } else if (currentHabits.length === 0) {
    habitRows = [
      el(
        'div',
        { className: 'sample-callout' },
        activeScope === 'project'
          ? '当前项目还没有单独记录的偏好规则。下面记一条，或日常修改经你同意后自动记进 .maus/preferences.json。'
          : '还没有全局个人偏好。你可以直接在下面写一条通用习惯；日常改稿开启学习后，经你确认也会自动剥离项目细节并沉淀到这里。',
      ),
    ];
  } else {
    habitRows = currentHabits.map((h) =>
      el(
        'div',
        { className: `habit-row ${h.enabled ? '' : 'muted-row'}` },
        el(
          'div',
          { className: 'habit-main' },
          el(
            'div',
            { className: 'chip-row' },
            el('span', { className: 'badge badge-ink' }, TRIGGER_LABELS[h.trigger] || h.trigger),
            el('span', { className: 'chip' }, SOURCE_LABELS[h.source] || '手动记下'),
          ),
          el('p', { className: 'habit-rule-text' }, h.rule),
          h.user_phrase_hint ? el('p', { className: 'help-note' }, h.user_phrase_hint) : null,
        ),
        el(
          'div',
          { className: 'habit-actions' },
          activeScope === 'project'
            ? el(
                'button',
                {
                  type: 'button',
                  className: 'btn btn-accent btn-compact',
                  onClick: () => actions.startPromoteProjectHabit(h),
                },
                '升为全局',
              )
            : null,
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-outline btn-compact',
              onClick: () => actions.editHabitIntoForm(h, activeScope),
            },
            '编辑',
          ),
          el(
            'button',
            {
              type: 'button',
              className: `btn btn-compact ${h.enabled ? 'btn-ink' : 'btn-outline'}`,
              onClick: () => {
                const next = currentHabits.map((x) => (x.id === h.id ? { ...x, enabled: !x.enabled } : x));
                saveTargetHabits(next);
              },
            },
            h.enabled ? '已启用' : '已暂停',
          ),
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-danger btn-compact',
              onClick: () => {
                const next = currentHabits.filter((x) => x.id !== h.id);
                saveTargetHabits(next);
              },
            },
            '删除',
          ),
        ),
      ),
    );
  }

  let promoRuleEl;
  let promoHintEl;
  const promoteBox = promoteDraft
    ? el(
        'div',
        { className: 'promote-box', 'data-scroll-target': 'promote-box' },
        el(
          'div',
          { className: 'card-head-row' },
          el('strong', {}, '升级为全局通用偏好'),
          el('span', { className: 'badge badge-ink' }, '全局通用'),
        ),
        el(
          'label',
          { className: 'field-label' },
          el('span', {}, '全局规则内容'),
          (promoRuleEl = el('textarea', {
            className: 'input-field',
            'data-focus-key': 'promote-rule',
            rows: 2,
            value: promoteDraft.rule,
            onInput: (e) => actions.setUiDraft('promoteDraft', { rule: e.target.value }),
          })),
        ),
        el(
          'label',
          { className: 'field-label' },
          el('span', {}, '触发情景或补充说明（可选）'),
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
          { className: 'draft-check' },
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
              className: 'btn btn-accent',
              onClick: () => {
                actions.setUiDraft('promoteDraft', {
                  rule: promoRuleEl.value,
                  hint: promoHintEl.value,
                });
                actions.confirmPromoteProjectHabit();
              },
            },
            '确认升级为全局',
          ),
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-outline',
              onClick: () => actions.cancelPromoteProjectHabit(),
            },
            '取消',
          ),
        ),
      )
    : null;

  let hTriggerEl;
  let hRuleEl;
  let hHintEl;
  let hJsonEl;

  const isEditingCurrent = Boolean(habitDraft.editingId && (!habitDraft.editingScope || habitDraft.editingScope === activeScope));
  const formDisabled = activeScope === 'project' && !projectReady;

  const addOrEditBox = formDisabled
    ? null
    : el(
        'div',
        { className: 'subform-box', 'data-scroll-target': 'habit-form' },
        el(
          'strong',
          {},
          isEditingCurrent
            ? `修改${activeScope === 'project' ? '当前项目' : '全局'}偏好`
            : activeScope === 'project'
              ? '新增当前项目偏好'
              : '新增全局偏好',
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
              : '例如：写完页面一定要带真实截图再汇报',
            onInput: (e) => actions.setUiDraft('habitForm', { rule: e.target.value }),
          })),
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-accent',
              onClick: () => {
                const ruleText = hRuleEl.value.trim();
                if (!ruleText) {
                  actions.reportValidationError('请先写下要让助手记住的偏好规则。');
                  return;
                }
                const chosenTrigger = hTriggerEl?.value || habitDraft.trigger || 'report';
                const chosenHint = hHintEl ? hHintEl.value.trim() : (habitDraft.user_phrase_hint || '');
                if (isEditingCurrent) {
                  const next = currentHabits.map((x) =>
                    x.id === habitDraft.editingId
                      ? { ...x, trigger: chosenTrigger, rule: ruleText, user_phrase_hint: chosenHint }
                      : x,
                  );
                  saveTargetHabits(next, { resetForm: true });
                  return;
                }
                const baseId = uniqueSlug(
                  `${chosenTrigger}-${currentHabits.length + 1}`,
                  'habit',
                  currentHabits.map((x) => x.id),
                );
                const next = [
                  ...currentHabits,
                  {
                    id: baseId,
                    trigger: chosenTrigger,
                    rule: ruleText,
                    user_phrase_hint: chosenHint,
                    action: 'auto_precheck_rework',
                    enabled: true,
                    source: 'manual',
                  },
                ];
                saveTargetHabits(next, { resetForm: true });
              },
            },
            isEditingCurrent ? '保存修改' : activeScope === 'project' ? '记到当前项目' : '记到全局并生效',
          ),
          isEditingCurrent
            ? el(
                'button',
                {
                  type: 'button',
                  className: 'btn btn-outline',
                  onClick: () => actions.editHabitIntoForm(null),
                },
                '取消编辑',
              )
            : null,
        ),
        el(
          'details',
          {
            className: 'disclosure-inline',
            open: Boolean(state.openDrawers?.habitAdvancedDrawer),
            onToggle: (e) => actions.setDrawerOpen('habitAdvancedDrawer', e.target.open),
          },
          el('summary', {}, '可选：指定检查阶段或补充说明'),
          el(
            'div',
            { className: 'disclosure-body form-grid-2' },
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
              el('span', {}, '补充背景说明（可选）'),
              (hHintEl = el('input', {
                type: 'text',
                className: 'input-field',
                'data-focus-key': 'habit-hint',
                value: habitDraft.user_phrase_hint,
                placeholder: '可选：补充适用场景',
                onInput: (e) => actions.setUiDraft('habitForm', { user_phrase_hint: e.target.value }),
              })),
            ),
          ),
        ),
      );

  const activeFallbackJson = JSON.stringify(
    activeScope === 'project'
      ? (projectHabitsDoc || { schema: 'maus-project-prefs-1', habits: projectHabits })
      : (habitsDoc || { schema: 'maus-habits-1', habits: globalHabits }),
    null,
    2,
  );

  const habitsCard = el(
    'article',
    { className: 'panel-box editorial-block' },
    el(
      'div',
      { className: 'block-head' },
      el('h2', {}, '2. 我的代言人'),
      el('span', { className: 'badge badge-ink' }, `全局 ${globalHabits.length} · 项目 ${projectHabits.length}`),
    ),
    el('p', { className: 'help-note' }, '在开工或汇报前自动核对个人与项目习惯。'),
    controlsStrip,
    scopeTabs,
    el('div', { className: 'habit-list' }, ...habitRows),
    promoteBox,
    addOrEditBox,
    formDisabled
      ? null
      : el(
          'details',
          {
            className: 'disclosure-inline',
            open: Boolean(state.openDrawers?.habitsJsonDrawer),
            onToggle: (e) => actions.setDrawerOpen('habitsJsonDrawer', e.target.open),
          },
          el('summary', {}, activeScope === 'project' ? '导入或导出当前项目偏好配置' : '导入或导出全局代言人配置'),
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
                  onClick: () => deliverAction(hJsonEl.value, activeScope === 'project' ? '当前项目偏好备份' : '全局代言人配置备份', actions),
                },
                '复制或发送备份',
              ),
            ),
          ),
        ),
  );

  return el('section', { className: 'editorial-stream' }, prefsCard, habitsCard);
}
