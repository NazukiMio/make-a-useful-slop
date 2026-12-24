import { joinList, tr } from './i18n.js';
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
      notes.push(tr('The full security check needs an independent review, so it was lowered to basic'));
    } else if (!mods.includes('review')) {
      mods.push('review');
      notes.push(tr('Independent review was turned on too, because the full security check needs it'));
      if (manual.includes('security')) {
        manual.push('review');
      }
    } else if (manual.includes('review') && !manual.includes('security')) {
      if (key === 'security' && mode === 'auto') {
        manual = manual.filter((m) => m !== 'review');
        notes.push(tr('Independent review now runs automatically too'));
      } else {
        manual.push('security');
        notes.push(tr('Independent review is manual only, so the full security check is manual only too'));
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
  tierNames = { light: tr('Light'), medium: tr('Standard'), heavy: tr('Strict'), custom: tr('Custom') },
}) {
  const cmd = `/${shortcutPrefix}-onboarding`;
  const targetTier = draft?.tier || 'custom';
  const curName = tierNames[currentTier] || currentTier;
  const targetName = tierNames[targetTier] || targetTier;
  const targetMods = sortModules(draft?.modules || []);
  const targetManual = sortModules(draft?.manual || []);

  const lines = [
    tr('{cmd} Please change the check settings of the sealed project “{workspacePath}”:', { cmd, workspacePath }),
    tr('- Level: from “{curName}” to “{targetName}” (in .maus/policy.json)', { curName, targetName }),
  ];

  if (targetTier === 'light') {
    lines.push(tr('- Target: Light (remove .maus/policy.json and the gate, and record it in docs/spec/decisions.md)'));
  } else {
    lines.push(tr('- Target modules: {x1}', { x1: targetMods.length ? targetMods.join(',') : tr('none') }));
    if (targetManual.length > 0) {
      lines.push(tr('- Manual only: {x1}', { x1: targetManual.join(',') }));
    }
    if (targetTier === 'custom' && (!targetMods.includes('gate') || targetManual.includes('gate'))) {
      lines.push(tr('- Note: the target leaves out the automatic gate. Ask me whether I really want to turn it off'));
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
      const modeTag = nextManualSet.has(id) ? (' ' + tr('[manual only]')) : '';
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
        modeChanged.push(`${moduleNames?.[id] || id} (${id}: ${wasManual ? tr('Manual only') : tr('Auto')} -> ${isManual ? tr('Manual only') : tr('Auto')})`);
      }
    }
  }

  if (added.length) lines.push(tr('- Turn on: {x1}', { x1: joinList(added) }));
  if (removed.length) lines.push(tr('- Turn off: {x1}', { x1: joinList(removed) }));
  if (levelChanged.length) lines.push(tr('- Strength: {x1}', { x1: joinList(levelChanged) }));
  if (modeChanged.length) lines.push(tr('- Trigger: {x1}', { x1: joinList(modeChanged) }));

  if (sealMissing) {
    lines.push(tr('- Verification: this project’s Git history was sealed but the seal is missing in the workspace (verification will report tampering). List the files you will change and the effects, wait for my confirmation, then verify and reseal (maus-gate reseal).'));
  } else if (targetTier === 'light') {
    lines.push(tr('- Verification: this project’s gate is sealed. Before switching to Light or unsealing, list the files you will change and the effects, wait for my confirmation, then finish verification.'));
  } else {
    lines.push(tr('- Verification: this project’s gate is sealed. List the files you will change and the effects, wait for my confirmation, then write the config and run maus-gate reseal to reseal and verify.'));
  }

  return lines.join('\n');
}
