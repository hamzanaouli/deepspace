import { APP_NAME } from './constants'

declare const __DEEPSPACE_SITE_ORIGIN__: string | undefined

export const seo = {
  title: `${APP_NAME} | DeepSpace build exercise`,
  description:
    'Signed-in equity brief: Finnhub quote, Exa news consensus, and OpenAI synthesis via DeepSpace integrations.',
  origin: typeof __DEEPSPACE_SITE_ORIGIN__ === 'string' ? __DEEPSPACE_SITE_ORIGIN__ : 'http://localhost',
  noindex: false,
}