/**
 * DEEPSPACE TERMINAL — serve pre-rendered Flask pages and API (cache + optional upstream).
 */

import type { Context, Hono } from 'hono'
import type { AppContext, Env } from '../../worker.js'

const PAGE_MAP: Record<string, string> = {
  '/screener': '/pages/screener.html',
  '/desk': '/pages/desk.html',
  '/intel': '/pages/intel.html',
  '/research': '/pages/research.html',
  '/reference': '/pages/reference.html',
  '/docs': '/pages/docs.html',
}

const TERMINAL_API_PREFIXES = [
  '/api/screen',
  '/api/sectors',
  '/api/sparklines',
  '/api/hyperliquid',
  '/api/company',
  '/api/settings',
  '/api/ollama',
  '/api/research',
  '/api/framework',
  '/api/checklist',
  '/api/hub',
]

async function assetFetch(c: { env: Env; req: { url: string } }, path: string): Promise<Response> {
  const url = new URL(c.req.url)
  url.pathname = path
  return c.env.ASSETS.fetch(new Request(url.toString(), { method: 'GET' }))
}

async function proxyToUpstream(c: Context<AppContext>): Promise<Response> {
  const upstream = (c.env as Env & { TERMINAL_UPSTREAM?: string }).TERMINAL_UPSTREAM?.replace(/\/$/, '')
  if (!upstream) {
    return c.json(
      {
        ok: false,
        error:
          'Live Python APIs are not wired on the edge. Set TERMINAL_UPSTREAM to your Flask host or use cached screener data.',
      },
      503,
    )
  }
  const src = new URL(c.req.url)
  const target = `${upstream}${src.pathname}${src.search}`
  const init: RequestInit = {
    method: c.req.method,
    headers: c.req.raw.headers,
    body: ['GET', 'HEAD'].includes(c.req.method) ? undefined : await c.req.raw.clone().arrayBuffer(),
  }
  try {
    const res = await fetch(target, init)
    return new Response(res.body, { status: res.status, headers: res.headers })
  } catch (err) {
    return c.json({ ok: false, error: `Upstream failed: ${String(err)}` }, 502)
  }
}

export function registerTerminalRoutes(app: Hono<AppContext>): void {
  app.get('/', (c) => c.redirect('/pages/screener.html', 302))

  for (const [route, file] of Object.entries(PAGE_MAP)) {
    app.get(route, (c) => c.redirect(file, 302))
  }

  app.get('/health', (c) =>
    c.json({ ok: true, service: 'deepspace-terminal', app: c.env.APP_NAME ?? 'DEEPSPACE TERMINAL' }),
  )

  app.all('/api/screen', async (c) => {
    let body: Record<string, unknown> = {}
    if (c.req.method !== 'GET') {
      try {
        body = await c.req.json()
      } catch {
        body = {}
      }
    } else {
      const q = new URL(c.req.url).searchParams
      q.forEach((v, k) => {
        body[k] = v
      })
    }
    const mode = String(body.mode ?? '').toLowerCase()
    if (mode === 'leaderboard') {
      const cached = await assetFetch(c, '/data/leaderboard.json')
      if (cached.ok) {
        return new Response(cached.body, {
          headers: { 'Content-Type': 'application/json' },
        })
      }
    }
    return proxyToUpstream(c)
  })

  for (const prefix of TERMINAL_API_PREFIXES) {
    if (prefix === '/api/screen') continue
    app.all(`${prefix}/*`, proxyToUpstream)
    app.all(prefix, proxyToUpstream)
  }
}