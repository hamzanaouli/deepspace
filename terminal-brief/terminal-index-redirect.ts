/**
 * After prerender, replace dist/client/index.html with a redirect into the
 * exported Flask terminal (public/pages/screener.html). The asset layer serves
 * index.html at / before Hono can answer, so the landing scaffold must not ship.
 */

import { writeFileSync } from 'node:fs'
import { join, resolve } from 'node:path'
import type { Plugin, ResolvedConfig } from 'vite'

const TERMINAL_HOME = '/pages/screener.html'

const REDIRECT_HTML = `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <meta http-equiv="refresh" content="0;url=${TERMINAL_HOME}" />
  <link rel="canonical" href="${TERMINAL_HOME}" />
  <title>terminal-brief</title>
  <script>location.replace("${TERMINAL_HOME}")</script>
</head>
<body>
  <p><a href="${TERMINAL_HOME}">terminal-brief</a></p>
</body>
</html>
`

export function terminalIndexRedirect(): Plugin {
  let config: ResolvedConfig
  let ran = false

  return {
    name: 'terminal-index-redirect',
    enforce: 'post',
    configResolved(resolved) {
      config = resolved
    },
    closeBundle() {
      if (config.command !== 'build' || ran) return
      const clientDir = join(config.root, 'dist', 'client')
      const envOutDir = this.environment?.config?.build?.outDir
      if (envOutDir ? resolve(config.root, envOutDir) !== clientDir : this.environment?.name !== 'client') return
      ran = true
      writeFileSync(join(clientDir, 'index.html'), REDIRECT_HTML, 'utf8')
      console.log(`[terminal-index-redirect] index.html → ${TERMINAL_HOME}`)
    },
  }
}