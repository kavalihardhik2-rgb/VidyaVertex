import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ContentLanguagePicker, LineChart, Model3DLinks, SceneView, TranslationStatus, fmt, useTranslatedContent, useUiText } from '../components/stem'
import { Card, ErrorNotice, Notice, PageHeader, Spinner, Tabs } from '../components/ui'
import { useApp } from '../context/AppContext'
import { api } from '../services/api'

const TEXT = {
  eyebrow: 'STEM Lab',
  title: 'Simulations',
  intro: 'Move the sliders and watch what changes. Every result is calculated from textbook equations, not measured, and each simulation lists its assumptions.',
  physics: 'Physics',
  chemistry: 'Chemistry',
  biology: 'Biology',
  math: 'Maths',
  thingsToChange: 'things to change',
  all: '← All simulations',
  simulation: 'Simulation',
  assumptions: 'Assumptions:',
  change: 'Change the values',
  think: 'Think about it',
  simulated: 'Simulated values from equations, not real measurements.',
}

function SimList({ sims }) {
  const { settings } = useApp()
  const ui = useUiText(TEXT)
  const titlesSource = useMemo(() => ({ titles: sims.map((s) => s.title) }), [sims])
  const { content: titlesT } = useTranslatedContent(titlesSource, settings.preferredLanguage)
  const [subject, setSubject] = useState('physics')
  const subjects = ['physics', 'chemistry', 'biology', 'math']
  return (
    <div className="space-y-6">
      <PageHeader eyebrow={ui.eyebrow} title={ui.title}>{ui.intro}</PageHeader>
      <Tabs label="Subject" value={subject} onChange={setSubject} tabs={subjects.map((s) => ({ value: s, label: ui[s] }))} />
      <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {sims.filter((s) => s.subject === subject).map((s) => (
          <li key={s.id}>
            <Link to={`/sims/${s.id}`} className="block h-full rounded-2xl border border-line bg-white p-4 hover:border-ink-600">
              <p className="font-display text-lg font-semibold">{titlesT?.titles?.[sims.indexOf(s)] || s.title}</p>
              <p className="text-sm text-ink-800/75">{s.params.length} {ui.thingsToChange}</p>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  )
}

function SimView({ sim }) {
  const { settings } = useApp()
  const ui = useUiText(TEXT)
  const metaSource = useMemo(() => ({
    title: sim.title,
    assumptions: sim.assumptions || '',
    params: sim.params.map((p) => ({ label: p.label })),
    whatif: sim.whatif || [],
  }), [sim])
  const { content: metaT, busy, error: tError, needsProvider, meta } = useTranslatedContent(metaSource, settings.preferredLanguage)
  const shown = metaT || metaSource
  const [params, setParams] = useState(() => Object.fromEntries(sim.params.map((p) => [p.name, p.default])))
  const [out, setOut] = useState(null)
  const [error, setError] = useState(null)
  const reqNo = useRef(0)
  useEffect(() => {
    const n = ++reqNo.current
    const t = setTimeout(() => {
      api.runSim(sim.id, params)
        .then((r) => { if (n === reqNo.current) { setOut(r); setError(null) } })
        .catch((e) => { if (n === reqNo.current) setError(e) })
    }, 200)
    return () => clearTimeout(t)
  }, [sim.id, params])
  // Result labels are fixed per simulation; translate them once, not on every slider move.
  const labelKey = out ? [out.xlabel, out.ylabel, ...out.scalars.map((x) => x.label), ...out.series.map((x) => x.name || '')].join('\u0001') : ''
  const labelSource = useMemo(() => (labelKey ? { labels: labelKey.split('\u0001') } : null), [labelKey])
  const { content: labelsT } = useTranslatedContent(labelSource, settings.preferredLanguage)
  const L = (i, fallback) => labelsT?.labels?.[i] || fallback
  return (
    <div className="space-y-6">
      <p><Link to="/sims" className="font-semibold underline">{ui.all}</Link></p>
      <PageHeader eyebrow={ui.simulation} title={shown.title}>{shown.assumptions && `${ui.assumptions} ${shown.assumptions}`}</PageHeader>
      <TranslationStatus targetLanguage={settings.preferredLanguage} busy={busy} error={tError} needsProvider={needsProvider} meta={meta} />
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="space-y-4">
          <h2 className="font-semibold">{ui.change}</h2>
          {sim.params.map((p, pi) => (
            <div key={p.name}>
              <label htmlFor={`p-${p.name}`} className="flex justify-between text-sm font-semibold">
                <span>{shown.params?.[pi]?.label || p.label}</span>
                <span>{params[p.name]} {p.unit}</span>
              </label>
              {p.options ? (
                <select id={`p-${p.name}`} className="mt-1 w-full rounded-lg border border-line p-2" value={params[p.name]} onChange={(e) => setParams({ ...params, [p.name]: e.target.value })}>
                  {p.options.map((o) => <option key={o}>{o}</option>)}
                </select>
              ) : (
                <input id={`p-${p.name}`} type="range" className="w-full accent-ink-900" min={p.min} max={p.max} step={p.step} value={params[p.name]}
                  onChange={(e) => setParams({ ...params, [p.name]: Number(e.target.value) })} />
              )}
            </div>
          ))}
          {shown.whatif?.length > 0 && (
            <div>
              <p className="text-sm font-semibold">{ui.think}</p>
              <ul className="list-disc pl-5 text-sm">{shown.whatif.map((w, wi) => <li key={wi}>{w}</li>)}</ul>
            </div>
          )}
        </Card>
        <Card className="space-y-4 lg:col-span-2">
          <ErrorNotice error={error} />
          {!out ? (
            <Spinner label="Calculating" />
          ) : (
            <>
              {out.series.length > 0 && (
                <LineChart
                  series={out.series.map((x, si) => ({ ...x, name: L(2 + out.scalars.length + si, x.name) }))}
                  xlabel={L(0, out.xlabel)}
                  ylabel={L(1, out.ylabel)}
                />
              )}
              <SceneView scene={out.scene} />
              <dl className="grid gap-2 sm:grid-cols-2">
                {out.scalars.map((s, si) => (
                  <div key={s.label} className="rounded-xl bg-ink-50 p-3">
                    <dt className="text-xs text-ink-800/75">{L(2 + si, s.label)}</dt>
                    <dd className="text-lg font-semibold">{fmt(s.value)} {s.unit}</dd>
                  </div>
                ))}
              </dl>
              {out.notes && <Notice kind="info">{out.notes}</Notice>}
              <p className="text-xs text-ink-800/75">{ui.simulated}</p>
            </>
          )}
        </Card>
      </div>
      <Model3DLinks query={sim.title} />
    </div>
  )
}

export default function Simulations() {
  const { simId } = useParams()
  const [sims, setSims] = useState(null)
  const [error, setError] = useState(null)
  useEffect(() => {
    api.sims().then((r) => setSims(r.sims)).catch(setError)
  }, [])
  const sim = sims?.find((s) => s.id === simId)
  return (
    <div className="space-y-5">
      <Card><ContentLanguagePicker /></Card>
      {error ? <ErrorNotice error={error} />
        : !sims ? <Spinner label="Loading simulations" />
          : !simId ? <SimList sims={sims} />
            : sim ? <SimView key={sim.id} sim={sim} /> : <ErrorNotice error="That simulation does not exist." />}
    </div>
  )
}
