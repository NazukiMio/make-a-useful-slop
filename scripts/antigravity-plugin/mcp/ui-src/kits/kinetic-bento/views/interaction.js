import { HABIT_TRIGGERS, slugifyInput } from '../../../core/validators.js';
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

export function renderInteractionView(state, actions) {
  const { prefs, taste_profile: taste, habits: habitsDoc } = state.data;
  const currentHabits = habitsDoc?.habits || [];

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
    trigger: 'report',
    rule: '',
    user_phrase_hint: '',
  };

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
            value: ['auto', 'zh', 'en'].includes(prefsDraft.lang) ? prefsDraft.lang : 'auto',
            onChange: (e) => actions.setUiDraft('prefs', { lang: e.target.value }),
          },
          el('option', { value: 'auto', selected: prefsDraft.lang === 'auto' }, '跟随对话语言（自动）'),
          el('option', { value: 'zh', selected: prefsDraft.lang === 'zh' }, '中文（始终用中文汇报）'),
          el('option', { value: 'en', selected: prefsDraft.lang === 'en' }, 'English（英文汇报）'),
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
            await actions.savePrefs({
              report: (state.uiDrafts?.prefs?.report) || prefsDraft.report,
              ask: askSelectEl.value,
              lang: langInputEl.value.trim() || 'auto',
            });
            await actions.saveTasteProfile({ copy_voice: voiceInputEl.value.trim() });
          },
        },
        '保存开发沟通风格',
      ),
    ),
  );

  // 2. My Spokesperson (habits.json — zero fake placeholder templates, simple single-input primary flow)
  let hTriggerEl;
  let hRuleEl;
  let hHintEl;
  let hJsonEl;

  const habitRows = currentHabits.length
    ? currentHabits.map((h) =>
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
              el('span', { className: 'chip' }, h.source === 'captured_from_rejection' ? '改稿沉淀' : '自设习惯'),
            ),
            el('p', { className: 'habit-rule-text' }, h.rule),
            h.user_phrase_hint ? el('p', { className: 'help-note' }, h.user_phrase_hint) : null,
          ),
          el(
            'div',
            { className: 'habit-actions' },
            el(
              'button',
              {
                type: 'button',
                className: 'btn btn-outline btn-compact',
                onClick: () => actions.editHabitIntoForm(h),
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
                  actions.saveHabits(next);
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
                  actions.saveHabits(next);
                },
              },
              '删除',
            ),
          ),
        ),
      )
    : [
        el(
          'div',
          { className: 'sample-callout' },
          '还没有个人偏好。你可以直接在下面写一条，让助手每次汇报前替你先自查；后续还将支持在改稿中征得你同意后自动学习，并支持外接个人记忆插件。',
        ),
      ];

  const habitsCard = el(
    'article',
    { className: 'panel-box editorial-block' },
    el('div', { className: 'block-head' }, el('h2', {}, '2. 我的代言人（帮我盯住个人习惯）'), el('span', { className: 'badge badge-ink' }, `共 ${currentHabits.length} 条`)),
    el('p', { className: 'help-note' }, '相当于你在助手团队里的代办守则，开工或汇报前自动替你复核。'),
    el('div', { className: 'habit-list' }, ...habitRows),
    el(
      'div',
      { className: 'subform-box', 'data-scroll-target': 'habit-form' },
      el('strong', {}, habitDraft.editingId ? '修改这条习惯' : '用一句大白话记一条个人习惯'),
      el(
        'div',
        { className: 'inline-add-row' },
        (hRuleEl = el('input', {
          type: 'text',
          className: 'input-field',
          'data-focus-key': 'habit-rule',
          value: habitDraft.rule,
          placeholder: '例如：写完页面一定要带真实截图再汇报',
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
                actions.reportValidationError('请先写下要让助手记住的习惯内容。');
                return;
              }
              const chosenTrigger = hTriggerEl?.value || habitDraft.trigger || 'report';
              const chosenHint = hHintEl ? hHintEl.value.trim() : (habitDraft.user_phrase_hint || '');
              if (habitDraft.editingId) {
                const next = currentHabits.map((x) =>
                  x.id === habitDraft.editingId
                    ? { ...x, trigger: chosenTrigger, rule: ruleText, user_phrase_hint: chosenHint }
                    : x,
                );
                actions.saveHabits(next, { resetForm: true });
                return;
              }
              let baseId = slugifyInput(chosenTrigger + '-' + (currentHabits.length + 1), 'habit');
              while (currentHabits.some((x) => x.id === baseId)) {
                baseId = `${baseId}-x`.slice(0, 38);
              }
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
              actions.saveHabits(next, { resetForm: true });
            },
          },
          habitDraft.editingId ? '保存修改' : '记下来并生效',
        ),
        habitDraft.editingId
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
        { className: 'disclosure-inline' },
        el('summary', {}, '可选：指定检查阶段或备注说明'),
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
    ),
    el(
      'details',
      {
        className: 'disclosure-inline',
        open: Boolean(state.openDrawers?.habitsJsonDrawer),
        onToggle: (e) => actions.setDrawerOpen('habitsJsonDrawer', e.target.open),
      },
      el('summary', {}, '导入或导出「我的代言人」配置'),
      el(
        'div',
        { className: 'disclosure-body' },
        (hJsonEl = el('textarea', {
          className: 'textarea-code',
          'data-focus-key': 'habits-json',
          rows: 5,
          value: state.uiDrafts?.habitsJson ?? JSON.stringify(habitsDoc || { schema: 'maus-habits-1', habits: currentHabits }, null, 2),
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
                  actions.saveHabits(arr);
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
              onClick: () => deliverAction(hJsonEl.value, '我的代言人配置备份', actions),
            },
            '复制或发送备份',
          ),
        ),
      ),
    ),
  );

  return el('section', { className: 'editorial-stream' }, prefsCard, habitsCard);
}
