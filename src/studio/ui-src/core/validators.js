import { tr } from './i18n.js';
export const SAFE_COLOR_RE = /^(#[0-9a-fA-F]{3,8}|rgba?\([0-9., %]+\))$/;
export const SLUG_RE = /^[a-z0-9][a-z0-9-]{0,39}$/;
export const HTTPS_URL_RE = /^https:\/\/[^\s<>"']+$/i;

export const HABIT_TRIGGERS = ['report', 'ui', 'code', 'scope'];
export const HABIT_SOURCES = ['manual', 'captured_from_rejection', 'learned_in_chat', 'promoted_from_project', 'auto_promoted'];
export const HABIT_SCALES = ['any', 'light', 'standard', 'strict'];
export const HABIT_TAG_RE = /^[a-z0-9][a-z0-9_-]{0,23}$/;
export const CUSTOM_TOOL_CATEGORIES = ['design', 'memory', 'docs', 'testing', 'other'];

export function parseHabitTags(raw) {
  const list = Array.isArray(raw) ? raw : String(raw || '').split(/[,，\s]+/);
  const out = [];
  const seen = new Set();
  for (const part of list) {
    if (typeof part !== 'string') {
      return { tags: null, error: tr('Tags must be text.') };
    }
    const clean = part.trim().toLowerCase();
    if (!clean) continue;
    if (!HABIT_TAG_RE.test(clean)) {
      return { tags: null, error: tr('Tag "{x1}" is not valid (lowercase letters, digits, - and _ only).', { x1: part.trim() }) };
    }
    if (!seen.has(clean)) {
      seen.add(clean);
      out.push(clean);
    }
    if (out.length >= 6) break;
  }
  return { tags: out, error: '' };
}
export const FORBIDDEN_PREF_KEYS = new Set([
  'interruption',
  'interrupt',
  'interrupt_mode',
  'cadence',
  'sleep_mode',
  'unattended',
  'quiet_mode',
]);

export const FORBIDDEN_SECRET_KEYS = new Set([
  'api_key',
  'apikey',
  'token',
  'secret',
  'password',
  'authorization',
  'cookie',
  'access_token',
  'private_key',
]);

export function isSafeColor(val) {
  return typeof val === 'string' && SAFE_COLOR_RE.test(val.trim());
}

export function isSafeHttpsUrl(val) {
  if (val === undefined || val === null || val === '') return true;
  return typeof val === 'string' && HTTPS_URL_RE.test(val.trim());
}

export function sanitizeDraftCount(raw) {
  const num = Number.parseInt(String(raw ?? ''), 10);
  if (Number.isNaN(num)) return 3;
  return Math.max(1, Math.min(30, num));
}

export function validateHabit(item) {
  if (!item || typeof item !== 'object') {
    return tr('A habit must be an object.');
  }
  for (const key of Object.keys(item)) {
    const low = key.toLowerCase();
    if (FORBIDDEN_PREF_KEYS.has(low)) {
      return tr('The session-interrupt field "{key}" cannot be saved in preferences.', { key });
    }
    if (FORBIDDEN_SECRET_KEYS.has(low)) {
      return tr('The sensitive field "{key}" cannot be saved in preferences.', { key });
    }
  }
  const id = String(item.id || '').trim();
  if (!SLUG_RE.test(id)) {
    return tr('Habit IDs can only use lowercase letters, digits and hyphens (1–40).');
  }
  if (!HABIT_TRIGGERS.includes(item.trigger)) {
    return tr('The trigger must be report, ui, code or scope.');
  }
  if (typeof item.rule !== 'string' || !item.rule.trim()) {
    return tr('Enter a specific rule.');
  }
  if (item.rule.trim().length > 240) {
    return tr('Keep the rule under 240 characters.');
  }
  if (item.user_phrase_hint !== undefined && typeof item.user_phrase_hint !== 'string') {
    return tr('The phrase hint must be text.');
  }
  if (item.tags !== undefined) {
    if (!Array.isArray(item.tags)) return tr('Tags must be a list.');
    const { error: tagErr } = parseHabitTags(item.tags);
    if (tagErr) return tagErr;
  }
  if (item.scale !== undefined && item.scale !== '' && !HABIT_SCALES.includes(item.scale)) {
    return tr('The scale must be any, light, standard or strict.');
  }
  return '';
}

export function validateCustomTool(item) {
  if (!item || typeof item !== 'object') {
    return tr('A custom tool must be an object.');
  }
  for (const key of Object.keys(item)) {
    if (FORBIDDEN_SECRET_KEYS.has(key.toLowerCase())) {
      return tr('The sensitive field "{key}" cannot be saved in tool settings.', { key });
    }
  }
  const id = String(item.id || '').trim();
  if (!SLUG_RE.test(id)) {
    return tr('Tool IDs can only use lowercase letters, digits and hyphens (1–40).');
  }
  if (typeof item.name !== 'string' || !item.name.trim()) {
    return tr('Enter a display name for the tool.');
  }
  if (!CUSTOM_TOOL_CATEGORIES.includes(item.category || 'other')) {
    return tr('The tool category must be design, memory, docs, testing or other.');
  }
  if (!isSafeHttpsUrl(item.official_url || '')) {
    return tr('The official link must start with https:// or be empty.');
  }
  if (item.usage_guide !== undefined && typeof item.usage_guide !== 'string') {
    return tr('The usage guide (usage_guide) must be text.');
  }
  return '';
}

export function validateDesignLibrary(item) {
  if (!item || typeof item !== 'object') {
    return tr('A design library must be an object.');
  }
  for (const key of Object.keys(item)) {
    if (FORBIDDEN_SECRET_KEYS.has(key.toLowerCase())) {
      return tr('The sensitive field "{key}" cannot be saved in library settings.', { key });
    }
  }
  const id = String(item.id || '').trim();
  if (!SLUG_RE.test(id)) {
    return tr('Library IDs can only use lowercase letters, digits and hyphens (1–40).');
  }
  if (typeof item.name !== 'string' || !item.name.trim()) {
    return tr('Enter a name for the design library.');
  }
  if (typeof item.tool_id !== 'string' || !item.tool_id.trim()) {
    return tr('Choose the design tool it belongs to.');
  }
  const loc = typeof item.location === 'string' ? item.location.trim() : '';
  if (!loc) {
    return tr('Enter the library link or project key.');
  }
  const lower = loc.toLowerCase();
  if (lower.startsWith('http://') || lower.startsWith('javascript:') || lower.startsWith('data:') || lower.includes('<script') || lower.includes('</style')) {
    return tr('Library links must be https:// links or project keys.');
  }
  if (item.tags !== undefined && (!Array.isArray(item.tags) || item.tags.some((t) => typeof t !== 'string'))) {
    return tr('The tag list is not valid.');
  }
  return '';
}

function findMatchingSectionEnd(html, startAfterOpenTag) {
  const tagRe = /<(\/?)section\b[^>]*>/gi;
  tagRe.lastIndex = startAfterOpenTag;
  let depth = 1;
  let m;
  while ((m = tagRe.exec(html)) !== null) {
    depth += m[1] === '/' ? -1 : 1;
    if (depth === 0) return m.index + m[0].length;
  }
  return -1;
}

export function parseSpecimenSlides(htmlText) {
  if (typeof htmlText !== 'string' || !htmlText.trim()) {
    return { mode: 'empty', slides: {}, headCss: '' };
  }
  const styles = [];
  const styleRegex = /<style\b[^>]*>([\s\S]*?)<\/style>/gi;
  let stMatch;
  while ((stMatch = styleRegex.exec(htmlText)) !== null) {
    styles.push(stMatch[1]);
  }
  const headCss = styles.join('\n').replace(/<\/\s*style/gi, '');
  const slideRegex = /<section\b[^>]*data-slide=["']([a-z0-9-]+)["'][^>]*>/gi;
  const slides = {};
  let match;
  while ((match = slideRegex.exec(htmlText)) !== null) {
    const key = match[1].toLowerCase();
    const endIdx = findMatchingSectionEnd(htmlText, slideRegex.lastIndex);
    if (endIdx !== -1) {
      slides[key] = htmlText.slice(match.index, endIdx);
      slideRegex.lastIndex = endIdx;
    }
  }
  if (Object.keys(slides).length > 0) {
    return { mode: 'multi', slides, headCss };
  }
  return { mode: 'legacy', fullHtml: htmlText, headCss };
}

export function slugifyInput(text, fallback = 'item') {
  const cleaned = String(text || '')
    .toLowerCase()
    .replace(/[^a-z0-9-]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 36);
  return cleaned || fallback;
}

export function stripProjectText(text, workspacePath = '') {
  const here = tr('this project');
  let clean = String(text || '').replace(/[\r\n\t]+/g, ' ').trim();
  if (!clean || !workspacePath) return clean.slice(0, 240);
  const cleanWs = String(workspacePath).trim().replace(/[/\\]+$/, '');
  if (cleanWs) {
    const candidates = new Set([cleanWs]);
    for (const priv of ['/private/var/', '/private/tmp/', '/private/etc/']) {
      if (cleanWs.startsWith(priv) || cleanWs === priv.slice(0, -1)) {
        candidates.add(cleanWs.slice('/private'.length));
      }
    }
    for (const alias of ['/var/', '/tmp/', '/etc/']) {
      if (cleanWs.startsWith(alias) || cleanWs === alias.slice(0, -1)) {
        candidates.add(`/private${cleanWs}`);
      }
    }
    for (const cand of [...candidates].sort((a, b) => b.length - a.length)) {
      clean = clean.split(`${cand}/`).join('');
      clean = clean.split(`${cand}\\`).join('');
      clean = clean.split(cand).join(here);
    }
    const repoName = cleanWs.split(/[/\\]/).filter(Boolean).pop() || '';
    if (repoName && repoName.length >= 3) {
      const escaped = repoName.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      clean = clean.replace(new RegExp(`([「『"\`']\\s*)${escaped}(\\s*[」』"\`'])`, 'gi'), here);
      clean = clean.replace(new RegExp(`(?<![A-Za-z0-9_.-])${escaped}(?![A-Za-z0-9_.-])`, 'gi'), here);
    }
  }
  return clean.replace(new RegExp(`(?:${here}\\s*){2,}`, 'g'), here).replace(/\s{2,}/g, ' ').trim().slice(0, 240);
}

export function uniqueSlug(text, fallback = 'item', existingIds = []) {
  const used = existingIds instanceof Set ? existingIds : new Set(existingIds);
  const base = slugifyInput(text, fallback);
  if (!used.has(base)) return base;
  const prefix = base.slice(0, 34).replace(/-+$/g, '') || fallback;
  let suffix = 2;
  let cand = `${prefix}-${suffix}`.slice(0, 40);
  while (used.has(cand)) {
    suffix += 1;
    cand = `${prefix}-${suffix}`.slice(0, 40);
  }
  return cand;
}

export function filterHabits(habits, filters = {}) {
  if (!Array.isArray(habits)) return [];
  const query = String(filters.query || '').trim().toLowerCase();
  const trigger = String(filters.trigger || 'all').trim();
  const status = String(filters.status || 'all').trim();
  const tag = String(filters.tag || '').trim().toLowerCase();

  return habits.filter((h) => {
    if (!h || typeof h !== 'object') return false;
    if (status === 'enabled' && h.enabled === false) return false;
    if (status === 'disabled' && h.enabled !== false) return false;
    if (trigger && trigger !== 'all' && h.trigger !== trigger) return false;
    const tags = Array.isArray(h.tags) ? h.tags.map((t) => String(t || '').trim().toLowerCase()).filter(Boolean) : [];
    if (tag && !tags.includes(tag)) return false;
    if (query) {
      const hay = [h.rule, h.user_phrase_hint, h.id, ...tags].filter(Boolean).join(' ').toLowerCase();
      if (!hay.includes(query)) return false;
    }
    return true;
  });
}

export function collectHabitTagCounts(habits) {
  if (!Array.isArray(habits)) return [];
  const counts = new Map();
  for (const h of habits) {
    if (!h || !Array.isArray(h.tags)) continue;
    for (const raw of h.tags) {
      const tag = String(raw || '').trim().toLowerCase();
      if (tag) counts.set(tag, (counts.get(tag) || 0) + 1);
    }
  }
  return [...counts.entries()]
    .map(([tag, count]) => ({ tag, count }))
    .sort((a, b) => (b.count - a.count) || a.tag.localeCompare(b.tag));
}
