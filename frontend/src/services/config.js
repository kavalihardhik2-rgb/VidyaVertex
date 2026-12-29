// The unified FastAPI backend serves every API. Optional base URLs are retained for deployments
// that put the API on a different origin; development uses Vite's same-origin /api proxy.
const env = import.meta.env || {}
const clean = (v) => (v || '').trim().replace(/\/+$/, '')

export const TRANSLATION_API_BASE_URL = clean(env.VITE_TRANSLATION_API_BASE_URL)
export const EDUCATION_API_BASE_URL = clean(env.VITE_EDUCATION_API_BASE_URL)
