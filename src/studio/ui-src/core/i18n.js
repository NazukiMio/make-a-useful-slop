import { ZH } from './zh.js';

// The English text is the key; zh.js holds the Chinese. `@@word` tells apart two uses of the same English and is never shown.
// Values: {name}. Plurals: {name|one|many}.
let lang = 'en';

const toLang = (tag) => (String(tag || '').toLowerCase().split('-')[0] === 'zh' ? 'zh' : 'en');

/** Returns true when the language changed. */
export function setLang(tag) {
  const next = toLang(tag);
  const changed = next !== lang;
  lang = next;
  return changed;
}
export const getLang = () => lang;
export const locale = () => (lang === 'zh' ? 'zh-CN' : 'en');

export function tr(key, params = {}) {
  const text = (lang === 'zh' && Object.hasOwn(ZH, key) ? ZH[key] : String(key ?? '')).replace(/@@[a-z]+$/, '');
  return text.replace(/\{(\w+)(?:\|([^|{}]*)\|([^{}]*))?\}/g, (raw, name, one, many) => {
    if (!Object.hasOwn(params, name)) return raw;
    if (one === undefined) return String(params[name]);
    return Number(params[name]) === 1 ? one : many;
  });
}

/** Marks text that is looked up later, so the self-test still finds it. */
export const mark = (key) => key;
export const joinList = (items) => items.join(lang === 'zh' ? '、' : ', ');
export const joinClauses = (items) => items.join(lang === 'zh' ? '；' : '; ');
