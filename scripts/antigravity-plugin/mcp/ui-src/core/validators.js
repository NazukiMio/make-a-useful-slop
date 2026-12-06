export const SAFE_COLOR_RE = /^(#[0-9a-fA-F]{3,8}|rgba?\([0-9., %]+\))$/;
export const SLUG_RE = /^[a-z0-9][a-z0-9-]{0,39}$/;
export const HTTPS_URL_RE = /^https:\/\/[^\s<>"']+$/i;

export const HABIT_TRIGGERS = ['report', 'ui', 'code', 'scope'];
export const CUSTOM_TOOL_CATEGORIES = ['design', 'memory', 'docs', 'testing', 'other'];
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
    return '习惯规则必须是对象。';
  }
  for (const key of Object.keys(item)) {
    if (FORBIDDEN_PREF_KEYS.has(key.toLowerCase())) {
      return `禁止在打回习惯中持久化会话中断字段 "${key}"。`;
    }
  }
  const id = String(item.id || '').trim();
  if (!SLUG_RE.test(id)) {
    return '习惯 ID 仅允许小写字母、数字和连字符（1–40 位）。';
  }
  if (!HABIT_TRIGGERS.includes(item.trigger)) {
    return '触发阶段仅支持 report / ui / code / scope。';
  }
  if (typeof item.rule !== 'string' || !item.rule.trim()) {
    return '请填写具体的打回自查规则。';
  }
  if (item.rule.trim().length > 240) {
    return '规则说明请控制在 240 字以内。';
  }
  if (item.user_phrase_hint !== undefined && typeof item.user_phrase_hint !== 'string') {
    return '口癖提示必须是文本。';
  }
  return '';
}

export function validateCustomTool(item) {
  if (!item || typeof item !== 'object') {
    return '自定义工具必须是对象。';
  }
  for (const key of Object.keys(item)) {
    if (FORBIDDEN_SECRET_KEYS.has(key.toLowerCase())) {
      return `禁止在自定义工具配置中保存敏感字段 "${key}"。`;
    }
  }
  const id = String(item.id || '').trim();
  if (!SLUG_RE.test(id)) {
    return '工具 ID 仅允许小写字母、数字和连字符（1–40 位）。';
  }
  if (typeof item.name !== 'string' || !item.name.trim()) {
    return '请填写工具显示名称。';
  }
  if (!CUSTOM_TOOL_CATEGORIES.includes(item.category || 'other')) {
    return '工具分类仅支持 design / memory / docs / testing / other。';
  }
  if (!isSafeHttpsUrl(item.official_url || '')) {
    return '官方链接仅允许 https:// 开头或留空。';
  }
  if (item.usage_guide !== undefined && typeof item.usage_guide !== 'string') {
    return '工具调用说明(usage_guide)必须是文本。';
  }
  return '';
}

export function validateDesignLibrary(item) {
  if (!item || typeof item !== 'object') {
    return '外部设计库配置必须是对象。';
  }
  for (const key of Object.keys(item)) {
    if (FORBIDDEN_SECRET_KEYS.has(key.toLowerCase())) {
      return `禁止在设计库配置中保存敏感字段 "${key}"。`;
    }
  }
  const id = String(item.id || '').trim();
  if (!SLUG_RE.test(id)) {
    return '设计库代号仅允许小写字母、数字和连字符（1–40 位）。';
  }
  if (typeof item.name !== 'string' || !item.name.trim()) {
    return '请填写设计库名称。';
  }
  if (typeof item.tool_id !== 'string' || !item.tool_id.trim()) {
    return '请选择所属设计工具。';
  }
  const loc = typeof item.location === 'string' ? item.location.trim() : '';
  if (!loc) {
    return '请填写外部设计库链接或项目标识。';
  }
  const lower = loc.toLowerCase();
  if (lower.startsWith('http://') || lower.startsWith('javascript:') || lower.startsWith('data:') || lower.includes('<script') || lower.includes('</style')) {
    return '设计库链接仅允许 https:// 安全链接或项目标识。';
  }
  if (item.tags !== undefined && (!Array.isArray(item.tags) || item.tags.some((t) => typeof t !== 'string'))) {
    return '标签列表格式有误。';
  }
  return '';
}

export function parseSpecimenSlides(htmlText) {
  if (typeof htmlText !== 'string' || !htmlText.trim()) {
    return { mode: 'empty', slides: {} };
  }
  const slideRegex = /<section\b[^>]*data-slide=["']([a-z0-9-]+)["'][^>]*>([\s\S]*?)<\/section>/gi;
  const slides = {};
  let match;
  while ((match = slideRegex.exec(htmlText)) !== null) {
    const key = match[1].toLowerCase();
    slides[key] = match[0];
  }
  if (Object.keys(slides).length > 0) {
    return { mode: 'multi', slides };
  }
  return { mode: 'legacy', fullHtml: htmlText };
}

export function slugifyInput(text, fallback = 'item') {
  const cleaned = String(text || '')
    .toLowerCase()
    .replace(/[^a-z0-9-]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 36);
  return cleaned || fallback;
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
