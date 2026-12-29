// Vidya Vertex 3.0: teacher review of AI-generated content. Teachers see their own items and their students' items
// (the server enforces this). Approve, request a correction, reject, comment, edit, compare and assign to a class.
import { useCallback, useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { ChecksList, ContentPreview, FieldEditor, StatusBadge, kindLabel } from '../components/review'
import { Button, Card, EmptyState, ErrorNotice, Field, Notice, PageHeader, Select, Tabs, inputClass } from '../components/ui'
import { api } from '../services/api'
import { reviewApi } from '../services/reviewApi'

const FILTERS = [
  { value: 'PENDING_TEACHER_REVIEW', label: 'Waiting' },
  { value: 'NEEDS_CORRECTION', label: 'Needs correction' },
  { value: 'TEACHER_APPROVED', label: 'Approved' },
  { value: 'REJECTED', label: 'Rejected' },
  { value: '', label: 'All' },
]

const ACTION_LABEL = {
  created: 'Created', automated_checks: 'Automated checks run', submitted: 'Sent for review', edited: 'Edited',
  renamed: 'Renamed', approved: 'Approved', rejected: 'Rejected', correction_requested: 'Correction requested',
  comment: 'Comment', assigned: 'Assigned to a class', unassigned: 'Removed from a class',
}

function when(t) {
  return new Date(t * 1000).toLocaleString()
}

function History({ id, version, kind }) {
  const [h, setH] = useState(null)
  const [compare, setCompare] = useState(null)
  useEffect(() => {
    reviewApi.history(id).then(setH).catch(() => setH({ reviews: [], versions: [] }))
  }, [id, version])
  if (!h) return null
  return (
    <div className="space-y-3">
      <ol className="space-y-1.5 text-sm">
        {h.reviews.map((r) => (
          <li key={r.id} className="border-l-2 border-ink-100 pl-3">
            <span className="font-semibold">{ACTION_LABEL[r.action] || r.action}</span> · version {r.version} · {r.by} ·{' '}
            <span className="text-ink-800/70">{when(r.created)}</span>
            {r.comment && <p className="text-ink-900">“{r.comment}”</p>}
            {r.changes?.changed && <p className="text-ink-800/70">Changed: {r.changes.changed.join(', ')}</p>}
          </li>
        ))}
      </ol>
      {h.versions.length > 1 && (
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <span className="font-semibold">Compare with:</span>
          {h.versions.slice(0, -1).map((v) => (
            <Button key={v.version} size="sm" variant="secondary"
              onClick={() => reviewApi.version(id, v.version).then(setCompare)}>Version {v.version}</Button>
          ))}
        </div>
      )}
      {compare && (
        <Card className="space-y-2 bg-ink-50">
          <div className="flex items-center justify-between">
            <p className="font-semibold">Version {compare.version} (earlier)</p>
            <Button size="sm" variant="secondary" onClick={() => setCompare(null)}>Close</Button>
          </div>
          <ContentPreview item={{ ...compare, kind, body: compare.body }} />
        </Card>
      )}
    </div>
  )
}

function Detail({ id, classes, onChanged }) {
  const [item, setItem] = useState(null)
  const [error, setError] = useState(null)
  const [comment, setComment] = useState('')
  const [editing, setEditing] = useState(null)
  const [busy, setBusy] = useState(false)
  const [classId, setClassId] = useState('')

  const load = useCallback(() => {
    setError(null)
    reviewApi.get(id).then((it) => { setItem(it); setEditing(null) }).catch(setError)
  }, [id])
  useEffect(load, [load])

  const act = async (fn) => {
    setBusy(true)
    setError(null)
    try {
      await fn()
      setComment('')
      load()
      onChanged()
    } catch (e) {
      setError(e)
    } finally {
      setBusy(false)
    }
  }

  if (error && !item) return <ErrorNotice error={error} />
  if (!item) return <p>Loading…</p>
  const waiting = ['PENDING_TEACHER_REVIEW', 'NEEDS_CORRECTION'].includes(item.status)
  return (
    <div className="space-y-4">
      <Card className="space-y-2">
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge status={item.status} />
          <span className="text-sm text-ink-800/80">
            {kindLabel(item.kind)} · version {item.version} · by {item.owner_name}
            {item.grade ? ` · Class ${item.grade}` : ''}{item.subject ? ` · ${item.subject}` : ''} · {item.language}
          </span>
        </div>
        {item.approved_version && item.approved_version !== item.version && (
          <Notice>Students still see approved version {item.approved_version} until you review this change.</Notice>
        )}
        <ErrorNotice error={error} />
      </Card>

      <Card className="space-y-3">
        <h2 className="font-display text-lg font-semibold">Automated checks</h2>
        <ChecksList report={item.checks} />
      </Card>

      <div className={item.source_text ? 'grid gap-4 lg:grid-cols-2' : ''}>
        {item.source_text && (
          <Card className="space-y-2">
            <h2 className="font-display text-lg font-semibold">Source material</h2>
            <p className="max-h-[32rem] overflow-auto whitespace-pre-line text-sm">{item.source_text}</p>
          </Card>
        )}
        <Card className="space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h2 className="font-display text-lg font-semibold">{editing ? 'Edit content' : 'Generated content'}</h2>
            {item.can_edit && !editing && <Button size="sm" variant="secondary" onClick={() => setEditing(item.body)}>Edit</Button>}
          </div>
          {editing ? (
            <div className="space-y-3">
              <FieldEditor value={editing} onChange={setEditing} />
              <p className="text-sm text-ink-800/80">Saving creates a new version and sends it back for review.</p>
              <div className="flex gap-2">
                <Button loading={busy} onClick={() => act(() => reviewApi.edit(id, { body: editing, comment: comment || undefined }))}>Save changes</Button>
                <Button variant="secondary" onClick={() => setEditing(null)}>Cancel</Button>
              </div>
            </div>
          ) : (
            <ContentPreview item={item} />
          )}
        </Card>
      </div>

      {item.can_review && (
        <Card className="space-y-3">
          <h2 className="font-display text-lg font-semibold">Your review</h2>
          <Field label="Comment (needed to reject or request a correction)" htmlFor="rv-comment">
            <textarea id="rv-comment" rows={3} className={inputClass} value={comment} onChange={(e) => setComment(e.target.value)} maxLength={2000} />
          </Field>
          <div className="flex flex-wrap gap-2">
            <Button loading={busy} disabled={!waiting} onClick={() => act(() => reviewApi.review(id, 'approve', comment || undefined))}>✓ Approve</Button>
            <Button variant="secondary" disabled={busy || !comment.trim() || item.status === 'TEACHER_APPROVED'}
              onClick={() => act(() => reviewApi.review(id, 'request_correction', comment))}>Request correction</Button>
            <Button variant="secondary" disabled={busy || !comment.trim() || item.status === 'REJECTED'}
              onClick={() => act(() => reviewApi.review(id, 'reject', comment))}>Reject</Button>
            <Button variant="secondary" disabled={busy || !comment.trim()} onClick={() => act(() => reviewApi.review(id, 'comment', comment))}>Add comment</Button>
          </div>
          <p className="text-sm text-ink-800/80">Approving records your name and the time. Automated checks are not approval: read the content yourself.</p>
        </Card>
      )}

      {item.can_review && (
        <Card className="space-y-3">
          <h2 className="font-display text-lg font-semibold">Assign to a class</h2>
          {!item.can_assign ? (
            <p className="text-sm">Approve this content first. Only approved content can be assigned.</p>
          ) : !classes.length ? (
            <p className="text-sm">You have no classes yet. <Link to="/classes" className="font-semibold underline">Create one</Link>.</p>
          ) : (
            <div className="flex flex-wrap items-end gap-2">
              <Field label="Class" htmlFor="rv-class">
                <Select id="rv-class" value={classId} onChange={setClassId}
                  options={[{ value: '', label: 'Choose a class' }, ...classes.map((c) => ({ value: String(c.id), label: c.name }))]} />
              </Field>
              <Button disabled={!classId || busy} onClick={() => act(() => reviewApi.assign(id, Number(classId)))}>Assign</Button>
            </div>
          )}
          {item.assigned_classes?.length > 0 && (
            <ul className="space-y-1 text-sm">
              {item.assigned_classes.map((c) => (
                <li key={c.id} className="flex items-center gap-2">
                  Assigned to <span className="font-semibold">{c.name}</span>
                  <Button size="sm" variant="secondary" onClick={() => act(() => reviewApi.unassign(id, c.id))}>Remove</Button>
                </li>
              ))}
            </ul>
          )}
        </Card>
      )}

      <Card className="space-y-2">
        <h2 className="font-display text-lg font-semibold">Review history</h2>
        <History id={id} kind={item.kind} version={`${item.version}-${item.status}`} />
      </Card>
    </div>
  )
}

export default function ReviewQueue() {
  const { user, checked } = useAuth()
  const [params, setParams] = useSearchParams()
  const [status, setStatus] = useState('PENDING_TEACHER_REVIEW')
  const [items, setItems] = useState(null)
  const [error, setError] = useState(null)
  const [classes, setClasses] = useState([])
  const selected = params.get('item')

  const load = useCallback(() => {
    reviewApi.list({ scope: 'review', status }).then((r) => setItems(r.items)).catch(setError)
  }, [status])
  useEffect(() => {
    if (user?.role === 'teacher') {
      load()
      api.classes().then((r) => setClasses(r.classes || [])).catch(() => setClasses([]))
    }
  }, [user, load])

  if (!checked) return null
  if (!user || user.role !== 'teacher') {
    return (
      <div className="space-y-4">
        <PageHeader eyebrow="Teacher workspace" title="Review AI-generated content" />
        <Notice kind="warning">Only teachers can review content. <Link to="/account" className="font-semibold underline">Log in with a teacher account</Link>.</Notice>
      </div>
    )
  }
  return (
    <div className="space-y-5">
      <PageHeader eyebrow="Teacher workspace" title="Review AI-generated content">
        Nothing made by AI reaches your students as approved material until you approve it here.
      </PageHeader>
      <Tabs label="Filter by status" tabs={FILTERS} value={status} onChange={(v) => { setStatus(v); setItems(null) }} />
      <ErrorNotice error={error} />
      <div className="grid gap-5 lg:grid-cols-[18rem_1fr]">
        <div>
          {!items ? <p>Loading…</p> : !items.length ? (
            <EmptyState title="Nothing here">Use “Add to review queue” on the lesson, worksheet, quiz or flashcard pages, or wait for students to submit work.</EmptyState>
          ) : (
            <ul className="space-y-2">
              {items.map((it) => (
                <li key={it.id}>
                  <button onClick={() => setParams({ item: String(it.id) })}
                    className={`w-full rounded-xl border p-3 text-left ${String(it.id) === selected ? 'border-ink-700 bg-ink-50' : 'border-line bg-white hover:border-ink-600'}`}>
                    <span className="block font-semibold">{it.title}</span>
                    <span className="block text-xs text-ink-800/75">{kindLabel(it.kind)} · {it.owner_name} · v{it.version}</span>
                    <span className="mt-1 block"><StatusBadge status={it.status} /></span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div>{selected ? <Detail key={selected} id={selected} classes={classes} onChanged={load} /> : (
          <EmptyState title="Choose an item">Select content on the left to preview, check, edit and review it.</EmptyState>
        )}</div>
      </div>
    </div>
  )
}
