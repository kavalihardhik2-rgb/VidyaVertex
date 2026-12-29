// Translation routes are served by the unified backend under /api/translation.
import { TRANSLATION_API_BASE_URL } from './config'
import { createClient } from './httpClient'

const c = createClient({
  baseUrl: TRANSLATION_API_BASE_URL,
  prefix: '/api/translation',
  service: 'translation',
  downMessage: 'The translation service is not reachable. Translation is unavailable right now; everything else still works.',
})

export const translationApi = {
  baseUrl: TRANSLATION_API_BASE_URL,
  health: (probe = false) => c.get(`/health${probe ? '?probe=true' : ''}`),
  capabilities: () => c.get('/capabilities'),
  translate: (body) => c.post('/translate', body),
  translateStructured: (body) => c.post('/translate/structured', body),
  detect: (text) => c.post('/detect-language', { text }),
  validate: (body) => c.post('/translate/validate', body),
  feedback: (body) => c.post('/feedback', body),
  glossary: (params = {}) => c.get(`/glossary?${new URLSearchParams(params)}`),
}
