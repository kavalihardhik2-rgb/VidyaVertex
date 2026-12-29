// Vidya Vertex 3.0: shared content and teacher review (/api/content-review). Login is required; the server decides
// who may see, edit, approve or assign each item, so nothing here is trusted for access.
import { EDUCATION_API_BASE_URL } from './config'
import { createClient } from './httpClient'

const client = createClient({
  baseUrl: EDUCATION_API_BASE_URL,
  prefix: '/api/content-review',
  service: 'education',
  downMessage: 'The Vidya Vertex backend is not reachable. Start the unified server on port 8000.',
})

const qs = (params) => {
  const p = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== ''))
  return p.toString() ? `?${p}` : ''
}

export const reviewApi = {
  workflow: () => client.get('/workflow'),
  create: (item) => client.post('/items', item),
  list: (params = {}) => client.get(`/items${qs(params)}`),
  get: (id) => client.get(`/items/${id}`),
  edit: (id, body) => client.request(`/items/${id}`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'vidya' }, body: JSON.stringify(body),
  }),
  review: (id, action, comment) => client.post(`/items/${id}/review`, { action, comment }),
  history: (id) => client.get(`/items/${id}/history`),
  version: (id, v) => client.get(`/items/${id}/versions/${v}`),
  assign: (id, classId) => client.post(`/items/${id}/assignments`, { class_id: classId }),
  unassign: (id, classId) => client.del(`/items/${id}/assignments/${classId}`),
  remove: (id) => client.del(`/items/${id}`),
}

export const STATUS = {
  AI_GENERATED: { label: 'AI-generated', tone: 'bg-ink-100 text-ink-900' },
  AUTOMATED_CHECKS_COMPLETED: { label: 'Automated checks done', tone: 'bg-ink-100 text-ink-900' },
  PENDING_TEACHER_REVIEW: { label: 'Waiting for teacher review', tone: 'bg-marigold-50 text-ink-950' },
  TEACHER_APPROVED: { label: 'Teacher-approved', tone: 'bg-leaf-100 text-leaf-700' },
  NEEDS_CORRECTION: { label: 'Needs correction', tone: 'bg-marigold-100 text-ink-950' },
  REJECTED: { label: 'Rejected', tone: 'bg-brick-100 text-brick-700' },
}

export const KIND_LABEL = {
  lesson: 'Lesson', explanation: 'Explanation', summary: 'Summary', translation: 'Translation', worksheet: 'Worksheet',
  quiz: 'Quiz', flashcards: 'Flashcards', model3d: '3D model', simulation: 'Simulation',
}

/** Turn a "Save" record (the shape SaveButton builds on each page) into a review item, or null if it has no content. */
export function toReviewItem(rec) {
  const base = { title: (rec.title || 'Untitled').slice(0, 200), language: rec.language || 'en', subject: rec.subject || null,
    grade: rec.grade || null }
  const d = rec.data || {}
  switch (rec.type) {
    case 'lesson':
      return d.primary?.lesson ? { ...base, kind: 'lesson', body: d.primary.lesson } : null
    case 'worksheet':
      return d.worksheet ? { ...base, kind: 'worksheet', body: d.worksheet } : null
    case 'quiz':
      return d.quiz ? { ...base, kind: 'quiz', body: d.quiz } : null
    case 'flashcards':
      return d.deck ? { ...base, kind: 'flashcards', body: d.deck } : null
    case 'summary':
      return d.summary_markdown ? { ...base, kind: 'summary', body: { markdown: d.summary_markdown },
        source_text: d.source_excerpt ? d.source_excerpt.slice(0, 60000) : null } : null
    case 'translation':
      return d.translated_text ? { ...base, kind: 'translation', language: d.target_language || base.language,
        body: { text: d.translated_text, source_language: d.source_language || null },
        source_text: (d.source_text || '').slice(0, 60000) } : null
    case 'answer':
      return d.answer ? { ...base, kind: 'explanation', body: { question: d.question || '', answer: d.answer } } : null
    default:
      return null
  }
}
