import { createMcpAdapter } from './adapters/mcp-app.js';
import { createStandaloneAdapter } from './adapters/standalone.js';
import { createKitRegistry } from './core/kit-contract.js';
import { createStudioStore } from './core/store.js';
import { kineticBentoKit } from './kits/kinetic-bento/index.js';

const registry = createKitRegistry();
registry.registerKit(kineticBentoKit);

const hasHostBridge = typeof window !== 'undefined' && window.parent !== window;

async function bootstrap() {
  const rootEl = document.getElementById('studio-root');
  if (!rootEl) return;

  let adapter;
  let initialState = null;
  let store;

  if (hasHostBridge) {
    adapter = createMcpAdapter({
      onHostTheme: (theme) => {
        if (store) store.actions.setPreviewTheme(theme);
      },
      onToolResult: (payload) => {
        if (store) store.actions.applyHostState(payload);
      },
    });
    store = createStudioStore(adapter);
    try {
      initialState = await adapter.connect();
    } catch {
      adapter = createStandaloneAdapter();
      store = createStudioStore(adapter);
      initialState = await adapter.connect();
    }
  } else {
    adapter = createStandaloneAdapter();
    store = createStudioStore(adapter);
    initialState = await adapter.connect();
  }

  const kit = registry.getKit(store.getState().activeKitId) || kineticBentoKit;
  kit.mount(rootEl, store.getState, store.actions);
  const urlParams = typeof window !== 'undefined' ? new URLSearchParams(window.location.search) : null;
  const urlTheme = urlParams ? urlParams.get('theme') : '';
  const urlSkin = urlParams ? urlParams.get('skin') : '';
  const urlRoute = urlParams ? urlParams.get('route') : '';
  await store.actions.init(initialState);
  if (urlTheme === 'dark' || urlTheme === 'light') {
    store.actions.setPreviewTheme(urlTheme);
  }
  if (['mineral', 'atelier', 'kinetic', 'editorial', 'workbench'].includes(urlSkin)) {
    store.actions.setSkin(urlSkin, false);
  }
  if (urlRoute) {
    store.actions.navigate(urlRoute);
  }

  if (hasHostBridge && typeof document !== 'undefined' && typeof window !== 'undefined') {
    let lastAutoSyncAt = 0;
    const triggerAutoSync = () => {
      const now = Date.now();
      if (now - lastAutoSyncAt < 1000) return;
      lastAutoSyncAt = now;
      store.actions.syncStudioState({ silent: true, background: true });
    };
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible') triggerAutoSync();
    });
    window.addEventListener('focus', triggerAutoSync);
    window.setInterval(() => {
      if (!document.hidden) triggerAutoSync();
    }, 3000);
  }
}

bootstrap();
