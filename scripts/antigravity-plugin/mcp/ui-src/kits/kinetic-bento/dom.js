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
          if (sv !== undefined && sv !== null) {
            if (sk.startsWith('--')) node.style.setProperty(sk, String(sv));
            else node.style[sk] = String(sv);
          }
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

export function deliverAction(text, label, actions, opts) {
  return actions.deliverPrompt(text, label, opts);
}

export function copyTextWithToast(text, label, actions, opts) {
  return actions.deliverPrompt(text, label, opts);
}

export function triggerBlobDownload(text, filename) {
  if (typeof document === 'undefined' || typeof Blob === 'undefined' || typeof URL === 'undefined' || typeof URL.createObjectURL !== 'function') {
    return false;
  }
  const blob = new Blob([String(text || '')], { type: 'application/json;charset=utf-8' });
  const href = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = href;
  link.download = filename;
  link.style.display = 'none';
  document.body.appendChild(link);
  link.click();
  setTimeout(() => {
    URL.revokeObjectURL(href);
    link.remove();
  }, 500);
  return true;
}
