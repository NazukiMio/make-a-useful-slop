export const PRESET_MODULES = {
  light: [],
  medium: ['gate', 'delivery', 'critique:brief', 'review', 'security:light'],
  heavy: ['gate', 'delivery', 'critique:full', 'review', 'structure', 'security:full'],
};

const MODULE_ORDER = ['gate', 'delivery', 'critique', 'review', 'structure', 'security', 'ui', 'prompt'];

function normList(list) {
  return [...new Set((Array.isArray(list) ? list : []).filter((item) => typeof item === 'string' && item.trim()))].sort();
}

function sameSet(a, b) {
  const sa = normList(a);
  const sb = normList(b);
  return sa.length === sb.length && sa.every((v, i) => v === sb[i]);
}

function sortModules(mods) {
  const rank = (m) => {
    const idx = MODULE_ORDER.indexOf(m.split(':')[0]);
    return idx === -1 ? MODULE_ORDER.length : idx;
  };
  return [...mods].sort((a, b) => rank(a) - rank(b) || a.localeCompare(b));
}

export function matchingTier(modules, manual = []) {
  if (!manual || manual.length === 0) {
    for (const [tier, defaults] of Object.entries(PRESET_MODULES)) {
      if (sameSet(modules, defaults)) {
        return tier;
      }
    }
  }
  return 'custom';
}

export function createBaseDraft(project = {}) {
  const rawPreset = project.display_tier || project.preset || 'light';
  const tier = ({ strict: 'heavy', standard: 'medium' })[rawPreset] || rawPreset || 'light';
  const modules = Array.isArray(project.modules) && project.modules.length > 0
    ? [...project.modules]
    : [...(PRESET_MODULES[tier] || [])];
  const manual = Array.isArray(project.manual) ? [...project.manual] : [];
  return { tier, modules, manual };
}

export function applyDraftTier(currentDraft, tier) {
  if (tier === 'custom') {
    return {
      tier: 'custom',
      modules: [...(currentDraft?.modules || [])],
      manual: [...(currentDraft?.manual || [])],
    };
  }
  return {
    tier,
    modules: [...(PRESET_MODULES[tier] || [])],
    manual: [],
  };
}

export function applyDraftModuleChange(draft, module, enabled, mode = null) {
  const key = module.split(':')[0];
  const notes = [];
  let mods = (draft?.modules || []).filter((m) => m.split(':')[0] !== key);
  let manual = [...(draft?.manual || [])];
  if (enabled) {
    mods.push(module);
  }
  if ((!enabled || mode === 'auto') && manual.includes(key)) {
    manual = manual.filter((m) => m !== key);
  }
  if (enabled && mode === 'manual' && !manual.includes(key)) {
    manual.push(key);
  }
  if (mods.includes('security:full')) {
    if (key === 'review' && !enabled) {
      mods[mods.indexOf('security:full')] = 'security:light';
      notes.push('完整安全检查需要独立评审，已降为基础检查');
    } else if (!mods.includes('review')) {
      mods.push('review');
      notes.push('已自动订阅完整安全检查的前置模块「独立评审把关」');
      if (manual.includes('security')) {
        manual.push('review');
      }
    } else if (manual.includes('review') && !manual.includes('security')) {
      if (key === 'security' && mode === 'auto') {
        manual = manual.filter((m) => m !== 'review');
        notes.push('独立评审已同步改为自动');
      } else {
        manual.push('security');
        notes.push('独立评审仅手动，完整安全检查也设为仅手动');
      }
    }
  }
  mods = sortModules([...new Set(mods)]);
  manual = sortModules([...new Set(manual)]);
  const tier = matchingTier(mods, manual);
  return { tier, modules: mods, manual, notes };
}

export function isDraftDirty(baseProject, draft) {
  if (!draft) return false;
  const base = createBaseDraft(baseProject);
  return (
    base.tier !== draft.tier
    || !sameSet(base.modules, draft.modules)
    || !sameSet(base.manual, draft.manual)
  );
}

function mapById(mods) {
  const map = new Map();
  for (const m of mods || []) {
    const [id, level] = m.split(':');
    map.set(id, level || '');
  }
  return map;
}

function fmtModule(id, level, moduleNames) {
  const name = moduleNames?.[id] || id;
  if (!level) return `${name} (${id})`;
  return `${name} (${id}:${level})`;
}

export function buildSealedChangePrompt({
  workspacePath,
  shortcutPrefix = 'maus',
  currentTier = 'heavy',
  baseModules = [],
  baseManual = [],
  draft,
  sealMissing = false,
  moduleNames = {},
  tierNames = { light: '轻量', medium: '标准', heavy: '严格', custom: '自定义' },
}) {
  const cmd = `/${shortcutPrefix}-onboarding`;
  const targetTier = draft?.tier || 'custom';
  const curName = tierNames[currentTier] || currentTier;
  const targetName = tierNames[targetTier] || targetTier;
  const targetMods = sortModules(draft?.modules || []);
  const targetManual = sortModules(draft?.manual || []);

  const lines = [
    `${cmd} 请调整已封存项目「${workspacePath}」的检查订阅配置：`,
    `- 档位变更：从「${curName}」（${currentTier}）调整为「${targetName}」（preset=${targetTier}）`,
  ];

  if (targetTier === 'light') {
    lines.push('- 目标配置：切为轻量档（移除 .maus/profile 及门禁约束，记录到 docs/spec/decisions.md）');
  } else {
    lines.push(`- 目标模块：modules=${targetMods.length ? targetMods.join(',') : '无'}`);
    if (targetManual.length > 0) {
      lines.push(`- 仅手动触发：manual=${targetManual.join(',')}`);
    }
    if (targetTier === 'custom' && (!targetMods.includes('gate') || targetManual.includes('gate'))) {
      lines.push('- 注意：目标配置未包含自动工程门禁 gate，请向我确认是否确实要关闭自动工程检查');
    }
  }

  const baseMap = mapById(baseModules);
  const nextMap = mapById(targetMods);
  const baseManualSet = new Set(baseManual || []);
  const nextManualSet = new Set(targetManual);
  const allIds = [...new Set([...MODULE_ORDER, ...baseMap.keys(), ...nextMap.keys()])];

  const added = [];
  const removed = [];
  const levelChanged = [];
  const modeChanged = [];

  for (const id of allIds) {
    const had = baseMap.has(id);
    const has = nextMap.has(id);
    if (!had && has) {
      const modeTag = nextManualSet.has(id) ? ' [仅手动]' : '';
      added.push(`${fmtModule(id, nextMap.get(id), moduleNames)}${modeTag}`);
    } else if (had && !has) {
      removed.push(fmtModule(id, baseMap.get(id), moduleNames));
    } else if (had && has) {
      if (baseMap.get(id) !== nextMap.get(id)) {
        levelChanged.push(`${moduleNames?.[id] || id} (${id}:${baseMap.get(id)} -> ${id}:${nextMap.get(id)})`);
      }
      const wasManual = baseManualSet.has(id);
      const isManual = nextManualSet.has(id);
      if (wasManual !== isManual) {
        modeChanged.push(`${moduleNames?.[id] || id} (${id}: ${wasManual ? '仅手动' : '自动'} -> ${isManual ? '仅手动' : '自动'})`);
      }
    }
  }

  if (added.length) lines.push(`- 新增开启：${added.join('、')}`);
  if (removed.length) lines.push(`- 关闭移除：${removed.join('、')}`);
  if (levelChanged.length) lines.push(`- 强度调整：${levelChanged.join('、')}`);
  if (modeChanged.length) lines.push(`- 触发方式调整：${modeChanged.join('、')}`);

  if (sealMissing) {
    lines.push('- 验证要求：该项目 Git 历史曾密封但当前工作区封条缺失（验收会报篡改），请先列出将修改的文件及影响等我确认，修改后执行验证并重新封存（maus-gate reseal）。');
  } else if (targetTier === 'light') {
    lines.push('- 验证要求：该项目门禁已封存，降为轻量档或解除封存需要先列出将修改的文件及影响，等我确认后再执行并完成验证。');
  } else {
    lines.push('- 验证要求：该项目门禁已封存，请先列出将修改的文件与影响范围，等我确认后再写入配置并执行 maus-gate reseal 完成重新封存与验证。');
  }

  return lines.join('\n');
}
