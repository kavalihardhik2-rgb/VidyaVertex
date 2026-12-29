// Vidya Vertex 3.0: shared learning materials. Students see teacher-approved content assigned to their class, and the
// review status of what they submitted. Anything not approved carries a clear "AI-generated draft" label.
import { useCallback, useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { ContentPreview, DraftLabel, StatusBadge, kindLabel } from '../components/review'
import { Button, Card, EmptyState, ErrorNotice, Notice, PageHeader, Tabs } from '../components/ui'
import { reviewApi } from '../services/reviewApi'

function Feedback({ id }) {
  const [rows, setRows] = useState([])
  useEffect(() => {
    reviewApi.history(id).then((h) => setRows(h.reviews.filter((r) => r.comment))).catch(() => setRows([]))
  }, [id])
  if (!rows.length) return null
  return (
    <Card className="space-y-2">
      <h2 className="font-display text-lg font-semibold">Teacher feedback</h2>
      <ul className="space-y-1 text-sm">
        {rows.map((r) => <li key={r.id}><span className="font-semibold">{r.by}:</span> “{r.comment}”</li>)}
      </ul>
    </Card>
  )
}

function Viewer({ id, onClose, onDeleted }) {
  const [item, setItem] = useState(null)
  const [error, setError] = useState(null)
  useEffect(() => {
    reviewApi.get(id).then(setItem).catch(setError)
  }, [id])
  if (error) return <ErrorNotice error={error} />
  if (!item) return <p>Loading…</p>
  const approvedView = item.status === 'TEACHER_APPROVED'
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <StatusBadge status={item.status} />
          <span className="text-sm text-ink-800/80">{kindLabel(item.kind)} · version {item.version}</span>
        </div>
        <div className="flex gap-2">
          {item.can_delete && (
            <Button size="sm" variant="secondary" onClick={() => reviewApi.remove(id).then(onDeleted).catch(setError)}>Delete</Button>
          )}
          <Button size="sm" variant="secondary" onClick={onClose}>Close</Button>
        </div>
      </div>
      {!approvedView && <DraftLabel />}
      {item.owner_id !== undefined && <Feedback id={id} />}
      <Card><ContentPreview item={item} /></Card>
    </div>
  )
}

export default function MyMaterials() {
  const { user, checked } = useAuth()
  const [params, setParams] = useSearchParams()
  const [tab, setTab] = useState(user?.role === 'teacher' ? 'mine' : 'class')
  const [items, setItems] = useState(null)
  const [error, setError] = useState(null)
  const open = params.get('item')

  const load = useCallback(() => {
    setItems(null)
    reviewApi.list({ scope: tab }).then((r) => setItems(r.items)).catch(setError)
  }, [tab])
  useEffect(() => {
    if (user) load()
  }, [user, load])

  if (!checked) return null
  if (!user) {
    return (
      <div className="space-y-4">
        <PageHeader eyebrow="My space" title="Class materials" />
        <Notice>
          <Link to="/account" className="font-semibold underline">Log in</Link> to see materials your teacher approved for your class.
          Materials saved on this device are under <Link to="/saved" className="font-semibold underline">Saved materials</Link>.
        </Notice>
      </div>
    )
  }
  const tabs = user.role === 'teacher'
    ? [{ value: 'mine', label: 'My content' }]
    : [{ value: 'class', label: 'From my teacher' }, { value: 'mine', label: 'My submissions' }]
  return (
    <div className="space-y-5">
      <PageHeader eyebrow="My space" title="Class materials">
        {user.role === 'teacher'
          ? 'Content you created and its review status. Review and assign it from the review page.'
          : 'Materials your teacher approved for your class, and the review status of work you submitted.'}
      </PageHeader>
      {tabs.length > 1 && <Tabs label="Materials" tabs={tabs} value={tab} onChange={(v) => { setTab(v); setParams({}) }} />}
      <ErrorNotice error={error} />
      {open ? (
        <Viewer key={open} id={open} onClose={() => setParams({})} onDeleted={() => { setParams({}); load() }} />
      ) : !items ? <p>Loading…</p> : !items.length ? (
        <EmptyState title="Nothing yet">
          {tab === 'class'
            ? 'When your teacher approves material and assigns it to your class, it appears here.'
            : 'Use “Submit for teacher review” on the lesson, quiz, flashcard or summary pages.'}
        </EmptyState>
      ) : (
        <ul className="grid gap-3 sm:grid-cols-2">
          {items.map((it) => (
            <li key={it.id}>
              <button onClick={() => setParams({ item: String(it.id) })}
                className="w-full rounded-2xl border border-line bg-white p-4 text-left hover:border-ink-600">
                <span className="block font-display text-lg font-semibold">{it.title}</span>
                <span className="block text-sm text-ink-800/75">{kindLabel(it.kind)}{it.grade ? ` · Class ${it.grade}` : ''}{it.subject ? ` · ${it.subject}` : ''}</span>
                <span className="mt-2 block"><StatusBadge status={it.status} /></span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
