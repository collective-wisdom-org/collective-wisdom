import { test } from 'node:test'
import assert from 'node:assert/strict'
import { request } from 'node:http'
import { mkdtempSync, mkdirSync, writeFileSync, rmSync, symlinkSync, realpathSync, readFileSync, readdirSync, existsSync } from 'node:fs'
import { execFileSync, spawn } from 'node:child_process'
import { createServer } from 'node:net'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { setTimeout as sleep } from 'node:timers/promises'
import { checkSentPy, codeFiles, codeVersion, mergedPageOf, pageVersion, pressResult, pressReturnMac, restartWatch, startServer, subscriptionPy, systemScheme } from './server.ts'

function tmpRoot(): string {
  return mkdtempSync(join(tmpdir(), 'dash-'))
}

function call(port: number, method: string, path: string, host?: string): Promise<{ status: number; body: string; headers: Record<string, unknown> }> {
  return new Promise((resolve, reject) => {
    const headers: Record<string, string> = host === undefined ? {} : { Host: host }
    const req = request({ host: '127.0.0.1', port, method, path, headers, setHost: host !== undefined }, (res) => {
      let body = ''
      res.on('data', (c) => (body += c))
      res.on('end', () => resolve({ status: res.statusCode ?? 0, body, headers: res.headers }))
    })
    req.on('error', reject)
    req.end()
  })
}

/** A git repo under a `.worktrees` folder, so snapshots at its root count as a worktree session and match a card on branch main. */
function wtRoot(): string {
  const root = join(realpathSync(mkdtempSync(join(tmpdir(), 'dash-'))), '.worktrees', 'dash')
  mkdirSync(root, { recursive: true })
  execFileSync('git', ['init', '-q', '-b', 'main', root])
  return root
}

const sessionIds = (api: any): string[] =>
  api.status.flatMap((g: any) => g.rows).flatMap((row: any) => row.gantt ?? []).map((s: { sessionId: string }) => s.sessionId)

const goodSnap = { sessionId: 'good', cwd: '', updatedAt: Date.now(), total: null, rows: [] }
const outsideDirs: string[] = []
const goodState = { tickets: { 'CW-1': { title: 'one', stage: 'build', status: 'coding', branch: 'main' } } }

test('host check', async () => {
  const root = tmpRoot()
  const srv = await startServer({ root, port: 0 })
  try {
    const p = srv.port
    const cases: [string | undefined, number][] = [
      [`127.0.0.1:${p}`, 200],
      [`localhost:${p}`, 200],
      ['evil.example', 403],
      ['127.0.0.1:1', 403],
      [undefined, 403],
    ]
    for (const route of ['/api', '/health']) {
      for (const [host, want] of cases) {
        const r = await call(p, 'GET', route, host)
        assert.equal(r.status, want, `${route} Host=${host}`)
      }
    }
  } finally {
    await srv.close()
    rmSync(root, { recursive: true, force: true })
  }
})

test('page version changes with either page file and is null when one is missing', () => {
  const dir = tmpRoot()
  try {
    writeFileSync(join(dir, 'index.html'), 'a')
    writeFileSync(join(dir, 'app.js'), 'b')
    const base = pageVersion(dir)
    assert.match(String(base), /^[0-9a-f]{16}$/)
    assert.equal(pageVersion(dir), base)
    writeFileSync(join(dir, 'app.js'), 'c')
    const js = pageVersion(dir)
    writeFileSync(join(dir, 'index.html'), 'd')
    const html = pageVersion(dir)
    assert.equal(new Set([base, js, html]).size, 3)
    rmSync(join(dir, 'app.js'))
    assert.equal(pageVersion(dir), null)
  } finally {
    rmSync(dir, { recursive: true, force: true })
  }
})

test('/api carries the version of the served page files', async () => {
  const root = tmpRoot()
  const srv = await startServer({ root, port: 0 })
  try {
    const body = JSON.parse((await call(srv.port, 'GET', '/api', `127.0.0.1:${srv.port}`)).body)
    assert.equal(body.version, pageVersion(join(import.meta.dirname, 'page')))
    assert.ok(body.version)
  } finally {
    await srv.close()
    rmSync(root, { recursive: true, force: true })
  }
})

test('mergedPage: an integer from 0 to 19, anything else reads as 0', () => {
  const cases: [string, number][] = [['/api', 0], ['/api?mergedPage=2', 2], ['/api?mergedPage=19', 19], ['/api?mergedPage=20', 0], ['/api?mergedPage=99', 0], ['/api?mergedPage=-1', 0], ['/api?mergedPage=abc', 0], ['/api?mergedPage=1.5', 0], ['/api?mergedPage=', 0], ['/api?mergedPage=3&mergedPage=4', 3]]
  for (const [url, want] of cases) assert.equal(mergedPageOf(url), want, url)
})

test('method and routes', async () => {
  const root = tmpRoot()
  const srv = await startServer({ root, port: 0 })
  try {
    const host = `127.0.0.1:${srv.port}`
    assert.equal((await call(srv.port, 'POST', '/api', host)).status, 405)
    assert.equal((await call(srv.port, 'GET', '/nope', host)).status, 404)
    const h = await call(srv.port, 'GET', '/health', host)
    assert.deepEqual(JSON.parse(h.body), { ok: true, root, code: codeVersion(codeFiles(join(import.meta.dirname, 'server.ts'))), pid: process.pid })
    assert.equal(h.headers['x-content-type-options'], 'nosniff')
    assert.match(String((await call(srv.port, 'GET', '/', host)).headers['content-security-policy']), /default-src 'self'/)
  } finally {
    await srv.close()
    rmSync(root, { recursive: true, force: true })
  }
})

test('degraded inputs still answer', async () => {
  const cases: { name: string; setup: (root: string) => void; sessions: string[]; status?: number }[] = [
    { name: 'no .agent-team', setup: () => {}, sessions: [] },
    {
      name: 'half-written state',
      setup: (r) => {
        mkdirSync(join(r, '.agent-team'))
        writeFileSync(join(r, '.agent-team/state.json'), '{"tickets":')
      },
      sessions: [],
    },
    {
      name: 'bad and good snapshots',
      setup: (r) => {
        mkdirSync(join(r, '.agent-team/gantt'), { recursive: true })
        writeFileSync(join(r, '.agent-team/gantt/bad.json'), '{"rows":')
        writeFileSync(join(r, '.agent-team/state.json'), JSON.stringify(goodState))
        writeFileSync(join(r, '.agent-team/gantt/good.json'), JSON.stringify({ ...goodSnap, cwd: r }))
      },
      sessions: ['good'],
    },
    {
      name: 'symlinked gantt folder',
      setup: (r) => {
        const outside = tmpRoot()
        outsideDirs.push(outside)
        writeFileSync(join(outside, 'good.json'), JSON.stringify({ ...goodSnap, cwd: r }))
        mkdirSync(join(r, '.agent-team'))
        writeFileSync(join(r, '.agent-team/state.json'), JSON.stringify(goodState))
        symlinkSync(outside, join(r, '.agent-team/gantt'))
      },
      sessions: [],
    },
    {
      name: 'symlinked state.json',
      setup: (r) => {
        const outside = tmpRoot()
        outsideDirs.push(outside)
        writeFileSync(join(outside, 'state.json'), JSON.stringify(goodState))
        mkdirSync(join(r, '.agent-team'))
        symlinkSync(join(outside, 'state.json'), join(r, '.agent-team/state.json'))
      },
      sessions: [],
      status: 0,
    },
  ]
  for (const c of cases) {
    const root = wtRoot()
    c.setup(root)
    const srv = await startServer({ root, port: 0 })
    try {
      const r = await call(srv.port, 'GET', '/api', `127.0.0.1:${srv.port}`)
      assert.equal(r.status, 200, c.name)
      const api = JSON.parse(r.body)
      const got = sessionIds(api)
      assert.deepEqual(got, c.sessions, c.name)
      assert.ok(!('gantt' in api), c.name)
      assert.deepEqual(api.merged, [], c.name)
      if (c.status !== undefined) assert.equal(api.status.length, c.status, c.name)
    } finally {
      await srv.close()
      rmSync(join(root, '..', '..'), { recursive: true, force: true })
      for (const d of outsideDirs.splice(0)) rmSync(d, { recursive: true, force: true })
    }
  }
})

test('records spend in the background and writes nothing through a link', async () => {
  const cases: { name: string; link: boolean }[] = [{ name: 'real folder', link: false }, { name: '.agent-team is a link', link: true }]
  for (const c of cases) {
    const root = wtRoot()
    const outside = tmpRoot()
    const agent = join(root, '.agent-team')
    if (c.link) symlinkSync(outside, agent)
    else mkdirSync(agent)
    mkdirSync(join(agent, 'gantt'))
    writeFileSync(join(agent, 'state.json'), JSON.stringify(goodState))
    const rows = [{ id: 'main', depth: 0, name: 'm', repo: 'r', start: 1, end: 2, tokens: 40, cost: 0.5, kind: 'session' }, { id: 't', depth: 1, name: 't', repo: 'r', start: 1, end: 2, tokens: 99, cost: 0.1, kind: 'task' }]
    writeFileSync(join(agent, 'gantt/a.json'), JSON.stringify({ ...goodSnap, sessionId: 'a', cwd: root, total: 0.5, rows }))
    let srv = await startServer({ root, port: 0 })
    try {
      const file = join(outside, 'spend.json')
      if (c.link) {
        assert.ok(!existsSync(file), c.name)
        assert.deepEqual(readdirSync(outside).sort(), ['gantt', 'state.json'], c.name)
        assert.ok(!existsSync(join(outside, 'gantt-history.json')), c.name)
      } else {
        const ledger = JSON.parse(readFileSync(join(agent, 'spend.json'), 'utf8'))
        assert.deepEqual(ledger.sessions.a, { ticket: 'CW-1', cost: 0.5, claude: 0.5, tokens: 40, updatedAt: goodSnap.updatedAt })
        assert.deepEqual(readdirSync(agent).sort(), ['gantt', 'gantt-history.json', 'spend.json', 'state.json'], c.name)
        const history = JSON.parse(readFileSync(join(agent, 'gantt-history.json'), 'utf8'))
        assert.equal(history.sessions.a.ticket, 'CW-1')
        assert.equal(history.sessions.a.session.rows[0].tokens, 40)
        await srv.close()
        rmSync(join(agent, 'gantt/a.json'))
        writeFileSync(join(agent, 'gantt/b.json'), JSON.stringify({ ...goodSnap, sessionId: 'b', cwd: root, total: 0.5, rows }))
        srv = await startServer({ root, port: 0 })
        assert.deepEqual(Object.keys(JSON.parse(readFileSync(join(agent, 'gantt-history.json'), 'utf8')).sessions).sort(), ['a', 'b'])
      }
    } finally {
      await srv.close()
      rmSync(join(root, '..', '..'), { recursive: true, force: true })
      rmSync(outside, { recursive: true, force: true })
    }
  }
})

test('a root checkout project manager session reaches /api pm and stays after its snapshot is gone', async () => {
  const root = tmpRoot()
  const agent = join(root, '.agent-team')
  mkdirSync(join(agent, 'gantt'), { recursive: true })
  const row = { id: 'main', depth: 0, name: 'm', repo: 'r', start: 1, end: null, tokens: 1, cost: null, kind: 'session', segments: [[1, 2]] }
  const snap = { ...goodSnap, sessionId: 'pm1', cwd: root, rows: [row], threadId: 'thread:pm1', heading: 'BACKLOG RANKING' }
  writeFileSync(join(agent, 'gantt/pm1.json'), JSON.stringify(snap))
  let srv = await startServer({ root, port: 0 })
  try {
    const get = async () => JSON.parse((await call(srv.port, 'GET', '/api', `127.0.0.1:${srv.port}`)).body)
    assert.deepEqual((await get()).pm.map((p: any) => [p.sessionId, p.role, p.state]), [['pm1', 'ranking', 'finished']])
    assert.deepEqual(sessionIds(await get()), [])
    await srv.close()
    rmSync(join(agent, 'gantt/pm1.json'))
    srv = await startServer({ root, port: 0 })
    assert.deepEqual((await get()).pm.map((p: any) => p.sessionId), ['pm1'])
  } finally {
    await srv.close()
    rmSync(root, { recursive: true, force: true })
  }
})

test('a root checkout helper that filed a ticket is recorded as that ticket\'s session; one with none is not', async () => {
  const root = tmpRoot()
  const agent = join(root, '.agent-team')
  mkdirSync(join(agent, 'gantt'), { recursive: true })
  mkdirSync(join(root, 'docs/agents'), { recursive: true })
  writeFileSync(join(root, 'docs/agents/project.md'), '| Issue identifier prefix | `CW` |\n')
  const row = { id: 'main', depth: 0, name: 'm', repo: 'r', start: 1, end: null, tokens: 7, cost: null, kind: 'session', segments: [[1, 2]] }
  for (const [id, ticket] of [['h1', 'CW-9'], ['h2', null], ['h3', 'XX-9']]) writeFileSync(join(agent, `gantt/${id}.json`), JSON.stringify({ ...goodSnap, sessionId: id, cwd: root, rows: [row], heading: 'TICKET HELPER', ticket }))
  const srv = await startServer({ root, port: 0 })
  try {
    assert.deepEqual(Object.entries(JSON.parse(readFileSync(join(agent, 'gantt-history.json'), 'utf8')).sessions).map(([id, e]: [string, any]) => [id, e.ticket]), [['h1', 'CW-9']])
    assert.deepEqual(Object.keys(JSON.parse(readFileSync(join(agent, 'spend.json'), 'utf8')).sessions), ['h1'])
  } finally {
    await srv.close()
    rmSync(root, { recursive: true, force: true })
  }
})

test('a linear project serves the Todo (under Waiting to spec) and Backlog the Chief of Staff saved, and a ticket in state shows once', async () => {
  const root = tmpRoot()
  mkdirSync(join(root, '.agent-team'))
  mkdirSync(join(root, 'docs/agents'), { recursive: true })
  writeFileSync(join(root, 'docs/agents/project.md'), '| Tracker | `linear` |\n| Repo | <https://example.com/o/r> |\n| Issue identifier prefix | `CW` |\n')
  writeFileSync(join(root, '.agent-team/state.json'), JSON.stringify(goodState))
  const list = (...tickets: object[]) => ({ at: '2026-11-14T10:00:00Z', list: tickets })
  writeFileSync(join(root, '.agent-team/tracker-lists.json'), JSON.stringify({ todo: list({ id: 'CW-1', title: 'in state' }, { id: 'CW-2', title: 'next', priority: 2 }), backlog: list({ id: 'CW-3', title: 'later', priority: 'Low' }) }))
  const srv = await startServer({ root, port: 0 })
  try {
    const api = JSON.parse((await call(srv.port, 'GET', '/api', `127.0.0.1:${srv.port}`)).body)
    const groups = Object.fromEntries(api.status.map((g: any) => [g.name, g.rows.map((r: any) => r.id)]))
    assert.deepEqual([groups.Todo, groups['Waiting to spec'], groups.Backlog], [undefined, ['CW-2'], ['CW-3']])
    assert.equal(api.status.find((g: any) => g.name === 'Backlog').moreUrl, undefined)
    assert.equal(Object.values(groups).flat().filter((id) => id === 'CW-1').length, 1)
  } finally {
    await srv.close()
    rmSync(root, { recursive: true, force: true })
  }
})

test('keeps last good state when state.json is half-written', async () => {
  const root = tmpRoot()
  mkdirSync(join(root, '.agent-team'))
  writeFileSync(join(root, '.agent-team/state.json'), JSON.stringify(goodState))
  const srv = await startServer({ root, port: 0 })
  try {
    const host = `127.0.0.1:${srv.port}`
    const first = JSON.parse((await call(srv.port, 'GET', '/api', host)).body)
    assert.ok(first.status.length > 0)
    writeFileSync(join(root, '.agent-team/state.json'), '{"tickets":')
    const second = JSON.parse((await call(srv.port, 'GET', '/api', host)).body)
    assert.deepEqual(second.status, first.status)
  } finally {
    await srv.close()
    rmSync(root, { recursive: true, force: true })
  }
})

test('CLI starts through a symlinked directory', async () => {
  const root = tmpRoot()
  const link = join(tmpRoot(), 'dashboard-link')
  symlinkSync(import.meta.dirname, link)
  const port = await new Promise<number>((resolve, reject) => {
    const s = createServer()
    s.once('error', reject)
    s.listen(0, '127.0.0.1', () => {
      const p = (s.address() as { port: number }).port
      s.close(() => resolve(p))
    })
  })
  const child = spawn(process.execPath, [join(link, 'server.ts'), '--root', root, '--port', String(port)], { stdio: 'ignore' })
  try {
    let body = ''
    for (let i = 0; i < 30 && !body; i++) {
      await sleep(100)
      try {
        const r = await call(port, 'GET', '/health', `127.0.0.1:${port}`)
        if (r.status === 200) body = r.body
      } catch {}
    }
    const health = JSON.parse(body || 'null')
    assert.deepEqual({ ...health, code: typeof health.code, pid: typeof health.pid }, { ok: true, root, code: 'string', pid: 'number' })
  } finally {
    child.kill()
    rmSync(root, { recursive: true, force: true })
  }
})

test('codeFiles follows relative imports once, skips bare and missing ones', () => {
  const dir = tmpRoot()
  try {
    mkdirSync(join(dir, 'x'))
    mkdirSync(join(dir, 'b'))
    writeFileSync(join(dir, 'x', 'entry.ts'), "import fs from 'node:fs'\nimport { a } from './a.ts'\nimport type { C } from '../b/c.ts'\nimport './gone.ts'\nimport { g } from './gone.ts'\n")
    writeFileSync(join(dir, 'x', 'a.ts'), "import { e } from './entry.ts'\n")
    writeFileSync(join(dir, 'b', 'c.ts'), '')
    const real = realpathSync(dir)
    assert.deepEqual(codeFiles(join(dir, 'x', 'entry.ts')), [join(real, 'b', 'c.ts'), join(real, 'x', 'a.ts'), join(real, 'x', 'entry.ts')])
    assert.deepEqual(codeFiles(join(dir, 'nope.ts')), [])
  } finally {
    rmSync(dir, { recursive: true, force: true })
  }
  const real = codeFiles(import.meta.dirname + '/server.ts').map((f) => f.split('/').pop())
  for (const f of ['server.ts', 'api.ts', 'groups.ts', 'rows.ts']) assert.ok(real.includes(f), f)
})

test('codeVersion changes with any file and is null when one is missing', () => {
  const dir = tmpRoot()
  try {
    const [a, b] = [join(dir, 'a.ts'), join(dir, 'b.ts')]
    writeFileSync(a, '1')
    writeFileSync(b, '2')
    const v = codeVersion([a, b])
    assert.match(v ?? '', /^[0-9a-f]{16}$/)
    assert.equal(codeVersion([a, b]), v)
    writeFileSync(b, '3')
    assert.notEqual(codeVersion([a, b]), v)
    assert.equal(codeVersion([a, join(dir, 'gone.ts')]), null)
    assert.equal(codeVersion([]), null)
  } finally {
    rmSync(dir, { recursive: true, force: true })
  }
})

test('restartWatch asks for a restart only for a new version seen twice, never a failed one', () => {
  // 'F:x' marks x failed before the next check.
  const cases: { running: string; steps: string[]; want: boolean[] }[] = [
    { running: 'r', steps: ['r', 'x', 'x'], want: [false, false, true] },
    { running: 'r', steps: ['x', 'y', 'y'], want: [false, false, true] },
    { running: 'r', steps: ['x', 'r', 'x'], want: [false, false, false] },
    { running: 'r', steps: ['null', 'null', 'null'], want: [false, false, false] },
    { running: 'r', steps: ['x', 'x', 'F:x', 'x', 'x', 'y', 'y'], want: [false, true, false, false, false, true] },
  ]
  for (const c of cases) {
    const w = restartWatch(c.running)
    const got: boolean[] = []
    for (const step of c.steps) {
      if (step.startsWith('F:')) w.failed(step.slice(2))
      else got.push(w.check(step === 'null' ? null : step))
    }
    assert.deepEqual(got, c.want, c.steps.join(','))
  }
})

test('systemScheme reads the macOS setting and says nothing elsewhere', () => {
  const cases: [string, { code: number | null; out: string } | null, 'dark' | 'light' | null][] = [
    ['darwin', { code: 0, out: 'Dark' }, 'dark'],
    ['darwin', { code: 0, out: 'Dark\n' }, 'dark'],
    ['darwin', { code: 1, out: '' }, 'light'],
    ['darwin', null, null],
    ['linux', { code: 0, out: 'Dark' }, null],
  ]
  for (const [platform, result, want] of cases) assert.equal(systemScheme(platform, result), want, `${platform} ${JSON.stringify(result)}`)
})

test('the page and /api carry the system scheme when it is known', async () => {
  for (const scheme of ['dark', 'light', null] as const) {
    const srv = await startServer({ root: tmpRoot(), port: 0, scheme: async () => scheme })
    try {
      const host = `127.0.0.1:${srv.port}`
      const html = (await call(srv.port, 'GET', '/', host)).body
      assert.equal(html.includes('<html lang="en" data-theme="'), scheme !== null)
      if (scheme) assert.ok(html.includes(`<html lang="en" data-theme="${scheme}">`))
      assert.equal(JSON.parse((await call(srv.port, 'GET', '/api', host)).body).theme, scheme)
    } finally {
      await srv.close()
    }
  }
})

test('the page allows avatar images from one host only, and /api carries the viewer login', async () => {
  const srv = await startServer({ root: tmpRoot(), port: 0, viewerGh: async () => 'David\n' })
  try {
    const host = `127.0.0.1:${srv.port}`
    const csp = String((await call(srv.port, 'GET', '/', host)).headers['content-security-policy'])
    assert.match(csp, /(^|; )img-src 'self' https:\/\/avatars\.githubusercontent\.com(;|$)/)
    let viewer: unknown = null
    for (let i = 0; i < 20 && !viewer; i++) {
      viewer = JSON.parse((await call(srv.port, 'GET', '/api', host)).body).viewer
      if (!viewer) await sleep(50)
    }
    assert.equal(viewer, 'David')
  } finally {
    await srv.close()
  }
})

const TOKEN = /<meta name="dashboard-token" content="([0-9a-f]{64})">/

function send(port: number, method: string, headers: Record<string, string>, body?: string): Promise<{ status: number; body: string }> {
  return new Promise((resolve, reject) => {
    const req = request({ host: '127.0.0.1', port, method, path: '/press-return', headers }, (res) => {
      let body = ''
      res.on('data', (c) => (body += c))
      res.on('end', () => resolve({ status: res.statusCode ?? 0, body }))
    })
    req.on('error', reject)
    req.end(body)
  })
}

const APPROVE = JSON.stringify({ command: 'approve 402' })

test('press-return guard presses only for the page with the token, once per 3 seconds', async () => {
  const root = tmpRoot()
  let presses = 0
  mkdirSync(join(root, '.agent-team'))
  writeFileSync(join(root, '.agent-team', 'state.json'), JSON.stringify({ chiefThreadId: 'ct' }))
  const srv = await startServer({ root, port: 0, pressReturn: async () => (presses++, 'sent'), checkSent: async () => true })
  try {
    const p = srv.port
    const host = `127.0.0.1:${p}`
    const page = await call(p, 'GET', '/', host)
    const token = TOKEN.exec(page.body)?.[1] ?? ''
    assert.ok(token, 'the served page carries the token')
    assert.match(String(page.headers['content-security-policy']), /frame-ancestors 'none'/)
    assert.equal(page.headers['x-frame-options'], 'DENY')
    for (const route of ['/api', '/health']) assert.ok(!(await call(p, 'GET', route, host)).body.includes(token), route)
    const ok = { Host: host, Origin: `http://127.0.0.1:${p}`, 'X-Dashboard-Token': token }
    const cases: [string, string, Record<string, string>, number][] = [
      ['no origin', 'POST', { ...ok, Origin: '' }, 403],
      ['other origin', 'POST', { ...ok, Origin: 'http://evil.example' }, 403],
      ['cross-site', 'POST', { ...ok, 'Sec-Fetch-Site': 'cross-site' }, 403],
      ['no token', 'POST', { ...ok, 'X-Dashboard-Token': '' }, 403],
      ['wrong token', 'POST', { ...ok, 'X-Dashboard-Token': 'a'.repeat(64) }, 403],
      ['wrong host', 'POST', { ...ok, Host: 'evil.example' }, 403],
      ['GET', 'GET', ok, 405],
      ['OPTIONS', 'OPTIONS', ok, 405],
    ]
    for (const [name, method, headers, status] of cases) assert.equal((await send(p, method, headers)).status, status, name)
    assert.equal(presses, 0, 'none of those pressed')
    const first = await send(p, 'POST', { ...ok, 'Sec-Fetch-Site': 'same-origin' }, APPROVE)
    assert.deepEqual([first.status, JSON.parse(first.body), presses], [200, { sent: true }, 1])
    assert.deepEqual([JSON.parse((await send(p, 'POST', ok, APPROVE)).body), presses], [{ sent: false, reason: 'busy' }, 1])
  } finally {
    await srv.close()
    rmSync(root, { recursive: true, force: true })
  }
})

/** One server for one press: posts `body` with the page's token and returns the answer. `chief` is the Chief of Staff thread id the state file holds, if any. */
async function pressOnce(body: string | undefined, o: { press?: string; chief?: string; checkSent?: (thread: string, command: string, after: string) => Promise<boolean | 'unchecked'> }): Promise<{ status: number; body: string; presses: number }> {
  let presses = 0
  const root = tmpRoot()
  if (o.chief) {
    mkdirSync(join(root, '.agent-team'))
    writeFileSync(join(root, '.agent-team', 'state.json'), JSON.stringify({ chiefThreadId: o.chief }))
  }
  const srv = await startServer({ root, port: 0, pressReturn: async () => (presses++, o.press ?? 'sent'), checkSent: o.checkSent ?? (async () => true) })
  try {
    const page = await call(srv.port, 'GET', '/', `127.0.0.1:${srv.port}`)
    const headers = { Host: `127.0.0.1:${srv.port}`, Origin: `http://127.0.0.1:${srv.port}`, 'X-Dashboard-Token': TOKEN.exec(page.body)?.[1] ?? '' }
    return { ...(await send(srv.port, 'POST', headers, body)), presses }
  } finally {
    await srv.close()
    rmSync(root, { recursive: true, force: true })
  }
}

test('press-return takes only an exact approve or start shipping command, and presses nothing for anything else', async () => {
  const cases: [string, string | undefined, number][] = [
    ['no body', undefined, 400],
    ['not JSON', 'approve 402', 400],
    ['no command', '{}', 400],
    ['command not a string', JSON.stringify({ command: 402 }), 400],
    ['too long', JSON.stringify({ command: 'approve 402', pad: 'x'.repeat(300) }), 400],
    ['trailing text', JSON.stringify({ command: 'approve 402; rm' }), 400],
    ['trailing newline', JSON.stringify({ command: 'approve 402\n' }), 400],
    ['too many digits', JSON.stringify({ command: 'approve 12345678' }), 400],
    ['other command', JSON.stringify({ command: 'changes 402' }), 400],
    ['approve', APPROVE, 200],
    ['approve another Jira key', JSON.stringify({ command: 'approve DEF-12' }), 200],
    ['approve another Jira key, trailing text', JSON.stringify({ command: 'approve DEF-12; x' }), 400],
    ['approve lower case key', JSON.stringify({ command: 'approve def-12' }), 400],
    ['start shipping', JSON.stringify({ command: 'start shipping 419' }), 200],
    ['start shipping another Jira key', JSON.stringify({ command: 'start shipping DEF-3' }), 200],
    ['old mark todo', JSON.stringify({ command: 'mark 419 todo' }), 400],
    ['start shipping no number', JSON.stringify({ command: 'start shipping' }), 400],
    ['start shipping trailing text', JSON.stringify({ command: 'start shipping 5; rm' }), 400],
    ['start shipping too many digits', JSON.stringify({ command: 'start shipping 12345678' }), 400],
  ]
  await Promise.all(cases.map(async ([name, body, status]) => {
    const res = await pressOnce(body, { chief: 'ct' })
    assert.deepEqual([res.status, res.presses], [status, status === 200 ? 1 : 0], name)
  }))
})

test('checkSentPy is true only for the user\'s own message and unchecked when the check cannot run', async () => {
  const dir = mkdtempSync(join(tmpdir(), 'cw-check-'))
  try {
    const db = join(dir, 't3.sqlite')
    execFileSync('python3', ['-I', '-c', `
import json, sqlite3, sys
con = sqlite3.connect(sys.argv[1])
con.execute("CREATE TABLE orchestration_v2_projection_messages (message_id TEXT, thread_id TEXT, role TEXT, streaming INTEGER, created_at TEXT, payload_json TEXT)")
con.executemany("INSERT INTO orchestration_v2_projection_messages VALUES (?,?,?,?,?,?)", [
  ("u1", "tu", "user", 0, "2026-11-02T01:00:00Z", json.dumps({"text": "approve 402", "createdBy": "user"})),
  ("a1", "ta", "user", 0, "2026-11-02T01:00:00Z", json.dumps({"text": "approve 402", "createdBy": "agent"})),
])
con.commit()
`, db])
    const after = '2026-11-02T00:30:00Z'
    const cases: [string, string, string, boolean | 'unchecked'][] = [
      ['user message', 'tu', db, true],
      ['agent message with the same words', 'ta', db, false],
      ['missing db file', 'tu', join(dir, 'none.sqlite'), 'unchecked'],
      ['thread id that reads as an option', '-tu', db, 'unchecked'],
    ]
    for (const [name, thread, file, want] of cases) assert.equal(await checkSentPy(thread, 'approve 402', after, file), want, name)
  } finally {
    rmSync(dir, { recursive: true, force: true })
  }
})

test('press-return answers sent only when the check finds the user\'s message, and runs no check when the press did not send', async () => {
  type Answer = boolean | 'unchecked' | Error
  // [name, press output, Chief of Staff thread in state, what each check run answers (the last repeats), the answer, how many runs (-1: until the 3 second limit)]
  const cases: [string, string, string | undefined, Answer[], unknown, number][] = [
    ['recorded', 'sent', 'ct', [true], { sent: true }, 1],
    ['recorded on a later try', 'sent', 'ct', [false, false, true], { sent: true }, 3],
    ['never recorded', 'sent', 'ct', [false], { sent: false, reason: 'not-recorded' }, -1],
    ['check could not run', 'sent', 'ct', ['unchecked'], { sent: false, reason: 'unchecked' }, 1],
    ['check threw', 'sent', 'ct', [new Error('boom')], { sent: false, reason: 'unchecked' }, 1],
    ['no Chief of Staff thread', 'sent', undefined, [true], { sent: false, reason: 'unchecked' }, 0],
    ['press found no message box', 'no-focus', 'ct', [true], { sent: false, reason: 'no-focus' }, 0],
    ['press found the thread not open', 'not-open', 'ct', [true], { sent: false, reason: 'not-open' }, 0],
  ]
  await Promise.all(cases.map(async ([name, press, chief, answers, want, runs]) => {
    const calls: [string, string, string][] = []
    const before = Date.now()
    const res = await pressOnce(APPROVE, {
      press,
      chief,
      checkSent: async (t, c, a) => {
        calls.push([t, c, a])
        const next = answers.length > 1 ? answers.shift()! : answers[0]
        if (next instanceof Error) throw next
        return next
      },
    })
    assert.deepEqual([res.status, JSON.parse(res.body)], [200, want], name)
    if (runs >= 0) assert.equal(calls.length, runs, name)
    else assert.ok(calls.length >= 3 && Date.now() - before >= 2500, `${name}: kept trying for about 3 seconds`)
    for (const [thread, command, after] of calls) {
      assert.deepEqual([thread, command], ['ct', 'approve 402'], name)
      assert.ok(Date.parse(after) >= before - 1 && /Z$/.test(after), `${name}: after is when the request arrived`)
    }
  }))
})

test('pressReturnMac presses nothing without a valid issue prefix', { skip: process.platform !== 'darwin' }, async () => {
  for (const prefix of [null, '', 'WI SE', 'WISE;', 'A'.repeat(17)]) assert.equal(await pressReturnMac(prefix), 'not-open', String(prefix))
})

test('pressResult maps the osascript output and errors', () => {
  const fail = (text: string) => Object.assign(new Error('Command failed'), { stderr: text })
  const cases: [unknown, unknown][] = [
    ['sent\n', { sent: true }],
    ['not-frontmost\n', { sent: false, reason: 'not-frontmost' }],
    ['unsupported', { sent: false, reason: 'unsupported' }],
    ['no-focus\n', { sent: false, reason: 'no-focus' }],
    ['not-open\n', { sent: false, reason: 'not-open' }],
    ['permission\n', { sent: false, reason: 'permission' }],
    ['', { sent: false, reason: 'error' }],
    [fail('execution error: Not authorized to send Apple events to System Events. (-1743)'), { sent: false, reason: 'permission' }],
    [fail('osascript is not allowed to send keystrokes. (1002)'), { sent: false, reason: 'permission' }],
    [fail('assistive access (-1719)'), { sent: false, reason: 'permission' }],
    [fail('(-25211)'), { sent: false, reason: 'permission' }],
    [fail('syntax error (-2741)'), { sent: false, reason: 'error' }],
    [Object.assign(new Error('timed out'), { killed: true }), { sent: false, reason: 'error' }],
  ]
  for (const [input, want] of cases) assert.deepEqual(pressResult(input), want, String(input))
})

test('subscriptionPy reads the figure from user.md and is null for anything else; /api carries it', async () => {
  const home = mkdtempSync(join(tmpdir(), 'cw-home-'))
  const was = process.env.HOME
  process.env.HOME = home
  try {
    const file = join(home, '.config', 'collective-wisdom', 'user.md')
    mkdirSync(join(file, '..'), { recursive: true })
    const cases: [string | null, number | null][] = [['`12000`', 12000], ['`none`', null], ['`-5`', null], ['`12,000`', null], [null, null]]
    for (const [cell, want] of cases) {
      if (cell === null) rmSync(file, { force: true })
      else writeFileSync(file, `| Claude subscription API-equivalent usage (dollars) | ${cell} |\n`)
      assert.equal(await subscriptionPy(), want, String(cell))
    }
  } finally {
    if (was === undefined) delete process.env.HOME
    else process.env.HOME = was
    rmSync(home, { recursive: true, force: true })
  }
  const root = tmpRoot()
  try {
    for (const want of [12000, null]) {
      const srv = await startServer({ root, port: 0, subscription: async () => want })
      await sleep(20)
      assert.equal(JSON.parse((await call(srv.port, 'GET', '/api', `127.0.0.1:${srv.port}`)).body).subscription, want)
      await srv.close()
    }
  } finally {
    rmSync(root, { recursive: true, force: true })
  }
})
