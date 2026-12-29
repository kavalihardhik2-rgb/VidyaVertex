// Vidya Vertex 3.0: generate an educational 3D model inside the app, from a topic, a description, textbook text, a
// PDF/Word/text file or concepts from a saved lesson. Shows every real step; never a fake completion.
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { ModelExplorer } from './Explore3D'
import { StatusBadge } from '../components/review'
import { LanguageSelect } from '../components/language'
import { Button, Card, EmptyState, ErrorNotice, Field, Notice, PageHeader, Select, Spinner, Tabs, inputClass } from '../components/ui'
import { db } from '../services/db'
import { modelGenApi } from '../services/modelGenApi'
import { reviewApi } from '../services/reviewApi'

const STEP_ICON = { done: '✓', active: '…', pending: '○', skipped: '–', failed: '✕' }
const STEP_TONE = { done: 'text-leaf-700', active: 'text-ink-900 font-semibold', pending: 'text-ink-800/50', skipped: 'text-ink-800/50', failed: 'text-brick-700 font-semibold' }

function Steps({ steps }) {
  return (
    <ol className="space-y-1" aria-label="Generation progress">
      {steps.map((s) => (
        <li key={s.id} className={`flex items-center gap-2 text-sm ${STEP_TONE[s.status]}`}>
          <span aria-hidden="true" className="w-4 text-center">{s.status === 'active' ? <Spinner small /> : STEP_ICON[s.status]}</span>
          {s.label}<span className="sr-only"> ({s.status})</span>
          {s.status === 'skipped' && <span className="text-xs">(not needed)</span>}
        </li>
      ))}
    </ol>
  )
}

function LessonConcepts({ onUse }) {
  const [lessons, setLessons] = useState(null)
  const [pick, setPick] = useState('')
  const [chosen, setChosen] = useState({})
  useEffect(() => {
    db.listMaterials().then((all) => setLessons(all.filter((m) => m.type === 'lesson'))).catch(() => setLessons([]))
  }, [])
  const lesson = lessons?.find((l) => String(l.id) === pick)
  const parts = useMemo(() => {
    const ls = lesson?.data?.primary?.lesson
    if (!ls) return []
    return [...ls.sections.map((s) => ({ key: `s:${s.heading}`, label: s.heading, text: `${s.heading}. ${s.explanation}` })),
      ...(ls.key_vocabulary || []).map((v) => ({ key: `v:${v.term}`, label: v.term, text: `${v.term}: ${v.meaning}` }))]
  }, [lesson])
  if (!lessons) return null
  if (!lessons.length) return <p className="text-sm text-ink-800/80">No saved lessons on this device yet. Save one from the <Link to="/lesson" className="underline">lesson generator</Link>.</p>
  return (
    <div className="space-y-2">
      <Select id="mg-lesson" value={pick} onChange={(v) => { setPick(v); setChosen({}) }} aria-label="Saved lesson"
        options={[{ value: '', label: 'Choose a saved lesson' }, ...lessons.map((l) => ({ value: String(l.id), label: l.title }))]} />
      {parts.length > 0 && (
        <fieldset className="space-y-1">
          <legend className="text-sm font-semibold">Concepts to model</legend>
          {parts.map((p) => (
            <label key={p.key} className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={!!chosen[p.key]} onChange={(e) => setChosen({ ...chosen, [p.key]: e.target.checked })} />{p.label}
            </label>
          ))}
          <Button size="sm" variant="secondary" disabled={!Object.values(chosen).some(Boolean)}
            onClick={() => onUse({ topic: parts.filter((p) => chosen[p.key]).map((p) => p.label).join(', ').slice(0, 200),
              text: parts.filter((p) => chosen[p.key]).map((p) => p.text).join('\n'), subject: lesson.subject, grade: lesson.grade })}>
            Use these concepts
          </Button>
        </fieldset>
      )}
    </div>
  )
}

function Result({ job, lang, onRetry }) {
  const navigate = useNavigate()
  const r = job.result
  if (job.state === 'reused') {
    const to = r.catalogue_id ? `/explore3d/${r.catalogue_id}` : `/explore3d/generated/${r.item_id}?lang=${lang}`
    return (
      <Notice kind="success" title="An existing model fits">
        {r.message}
        <div className="mt-2"><Button onClick={() => navigate(to)}>Open in 3D viewer</Button></div>
      </Notice>
    )
  }
  if (job.state === 'failed') {
    const e = job.error || {}
    return (
      <div className="space-y-3">
        <Notice kind="warning" title="No 3D model was generated">{e.message}</Notice>
        {e.suggestions?.length > 0 && (
          <Card className="space-y-2">
            <h3 className="font-semibold">Existing models you could use instead</h3>
            <ul className="space-y-1">{e.suggestions.map((m) => <li key={m.id}><Link className="font-semibold underline" to={`/explore3d/${m.id}`}>{m.title}</Link> <span className="text-sm text-ink-800/70">{m.summary}</span></li>)}</ul>
          </Card>
        )}
        {e.fallback_2d && <Fallback2D fb={e.fallback_2d} />}
        {e.templates && (
          <p className="text-sm text-ink-800/80">Topics Vidya Vertex can build in 3D: {e.templates.flatMap((t) => t.examples).join(', ')}.</p>
        )}
        <Button variant="secondary" onClick={onRetry}>↻ Retry</Button>
      </div>
    )
  }
  return (
    <div className="space-y-3">
      <Notice kind="success" title={`${r.title} is ready`}>
        Built {r.method === 'procedural' ? 'from a scientific template' : 'by the AI 3D service'} and saved in your model
        library. It is <strong>not teacher-approved yet</strong>: it waits for review before students see it as approved.
      </Notice>
      <div className="flex flex-wrap gap-2">
        <Button onClick={() => navigate(`/explore3d/generated/${r.item_id}?lang=${lang}`)}>Open in 3D viewer</Button>
        <Button variant="secondary" onClick={onRetry}>↻ Generate again</Button>
      </div>
      {r.quality && (
        <p className="text-sm text-ink-800/80">Quality levels: {Object.entries(r.quality).map(([q, v]) => `${q} ${Math.round(v.bytes / 1000)} KB, ${v.triangles.toLocaleString()} triangles`).join(' · ')}</p>
      )}
    </div>
  )
}

function Fallback2D({ fb }) {
  const [saved, setSaved] = useState(null)
  return (
    <Card className="space-y-2 border-2 border-dashed">
      <p className="text-xs font-semibold text-marigold-600">{fb.label}</p>
      <h3 className="text-lg font-semibold">{fb.title}</h3>
      {fb.summary && <p>{fb.summary}</p>}
      <ul className="list-disc space-y-1 pl-5">{fb.parts.map((p, i) => <li key={i}><span className="font-semibold">{p.name}:</span> {p.role}</li>)}</ul>
      <Button size="sm" variant="secondary" disabled={!!saved}
        onClick={() => reviewApi.create({ kind: 'explanation', title: `${fb.title} (2D explanation)`.slice(0, 200), language: 'en',
          body: { label: fb.label, summary: fb.summary, parts: fb.parts, relationships: fb.relationships } }).then(setSaved).catch(() => setSaved(false))}>
        {saved ? 'Sent for teacher review ✓' : 'Send this 2D explanation for review'}
      </Button>
    </Card>
  )
}

function Generate() {
  const [form, setForm] = useState({ topic: '', text: '', grade: '', subject: '', chapter: '' })
  const [file, setFile] = useState(null)
  const [lang, setLang] = useState('en')
  const [job, setJob] = useState(null)
  const [error, setError] = useState(null)
  const [caps, setCaps] = useState(null)
  const timer = useRef(null)
  const fileRef = useRef(null)
  useEffect(() => {
    modelGenApi.capabilities().then(setCaps).catch(() => {})
    return () => clearTimeout(timer.current)
  }, [])

  const poll = useCallback((id) => {
    timer.current = setTimeout(async () => {
      try {
        const j = await modelGenApi.job(id)
        setJob(j)
        if (j.state === 'running') poll(id)
      } catch (e) {
        setError(e)
      }
    }, 700)
  }, [])

  const run = async () => {
    setError(null)
    setJob(null)
    try {
      const j = await modelGenApi.start({ ...form, file })
      setJob(j)
      if (j.state === 'running') poll(j.job_id)
    } catch (e) {
      setError(e)
    }
  }
  const running = job?.state === 'running'
  const ready = form.topic.trim() || form.text.trim() || file
  return (
    <div className="grid gap-5 lg:grid-cols-[1fr_22rem]">
      <Card className="space-y-4">
        <Field label="Topic" htmlFor="mg-topic" hint="For example: carbon dioxide, sodium atom, electric circuit, bicycle brakes, neuron, human heart">
          <input id="mg-topic" className={inputClass} maxLength={200} value={form.topic} onChange={(e) => setForm({ ...form, topic: e.target.value })} />
        </Field>
        <Field label="Description or textbook text (optional)" htmlFor="mg-text">
          <textarea id="mg-text" rows={5} className={inputClass} maxLength={60000} value={form.text} onChange={(e) => setForm({ ...form, text: e.target.value })} />
        </Field>
        <Field label="Textbook file (optional): PDF, Word or text" htmlFor="mg-file">
          <input id="mg-file" ref={fileRef} type="file" accept=".pdf,.docx,.txt,application/pdf" onChange={(e) => setFile(e.target.files?.[0] || null)} />
        </Field>
        <div className="grid gap-3 sm:grid-cols-3">
          <Field label="Class" htmlFor="mg-grade">
            <Select id="mg-grade" value={form.grade} onChange={(v) => setForm({ ...form, grade: v })}
              options={[{ value: '', label: 'Any' }, ...Array.from({ length: 12 }, (_, i) => ({ value: String(i + 1), label: `Class ${i + 1}` }))]} />
          </Field>
          <Field label="Subject" htmlFor="mg-subject">
            <Select id="mg-subject" value={form.subject} onChange={(v) => setForm({ ...form, subject: v })}
              options={['', 'Physics', 'Chemistry', 'Biology', 'Science'].map((s) => ({ value: s, label: s || 'Any' }))} />
          </Field>
          <Field label="Chapter" htmlFor="mg-chapter">
            <input id="mg-chapter" className={inputClass} maxLength={120} value={form.chapter} onChange={(e) => setForm({ ...form, chapter: e.target.value })} />
          </Field>
        </div>
        <Field label="Language for the explanations" htmlFor="mg-lang" hint="The 3D model is the same in every language; only the text is translated.">
          <LanguageSelect id="mg-lang" value={lang} onChange={setLang} capability="text_translation" />
        </Field>
        <div className="flex flex-wrap gap-2">
          <Button onClick={run} loading={running} disabled={!ready || running}>Generate 3D model</Button>
          {(job || error) && !running && <Button variant="secondary" onClick={run} disabled={!ready}>↻ Retry</Button>}
        </div>
        <ErrorNotice error={error} />
      </Card>
      <div className="space-y-4">
        <Card className="space-y-3">
          <h2 className="font-display text-lg font-semibold">Progress</h2>
          {job ? <Steps steps={job.steps} /> : <p className="text-sm text-ink-800/70">Steps appear here when you start.</p>}
        </Card>
        <Card className="space-y-2">
          <h2 className="font-display text-lg font-semibold">Use concepts from a saved lesson</h2>
          <LessonConcepts onUse={(v) => setForm({ ...form, topic: v.topic, text: v.text, subject: v.subject || form.subject, grade: v.grade ? String(v.grade) : form.grade })} />
        </Card>
        {caps && (
          <Card className="space-y-1 text-sm">
            <h2 className="font-display text-lg font-semibold">How models are made</h2>
            <p>1. Reuse an existing model when one fits.</p>
            <p>2. Build from a scientific template: {caps.methods.procedural.templates.map((t) => t.id).join(', ')}.</p>
            <p>3. AI 3D generation: {caps.methods.ai_3d.available ? `on (${caps.methods.ai_3d.provider})` : `not available. ${caps.methods.ai_3d.reason}`}</p>
          </Card>
        )}
      </div>
      {job && job.state !== 'running' && <div className="lg:col-span-2"><Result job={job} lang={lang} onRetry={run} /></div>}
    </div>
  )
}

function Library() {
  const { user } = useAuth()
  const [scope, setScope] = useState(user?.role === 'student' ? 'mine' : 'mine')
  const [filters, setFilters] = useState({ q: '', subject: '', chapter: '' })
  const [models, setModels] = useState(null)
  const [error, setError] = useState(null)
  const load = useCallback(() => {
    setModels(null)
    modelGenApi.library({ scope, ...filters }).then((r) => setModels(r.models)).catch(setError)
  }, [scope, filters])
  useEffect(() => { load() }, [load])
  const scopes = user?.role === 'teacher'
    ? [{ value: 'mine', label: 'My models' }, { value: 'review', label: 'Mine and my students’' }]
    : [{ value: 'mine', label: 'My models' }, { value: 'class', label: 'From my teacher' }]
  return (
    <div className="space-y-4">
      <Tabs label="Which models" tabs={scopes} value={scope} onChange={setScope} />
      <div className="grid gap-3 sm:grid-cols-3">
        <input aria-label="Search models" placeholder="Search" className={inputClass} value={filters.q} onChange={(e) => setFilters({ ...filters, q: e.target.value })} />
        <Select id="lib-subject" aria-label="Subject" value={filters.subject} onChange={(v) => setFilters({ ...filters, subject: v })}
          options={['', 'Physics', 'Chemistry', 'Biology'].map((s) => ({ value: s, label: s || 'All subjects' }))} />
        <input aria-label="Chapter" placeholder="Chapter" className={inputClass} value={filters.chapter} onChange={(e) => setFilters({ ...filters, chapter: e.target.value })} />
      </div>
      <ErrorNotice error={error} />
      {!models ? <Spinner label="Loading models…" /> : !models.length ? (
        <EmptyState title="No models here yet">Generated models appear here. Approved models your teacher assigns appear under “From my teacher”.</EmptyState>
      ) : (
        <ul className="grid gap-3 sm:grid-cols-2">
          {models.map((m) => (
            <li key={m.id}>
              <Link to={`/explore3d/generated/${m.id}`} className="block rounded-2xl border border-line bg-white p-4 hover:border-ink-600">
                <span className="block font-display text-lg font-semibold">{m.title}</span>
                <span className="block text-sm text-ink-800/75">{m.subject || 'Science'}{m.chapter ? ` · ${m.chapter}` : ''}{m.owner_name ? ` · by ${m.owner_name}` : ''}</span>
                <span className="mt-2 flex items-center gap-2"><StatusBadge status={m.status} /><span className="text-xs text-ink-800/70">{m.method === 'procedural' ? 'Template' : m.method === 'ai_3d' ? 'AI 3D' : ''}</span></span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export default function ModelGenerator() {
  const { user, checked } = useAuth()
  const [params, setParams] = useSearchParams()
  const tab = params.get('tab') === 'library' ? 'library' : 'generate'
  if (!checked) return null
  return (
    <div className="space-y-5">
      <PageHeader eyebrow="Learn by seeing" title="Generate a 3D model">
        Turn a topic or a textbook chapter into an interactive 3D model with labelled parts, a guided tour and a quiz.
        Every generated model is checked automatically and then reviewed by a teacher.
      </PageHeader>
      {!user ? (
        <Notice kind="warning"><Link to="/account" className="font-semibold underline">Log in</Link> to generate and save 3D models. The <Link to="/explore3d" className="underline">3D Explore</Link> library works without an account.</Notice>
      ) : (
        <>
          <Tabs label="Section" value={tab} onChange={(v) => setParams(v === 'library' ? { tab: 'library' } : {})}
            tabs={[{ value: 'generate', label: 'Generate' }, { value: 'library', label: 'Model library' }]} />
          {tab === 'generate' ? <Generate /> : <Library />}
        </>
      )}
    </div>
  )
}

/** A generated model in the existing 3D viewer, with its review status and a quality choice. */
export function GeneratedModel() {
  const { itemId } = useParams()
  const [params, setParams] = useSearchParams()
  const quality = ['low', 'balanced', 'high'].includes(params.get('q')) ? params.get('q') : 'balanced'
  const [meta, setMeta] = useState(null)
  const source = useMemo(() => ({
    load: (id) => modelGenApi.model(id).then((m) => { setMeta(m); return { ...m, file: modelGenApi.fileUrl(id, quality) } }),
    translate: (id, body) => modelGenApi.translate(id, body),
    cache: false,
    back: { to: '/model-generator?tab=library', label: '← Model library' },
    challenges: { start: modelGenApi.startChallenge, check: modelGenApi.checkChallenge },
  }), [quality])
  const extra = meta && (
    <div className="flex flex-wrap items-center gap-3">
      <StatusBadge status={meta.status} />
      {meta.status !== 'TEACHER_APPROVED' && <span className="text-sm font-semibold text-marigold-600">AI-generated draft: not teacher-approved yet.</span>}
      <label className="ml-auto inline-flex items-center gap-2 text-sm">Rendering quality
        <select className="rounded-lg border border-line px-2 py-1" value={quality} onChange={(e) => setParams({ q: e.target.value, ...(params.get('lang') ? { lang: params.get('lang') } : {}) })}>
          <option value="low">Low (fast)</option><option value="balanced">Balanced</option><option value="high">High</option>
        </select>
      </label>
    </div>
  )
  return <ModelExplorer key={`${itemId}-${quality}`} id={itemId} source={source} extra={extra} initialLang={params.get('lang')} />
}
