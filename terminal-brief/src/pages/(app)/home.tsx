/**
 * Equity brief — one server action chains three DeepSpace integrations.
 */

import { getAuthToken, useAuthProfileReady } from 'deepspace'
import { useState } from 'react'
import { Button } from '../../components/ui/Button'
import { Input } from '../../components/ui/Input'
import { Textarea } from '../../components/ui/Textarea'
import { APP_NAME } from '../../constants'

type BriefPayload = {
  symbol?: string
  quote?: Record<string, unknown>
  headlines?: string[]
  articles?: Array<{ title?: string; url?: string }>
  brief?: string
  integrations?: string[]
}

type BriefResult = {
  success?: boolean
  error?: string
  data?: BriefPayload
}

export default function HomePage() {
  const { isSignedIn, user } = useAuthProfileReady({ requireUser: true })
  const [symbol, setSymbol] = useState('AAPL')
  const [ask, setAsk] = useState(
    'Do research — beyond the numbers, is this a good buy? What is street consensus?',
  )
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<BriefPayload | null>(null)

  async function runBrief() {
    const sym = symbol.trim().toUpperCase()
    if (!sym) return
    setLoading(true)
    setError(null)
    setResult(null)
    try {
      const token = await getAuthToken()
      const res = await fetch('/api/actions/equityBrief', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ symbol: sym, ask }),
      })
      const data = (await res.json()) as BriefResult
      if (!res.ok || data.success === false) {
        setError(data.error ?? `Request failed (${res.status})`)
        return
      }
      setResult(data.data ?? null)
    } catch (err) {
      setError(String(err))
    } finally {
      setLoading(false)
    }
  }

  const price = result?.quote && typeof result.quote.c === 'number' ? result.quote.c : null

  return (
    <div className="mx-auto flex min-h-full max-w-3xl flex-col gap-6 px-4 py-8 text-foreground">
      <header>
        <h1 className="text-2xl font-semibold">{APP_NAME}</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Signed-in research flow: Finnhub quote → Exa news consensus → OpenAI synthesis (DeepSpace
          integration proxy).
        </p>
        {isSignedIn && user && (
          <p className="mt-1 text-xs text-muted-foreground">Signed in as {user.email ?? user.name}</p>
        )}
      </header>

      <section className="flex flex-col gap-3 rounded-xl border border-border bg-card p-4">
        <label className="text-xs font-medium uppercase tracking-wide text-muted-foreground">Symbol</label>
        <Input value={symbol} onChange={(e) => setSymbol(e.target.value)} placeholder="AAPL" />
        <label className="text-xs font-medium uppercase tracking-wide text-muted-foreground">Your question</label>
        <Textarea value={ask} onChange={(e) => setAsk(e.target.value)} rows={3} />
        <Button type="button" disabled={loading} onClick={runBrief}>
          {loading ? 'Researching…' : 'Run equity brief'}
        </Button>
        {error && <p className="text-sm text-destructive">{error}</p>}
      </section>

      {result && (
        <section className="flex flex-col gap-4 rounded-xl border border-border bg-card p-4">
          <p className="text-xs text-muted-foreground">
            Integrations: {(result.integrations ?? []).join(' → ')}
          </p>
          {price != null && (
            <p className="font-mono text-lg">
              {result.symbol} · ${price.toFixed(2)} <span className="text-sm text-muted-foreground">(Finnhub)</span>
            </p>
          )}
          {result.headlines && result.headlines.length > 0 && (
            <div>
              <h2 className="mb-2 text-sm font-semibold">Street headlines (Exa)</h2>
              <ul className="list-inside list-disc text-sm text-muted-foreground">
                {result.headlines.slice(0, 6).map((h) => (
                  <li key={h}>{h}</li>
                ))}
              </ul>
            </div>
          )}
          <div>
            <h2 className="mb-2 text-sm font-semibold">Analyst brief</h2>
            <pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed">{result.brief}</pre>
          </div>
        </section>
      )}
    </div>
  )
}