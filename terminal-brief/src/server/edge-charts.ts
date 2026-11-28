/** Yahoo Finance chart quotes for edge /api/company/:symbol/charts */

function yfSymbol(symbol: string): string {
  let s = symbol.trim().toUpperCase()
  if (s.includes(':')) s = s.split(':').pop()!
  return s.replace(/\./g, '-')
}

function lineChart(labels: string[], values: number[], label: string, yAxis: string) {
  return {
    type: 'line',
    label,
    labels,
    datasets: [{ label, data: values, tension: 0.15, fill: false, pointRadius: 2 }],
    y_axis: yAxis,
  }
}

export async function buildChartBundle(symbol: string): Promise<Record<string, unknown>> {
  const sym = yfSymbol(symbol)
  const dailyUrl = `https://query1.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(sym)}?interval=1d&range=5y`
  const intraUrl = `https://query1.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(sym)}?interval=5m&range=1d`

  let daily: ReturnType<typeof lineChart> | null = null
  let intraday: ReturnType<typeof lineChart> | null = null

  try {
    const res = await fetch(dailyUrl, { headers: { 'User-Agent': 'terminal-brief/1.0' } })
    if (res.ok) {
      const body = (await res.json()) as {
        chart?: { result?: Array<{ timestamp?: number[]; indicators?: { quote?: Array<{ close?: Array<number | null> }> } }> }
      }
      const result = body.chart?.result?.[0]
      const ts = result?.timestamp ?? []
      const closes = result?.indicators?.quote?.[0]?.close ?? []
      const labels: string[] = []
      const values: number[] = []
      for (let i = 0; i < ts.length; i++) {
        const c = closes[i]
        if (c == null || !Number.isFinite(c)) continue
        const d = new Date(ts[i] * 1000)
        labels.push(d.toISOString().slice(0, 10))
        values.push(Math.round(c * 100) / 100)
      }
      if (values.length > 5) daily = lineChart(labels, values, `${sym} · daily (5y)`, 'price')
    }
  } catch {
    /* optional */
  }

  try {
    const res = await fetch(intraUrl, { headers: { 'User-Agent': 'terminal-brief/1.0' } })
    if (res.ok) {
      const body = (await res.json()) as {
        chart?: { result?: Array<{ timestamp?: number[]; indicators?: { quote?: Array<{ close?: Array<number | null> }> } }> }
      }
      const result = body.chart?.result?.[0]
      const ts = result?.timestamp ?? []
      const closes = result?.indicators?.quote?.[0]?.close ?? []
      const labels: string[] = []
      const values: number[] = []
      for (let i = 0; i < ts.length; i++) {
        const c = closes[i]
        if (c == null || !Number.isFinite(c)) continue
        const d = new Date(ts[i] * 1000)
        labels.push(`${String(d.getUTCMonth() + 1).padStart(2, '0')}-${String(d.getUTCDate()).padStart(2, '0')} ${String(d.getUTCHours()).padStart(2, '0')}:${String(d.getUTCMinutes()).padStart(2, '0')}`)
        values.push(Math.round(c * 100) / 100)
      }
      if (values.length > 5) intraday = lineChart(labels, values, `${sym} · intraday (5m)`, 'price')
    }
  } catch {
    /* optional */
  }

  return {
    ok: true,
    symbol: sym,
    has_intraday: !!intraday,
    has_daily: !!daily,
    intraday_5m: intraday,
    daily_5y: daily,
    annual: {},
    messages: {
      intraday: intraday ? 'Loaded from Yahoo Finance.' : 'Intraday unavailable on edge.',
      daily: daily ? 'Loaded from Yahoo Finance.' : 'Daily history unavailable.',
    },
  }
}