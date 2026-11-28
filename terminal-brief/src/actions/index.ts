import type { ActionHandler } from 'deepspace/worker'
import type { Env } from '../../worker'

type BriefParams = {
  symbol?: string
  ask?: string
}

export const actions: Record<string, ActionHandler<Env>> = {
  equityBrief: async ({ params, tools }) => {
    const symbol = String(params.symbol ?? '')
      .trim()
      .toUpperCase()
    const ask = String(params.ask ?? 'Is this a good buy? Summarize consensus vs risks.').trim()
    if (!symbol) {
      return { success: false, error: 'Symbol required.' }
    }

    const quote = await tools.integration('finnhub/stock-price', { symbol })
    if (!quote.success) {
      return { success: false, error: quote.error ?? 'Quote fetch failed.' }
    }

    const news = await tools.integration('exa/news-search', {
      query: `${symbol} stock analyst consensus earnings outlook`,
      numResults: 8,
    })
    if (!news.success) {
      return { success: false, error: news.error ?? 'News search failed.' }
    }

    const headlines = ((news.data as { headlines?: string[] })?.headlines ?? []).slice(0, 10)
    const articles = (
      (news.data as { results?: Array<{ title?: string; summary?: string; url?: string }> })?.results ?? []
    )
      .slice(0, 6)
      .map((r) => ({ title: r.title, summary: r.summary, url: r.url }))

    const prompt = [
      `Symbol: ${symbol}`,
      `User question: ${ask}`,
      `Realtime quote JSON: ${JSON.stringify(quote.data)}`,
      `Headlines: ${headlines.join(' | ') || 'none'}`,
      `Articles: ${JSON.stringify(articles)}`,
      'Answer in 3 sections: (1) What the numbers say (2) Street/narrative consensus (3) Good buy or not — thesis, risks, what would change your mind. No invented numbers.',
    ].join('\n\n')

    const llm = await tools.integration('openai/chat-completion', {
      model: 'gpt-4o-mini',
      max_tokens: 1200,
      temperature: 0.25,
      messages: [
        {
          role: 'system',
          content:
            'You are a buy-side research analyst. Use only the provided quote and article snippets. Flag missing data.',
        },
        { role: 'user', content: prompt },
      ],
    })
    if (!llm.success) {
      return { success: false, error: llm.error ?? 'LLM synthesis failed.' }
    }

    const text =
      (llm.data as { choices?: Array<{ message?: { content?: string } }> })?.choices?.[0]?.message?.content ??
      (llm.data as { content?: string })?.content ??
      String((llm.data as { text?: string })?.text ?? '')

    return {
      success: true,
      data: {
        symbol,
        quote: quote.data,
        headlines,
        articles,
        brief: text.trim() || 'Model returned empty text.',
        integrations: ['finnhub/stock-price', 'exa/news-search', 'openai/chat-completion'],
      },
    }
  },
}