// The MAUS side pane for Claude Code (plain JSX: the repo's commit gate has no TypeScript toolchain).
// Its state lives in this module (a $.state value would need a TypeScript contract), redrawn with
// $.ui.invalidate. key is the pane's secret for the maus_side_pane tool; a reload makes a new one, which
// the server accepts once the old key has been quiet for a few seconds.
// Claude Code draws an MCP App inline in the
// transcript, where it scrolls away, so the full Studio runs in the browser page of
// the shared MAUS Runtime host (studio/web_server.py; mcp/host_adapter.py only
// attaches this session to it) and this pane stays beside the chat: project status,
// a button that opens the page, and delivery of what the page sends back.

const PANE = 'maus-studio'
const TITLE = 'MAUS Studio'
const OPEN_TOOL = 'mcp__plugin_make-a-useful-slop_studio__open_maus_studio'
// Claude Code hides app-only MCP tools from mods, so the pane talks through one keyed tool.
const PANE_TOOL = 'maus_side_pane'
const OUTBOX_MS = 2000
const SUMMARY_EVERY = 8 // outbox polls between two summary refreshes
// An upgrade replaces the files, but the running Studio server keeps the old code until it restarts.
const UNKNOWN_TOOL = /未知工具|unknown tool|no connected MCP tool/i

// Fixed words of the pane: [Chinese, English]. The server says which language the user reads.
const WORDS = {
  stale: ['正在运行的 Studio 服务器还是升级前的版本：开一个新对话，或在 /mcp 里重连 studio，再打开一次。', 'The running Studio server is from before the upgrade: start a new conversation, or reconnect studio in /mcp, then open it again.'],
  noServer: ['MAUS Studio 服务器没有连上，先在 /mcp 里确认 studio 已连接。', 'The MAUS Studio server is not connected. Check that studio is connected in /mcp.'],
  webFailed: ['网页版没能启动', 'The browser page could not be started'],
  paneOnly: ['侧栏已打开。', 'The side pane is open. '],
  opened: ['已打开 MAUS 侧栏，完整 Studio 在浏览器里。', 'The MAUS side pane is open; the full Studio is in your browser.'],
  loading: ['正在读取项目…', 'Reading the project…'],
  notSetUp: ['还没接入 MAUS', 'MAUS is not set up'],
  howToSetUp: ['在对话里说「接入 MAUS」', 'Say "set up MAUS" in the chat'],
  thisProject: ['当前项目', 'This project'],
  pending: ['已选「{tier}」档位，等助手应用', '{tier} selected, waiting for the assistant'],
  review: ['待审草稿', 'To review'],
  ready: ['待开发', 'To build'],
  notes: ['未发批注', 'Unsent notes'],
  lastReview: ['最近评审', 'Last review'],
  none: ['暂无', 'None'],
  notCompared: ['还没比过', 'Not compared yet'],
  notTried: ['还没试过', 'Not tried yet'],
  openStudio: ['打开完整 Studio', 'Open full Studio'],
  refresh: ['刷新', 'Refresh'],
}

function payload(res) {
  if (!res || res.isError) return {}
  if (res.structuredContent && typeof res.structuredContent === 'object') {
    return res.structuredContent
  }
  const block = res.content.find(c => c.type === 'text')
  try {
    const parsed = JSON.parse(block?.text ?? '')
    return parsed && typeof parsed === 'object' ? parsed : {}
  } catch {
    return {}
  }
}

// A call that throws (server gone, tool missing) becomes an error result, so the pane can say why.
function failed(err) {
  return { isError: true, content: [{ type: 'text', text: err instanceof Error ? err.message : String(err) }] }
}

function texts(out) {
  const list = Array.isArray(out.messages) ? out.messages : []
  return list.filter(t => typeof t === 'string' && t.trim() !== '')
}

export const register = on => {
  let server = ''
  let lang = 'en'
  const w = key => WORDS[key][lang === 'zh' ? 0 : 1]
  const heard = out => {
    if (out.lang) lang = out.lang
    return out
  }
  let ticks = 0
  let view = { summary: null, note: '', active: false, key: crypto.randomUUID() }

  on('session.start', async ($, e, next) => {
    const conn = await $.mcp.connect('studio')
    server = conn.isConnected ? conn.server : ''
    await $.command.register({
      name: 'maus-pane',
      description: 'Show the MAUS Studio side pane and open the full Studio in the browser',
    })
    // One timer per session; it does nothing until the pane has been opened.
    $.clock.every(OUTBOX_MS, async () => {
      const v = view
      if (!v.active || !server) return
      ticks += 1
      const out = payload(await $.mcp.call(server, PANE_TOOL, { key: v.key, action: 'take_outbox' }).catch(failed))
      const messages = texts(out)
      for (const text of messages) {
        await $.prompt.submit({ text })
      }
      if (messages.length || ticks % SUMMARY_EVERY === 1) {
        const summary = heard(payload(
          await $.mcp.call(server, PANE_TOOL, { key: v.key, action: 'summary' }).catch(failed),
        ))
        if (summary.ok) {
          view = { ...view, summary }
          $.ui.invalidate('ui.render')
        }
      }
    })
    return next(e)
  })

  on('command.run', { command: 'maus-pane' }, async $ => {
    if (!server) return { text: w('noServer') }
    ticks = 0
    view = { ...view, active: true, note: '' }
    void $.ui.open({ id: PANE, title: TITLE })
    const { key } = view
    const raw = await $.mcp.call(server, PANE_TOOL, { key, action: 'web', open: true }).catch(failed)
    const web = heard(payload(raw))
    if (!web.ok) {
      const detail = raw?.content.find(c => c.type === 'text')?.text || ''
      const stale = UNKNOWN_TOOL.test(detail)
      const note = stale ? w('stale') : `${w('webFailed')}${detail ? ` (${detail.slice(0, 200)})` : ''}`
      view = { ...view, note }
      $.ui.invalidate('ui.render')
      return { text: `${w('paneOnly')}${note}` }
    }
    return { text: w('opened') }
  })

  // The model opened Studio: the server has opened the browser page; show the pane beside the chat.
  on('tool.call', { tool: OPEN_TOOL }, async ($, e, next) => {
    const ran = await next(e)
    try {
      ticks = 0
      view = { ...view, active: true, note: '' }
      void $.ui.open({ id: PANE, title: TITLE })
    } catch {
      // The pane is a convenience: never let it change the tool's result.
    }
    return ran
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text, Button, Progress } = $.ui.resolve(e)
    const v = view
    const s = v.summary
    const p = s?.project
    const c = s?.canvas
    const r = s?.last_review
    const openWeb = async () => {
      if (server) await $.mcp.call(server, PANE_TOOL, { key: v.key, action: 'web', open: true }).catch(failed)
    }
    const refresh = async () => {
      if (!server) return
      const summary = heard(payload(
        await $.mcp.call(server, PANE_TOOL, { key: v.key, action: 'summary' }).catch(failed),
      ))
      if (summary.ok) {
        view = { ...view, summary }
        $.ui.invalidate('ui.render')
      }
    }
    const tile = (key, value, label, hot) => (
      <Box key={key} flexDirection="column" flexGrow={1} borderStyle="round" borderDimColor paddingX={1}>
        <Text size="title" weight="semibold" tabular color={hot ? 'warning' : undefined}>
          {String(value)}
        </Text>
        <Text size="caption" dimColor>
          {label}
        </Text>
      </Box>
    )
    const pending = p?.requested_tier || ''
    const ratio = r && r.max_score > 0 ? r.score / r.max_score : 0
    return (
      <Box flexDirection="column" gap={1} paddingX={1}>
        {!s && <Text dimColor>{w('loading')}</Text>}
        {p && !p.loaded && (
          <Box flexDirection="column">
            <Text size="heading" weight="semibold">{w('notSetUp')}</Text>
            <Text size="caption" dimColor>
              {w('howToSetUp')}
            </Text>
          </Box>
        )}
        {p && p.loaded && (
          <Box flexDirection="row" justifyContent="space-between" alignItems="center">
            <Text size="heading" weight="semibold" wrap="truncate-end">
              {p.name || w('thisProject')}
            </Text>
            <Text size="caption" dimColor>
              {p.tier}
            </Text>
          </Box>
        )}
        {pending && (
          <Text size="caption" color="warning">
            {w('pending').replace('{tier}', pending)}
          </Text>
        )}
        {p && p.loaded && c && (
          <Box flexDirection="row" gap={1}>
            {tile('review', c.review, w('review'), c.review > 0)}
            {tile('ready', c.ready, w('ready'), false)}
            {tile('notes', c.unsent_annotations, w('notes'), c.unsent_annotations > 0)}
          </Box>
        )}
        {p && p.loaded && (
          <Box flexDirection="column">
            <Box flexDirection="row" justifyContent="space-between">
              <Text size="caption" dimColor>
                {w('lastReview')}
              </Text>
              <Text weight="semibold" tabular>
                {!r ? w('none') : r.score == null ? r.track === 'prompt' ? w('notTried') : w('notCompared') : `${r.score} / ${r.max_score}`}
              </Text>
            </Box>
            {r && r.score != null && (
              <Progress
                label={w('lastReview')}
                value={r.score}
                max={r.max_score}
                valueText={`${r.score} / ${r.max_score}`}
                color={ratio >= 0.8 ? 'success' : ratio >= 0.6 ? 'warning' : 'error'}
              />
            )}
          </Box>
        )}
        {v.note && (
          <Text size="caption" color="warning">
            {v.note}
          </Text>
        )}
        <Button key="open" variant="primary" onPress={openWeb}>
          {w('openStudio')}
        </Button>
        <Button key="refresh" plain dimColor onPress={refresh}>
          {w('refresh')}
        </Button>
      </Box>
    )
  })
}
