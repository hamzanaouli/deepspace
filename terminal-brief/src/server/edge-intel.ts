/**
 * Company intel on the edge — built from exported leaderboard.json (+ framework.json).
 * Matches Flask /api/company/:symbol/intel shape for terminal.js.
 */

export type ScanRow = Record<string, unknown>

const SCORE_BANDS: Array<[number, number, string]> = [
  [85, 100, 'Excellent'],
  [72, 84, 'Strong'],
  [58, 71, 'Fair'],
  [40, 57, 'Weak'],
  [0, 39, 'Poor'],
]

const METRIC_MAP: Array<{ id: string; key: string; label: string; unit: string }> = [
  { id: 'revenue_growth_yoy', key: 'rev_growth', label: 'Revenue growth (YoY)', unit: 'percent' },
  { id: 'gross_margin', key: 'gross_margin', label: 'Gross margin', unit: 'percent' },
  { id: 'operating_margin', key: 'op_margin', label: 'Operating margin', unit: 'percent' },
  { id: 'roe', key: 'roe', label: 'Return on equity', unit: 'percent' },
  { id: 'roic', key: 'roic', label: 'ROIC', unit: 'percent' },
  { id: 'fcf_yield', key: 'fcf_yield_pct', label: 'FCF yield', unit: 'percent' },
  { id: 'pe_ttm', key: 'pe', label: 'P/E (TTM)', unit: 'ratio' },
  { id: 'forward_pe', key: 'fwd_pe', label: 'Forward P/E', unit: 'ratio' },
  { id: 'peg', key: 'peg', label: 'PEG', unit: 'ratio' },
  { id: 'ev_ebitda', key: 'ev_ebitda', label: 'EV / EBITDA', unit: 'ratio' },
  { id: 'pb', key: 'pb', label: 'P/B', unit: 'ratio' },
  { id: 'debt_to_equity', key: 'de', label: 'Debt / equity', unit: 'ratio' },
]

function clampScore(x: number): number {
  return Math.round(Math.max(0, Math.min(100, x)) * 10) / 10
}

function band(score: number): string {
  for (const [lo, hi, label] of SCORE_BANDS) {
    if (lo <= score && score <= hi) return label
  }
  return '—'
}

function num(v: unknown): number | undefined {
  const n = Number(v)
  return Number.isFinite(n) ? n : undefined
}

function symbolMatch(stock: ScanRow, symbol: string): boolean {
  const sym = symbol.trim().toUpperCase()
  const bare = sym.includes(':') ? sym.split(':').pop()! : sym
  const t = String(stock.ticker ?? '')
  const tBare = t.includes(':') ? t.split(':').pop()!.toUpperCase() : t.toUpperCase()
  const name = String(stock.name ?? '').toUpperCase()
  return tBare === bare || t.toUpperCase() === sym || name === bare
}

export function findScanRow(stocks: ScanRow[], symbol: string): ScanRow | null {
  for (const s of stocks) {
    if (symbolMatch(s, symbol)) return s
  }
  return null
}

function categoryScores(scanRow: ScanRow | null, frameworkSections: FrameworkSection[]): Record<string, CategoryCard> {
  const m = (scanRow?.metrics as Record<string, unknown> | undefined) ?? {}
  const vs = (scanRow?.vs_sector as Record<string, unknown> | undefined) ?? {}
  const value = num(scanRow?.value_score) ?? 50
  const quality = num(scanRow?.quality_score) ?? 50
  const headline = num(scanRow?.score) ?? 50

  let valScore = value
  const peDisc = num(vs.pe_discount_pct)
  const evDisc = num(vs.ev_discount_pct)
  if (peDisc != null && peDisc > 0) valScore = Math.min(100, valScore + Math.min(15, peDisc / 4))
  if (evDisc != null && evDisc > 0) valScore = Math.min(100, valScore + Math.min(10, evDisc / 5))

  let prof = quality
  const roe = num(m.roe)
  const roic = num(m.roic)
  if (roe != null && roe > 15) prof = Math.min(100, prof + 5)
  if (roic != null && roic > 12) prof = Math.min(100, prof + 5)

  const revG = num(m.rev_growth)
  let growth = 50
  if (revG != null) {
    if (revG >= 25) growth = 85
    else if (revG >= 10) growth = 72
    else if (revG >= 0) growth = 58
    else growth = 35
  }

  let health = quality
  const de = num(m.de)
  if (de != null) {
    if (de < 0.5) health = Math.min(100, health + 8)
    else if (de > 2.5) health = Math.max(20, health - 15)
  }

  const fcf = num(m.fcf_yield_pct)
  let eff = 55
  if (fcf != null) {
    if (fcf >= 8) eff = 80
    else if (fcf >= 4) eff = 65
    else eff = 45
  }

  const flags = (scanRow?.quality_red_flags as string[] | undefined) ?? []
  let risk = clampScore(80 - flags.length * 12)

  const ids = Object.fromEntries(frameworkSections.map((s) => [s.id, s]))
  const mapping: Record<string, number> = {
    profitability: prof,
    growth,
    financial_health: health,
    valuation: valScore,
    efficiency: eff,
    employees: 50,
    management: quality * 0.9 + 5,
    competitive: headline,
    capital: (value + quality) / 2,
    risk,
    industry: 60,
    shareholder: quality,
    sentiment: Math.max(25, Math.min(85, headline - 5)),
    regulatory: 50,
    macro: 55,
  }

  const out: Record<string, CategoryCard> = {}
  for (const [cid, score] of Object.entries(mapping)) {
    const sc = clampScore(score)
    const meta = ids[cid]
    out[cid] = {
      id: cid,
      title: meta?.title ?? cid,
      score: sc,
      band: band(sc),
      brief: meta?.brief ?? '',
      sources: meta?.sources ?? [],
    }
  }
  return out
}

function headlineScores(scanRow: ScanRow | null, cats: Record<string, CategoryCard>) {
  const bq = (cats.profitability.score + cats.efficiency.score + cats.competitive.score + cats.management.score) / 4
  const gr = (cats.growth.score + cats.industry.score + cats.capital.score) / 3
  return {
    business_quality: clampScore(bq),
    growth_sustainability: clampScore(gr),
    valuation: cats.valuation.score,
  }
}

function buyPotential(scanRow: ScanRow | null) {
  const existing = scanRow?.buy_potential as Record<string, string> | undefined
  if (existing?.signal) return existing
  const headline = num(scanRow?.score) ?? 0
  const valueS = num(scanRow?.value_score) ?? 0
  const qualityS = num(scanRow?.quality_score) ?? 0
  const flags = (scanRow?.quality_red_flags as string[] | undefined) ?? []
  if (flags.length || qualityS < 50) {
    return { signal: 'AVOID', label: 'Avoid', thesis: flags[0] ?? 'Quality concerns dominate the picture.' }
  }
  if (headline >= 80 && valueS >= 72 && qualityS >= 72) {
    return { signal: 'STRONG_BUY', label: 'Strong opportunity', thesis: 'Attractive valuation with solid business quality.' }
  }
  if (headline >= 72 && qualityS >= 65) {
    return { signal: 'BUY', label: 'Buy', thesis: 'Favorable balance of price and fundamentals.' }
  }
  if (headline >= 55 || (valueS >= 60 && qualityS >= 70)) {
    return {
      signal: 'WATCH',
      label: 'Watch',
      thesis: 'Mixed picture — monitor for a better entry or improving trends.',
    }
  }
  return { signal: 'PASS', label: 'Pass', thesis: 'Does not meet minimum attractiveness thresholds.' }
}

function executiveBrief(symbol: string, scanRow: ScanRow | null, cats: Record<string, CategoryCard>, hs: ReturnType<typeof headlineScores>) {
  const name = String(scanRow?.name ?? symbol)
  const sector = String(scanRow?.sector ?? '—')
  const bp = buyPotential(scanRow)
  const top = Object.values(cats)
    .sort((a, b) => b.score - a.score)
    .slice(0, 3)
  const weak = Object.values(cats)
    .sort((a, b) => a.score - b.score)
    .slice(0, 2)
  const parts = [
    `${name} (${sector}): DeepSpace rates business quality ${hs.business_quality.toFixed(0)}, ` +
      `growth sustainability ${hs.growth_sustainability.toFixed(0)}, valuation ${hs.valuation.toFixed(0)}.`,
    `Signal: ${bp.label} — ${bp.thesis}`,
    'Strengths: ' + top.map((t) => `${t.title} (${t.score.toFixed(0)})`).join(', ') + '.',
    'Watch: ' + weak.map((t) => `${t.title} (${t.score.toFixed(0)})`).join(', ') + '.',
  ]
  const flags = (scanRow?.quality_red_flags as string[] | undefined) ?? []
  if (flags.length) parts.push('Red flags: ' + flags.slice(0, 3).join('; ') + '.')
  return parts.join(' ')
}

function structuredMetrics(scanRow: ScanRow | null) {
  const m = (scanRow?.metrics as Record<string, unknown> | undefined) ?? {}
  const vs = (scanRow?.vs_sector as Record<string, unknown> | undefined) ?? {}
  return METRIC_MAP.map(({ id, key, label, unit }) => {
    const value = num(m[key])
    return {
      metric: id,
      value: value ?? null,
      unit,
      period: 'TTM',
      previous_value: null,
      change_yoy: null,
      trend: value != null ? 'stable' : 'unknown',
      industry_percentile: id === 'pe_ttm' ? num(vs.pe_discount_pct) ?? null : null,
      source_type: 'retrieved',
      source: 'tradingview',
      status: value != null ? 'retrieved' : 'unavailable',
      confidence: value != null ? 'medium' : 'none',
      meaning: label,
    }
  })
}

function deterministicOutlook(
  scanRow: ScanRow | null,
  hs: ReturnType<typeof headlineScores>,
  categories: CategoryCard[],
) {
  const headline = num(scanRow?.score) ?? 0
  const valueS = num(scanRow?.value_score) ?? 0
  const qualityS = num(scanRow?.quality_score) ?? 0
  const bp = buyPotential(scanRow)
  const flags = (scanRow?.quality_red_flags as string[] | undefined) ?? []
  const negatives: Array<{ source: string; text: string; rank?: string; id?: string }> = []
  const positives: Array<{ source: string; text: string; id?: string }> = []

  for (let i = 0; i < flags.length; i++) negatives.push({ source: 'quality_red_flag', text: flags[i], rank: String(i + 1) })

  for (const c of (scanRow?.checks as Array<Record<string, string>> | undefined) ?? []) {
    if (c.status === 'fail') {
      negatives.push({
        source: 'check_fail',
        text: `${c.label}: ${c.detail}`.replace(/: $/, ''),
        id: c.id,
      })
    }
  }

  const weak = [...categories].sort((a, b) => a.score - b.score)
  const strong = [...categories].sort((a, b) => b.score - a.score)
  for (const c of weak.slice(0, 4)) {
    if (c.score < 58) negatives.push({ source: 'category', text: `${c.title} scored ${c.score.toFixed(0)} (${c.band})`, id: c.id })
  }
  for (const c of strong.slice(0, 4)) {
    if (c.score >= 72) positives.push({ source: 'category', text: `${c.title} scored ${c.score.toFixed(0)}`, id: c.id })
  }

  const ruleTrace = [
    `Rule: ${bp.signal} — headline ${headline.toFixed(1)} (value ${valueS.toFixed(1)}, quality ${qualityS.toFixed(1)}).`,
  ]

  const summaryLines = [
    `Outlook: ${bp.label.toUpperCase()} — ${bp.thesis}`,
    `Scores — headline ${headline.toFixed(0)}, value ${valueS.toFixed(0)}, quality ${qualityS.toFixed(0)}; ` +
      `business quality ${hs.business_quality.toFixed(0)}, growth ${hs.growth_sustainability.toFixed(0)}, valuation lens ${hs.valuation.toFixed(0)}.`,
  ]

  return {
    signal: bp,
    headline,
    value_score: valueS,
    quality_score: qualityS,
    headline_scores: hs,
    negative_drivers: negatives,
    positive_drivers: positives.slice(0, 10),
    rule_trace: ruleTrace,
    summary_text: summaryLines.join('\n'),
    summary_paragraph: summaryLines.join(' '),
    entity_name: String(scanRow?.name ?? scanRow?.ticker ?? '—'),
  }
}

type FrameworkSection = { id: string; title: string; brief: string; sources?: string[] }
type CategoryCard = {
  id: string
  title: string
  score: number
  band: string
  brief: string
  sources: string[]
}

export function buildCompanyIntel(symbol: string, scanRow: ScanRow | null, frameworkSections: FrameworkSection[]) {
  const cats = categoryScores(scanRow, frameworkSections)
  const catList = Object.values(cats)
  const hs = headlineScores(scanRow, cats)
  const bp = buyPotential(scanRow)
  const metrics = structuredMetrics(scanRow)
  const flags = (scanRow?.quality_red_flags as string[] | undefined) ?? []
  const bare = symbol.includes(':') ? symbol.split(':').pop()! : symbol

  return {
    ok: true,
    symbol: bare.toUpperCase(),
    ticker_tv: String(scanRow?.ticker ?? symbol),
    name: scanRow?.name,
    sector: scanRow?.sector,
    industry: scanRow?.industry,
    description: scanRow?.description,
    scan: scanRow,
    headline_scores: hs,
    buy_potential: bp,
    deterministic_outlook: deterministicOutlook(scanRow, hs, catList),
    categories: catList,
    category_map: cats,
    executive_brief: executiveBrief(symbol, scanRow, cats, hs),
    structured_metrics: metrics,
    historical_trends: {},
    red_flags_panel: flags,
    opportunities_panel: [] as string[],
    yfinance: { available: false, reason: 'edge bundle uses exported scanner data' },
    provenance: {
      scanner: 'tradingview-screener-export',
      charts: 'yahoo-chart-api',
      fundamentals_extra: 'leaderboard-cache',
    },
  }
}