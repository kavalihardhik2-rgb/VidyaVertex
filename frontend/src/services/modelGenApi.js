// Vidya Vertex 3.0: hybrid 3D model generation (/api/model-generation). The server decides how a model is made
// (reuse, procedural template or a configured AI 3D service) and who may open it.
import { EDUCATION_API_BASE_URL } from './config'
import { createClient } from './httpClient'

const client = createClient({
  baseUrl: EDUCATION_API_BASE_URL,
  prefix: '/api/model-generation',
  service: 'education',
  downMessage: 'The Vidya Vertex backend is not reachable. Start the unified server on port 8000.',
})

export const modelGenApi = {
  capabilities: () => client.get('/capabilities'),
  start: ({ topic, text, grade, subject, chapter, file }) => {
    const form = new FormData()
    if (topic) form.append('topic', topic)
    if (text) form.append('text', text)
    if (grade) form.append('grade', String(grade))
    if (subject) form.append('subject', subject)
    if (chapter) form.append('chapter', chapter)
    if (file) form.append('file', file)
    return client.request('/jobs', { method: 'POST', headers: { 'X-Requested-With': 'vidya' }, body: form })
  },
  job: (id) => client.get(`/jobs/${encodeURIComponent(id)}`),
  library: (params = {}) => {
    const p = new URLSearchParams(Object.entries(params).filter(([, v]) => v))
    return client.get(`/library${p.toString() ? `?${p}` : ''}`)
  },
  model: (itemId) => client.get(`/models/${itemId}`),
  fileUrl: (itemId, quality = 'balanced') => client.url(`/models/${itemId}/model.glb?quality=${quality}`),
  translate: (itemId, body) => client.post(`/models/${itemId}/translate`, body),
  startChallenge: (itemId, body) => client.post(`/models/${itemId}/challenges`, body),
  checkChallenge: (itemId, body) => client.post(`/models/${itemId}/challenges/check`, body),
}
