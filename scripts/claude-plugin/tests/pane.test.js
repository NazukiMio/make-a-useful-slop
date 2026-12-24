import { expect, mock, test } from 'claude-code/testing'

// claude plugin test runs only *.test.ts: tests/guardrail-selftest/claude-plugin.py copies this file as one (it holds no TypeScript).

const SERVER = 'plugin:make-a-useful-slop:studio'
const PANE = {
  plugin: 'make-a-useful-slop',
  component: 'Pane',
  requestId: 'maus-studio',
  props: {
    title: 'MAUS Studio',
    isFocused: false,
    bodyColumns: 40,
    placement: 'dock',
    scroll: { offset: 0, bodyRows: 20 },
    view: {},
  },
}

const SUMMARY = {
  ok: true,
  lang: 'zh',
  project: { loaded: true, name: 'demo-shop', tier: '标准', sealed: false, requested_tier: '严格' },
  canvas: { review: 2, ready: 1, unsent_annotations: 3 },
  last_review: { score: 8.6, max_score: 10, status: 'pass' },
  web_url: 'http://127.0.0.1:1/studio?t=x',
}

function studio(on, outbox, summary = SUMMARY) {
  const calls = []
  on('mcp.connect', () => ({ value: { isConnected: true, server: SERVER } }))
  on('mcp.call', (_, e) => {
    const args = e.args ?? {}
    expect(e.tool).toBe('maus_side_pane')
    expect(String(args.key).length).toBeGreaterThan(15)
    calls.push({ action: String(args.action), args })
    const body =
      args.action === 'take_outbox'
        ? { ok: true, messages: outbox.shift() ?? [] }
        : args.action === 'summary'
          ? summary
          : { ok: true, lang: summary.lang, url: SUMMARY.web_url, opened: true }
    return { value: { content: [], isError: false, structuredContent: body } }
  })
  return calls
}

test('the command opens the pane and the browser page, and the pane shows the project', async ($, on) => {
  const clock = mock.clock(on)
  const calls = studio(on, [])
  const opened = []
  on('command.register', () => ({ value: { command: 'maus-pane' } }))
  on('ui.open', (_, e) => {
    opened.push(e.id)
    return { value: { isPlaced: true } }
  })
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('command.run', () => ({ text: '' }))

  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  await $.command.run({ command: 'maus-pane', args: '' })
  expect(opened).toEqual(['maus-studio'])
  expect(calls.find(c => c.action === 'web')?.args.open).toBe(true)
  // One key per session, the same on every call.
  expect(new Set(calls.map(c => c.args.key)).size).toBe(1)

  await clock.advance(2000)
  for (const surface of ['terminal', 'desktop', 'vscode', 'mobile']) {
    const ui = await $.ui.mount({ ...PANE, surface })
    expect((await ui.find({ type: 'Text', text: /demo-shop/ }))?.text).toBe('demo-shop')
    expect((await ui.find({ type: 'Text', text: /^标准$/ }))?.text).toBe('标准')
    expect((await ui.find({ type: 'Text', text: /待审草稿/ }))?.text).toBe('待审草稿')
    expect((await ui.find({ type: 'Text', text: /^3$/ }))?.text).toBe('3')
    expect((await ui.find({ type: 'Text', text: /8\.6 \/ 10/ }))?.text).toBe('8.6 / 10')
    expect((await ui.find({ type: 'Text', text: /档位/ }))?.text).toBe('已选「严格」档位，等助手应用')
    await ui.unmount()
  }
})

test('an English reader sees an English pane', async ($, on) => {
  const clock = mock.clock(on)
  studio(on, [], { ...SUMMARY, lang: 'en', project: { ...SUMMARY.project, tier: 'Standard', requested_tier: 'Strict' } })
  on('command.register', () => ({ value: { command: 'maus-pane' } }))
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('command.run', () => ({ text: '' }))

  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  expect((await $.command.run({ command: 'maus-pane', args: '' })).text).toContain('browser')
  await clock.advance(2000)
  const ui = await $.ui.mount({ ...PANE, surface: 'desktop' })
  expect((await ui.find({ type: 'Text', text: /To review/ }))?.text).toBe('To review')
  expect((await ui.find({ type: 'Text', text: /selected/ }))?.text).toBe('Strict selected, waiting for the assistant')
  expect(await ui.find({ type: 'Text', text: /[\u4e00-\u9fff]/ })).toBeFalsy()
  await ui.unmount()
})

test('messages the web page queued are submitted as prompts, only while the pane is active', async ($, on) => {
  const clock = mock.clock(on)
  const calls = studio(on, [['发去开发：draft-1']])
  const submitted = []
  on('command.register', () => ({ value: { command: 'maus-pane' } }))
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('command.run', () => ({ text: '' }))
  on('prompt.submit', (_, e) => {
    submitted.push(e.text)
    return { text: e.text }
  })

  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  await clock.advance(6000)
  expect(calls.filter(c => c.action === 'take_outbox').length).toBe(0)

  await $.command.run({ command: 'maus-pane', args: '' })
  await clock.advance(2000)
  expect(submitted).toEqual(['发去开发：draft-1'])
})

test('an old Studio server left running after an upgrade is named, with what to do', async ($, on) => {
  on('mcp.connect', () => ({ value: { isConnected: true, server: SERVER } }))
  on('mcp.call', () => ({
    value: { content: [{ type: 'text', text: '未知工具: maus_side_pane' }], isError: true, structuredContent: { ok: false } },
  }))
  on('command.register', () => ({ value: { command: 'maus-pane' } }))
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  let said = ''
  on('command.run', (_, e) => ({ text: '' }))

  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  said = (await $.command.run({ command: 'maus-pane', args: '' })).text ?? ''
  expect(said).toContain('/mcp')
  const ui = await $.ui.mount({ ...PANE, surface: 'desktop' })
  expect((await ui.find({ type: 'Text', text: /before the upgrade/ }))?.text).toContain('new conversation')
  await ui.unmount()
})
