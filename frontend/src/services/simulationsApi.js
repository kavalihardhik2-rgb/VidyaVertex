// Vidya Vertex 3.0: Science Around My Village simulations (/api/simulations). Fixed formulas on the server; no AI key
// is needed except to translate the text.
import { EDUCATION_API_BASE_URL } from './config'
import { createClient } from './httpClient'

const client = createClient({
  baseUrl: EDUCATION_API_BASE_URL,
  prefix: '/api/simulations',
  service: 'education',
  downMessage: 'The Vidya Vertex backend is not reachable. Start the unified server on port 8000.',
})

export const simulationsApi = {
  list: () => client.get(''),
  get: (id) => client.get(`/${id}`),
  run: (id, params) => client.post(`/${id}/run`, { params }),
  check: (id, answers) => client.post(`/${id}/check`, { answers }),
  translate: (id, body) => client.post(`/${id}/translate`, body),
}
