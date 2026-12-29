// Vidya Vertex 3.0: teachers keep science terms consistent across chapters. Terms a teacher marks "reviewed" are given
// to the AI as the words to use; unreviewed ones are only flagged. Also lists translation error reports.
import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { useApp } from '../context/AppContext'
import { useAuth } from '../context/AuthContext'
import { Button, Card, ErrorNotice, Field, Notice, PageHeader, Select, inputClass } from '../components/ui'
import { EDUCATION_API_BASE_URL } from '../services/config'
import { createClient } from '../services/httpClient'

const client = createClient({ baseUrl: EDUCATION_API_BASE_URL, prefix: '/api/content-review', service: 'education',
  downMessage: 'The Vidya Vertex backend is not reachable.' })
const putJson = (path, body) => client.request(path, {
  method: 'PUT', headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'vidya' }, body: JSON.stringify(body),
})

const EMPTY = { term: '', subject: 'physics', text: '', status: 'reviewed', definition: '' }

export default function GlossaryReview() {
  const { user, checked } = useAuth()
  const { languages } = useApp()
  const [lang, setLang] = useState('kn')
  const [data, setData] = useState(null)
  const [reports, setReports] = useState(null)
  const [form, setForm] = useState(EMPTY)
  const [error, setError] = useState(null)
  const [saved, setSaved] = useState('')

  const load = useCallback(() => {
    setError(null)
    client.get(`/glossary?language=${lang}`).then(setData).catch(setError)
  }, [lang])
  useEffect(() => {
    if (user?.role === 'teacher') {
      load()
      client.get('/translation-reports?limit=30').then(setReports).catch(() => setReports(null))
    }
  }, [user, load])

  const langOptions = useMemo(() => languages.filter((l) => l.code !== 'en').map((l) => ({ value: l.code, label: `${l.name} (${l.native_name})` })), [languages])
  const langName = languages.find((l) => l.code === lang)?.name || lang

  if (!checked) return null
  if (!user || user.role !== 'teacher') {
    return (
      <div className="space-y-4">
        <PageHeader eyebrow="Teacher workspace" title="Science terms glossary" />
        <Notice kind="warning">Only teachers can edit the glossary. <Link to="/account" className="font-semibold underline">Log in with a teacher account</Link>.</Notice>
      </div>
    )
  }

  const save = async (e) => {
    e.preventDefault()
    setError(null)
    setSaved('')
    try {
      const r = await putJson('/glossary', { ...form, language: lang, definition: form.definition || undefined })
      setSaved(`Saved: ${r.term} → ${r.text}${r.reviewed ? ' (reviewed)' : ' (not reviewed yet)'}`)
      setForm(EMPTY)
      load()
    } catch (err) {
      setError(err)
    }
  }

  const edit = (e) => setForm({ term: e.term, subject: e.subject, text: e.targets[lang]?.text || '', status: 'reviewed', definition: e.definition || '' })

  return (
    <div className="space-y-5">
      <PageHeader eyebrow="Teacher workspace" title="Science terms glossary">
        Choose the word your school uses for each science term. Reviewed terms are given to the AI in every translation
        and checked in generated content, so chapters use the same vocabulary.
      </PageHeader>
      <div className="flex flex-wrap items-end gap-3">
        <Field label="Language" htmlFor="gl-lang">
          <Select id="gl-lang" value={lang} onChange={(v) => { setLang(v); setForm(EMPTY) }} options={langOptions} />
        </Field>
        {data?.coverage?.[lang] && (
          <p className="pb-2 text-sm">{data.coverage[lang].terms} terms in {langName}, {data.coverage[lang].reviewed} reviewed by a teacher.</p>
        )}
      </div>
      <ErrorNotice error={error} />

      {data && (
        <Card className="space-y-2">
          <h2 className="font-display text-lg font-semibold">Core terms</h2>
          <ul className="flex flex-wrap gap-2">
            {data.core_terms.map((c) => {
              const e = data.entries.find((x) => x.term.toLowerCase() === c.term)
              const t = e?.targets?.[lang]
              const tone = t?.reviewed ? 'bg-leaf-100 text-leaf-700' : t?.text ? 'bg-marigold-50 text-ink-950' : 'bg-ink-100 text-ink-900'
              return (
                <li key={c.term}>
                  <button className={`rounded-full px-3 py-1 text-sm font-semibold ${tone}`}
                    onClick={() => (e ? edit(e) : setForm({ ...EMPTY, term: c.term }))}>
                    {c.term}{t?.text ? `: ${t.text}` : ': missing'}{t?.reviewed ? ' ✓' : ''}
                  </button>
                </li>
              )
            })}
          </ul>
          <p className="text-xs text-ink-800/70">Green: reviewed · Yellow: suggestion not yet reviewed · Grey: no {langName} term yet. Click a term to edit it.</p>
        </Card>
      )}

      <Card>
        <form onSubmit={save} className="grid gap-3 sm:grid-cols-2">
          <h2 className="font-display text-lg font-semibold sm:col-span-2">Add or correct a term</h2>
          <Field label="English term" htmlFor="gl-term">
            <input id="gl-term" className={inputClass} value={form.term} maxLength={60} required onChange={(e) => setForm({ ...form, term: e.target.value })} />
          </Field>
          <Field label="Subject" htmlFor="gl-subject">
            <Select id="gl-subject" value={form.subject} onChange={(v) => setForm({ ...form, subject: v })}
              options={['physics', 'chemistry', 'biology', 'mathematics', 'geography', 'general'].map((s) => ({ value: s, label: s }))} />
          </Field>
          <Field label={`${langName} term`} htmlFor="gl-text">
            <input id="gl-text" className={inputClass} value={form.text} maxLength={120} required lang={lang} onChange={(e) => setForm({ ...form, text: e.target.value })} />
          </Field>
          <Field label="Status" htmlFor="gl-status">
            <Select id="gl-status" value={form.status} onChange={(v) => setForm({ ...form, status: v })}
              options={[{ value: 'reviewed', label: 'Reviewed: I checked this term' }, { value: 'unreviewed', label: 'Suggestion: someone should check it' }]} />
          </Field>
          <Field label="Short definition (optional)" htmlFor="gl-def" className="sm:col-span-2">
            <input id="gl-def" className={inputClass} value={form.definition} maxLength={300} onChange={(e) => setForm({ ...form, definition: e.target.value })} />
          </Field>
          <div className="flex items-center gap-3 sm:col-span-2">
            <Button type="submit">Save term</Button>
            {saved && <span role="status" className="text-sm text-leaf-700">{saved}</span>}
          </div>
        </form>
      </Card>

      {data && (
        <Card className="overflow-x-auto">
          <h2 className="mb-2 font-display text-lg font-semibold">All terms</h2>
          <table className="w-full text-left text-sm">
            <thead><tr className="border-b border-line"><th className="py-1 pr-3">Term</th><th className="pr-3">Subject</th><th className="pr-3">{langName}</th><th className="pr-3">Status</th><th /></tr></thead>
            <tbody>
              {data.entries.map((e) => (
                <tr key={`${e.term}-${e.subject}`} className="border-b border-line/60">
                  <td className="py-1 pr-3 font-medium">{e.term}</td>
                  <td className="pr-3">{e.subject}</td>
                  <td className="pr-3" lang={lang}>{e.targets[lang]?.text || '—'}</td>
                  <td className="pr-3">{e.targets[lang]?.reviewed ? `Reviewed${e.targets[lang].reviewed_by ? ` by ${e.targets[lang].reviewed_by}` : ''}` : e.targets[lang]?.text ? 'Not reviewed' : ''}</td>
                  <td><Button size="sm" variant="secondary" onClick={() => edit(e)}>Edit</Button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      {reports && (
        <Card className="space-y-2">
          <h2 className="font-display text-lg font-semibold">Translation error reports ({reports.summary.count})</h2>
          <p className="text-sm text-ink-800/80">{reports.note} To correct a translation for your class, use “Add to review queue” on the Translator and edit it in <Link to="/review" className="underline">Review content</Link>.</p>
          {!reports.reports.length ? <p className="text-sm">No reports yet.</p> : (
            <ul className="space-y-2 text-sm">
              {reports.reports.map((r, i) => (
                <li key={i} className="rounded-lg border border-line p-2">
                  <p className="text-xs text-ink-800/70">{r.source_language} → {r.target_language}{r.rating ? ` · rated ${r.rating}/5` : ''}{r.at ? ` · ${new Date(r.at * 1000).toLocaleDateString()}` : ''}</p>
                  <p><span className="font-semibold">Original:</span> {r.source_text}</p>
                  <p><span className="font-semibold">AI:</span> {r.ai_text}</p>
                  {r.corrected_text && <p><span className="font-semibold">Suggested:</span> {r.corrected_text}</p>}
                  {r.reason && <p className="text-ink-800/80">“{r.reason}”</p>}
                </li>
              ))}
            </ul>
          )}
        </Card>
      )}
    </div>
  )
}
