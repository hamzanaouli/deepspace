/** Hyperliquid L2 book — edge fetch (same contract as Flask intelligence/hyperliquid.py). */

const HL_INFO = 'https://api.hyperliquid.xyz/info'

export function resolveHlCoin(symbol: string): string {
  const s = String(symbol || '').trim()
  if (!s) return ''
  if (s.includes(':')) {
    const [dex, tail] = s.split(':', 2)
    return `${dex.trim().toLowerCase()}:${tail.trim().toUpperCase()}`
  }
  const sym = s.toUpperCase()
  if (['BTC', 'ETH', 'SOL', 'DOGE', 'XRP', 'AVAX', 'LINK', 'ARB', 'OP'].includes(sym)) return sym
  if (/^[A-Z0-9.-]{1,12}$/.test(sym)) return `xyz:${sym.replace(/-/g, '')}`
  return sym
}

type HlLevel = { px: string; sz: string }

function enrichSide(levels: HlLevel[], reverseCum: boolean) {
  const parsed: Array<[number, number, number]> = []
  for (const lv of levels) {
    const px = Number(lv.px)
    const sz = Number(lv.sz)
    if (!Number.isFinite(px) || !Number.isFinite(sz)) continue
    parsed.push([px, sz, px * sz])
  }
  let ordered = reverseCum ? [...parsed].reverse() : parsed
  let running = 0
  const out: Array<{
    px: number
    sz: number
    notional: number
    total_notional: number
    depth_pct?: number
  }> = []
  for (const [px, sz, notional] of ordered) {
    running += notional
    out.push({ px, sz, notional: Math.round(notional * 100) / 100, total_notional: Math.round(running * 100) / 100 })
  }
  if (reverseCum) out.reverse()
  const maxTotal = Math.max(...out.map((r) => r.total_notional), 1)
  for (const r of out) r.depth_pct = Math.round((r.total_notional / maxTotal) * 1000) / 10
  return out
}

export async function fetchHyperliquidBook(symbol: string): Promise<Record<string, unknown>> {
  const coin = resolveHlCoin(symbol)
  if (!coin) return { ok: false, error: 'coin required' }
  try {
    const res = await fetch(HL_INFO, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ type: 'l2Book', coin }),
    })
    if (!res.ok) {
      return {
        ok: false,
        coin,
        supported: false,
        error: 'Not listed on trade.xyz perpetuals (or book unavailable).',
      }
    }
    const raw = (await res.json()) as { levels?: [HlLevel[], HlLevel[]]; time?: number }
    const levels = raw.levels ?? [[], []]
    const bidsRaw = levels[0] ?? []
    const asksRaw = levels[1] ?? []
    const asks = enrichSide(asksRaw, false).sort((a, b) => b.px - a.px)
    const bids = enrichSide(bidsRaw, false).sort((a, b) => b.px - a.px)

    if (!bids.length && !asks.length) {
      return { ok: false, coin, supported: false, error: 'No trade.xyz order book for this symbol.' }
    }

    const bestBid = bids[0]?.px ?? null
    const bestAsk = asks.length ? asks[asks.length - 1]?.px ?? null : null
    let spread: number | null = null
    let spreadPct: number | null = null
    if (bestBid != null && bestAsk != null) {
      spread = Math.round((bestAsk - bestBid) * 1e6) / 1e6
      const mid = (bestAsk + bestBid) / 2
      spreadPct = mid ? Math.round((spread / mid) * 10000) / 10000 : null
    }

    const bidDepth = bids.slice(0, 20).reduce((s, r) => s + r.notional, 0)
    const askDepth = asks.slice(0, 20).reduce((s, r) => s + r.notional, 0)
    const total = bidDepth + askDepth
    const bidPct = total ? Math.round((bidDepth / total) * 1000) / 10 : 50
    const askPct = total ? Math.round((askDepth / total) * 1000) / 10 : 50
    let lean = 'balanced'
    let leanLabel = 'Balanced book'
    if (bidPct >= 55) {
      lean = 'long'
      leanLabel = 'Bid-heavy (long / support side)'
    } else if (askPct >= 55) {
      lean = 'short'
      leanLabel = 'Ask-heavy (short / offer side)'
    }

    return {
      ok: true,
      coin,
      venue: 'trade.xyz',
      market_type: '24/7 crypto perpetual (Hyperliquid xyz)',
      time: raw.time,
      bids: bids.slice(0, 20),
      asks: asks.slice(0, 20),
      best_bid: bestBid,
      best_ask: bestAsk,
      spread,
      spread_pct: spreadPct,
      bid_depth_notional_20: Math.round(bidDepth * 100) / 100,
      ask_depth_notional_20: Math.round(askDepth * 100) / 100,
      quote_ccy: 'USDC',
      book_imbalance: {
        bid_depth: Math.round(bidDepth * 100) / 100,
        ask_depth: Math.round(askDepth * 100) / 100,
        bid_pct: bidPct,
        ask_pct: askPct,
        lean,
        lean_label: leanLabel,
      },
    }
  } catch (err) {
    return { ok: false, coin, supported: false, error: String(err) }
  }
}