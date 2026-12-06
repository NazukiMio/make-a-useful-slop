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

const HABIT_TEMPLATES = [
  {
    id: 'require-real-evidence',
    trigger: 'report',
    rule: '没跑真实命令或未附浏览器实测截图，不得汇报已完成',
    user_phrase_hint: '我常问：「你确定真的跑过了吗」',
  },
  {
    id: 'ban-ai-cliche-copy',
    trigger: 'ui',
    rule: '界面文案禁用「赋能/脉冲轨/生态矩阵」等生造 AI 腔，改用直白人话',
    user_phrase_hint: '我常说：「这句不像人写的」',
  },
  {
    id: 'ask-before-scope-creep',
    trigger: 'scope',
    rule: '改动超出当前约定范围或新增无关页面前，必须先停下来问我',
    user_phrase_hint: '我常说：「我没让你顺便改那块」',
  },
];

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

  // 1. Communication Prefs (prefs.json)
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
      'div',
      { className: 'btn-row' },
      el(
        'button',
        {
          type: 'button',
          className: 'btn btn-accent',
          onClick: () =>
            actions.savePrefs({
              report: (state.uiDrafts?.prefs?.report) || prefsDraft.report,
              ask: askSelectEl.value,
              lang: langInputEl.value.trim() || 'auto',
            }),
        },
        '保存沟通偏好',
      ),
    ),
  );

  // 2. Personal Rejection & Pre-Check Habits (habits.json)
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
              el('span', { className: 'chip' }, h.source === 'captured_from_rejection' ? '打回沉淀' : '自设规则'),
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
    : [el('p', { className: 'help-note' }, '还没有设打回底线，可以直接点上方常用规则一键添加，或在下面自己写一条。')];

  const habitsCard = el(
    'article',
    { className: 'panel-box editorial-block' },
    el('div', { className: 'block-head' }, el('h2', {}, '2. 我的打回底线（汇报前自动核对）'), el('span', { className: 'badge badge-ink' }, `共 ${currentHabits.length} 条`)),
    el(
      'div',
      { className: 'preset-list-wrap' },
      el('span', { className: 'help-note' }, '点一条立即加入常用底线：'),
      ...HABIT_TEMPLATES.map((tpl) => {
        const exists = currentHabits.some((h) => h.id === tpl.id);
        return el(
          'button',
          {
            type: 'button',
            className: 'preset-chip-btn',
            disabled: exists,
            onClick: () => {
              const next = [...currentHabits, { ...tpl, action: 'auto_precheck_rework', enabled: true, source: 'manual' }];
              actions.saveHabits(next);
            },
          },
          exists ? `✓ 已加入：${tpl.rule}` : `+ ${tpl.rule}`,
        );
      }),
    ),
    el('div', { className: 'habit-list' }, ...habitRows),
    el(
      'div',
      { className: 'subform-box', 'data-scroll-target': 'habit-form' },
      el('strong', {}, habitDraft.editingId ? '正在修改这条底线' : '自己写一条打回底线'),
      el(
        'div',
        { className: 'form-grid-2' },
        el(
          'label',
          { className: 'field-label' },
          el('span', {}, '什么时候自查'),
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
          el('span', {}, '我的常用口头禅（可选）'),
          (hHintEl = el('input', {
            type: 'text',
            className: 'input-field',
            'data-focus-key': 'habit-hint',
            value: habitDraft.user_phrase_hint,
            placeholder: '例如：我说「太像模板」时检查留白',
            onInput: (e) => actions.setUiDraft('habitForm', { user_phrase_hint: e.target.value }),
          })),
        ),
      ),
      el(
        'label',
        { className: 'field-label' },
        el('span', {}, '不能碰的红线内容'),
        (hRuleEl = el('input', {
          type: 'text',
          className: 'input-field',
          'data-focus-key': 'habit-rule',
          value: habitDraft.rule,
          placeholder: '例如：没有实机截图不得宣布页面修改完成',
          onInput: (e) => actions.setUiDraft('habitForm', { rule: e.target.value }),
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
            onClick: () => {
              const ruleText = hRuleEl.value.trim();
              if (!ruleText) {
                actions.reportValidationError('请先填写「不能碰的红线内容」再保存。');
                return;
              }
              if (habitDraft.editingId) {
                const next = currentHabits.map((x) =>
                  x.id === habitDraft.editingId
                    ? { ...x, trigger: hTriggerEl.value, rule: ruleText, user_phrase_hint: hHintEl.value.trim() }
                    : x,
                );
                actions.saveHabits(next, { resetForm: true });
                return;
              }
              let baseId = slugifyInput(hTriggerEl.value + '-' + (currentHabits.length + 1), 'habit');
              while (currentHabits.some((x) => x.id === baseId)) {
                baseId = `${baseId}-x`.slice(0, 38);
              }
              const next = [
                ...currentHabits,
                {
                  id: baseId,
                  trigger: hTriggerEl.value,
                  rule: ruleText,
                  user_phrase_hint: hHintEl.value.trim(),
                  action: 'auto_precheck_rework',
                  enabled: true,
                  source: 'manual',
                },
              ];
              actions.saveHabits(next, { resetForm: true });
            },
          },
          habitDraft.editingId ? '保存修改' : '添加并生效',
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
    ),
    el(
      'details',
      {
        className: 'disclosure-inline',
        open: Boolean(state.openDrawers?.habitsJsonDrawer),
        onToggle: (e) => actions.setDrawerOpen('habitsJsonDrawer', e.target.open),
      },
      el('summary', {}, '备份或导入底线配置'),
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
              onClick: () => deliverAction(hJsonEl.value, '打回底线备份内容', actions),
            },
            '复制或发送备份',
          ),
        ),
      ),
    ),
  );

  // 3. Visual Taste & Copy Voice (L1/L2 Secondary Panel)
  let modeSelectEl;
  let wsSelectEl;
  let voiceInputEl;
  let newLikeEl;
  let newDislikeEl;

  function renderTraitChips(list, field) {
    return el(
      'div',
      { className: 'chip-row' },
      ...list.map((trait) =>
        el(
          'span',
          { className: 'chip chip-editable' },
          el('span', {}, trait),
          el(
            'button',
            {
              type: 'button',
              className: 'chip-del',
              'aria-label': `删除 ${trait}`,
              onClick: () => {
                const next = list.filter((x) => x !== trait);
                actions.saveTasteProfile({ [field]: next }, { clearTraitField: '_' });
              },
            },
            '×',
          ),
        ),
      ),
    );
  }

  const tasteCard = el(
    'article',
    { className: 'panel-box editorial-block' },
    el('div', { className: 'block-head' }, el('h2', {}, '3. 审美口味与界面文案要求'), el('span', { className: 'badge' }, '跨项目记住')),
    el(
      'div',
      { className: 'form-grid-2' },
      el(
        'label',
        { className: 'field-label' },
        el('span', {}, '默认视觉取向'),
        (modeSelectEl = el(
          'select',
          {
            className: 'input-field',
            'data-focus-key': 'taste-mode',
            value: tasteDraft.default_mode,
            onChange: (e) => actions.setUiDraft('taste', { default_mode: e.target.value }),
          },
          el('option', { value: 'standard', selected: tasteDraft.default_mode === 'standard' }, '克制稳健优先（工具/后台推荐）'),
          el('option', { value: 'creative', selected: tasteDraft.default_mode === 'creative' }, '突出视觉张力（展示/海报推荐）'),
        )),
      ),
      el(
        'label',
        { className: 'field-label' },
        el('span', {}, '页面松紧密度'),
        (wsSelectEl = el(
          'select',
          {
            className: 'input-field',
            'data-focus-key': 'taste-ws',
            value: tasteDraft.whitespace_pref,
            onChange: (e) => actions.setUiDraft('taste', { whitespace_pref: e.target.value }),
          },
          el('option', { value: 'dense', selected: tasteDraft.whitespace_pref === 'dense' }, '紧凑高效'),
          el('option', { value: 'balanced', selected: tasteDraft.whitespace_pref === 'balanced' }, '均衡留白'),
          el('option', { value: 'airy', selected: tasteDraft.whitespace_pref === 'airy' }, '宽松呼吸感'),
        )),
      ),
    ),
    el(
      'label',
      { className: 'field-label' },
      el('span', {}, '界面文字怎么写'),
      (voiceInputEl = el('input', {
        type: 'text',
        className: 'input-field',
        'data-focus-key': 'taste-voice',
        value: tasteDraft.copy_voice,
        placeholder: '例如：直白说数字和结果，不写假大空口号',
        onInput: (e) => actions.setUiDraft('taste', { copy_voice: e.target.value }),
      })),
    ),
    el('div', { className: 'trait-section' }, el('strong', {}, '明确喜欢的特征'), renderTraitChips(taste.liked_traits || [], 'liked_traits')),
    el(
      'div',
      { className: 'inline-add-row' },
      (newLikeEl = el('input', {
        type: 'text',
        className: 'input-field',
        'data-focus-key': 'taste-like',
        value: tasteDraft.newLike || '',
        placeholder: '写一条你喜欢的风格特点…',
        onInput: (e) => actions.setUiDraft('taste', { newLike: e.target.value }),
      })),
      el(
        'button',
        {
          type: 'button',
          className: 'btn btn-outline',
          onClick: () => {
            const v = newLikeEl.value.trim();
            if (!v) {
              actions.reportValidationError('请先填写一条「喜欢的设计特征」再添加。');
              return;
            }
            const merged = Array.from(new Set([...(taste.liked_traits || []), v]));
            actions.saveTasteProfile({ liked_traits: merged }, { clearTraitField: 'newLike' });
          },
        },
        '+ 添加喜欢',
      ),
    ),
    el('div', { className: 'trait-section' }, el('strong', {}, '一看就嫌弃的雷区'), renderTraitChips(taste.disliked_traits || [], 'disliked_traits')),
    el(
      'div',
      { className: 'inline-add-row' },
      (newDislikeEl = el('input', {
        type: 'text',
        className: 'input-field',
        'data-focus-key': 'taste-dislike',
        value: tasteDraft.newDislike || '',
        placeholder: '写一条你最讨厌的界面套路…',
        onInput: (e) => actions.setUiDraft('taste', { newDislike: e.target.value }),
      })),
      el(
        'button',
        {
          type: 'button',
          className: 'btn btn-outline',
          onClick: () => {
            const v = newDislikeEl.value.trim();
            if (!v) {
              actions.reportValidationError('请先填写一条「嫌弃的反例特征」再添加。');
              return;
            }
            const merged = Array.from(new Set([...(taste.disliked_traits || []), v]));
            actions.saveTasteProfile({ disliked_traits: merged }, { clearTraitField: 'newDislike' });
          },
        },
        '+ 添加雷区',
      ),
    ),
    el(
      'div',
      { className: 'btn-row' },
      el(
        'button',
        {
          type: 'button',
          className: 'btn btn-ink',
          onClick: () =>
            actions.saveTasteProfile({
              default_mode: modeSelectEl.value,
              whitespace_pref: wsSelectEl.value,
              copy_voice: voiceInputEl.value.trim(),
            }),
        },
        '保存审美偏好',
      ),
    ),
  );

  return el('section', { className: 'editorial-stream' }, prefsCard, habitsCard, tasteCard);
}
