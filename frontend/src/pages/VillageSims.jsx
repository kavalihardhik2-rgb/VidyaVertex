// Vidya Vertex 3.0 module 5: Science Around My Village. Five interactive simulations whose numbers all come from the
// server's fixed formulas. Changing the language translates only the text; numbers and formulas stay the same.
import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useParams, useNavigate } from 'react-router-dom'
import { SpeakButton } from '../components/common'
import { ContentLanguagePicker, LineChart, fmt } from '../components/stem'
import { Button, Card, ErrorNotice, Notice, PageHeader, Spinner } from '../components/ui'
import { useApp } from '../context/AppContext'
import { XP_PER_CORRECT, awardLocal, notifyRewards } from '../services/rewards'
import { simulationsApi } from '../services/simulationsApi'

const fill = (template, values) => template.replace(/\{([a-z_0-9]+)\}/g, (_, k) => (values?.[k] ?? `{${k}}`))

// ------------------------------------------------------------------ translated text (server-cached per language)
function useSimText(sim) {
  const { settings, translationReady } = useApp()
  const lang = settings.preferredLanguage
  const [state, setState] = useState({ text: null, meta: null, busy: false, error: null })
  useEffect(() => {
    let active = true
    setState({ text: null, meta: null, busy: false, error: null })
    if (!sim || lang === 'en' || !translationReady) return () => { active = false }
    setState((s) => ({ ...s, busy: true }))
    simulationsApi.translate(sim.id, { language: lang, grade: settings.grade || 8, allow_untested: !!settings.allowUntested })
      .then((r) => active && setState({ text: r.text, meta: r.meta, busy: false, error: null }))
      .catch((error) => active && setState({ text: null, meta: null, busy: false, error }))
    return () => { active = false }
  }, [sim, lang, translationReady, settings.grade, settings.allowUntested])
  return { ...state, text: state.text || sim?.text, lang, needsProvider: lang !== 'en' && !translationReady }
}

// ------------------------------------------------------------------ scenes (simple SVG drawings driven by the results)
function BicycleScene({ out, params }) {
  const [t, setT] = useState(0)
  const brake = out.series.brake
  const dist = brake[brake.length - 1]?.x || 0
  const duration = brake[brake.length - 1]?.t || 0
  useEffect(() => {
    setT(0)
    if (!duration) return undefined
    let raf
    const start = performance.now()
    const tick = (now) => {
      const s = ((now - start) / 1000) % (duration + 1.2)
      setT(Math.min(s, duration))
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [out, duration])
  const pos = brake.find((p) => p.t >= t) || brake[brake.length - 1]
  const scale = 360 / Math.max(dist, 8)
  const ground = { dry_tar: '#3f3f46', wet_tar: '#1e3a5f', gravel: '#a8a29e', mud: '#7c4a1e' }[params.surface]
  const x = 60 + (pos?.x || 0) * scale
  return (
    <svg viewBox="0 0 480 170" className="w-full rounded-xl bg-sky-50" role="img" aria-label="Bicycle braking on the road">
      <g transform={`rotate(${-params.slope * 1.5} 240 130)`}>
        <rect x="-40" y="130" width="560" height="40" fill={ground} />
        <line x1="60" x2="60" y1="100" y2="130" stroke="#0f766e" strokeWidth="2" strokeDasharray="3 3" />
        <text x="62" y="96" fontSize="10" fill="#0f766e">brakes on</text>
        {out.state.stops && <line x1={60 + dist * scale} x2={60 + dist * scale} y1="100" y2="130" stroke="#b42318" strokeWidth="2" />}
        <g transform={`translate(${x} 0)`}>
          <circle cx="-18" cy="116" r="14" fill="none" stroke="#1f1d4d" strokeWidth="3" />
          <circle cx="18" cy="116" r="14" fill="none" stroke="#1f1d4d" strokeWidth="3" />
          <path d="M-18 116 L-4 96 L14 96 L18 116 M-4 96 L2 116 L-18 116 M14 96 L10 88" fill="none" stroke="#965500" strokeWidth="3" />
          <circle cx="-2" cy="78" r="6" fill="#1f1d4d" />
          <path d="M-2 84 L-4 96 M-2 86 L10 90" stroke="#1f1d4d" strokeWidth="3" />
          {out.state.skid && pos?.v > 0 && <text x="-30" y="150" fontSize="12" fill="#fde68a">skid!</text>}
        </g>
      </g>
      <text x="10" y="18" fontSize="13" fill="#1b1a33">{fmt(pos?.v ?? 0)} km/h · {fmt(pos?.x ?? 0)} m</text>
    </svg>
  )
}

function PumpScene({ out, params }) {
  const fillShare = Math.max(0, Math.min(1, out.state.fill))
  const depth = params.water_depth
  const wellTop = 40
  const waterY = wellTop + 10 + depth * 7
  return (
    <svg viewBox="0 0 480 170" className="w-full rounded-xl bg-amber-50" role="img" aria-label="Hand pump lifting water from a well">
      <rect x="0" y="40" width="480" height="130" fill="#d6b98c" />
      <rect x="200" y={wellTop} width="40" height="125" fill="#f5f0e6" stroke="#7c5a2e" />
      <rect x="201" y={waterY} width="38" height={165 - waterY} fill="#60a5fa" />
      <rect x="201" y={waterY - (waterY - wellTop) * fillShare} width="38" height={(waterY - wellTop) * fillShare} fill="#93c5fd" opacity="0.8" />
      <rect x="208" y="10" width="24" height="32" fill="#475569" />
      <line x1="232" y1="16" x2="290" y2={8 + (1 - Math.min(params.pump_force / 400, 1)) * 18} stroke="#1f1d4d" strokeWidth="5" strokeLinecap="round" />
      <path d="M208 24 L180 24 L180 32" stroke="#475569" strokeWidth="6" fill="none" />
      {out.state.lifts && <path d="M180 34 q-2 10 0 30" stroke="#3b82f6" strokeWidth="4" fill="none" className="animate-pulse" />}
      <text x="250" y={waterY + 4} fontSize="11" fill="#1b1a33">water {fmt(depth)} m down</text>
      <text x="10" y="20" fontSize="13" fill="#1b1a33">{out.state.lifts ? 'Water flows' : out.state.beyond_suction ? 'Too deep for suction' : 'Not enough pressure'}</text>
    </svg>
  )
}

function SolarScene({ out, params }) {
  const tilt = params.angle
  const glow = Math.max(0.1, out.state.share)
  return (
    <svg viewBox="0 0 480 170" className="w-full rounded-xl bg-sky-100" role="img" aria-label="Solar panel facing the sun">
      <circle cx="60" cy="40" r="24" fill="#facc15" opacity={0.3 + 0.7 * (params.light / 1000)} />
      {[0, 1, 2, 3].map((i) => (
        <line key={i} x1="80" y1={45 + i * 6} x2="250" y2={95 + i * 8} stroke="#facc15" strokeWidth="2" opacity={params.light / 1000} />
      ))}
      <rect x="0" y="150" width="480" height="20" fill="#65a30d" />
      <g transform={`rotate(${tilt} 280 110)`}>
        <rect x="230" y="104" width="110" height="12" fill="#1e3a8a" stroke="#0f172a" />
        <rect x={230 + 110 * (1 - params.shade / 100)} y="104" width={110 * (params.shade / 100)} height="12" fill="#0f172a" opacity="0.6" />
      </g>
      <line x1="280" y1="116" x2="280" y2="150" stroke="#475569" strokeWidth="4" />
      <path d="M290 140 L380 140 L380 120" stroke="#1f1d4d" strokeWidth="2" fill="none" />
      <circle cx="380" cy="110" r="10" fill="#fde047" opacity={glow} stroke="#965500" />
      <text x="300" y="30" fontSize="13" fill="#1b1a33">{out.results.find((r) => r.id === 'electric_power')?.value} W</text>
    </svg>
  )
}

function CookerScene({ out, params }) {
  const tb = out.state.boiling_point
  return (
    <svg viewBox="0 0 480 170" className="w-full rounded-xl bg-orange-50" role="img" aria-label="Pressure cooker on a stove">
      <rect x="150" y="60" width="140" height="80" rx="12" fill="#a1a1aa" stroke="#3f3f46" />
      <rect x="140" y="52" width="160" height="12" rx="4" fill="#71717a" />
      <rect x="214" y="36" width="12" height="16" fill="#3f3f46" />
      {out.state.boiling && [0, 1, 2].map((i) => (
        <path key={i} d={`M${214 + i * 6} 30 q-6 -10 0 -20`} stroke="#cbd5e1" strokeWidth="3" fill="none" className="animate-pulse" />
      ))}
      {[0, 1, 2, 3, 4].map((i) => (
        <path key={i} d={`M${170 + i * 25} 160 q5 -${6 + params.heat / 250} 0 -${10 + params.heat / 200}`} stroke="#f97316" strokeWidth="4" fill="none" />
      ))}
      <rect x="140" y="140" width="160" height="6" fill="#1f2937" />
      <text x="320" y="80" fontSize="13" fill="#1b1a33">boils at {fmt(tb)} °C</text>
      <text x="320" y="100" fontSize="12" fill="#55536b">{fmt(101.3 + params.pressure)} kPa inside</text>
    </svg>
  )
}

function IrrigationScene({ out, params }) {
  const tankH = Math.min(1, params.water_level / 5)
  const drop = Math.min(60, 20 * Math.sin((params.pipe_angle * Math.PI) / 180) * 4)
  const method = params.method
  return (
    <svg viewBox="0 0 480 170" className="w-full rounded-xl bg-lime-50" role="img" aria-label="Water flowing from a raised tank to a field">
      <rect x="30" y="20" width="70" height="80" fill="#e5e7eb" stroke="#475569" />
      <rect x="31" y={20 + 80 * (1 - tankH)} width="68" height={80 * tankH} fill="#60a5fa" />
      <line x1="40" x2="40" y1="100" y2="150" stroke="#475569" strokeWidth="4" />
      <line x1="90" x2="90" y1="100" y2="150" stroke="#475569" strokeWidth="4" />
      <path d={`M100 92 L300 ${92 + drop}`} stroke="#475569" strokeWidth={2 + params.opening / 10} />
      <path d={`M100 92 L300 ${92 + drop}`} stroke="#93c5fd" strokeWidth={params.opening / 12} strokeDasharray="6 8" className="animate-pulse" />
      <rect x="290" y="150" width="190" height="20" fill="#854d0e" />
      {[0, 1, 2, 3, 4, 5].map((i) => (
        <g key={i}>
          <path d={`M${310 + i * 28} 150 l0 -18 m0 6 l-6 -6 m6 2 l6 -6`} stroke="#15803d" strokeWidth="2" fill="none" />
          {method === 'drip' && <circle cx={310 + i * 28} cy="148" r="2.5" fill="#3b82f6" />}
        </g>
      ))}
      {method === 'flood' && <rect x="290" y="144" width="190" height="6" fill="#3b82f6" opacity="0.5" />}
      {method === 'furrow' && [0, 1, 2, 3, 4].map((i) => <rect key={i} x={318 + i * 28} y="146" width="10" height="4" fill="#3b82f6" />)}
      <text x="120" y="30" fontSize="13" fill="#1b1a33">{out.results.find((r) => r.id === 'flow')?.value} L/min</text>
    </svg>
  )
}

const SCENES = { bicycle: BicycleScene, water_pump: PumpScene, solar_panel: SolarScene, pressure_cooker: CookerScene, irrigation: IrrigationScene }

function Charts({ simId, out }) {
  const s = out.series
  if (simId === 'bicycle') {
    return (
      <div className="grid gap-4 md:grid-cols-2">
        <LineChart height={200} xlabel="time (s)" ylabel="speed (km/h)" series={[{ name: 'pedalling from rest', x: s.pedal.map((p) => p.t), y: s.pedal.map((p) => p.v) }]} />
        <LineChart height={200} xlabel="distance (m)" ylabel="speed (km/h)" series={[{ name: 'braking', x: s.brake.map((p) => p.x), y: s.brake.map((p) => p.v) }]} />
      </div>
    )
  }
  if (simId === 'solar_panel') return <LineChart height={200} xlabel="angle away from the sun (°)" ylabel="power (W)" series={[{ name: 'power', x: s.map((p) => p.angle), y: s.map((p) => p.power) }]} />
  if (simId === 'pressure_cooker') return <LineChart height={200} xlabel="time (min)" ylabel="water temperature (°C)" series={[{ name: 'temperature', x: s.map((p) => p.t), y: s.map((p) => p.temp) }]} />
  if (simId === 'irrigation') return <LineChart height={200} xlabel="time (min)" ylabel="flow (L/min)" series={[{ name: 'flow', x: s.map((p) => p.t), y: s.map((p) => p.flow) }]} />
  return null
}

// ------------------------------------------------------------------ controls, results, knowledge check
function Control({ c, label, options, value, onChange }) {
  const id = `ctl-${c.id}`
  if (c.options) {
    return (
      <fieldset>
        <legend className="mb-1 text-sm font-semibold">{label}</legend>
        <div className="flex flex-wrap gap-2">
          {c.options.map((o) => (
            <button key={o} type="button" aria-pressed={value === o} onClick={() => onChange(o)}
              className={`min-h-9 rounded-xl border px-3 text-sm ${value === o ? 'border-ink-900 bg-ink-900 text-white' : 'border-line bg-white'}`}>
              {options?.[o] || o}
            </button>
          ))}
        </div>
      </fieldset>
    )
  }
  return (
    <div>
      <label htmlFor={id} className="flex justify-between text-sm font-semibold">
        <span>{label}</span><span className="tabular-nums">{fmt(value)} {c.unit}</span>
      </label>
      <input id={id} type="range" className="w-full accent-marigold-600" min={c.min} max={c.max} step={c.step} value={value}
        onChange={(e) => onChange(Number(e.target.value))} />
    </div>
  )
}

function KnowledgeCheck({ sim, text }) {
  const [picks, setPicks] = useState(() => sim.text.questions.map(() => null))
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const qs = text.questions || sim.text.questions
  const submit = () => {
    setError(null)
    simulationsApi.check(sim.id, picks).then((r) => {
      setResult(r)
      awardLocal({ kind: 'village_sim', topic: sim.id, score: r.score, total: r.total })
      notifyRewards()
    }).catch(setError)
  }
  return (
    <Card className="space-y-3">
      <h2 className="font-semibold">Knowledge check</h2>
      {qs.map((q, qi) => (
        <fieldset key={qi} disabled={!!result}>
          <legend className="font-semibold">{qi + 1}. {q.q}</legend>
          {q.options.map((o, oi) => (
            <label key={oi} className="flex min-h-9 items-center gap-2">
              <input type="radio" name={`q-${sim.id}-${qi}`} checked={picks[qi] === oi}
                onChange={() => setPicks((p) => p.map((x, i) => (i === qi ? oi : x)))} /> {o}
            </label>
          ))}
          {result && (
            <Notice kind={result.results[qi].correct ? 'success' : 'warning'}>
              {result.results[qi].correct ? 'Correct. ' : `Answer: ${q.options[result.results[qi].answer]}. `}{result.results[qi].why}
            </Notice>
          )}
        </fieldset>
      ))}
      <ErrorNotice error={error} />
      {!result ? (
        <Button size="sm" disabled={picks.some((p) => p == null)} onClick={submit}>Check answers</Button>
      ) : (
        <div className="flex items-center gap-3">
          <p className="font-semibold">{result.score} / {result.total} · +{result.score * XP_PER_CORRECT} XP</p>
          <Button size="sm" variant="secondary" onClick={() => { setResult(null); setPicks(qs.map(() => null)) }}>Try again</Button>
        </div>
      )}
    </Card>
  )
}

function SimulationView({ simId }) {
  const { getLang } = useApp()
  const [sim, setSim] = useState(null)
  const [params, setParams] = useState(null)
  const [out, setOut] = useState(null)
  const [error, setError] = useState(null)
  const timer = useRef()
  useEffect(() => {
    setSim(null); setOut(null); setError(null)
    simulationsApi.get(simId).then((d) => {
      setSim(d)
      setParams(d.initial.params)
      setOut(d.initial)
    }).catch(setError)
  }, [simId])
  const update = (id, value) => {
    const next = { ...params, [id]: value }
    setParams(next)
    clearTimeout(timer.current)
    timer.current = setTimeout(() => {
      simulationsApi.run(simId, next).then((r) => { setOut(r); setError(null) }).catch(setError)
    }, 150)
  }
  useEffect(() => () => clearTimeout(timer.current), [])
  const tr = useSimText(sim)
  const text = tr.text
  const bcp47 = getLang(tr.lang)?.bcp47
  const observations = useMemo(() => (out && text ? out.observations.map((o) => fill(text.observations[o.key] || sim.text.observations[o.key], o.values)) : []), [out, text, sim])
  if (error && !sim) return <ErrorNotice error={error} />
  if (!sim || !out || !params) return <Spinner label="Loading simulation" />
  const Scene = SCENES[simId]
  const narration = [text.title, ...observations].join('. ')
  return (
    <div className="space-y-4">
      <Card className="space-y-2">
        <p className="text-sm text-ink-800/75">{sim.icon} {sim.subject} · Classes {sim.classes.join(', ')}</p>
        <h2 className="text-xl font-semibold" lang={bcp47}>{text.title}</h2>
        <p lang={bcp47}>{text.intro}</p>
        <div className="flex flex-wrap gap-2">
          {text.concepts.map((c) => <span key={c} className="rounded-full bg-marigold-50 px-2 py-0.5 text-xs font-semibold">{c}</span>)}
        </div>
        {tr.busy && <Notice kind="info">Translating the simulation text…</Notice>}
        {tr.needsProvider && <Notice kind="warning">Translation needs the AI service; showing English. Numbers are the same in every language.</Notice>}
        <ErrorNotice error={tr.error} />
        {tr.meta?.warnings?.map((w, i) => <Notice key={i} kind="warning">{w}</Notice>)}
      </Card>
      <div className="grid gap-4 lg:grid-cols-5">
        <Card className="space-y-4 lg:col-span-2">
          <h3 className="font-semibold">Controls</h3>
          {sim.controls.map((c) => (
            <Control key={c.id} c={c} label={text.controls[c.id]} options={text.options} value={params[c.id]} onChange={(v) => update(c.id, v)} />
          ))}
          <Button size="sm" variant="secondary" onClick={() => { setParams(sim.initial.params); setOut(sim.initial) }}>Reset</Button>
        </Card>
        <div className="space-y-4 lg:col-span-3">
          <Scene out={out} params={params} />
          <ErrorNotice error={error} />
          <Card>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="font-semibold">What happens</h3>
              <SpeakButton text={narration} language={tr.lang} />
            </div>
            <ul className="mt-2 list-disc space-y-1 pl-5" lang={bcp47} aria-live="polite">
              {observations.map((o, i) => <li key={i}>{o}</li>)}
            </ul>
          </Card>
          <Card>
            <h3 className="mb-2 font-semibold">Results</h3>
            <dl className="grid gap-2 sm:grid-cols-2">
              {out.results.map((r) => (
                <div key={r.id} className="rounded-xl border border-line p-2">
                  <dt className="text-xs text-ink-800/75" lang={bcp47}>{text.results[r.id]}</dt>
                  <dd className="text-lg font-semibold tabular-nums">{r.value == null ? '–' : `${fmt(r.value)} ${r.unit}`}</dd>
                </div>
              ))}
            </dl>
          </Card>
        </div>
      </div>
      <Card><Charts simId={simId} out={out} /></Card>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <h3 className="mb-2 font-semibold">Formulas used</h3>
          <ul className="space-y-2">
            {out.formulas.map((f) => (
              <li key={f.id}>
                <p className="text-sm font-semibold" lang={bcp47}>{text.formulas[f.id]}</p>
                <p className="font-mono text-sm">{f.formula}</p>
                <p className="font-mono text-xs text-ink-800/75">{f.substituted}</p>
              </li>
            ))}
          </ul>
        </Card>
        <Card>
          <h3 className="mb-2 font-semibold">Assumptions</h3>
          <ul className="list-disc space-y-1 pl-5 text-sm" lang={bcp47}>
            {text.assumptions.map((a, i) => <li key={i}>{a}</li>)}
          </ul>
          <p className="mt-3 text-xs text-ink-800/75">{sim.note}</p>
        </Card>
      </div>
      <KnowledgeCheck key={`${simId}-${tr.lang}`} sim={sim} text={text} />
    </div>
  )
}

export default function VillageSims() {
  const { simId } = useParams()
  const navigate = useNavigate()
  const [list, setList] = useState(null)
  const [error, setError] = useState(null)
  useEffect(() => { simulationsApi.list().then((r) => setList(r.simulations)).catch(setError) }, [])
  const active = simId || list?.[0]?.id
  return (
    <div className="space-y-6">
      <PageHeader eyebrow="STEM Lab" title="Science Around My Village">
        Interactive simulations of things you see every day. Move the controls and watch the numbers change. Every number
        comes from a formula shown below it. <Link className="underline" to="/village">Read the village topics</Link>.
      </PageHeader>
      <Card><ContentLanguagePicker /></Card>
      <ErrorNotice error={error} />
      {!list ? <Spinner label="Loading simulations" /> : (
        <>
          <div role="tablist" aria-label="Simulations" className="flex flex-wrap gap-2">
            {list.map((s) => (
              <button key={s.id} role="tab" aria-selected={s.id === active} onClick={() => navigate(`/village-sims/${s.id}`)}
                className={`min-h-10 rounded-xl border px-3 py-2 text-sm font-semibold ${s.id === active ? 'border-ink-900 bg-ink-900 text-white' : 'border-line bg-white'}`}>
                {s.icon} {s.title.split(':')[0]}
              </button>
            ))}
          </div>
          {active && <SimulationView key={active} simId={active} />}
        </>
      )}
    </div>
  )
}
