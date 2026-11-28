/**
 * Value scan on the edge — filter exported leaderboard (same shape as Flask /api/screen).
 */

import type { ScanRow } from './edge-intel.js'

const QUALITY_CHECK_IDS = new Set([
  'de',
  'nd_ebitda',
  'current_ratio',
  'quick_ratio',
  'payout',
  'roe',
  'roic',
  'gross_margin',
  'op_margin',
  'rev_growth',
  'short_interest',
  'altman_z',
  'piotroski',
  'cash_earnings',
  'share_dilution',
])

export type ScreenRequest = {
  min_market_cap_b?: number
  min_score?: number
  strict?: boolean | number | string
  sector?: string
  limit?: number
}

function parseStrict(v: unknown): boolean {
  if (typeof v === 'boolean') return v
  const s = String(v ?? '1').toLowerCase()
  return !['0', 'false', 'no'].includes(s)
}

function parseSector(v: unknown): string | null {
  const s = String(v ?? '').trim()
  if (!s || ['all', 'any'].includes(s.toLowerCase())) return null
  return s
}

export function runEdgeValueScan(stocks: ScanRow[], req: ScreenRequest) {
  const t0 = Date.now()
  const minCapB = Number(req.min_market_cap_b ?? 2)
  const minScore = Number(req.min_score ?? 72)
  const strict = parseStrict(req.strict)
  const sector = parseSector(req.sector)
  const minCap = minCapB * 1e9

  let universe = stocks.filter((s) => {
    const cap = Number(s.market_cap_basic)
    return Number.isFinite(cap) && cap >= minCap
  })
  if (sector) universe = universe.filter((s) => String(s.sector ?? '') === sector)

  const results: ScanRow[] = []
  for (const rec of universe) {
    if (strict) {
      const flags = (rec.quality_red_flags as string[] | undefined) ?? []
      if (flags.length) continue
      const checks = (rec.checks as Array<{ id?: string; status?: string }> | undefined) ?? []
      if (checks.some((c) => c.id && QUALITY_CHECK_IDS.has(c.id) && c.status === 'fail')) continue
      const score = Number(rec.score)
      if (!Number.isFinite(score) || score < minScore) continue
    }
    results.push(rec)
  }

  results.sort((a, b) => {
    const ds = Number(b.score ?? 0) - Number(a.score ?? 0)
    if (ds !== 0) return ds
    const peA = Number((a.metrics as Record<string, unknown> | undefined)?.pe ?? 999)
    const peB = Number((b.metrics as Record<string, unknown> | undefined)?.pe ?? 999)
    return peA - peB
  })

  const sectors = [...new Set(stocks.map((s) => String(s.sector ?? '')).filter(Boolean))].sort()

  const elapsed = Math.round((Date.now() - t0) / 100) / 10

  return {
    ok: true,
    stocks: results.slice(0, 200),
    meta: {
      mode: 'value_scan',
      universe: universe.length,
      universe_total_reported: universe.length,
      matched: results.length,
      elapsed_sec: elapsed,
      min_score: minScore,
      strict,
      sector,
      sectors_available: sectors,
      edge: true,
      note: 'Filtered from exported top-500 leaderboard; full universe scan requires Flask or TERMINAL_UPSTREAM.',
    },
    leaders: {},
    sector_benchmarks: {},
  }
}