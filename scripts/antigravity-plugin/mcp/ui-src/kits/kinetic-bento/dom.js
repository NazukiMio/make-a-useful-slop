import { isSafeColor } from '../../core/validators.js';

export function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  if (attrs && typeof attrs === 'object') {
    for (const [k, v] of Object.entries(attrs)) {
      if (v === null || v === undefined || v === false) continue;
      if (k === 'className') {
        node.className = v;
      } else if (k === 'dataset' && typeof v === 'object') {
        for (const [dk, dv] of Object.entries(v)) {
          if (dv !== undefined && dv !== null) node.dataset[dk] = String(dv);
        }
      } else if (k.startsWith('on') && typeof v === 'function') {
        node.addEventListener(k.slice(2).toLowerCase(), v);
      } else if (k === 'style' && typeof v === 'object') {
        for (const [sk, sv] of Object.entries(v)) {
          if (sv !== undefined && sv !== null) node.style[sk] = String(sv);
        }
      } else if (k === 'checked' || k === 'disabled' || k === 'selected' || k === 'readOnly') {
        node[k] = Boolean(v);
      } else if (k === 'value') {
        node.value = String(v);
      } else {
        node.setAttribute(k, v === true ? '' : String(v));
      }
    }
  }
  appendChildren(node, children);
  return node;
}

export function appendChildren(parent, items) {
  for (const child of items.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    if (child instanceof Node) {
      parent.appendChild(child);
    } else {
      parent.appendChild(document.createTextNode(String(child)));
    }
  }
}

export function safeSwatch(color, fallback = '#ebe6d7') {
  return isSafeColor(color) ? color.trim() : fallback;
}

export async function copyTextWithToast(text, label, actions) {
  try {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
      await navigator.clipboard.writeText(text);
      actions.showToast(`已复制${label}，可直接粘贴发给助手。`);
      return;
    }
  } catch {
    // Fallback below
  }
  actions.showToast(`${label}：${text}`);
}
