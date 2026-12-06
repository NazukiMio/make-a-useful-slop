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
  const urlTheme = typeof window !== 'undefined'
    ? new URLSearchParams(window.location.search).get('theme')
    : '';
  await store.actions.init(initialState);
  if (urlTheme === 'dark' || urlTheme === 'light') {
    store.actions.setPreviewTheme(urlTheme);
  }
}

bootstrap();
