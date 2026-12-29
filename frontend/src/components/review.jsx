// Vidya Vertex 3.0 review building blocks: status badges, automated-check lists, content previews, a simple field
// editor and the "Submit for teacher review" button shown next to Save on generator pages.
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { KIND_LABEL, STATUS, reviewApi, toReviewItem } from '../services/reviewApi'
import { Markdown } from './common'
import { Button } from './ui'
import { LessonView, WorksheetView } from './viewers'

export function StatusBadge({ status }) {
  const s = STATUS[status] || { label: status, tone: 'bg-ink-100 text-ink-900' }
  return <span className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-semibold ${s.tone}`}>{s.label}</span>
}

/** Shown on anything a student sees that a teacher has not approved. */
export function DraftLabel() {
  return (
    <p role="note" className="rounded-lg border border-marigold-400 bg-marigold-50 px-3 py-2 text-sm font-semibold text-ink-950">
      AI-generated draft. A teacher has not approved this content; check it before relying on it.
    </p>
  )
}

const RESULT = {
  pass: ['✓', 'text-leaf-700', 'Passed'],
  warning: ['!', 'text-marigold-600', 'Check'],
  fail: ['✕', 'text-brick-700', 'Failed'],
  not_run: ['–', 'text-ink-800/60', 'Not checked automatically'],
}

export function ChecksList({ report }) {
  if (!report) return null
  return (
    <div className="space-y-2">
      <p className="text-sm text-ink-800/80">{report.note}</p>
      <ul className="space-y-1.5">
        {report.checks.map((c, i) => {
          const [icon, tone, word] = RESULT[c.result] || RESULT.not_run
          return (
            <li key={i} className="flex gap-2 text-sm">
              <span aria-hidden="true" className={`w-4 shrink-0 font-semibold ${tone}`}>{icon}</span>
              <span>
                <span className="font-semibold">{c.label}</span>
                <span className="sr-only"> ({word})</span>
                {c.detail && <span className="block text-ink-800/80">{c.detail}</span>}
              </span>
            </li>
          )
        })}
      </ul>
    </div>
  )
}

function QuizKey({ quiz }) {
  return (
    <div className="space-y-3">
      <h2 className="text-xl font-semibold">{quiz.title}</h2>
      <ol className="list-decimal space-y-3 pl-5">
        {quiz.questions.map((q, i) => (
          <li key={i}>
            <p className="font-medium">{q.question}</p>
            <ul className="mt-1 space-y-0.5 text-sm">
              {q.options.map((o, j) => (
                <li key={j} className={j === q.correct_index ? 'font-semibold text-leaf-700' : ''}>
                  {String.fromCharCode(65 + j)}. {o}{j === q.correct_index ? ' ✓' : ''}
                </li>
              ))}
            </ul>
            {q.explanation && <p className="mt-1 text-sm text-ink-800/80">{q.explanation}</p>}
          </li>
        ))}
      </ol>
    </div>
  )
}

function Cards({ deck }) {
  return (
    <div className="space-y-2">
      <h2 className="text-xl font-semibold">{deck.title}</h2>
      <ul className="grid gap-2 sm:grid-cols-2">
        {deck.cards.map((c, i) => (
          <li key={i} className="rounded-xl border border-line p-3">
            <p className="font-semibold">{c.front}</p>
            <p className="text-sm">{c.back}</p>
          </li>
        ))}
      </ul>
    </div>
  )
}

function Fields({ value, depth = 0 }) {
  if (typeof value === 'string' || typeof value === 'number') return <p className="whitespace-pre-line">{String(value)}</p>
  if (Array.isArray(value)) return <ul className="list-disc space-y-1 pl-5">{value.map((v, i) => <li key={i}><Fields value={v} depth={depth + 1} /></li>)}</ul>
  if (value && typeof value === 'object') {
    return (
      <dl className="space-y-2">
        {Object.entries(value).map(([k, v]) => (
          <div key={k}>
            <dt className="text-xs font-semibold text-ink-800/60">{k.replace(/_/g, ' ')}</dt>
            <dd><Fields value={v} depth={depth + 1} /></dd>
          </div>
        ))}
      </dl>
    )
  }
  return null
}

/** Read-only view of an item's content, by kind. Unknown shapes fall back to a labelled field list. */
export function ContentPreview({ item, extra }) {
  const b = item.body
  try {
    if (extra?.[item.kind]) return extra[item.kind](item)
    if (item.kind === 'lesson') return <LessonView lesson={b} language={item.language} />
    if (item.kind === 'worksheet') return <WorksheetView worksheet={b} language={item.language} mode="teacher" />
    if (item.kind === 'quiz') return <QuizKey quiz={b} />
    if (item.kind === 'flashcards') return <Cards deck={b} />
    if (item.kind === 'summary') return <Markdown>{b.markdown}</Markdown>
    if (item.kind === 'explanation' && b.answer) {
      return (
        <div className="space-y-2">
          {b.question && <p className="font-semibold">{b.question}</p>}
          <Markdown>{b.answer}</Markdown>
        </div>
      )
    }
  } catch {
    /* malformed content: show the raw fields below */
  }
  return <Fields value={b} />
}

/** Edits every text field in place, keeping the structure. Numbers stay numbers. */
export function FieldEditor({ value, onChange, path = '' }) {
  if (typeof value === 'string') {
    const id = `f-${path}`
    return (
      <div>
        <label htmlFor={id} className="text-xs font-semibold text-ink-800/60">{path.replace(/\./g, ' › ').replace(/_/g, ' ') || 'text'}</label>
        <textarea id={id} value={value} rows={Math.min(8, Math.max(1, Math.ceil(value.length / 90)))}
          onChange={(e) => onChange(e.target.value)}
          className="mt-0.5 w-full rounded-lg border border-line bg-white p-2 text-sm" />
      </div>
    )
  }
  if (Array.isArray(value)) {
    return (
      <div className="space-y-2 border-l-2 border-ink-100 pl-3">
        {value.map((v, i) => (
          <FieldEditor key={i} value={v} path={`${path}.${i + 1}`} onChange={(nv) => onChange(value.map((x, j) => (j === i ? nv : x)))} />
        ))}
      </div>
    )
  }
  if (value && typeof value === 'object') {
    return (
      <div className="space-y-2">
        {Object.entries(value).map(([k, v]) => (
          <FieldEditor key={k} value={v} path={path ? `${path}.${k}` : k} onChange={(nv) => onChange({ ...value, [k]: nv })} />
        ))}
      </div>
    )
  }
  return null
}

export function kindLabel(kind) {
  return KIND_LABEL[kind] || kind
}

/** Sends generated content to the teacher review queue. Shown only to logged-in users. */
export function SubmitForReview({ build }) {
  const { user } = useAuth() || {}
  const [state, setState] = useState({ phase: 'idle' })
  if (!user) return null
  const submit = async () => {
    const item = toReviewItem(build())
    if (!item) {
      setState({ phase: 'error', message: 'This content cannot be sent for review.' })
      return
    }
    setState({ phase: 'sending' })
    try {
      const r = await reviewApi.create(item)
      setState({ phase: 'done', id: r.id })
    } catch (e) {
      setState({ phase: 'error', message: e.message })
    }
  }
  return (
    <span className="inline-flex items-center gap-2">
      <Button variant="secondary" size="sm" loading={state.phase === 'sending'} disabled={state.phase === 'done'} onClick={submit}>
        {state.phase === 'done' ? 'Sent for review ✓' : user.role === 'teacher' ? 'Add to review queue' : 'Submit for teacher review'}
      </Button>
      {state.phase === 'done' && (
        <Link to={user.role === 'teacher' ? `/review?item=${state.id}` : '/materials'} className="text-sm font-semibold text-ink-700 underline">
          {user.role === 'teacher' ? 'Review now' : 'See status'}
        </Link>
      )}
      {state.phase === 'error' && <span className="text-xs text-brick-700">{state.message}</span>}
    </span>
  )
}
