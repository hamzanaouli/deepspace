# DeepSpace build exercise — Terminal Brief

## Live URL
**https://deepspace-terminal.app.space** (after redeploy; same app id)

(App id: `app_01M8G80QPADS1BKR34YS1EW888`)

The live site is the **Flask terminal UI** (pre-rendered pages + static JS/CSS), not the SDK login/brief placeholder.

## Repository
- **Monorepo:** `hamzanaouli/deepspace` (Flask terminal + `terminal-brief/` DeepSpace app)
- **Submission app directory:** `terminal-brief/`

## What we built
**Terminal Brief** — a focused equity-research flow for the exercise: enter a ticker and a natural-language question (e.g. “do research — is this a good buy?”). A server action chains three platform integrations and returns quote data, headline consensus, and a structured analyst brief.

The larger **DEEPSPACE TERMINAL** (Flask, port 8765) remains local research infrastructure; the **deployable** exercise artifact is `terminal-brief`.

## DeepSpace integrations (3+)
| Integration | Endpoint | Role |
|-------------|----------|------|
| Finnhub | `finnhub/stock-price` | Live quote for the symbol |
| Exa | `exa/news-search` | News / street narrative & headlines |
| OpenAI | `openai/chat-completion` | Synthesis: numbers + consensus → buy/hold thesis |

All calls go through `tools.integration` in `src/actions/index.ts` (owner-billed per `src/integrations.ts`).

## Main tradeoff
**Scope vs. depth:** We did not port the full multi-panel Flask terminal to Workers. Instead we shipped one **high-signal path** (quote → news → LLM brief) that proves integration wiring, auth, and deploy. Flask keeps advanced intel/screener locally; Terminal Brief is what reviewers open on `.app.space`.

## Agent vs. applicant
- **Agent:** Scaffolded DeepSpace app, wired `equityBrief` action, integrated Finnhub/Exa/OpenAI, upgraded Node for `create-deepspace`, documented submission.
- **Applicant:** Product direction (terminal + brief), scope choice, deploy/login, portal writeup, verifying integration responses and billing config.

## Verified myself
- `npx deepspace integrations list` / `info` for request shapes
- Python probe of Ollama empty-reply issue on Flask Research (separate track)
- `equityBrief` action success shape (`success` on integration results)
- Local `npm run validate` in `terminal-brief` (when run)

## What’s next (if more time)
- Link Terminal Brief to saved watchlists (RecordRoom)
- Optional `newsapi/top-headlines` as Exa fallback
- Share one auth session between Flask and `.app.space` (out of scope for 5-day window)