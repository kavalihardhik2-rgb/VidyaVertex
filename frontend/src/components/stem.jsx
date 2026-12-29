import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { useApp } from '../context/AppContext'
import { useAuth } from '../context/AuthContext'
import { api } from '../services/api'
import { LanguageSelect } from './language'
import { SpeakButton } from './common'
import { Button, Card, ErrorNotice, Notice, Select, inputClass } from './ui'
import { REWARDS_EVENT, XP_PER_CORRECT, awardLocal, localProfile, notifyRewards, starsFor } from '../services/rewards'

const fmt = (v) => (v == null ? '–' : Math.abs(v) >= 1e5 || (Math.abs(v) < 1e-3 && v !== 0) ? v.toExponential(3) : Number(v.toFixed(3)).toString())
export { fmt }

/** Small dependency-free SVG line chart. Gaps (null) break the line. */
export function LineChart({ series, xlabel, ylabel, height = 260 }) {
  const W = 560
  const H = height
  const pad = { l: 56, r: 12, t: 12, b: 40 }
  const pts = series.flatMap((s) => s.x.map((x, i) => [x, s.y[i]])).filter(([x, y]) => x != null && y != null)
  if (!pts.length) return <p className="text-sm text-ink-800/75">No values to plot for these settings.</p>
  let [x0, x1] = [Math.min(...pts.map((p) => p[0])), Math.max(...pts.map((p) => p[0]))]
  let [y0, y1] = [Math.min(...pts.map((p) => p[1])), Math.max(...pts.map((p) => p[1]))]
  if (x0 === x1) x1 = x0 + 1
  if (y0 === y1) { y0 -= 1; y1 += 1 }
  if (y0 > 0 && y0 < (y1 - y0) * 0.5) y0 = 0
  const sx = (x) => pad.l + ((x - x0) / (x1 - x0)) * (W - pad.l - pad.r)
  const sy = (y) => H - pad.b - ((y - y0) / (y1 - y0)) * (H - pad.t - pad.b)
  const colours = ['#1f1d4d', '#965500', '#0f766e', '#b42318']
  const ticks = (a, b) => Array.from({ length: 5 }, (_, i) => a + ((b - a) * i) / 4)
  return (
    <figure>
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={`Graph of ${ylabel} against ${xlabel}`}>
        {ticks(y0, y1).map((t, i) => (
          <g key={`y${i}`}>
            <line x1={pad.l} x2={W - pad.r} y1={sy(t)} y2={sy(t)} stroke="#e7e5f0" />
            <text x={pad.l - 6} y={sy(t) + 4} fontSize="11" textAnchor="end" fill="#55536b">{fmt(t)}</text>
          </g>
        ))}
        {ticks(x0, x1).map((t, i) => (
          <text key={`x${i}`} x={sx(t)} y={H - pad.b + 16} fontSize="11" textAnchor="middle" fill="#55536b">{fmt(t)}</text>
        ))}
        <line x1={pad.l} x2={pad.l} y1={pad.t} y2={H - pad.b} stroke="#55536b" />
        <line x1={pad.l} x2={W - pad.r} y1={H - pad.b} y2={H - pad.b} stroke="#55536b" />
        {series.map((s, si) => {
          let d = ''
          let pen = false
          s.x.forEach((x, i) => {
            const y = s.y[i]
            if (x == null || y == null) { pen = false; return }
            d += `${pen ? 'L' : 'M'}${sx(x).toFixed(1)},${sy(y).toFixed(1)} `
            pen = true
          })
          return <path key={si} d={d} fill="none" stroke={colours[si % colours.length]} strokeWidth="2.5" />
        })}
        <text x={(pad.l + W - pad.r) / 2} y={H - 6} fontSize="12" textAnchor="middle" fill="#1b1a33">{xlabel}</text>
        <text x={14} y={(pad.t + H - pad.b) / 2} fontSize="12" textAnchor="middle" fill="#1b1a33" transform={`rotate(-90 14 ${(pad.t + H - pad.b) / 2})`}>{ylabel}</text>
      </svg>
      {series.length > 1 && (
        <figcaption className="flex flex-wrap gap-3 text-xs">
          {series.map((s, i) => (
            <span key={i} className="inline-flex items-center gap-1"><span className="inline-block h-1 w-4" style={{ background: colours[i % colours.length] }} />{s.name}</span>
          ))}
        </figcaption>
      )}
    </figure>
  )
}

/** Extra drawing some simulations return: light rays at a boundary, or a bar chart. */
export function SceneView({ scene }) {
  if (!scene) return null
  if (scene.kind === 'bars') {
    const max = Math.max(...scene.bars.map((b) => b[1]), 1e-9)
    return (
      <div>
        <p className="mb-1 text-sm font-semibold">{scene.title}</p>
        <div className="space-y-1">
          {scene.bars.map(([label, v]) => (
            <div key={label} className="flex items-center gap-2 text-sm">
              <span className="w-8">{label}</span>
              <span className="h-4 rounded bg-ink-800" style={{ width: `${Math.max(2, (v / max) * 70)}%` }} />
              <span>{fmt(v)}</span>
            </div>
          ))}
        </div>
      </div>
    )
  }
  if (scene.kind === 'rays') {
    const S = 120
    const p = ([x, y]) => `${(x + 1) * S},${(1 - y) * S}`
    const col = { incident: '#965500', refracted: '#0f766e', 'totally reflected': '#b42318', 'weak reflection': '#965500' }
    return (
      <svg viewBox={`0 0 ${2 * S} ${2 * S}`} className="mx-auto w-60" role="img" aria-label="Light ray diagram">
        <rect x="0" y={S} width={2 * S} height={S} fill="#dbeafe" />
        <line x1={S} x2={S} y1="0" y2={2 * S} stroke="#55536b" strokeDasharray="4 4" />
        {scene.rays.map((r, i) => (
          <polyline key={i} points={r.points.map(p).join(' ')} fill="none" stroke={col[r.name] || '#1f1d4d'} strokeWidth={r.faint ? 1 : 3} strokeDasharray={r.faint ? '3 3' : undefined} />
        ))}
        <text x="6" y="16" fontSize="12">n₁ = {scene.n1}</text>
        <text x="6" y={2 * S - 8} fontSize="12">n₂ = {scene.n2}</text>
      </svg>
    )
  }
  return null
}

// One-tap languages shown above the full list, so English is always one click away.
const QUICK_LANGUAGES = ['en', 'hi', 'kn', 'te']

export function ContentLanguagePicker() {
  const { settings, updateSettings, getLang, translationReady } = useApp()
  const current = settings.preferredLanguage
  const pick = (preferredLanguage) => updateSettings({ preferredLanguage })
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Quick language choice">
        <span className="text-sm font-semibold">Learning content language</span>
        {QUICK_LANGUAGES.map((code) => {
          const lang = getLang(code)
          const label = code === 'en' ? 'English' : lang?.native_name || code
          return (
            <button
              key={code}
              type="button"
              aria-pressed={current === code}
              onClick={() => pick(code)}
              className={`min-h-10 rounded-xl border px-3 py-1.5 text-sm font-semibold ${current === code ? 'border-ink-900 bg-ink-900 text-white' : 'border-line bg-white hover:bg-ink-50'}`}
            >
              {label}
            </button>
          )
        })}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <label htmlFor="stem-content-language" className="text-sm text-ink-800/80">More languages</label>
        <div className="min-w-56">
          <LanguageSelect id="stem-content-language" value={current} onChange={pick} capability="text_translation" />
        </div>
        {current !== 'en' && (
          <button type="button" className="text-sm font-semibold underline" onClick={() => pick('en')}>Back to English</button>
        )}
      </div>
      {current !== 'en' && !translationReady && (
        <p className="text-xs text-brick-700">Translation needs the AI provider. Content is shown in English until it is available.</p>
      )}
    </div>
  )
}

// Translations are cached per language and content, in memory and on the device, so switching back
// and forth or revisiting a topic does not call the AI again.
const memoryCache = new Map()
const CACHE_PREFIX = 'vidya.stemT.'
function hashKey(text) {
  let h = 5381
  for (let i = 0; i < text.length; i += 1) h = ((h << 5) + h + text.charCodeAt(i)) | 0
  return (h >>> 0).toString(36) + text.length.toString(36)
}
function cacheGet(key) {
  if (memoryCache.has(key)) return memoryCache.get(key)
  try {
    const v = JSON.parse(localStorage.getItem(CACHE_PREFIX + key) || 'null')
    if (v) memoryCache.set(key, v)
    return v
  } catch {
    return null
  }
}
function cacheSet(key, value) {
  memoryCache.set(key, value)
  try {
    localStorage.setItem(CACHE_PREFIX + key, JSON.stringify(value))
  } catch {
    /* storage full: memory cache still works */
  }
}

/** Translate structured STEM text while preserving ids, answer indexes, and numeric values. */
export function useTranslatedContent(content, targetLanguage) {
  const { settings, translationReady } = useApp()
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    let active = true
    setResult(null)
    setError(null)
    if (!content || targetLanguage === 'en' || !translationReady) {
      setBusy(false)
      return () => { active = false }
    }
    const key = `${targetLanguage}.${settings.grade}.${hashKey(JSON.stringify(content))}`
    const cached = cacheGet(key)
    if (cached) {
      setResult(cached)
      setBusy(false)
      return () => { active = false }
    }

    setBusy(true)
    api.translateStructured({
      data: content,
      target_language: targetLanguage,
      grade: settings.grade,
      allow_untested: settings.allowUntested,
    })
      .then((response) => {
        cacheSet(key, response)
        if (active) setResult(response)
      })
      .catch((reason) => { if (active) setError(reason) })
      .finally(() => { if (active) setBusy(false) })

    return () => { active = false }
  }, [content, targetLanguage, settings.grade, settings.allowUntested, translationReady])

  return { content: result?.content || null, meta: result?.meta || null, error, busy,
    needsProvider: !!content && targetLanguage !== 'en' && !translationReady }
}

/**
 * Fixed page text (headings, buttons) in the learning language. Pass a stable object of English strings;
 * returns the same keys, translated when a provider is available, otherwise the English originals.
 */
export function useUiText(strings) {
  const { settings } = useApp()
  const { content } = useTranslatedContent(strings, settings.preferredLanguage)
  return useMemo(() => {
    if (!content) return strings
    const out = { ...strings }
    for (const k of Object.keys(strings)) if (typeof content[k] === 'string' && content[k].trim()) out[k] = content[k]
    return out
  }, [strings, content])
}

export function TranslationStatus({ targetLanguage, busy, error, needsProvider, meta }) {
  return (
    <>
      {busy && <Notice kind="info">Translating learning content…</Notice>}
      {needsProvider && <Notice kind="warning">Choose English or configure an AI provider to translate this content.</Notice>}
      <ErrorNotice error={error} />
      {meta?.warnings?.map((warning, index) => <Notice key={index} kind="warning">{warning}</Notice>)}
      {targetLanguage !== 'en' && meta && (
        <p className="text-xs text-ink-800/75">Translated by AI ({meta.provider} · {meta.model}); not yet reviewed by a fluent speaker.</p>
      )}
    </>
  )
}

/** Practice questions are displayed translated, but the original question remains the grading input. */
export function useTranslatedQuestions(questions, targetLanguage) {
  const payload = useMemo(() => questions && ({
    questions: questions.map((question) => ({
      q: question.q,
      options: question.options || [],
      answer: question.answer,
      explain: question.explain || '',
    })),
  }), [questions])
  return useTranslatedContent(payload, targetLanguage)
}

/** Practice questions from the built-in bank, graded by the server. */
const PRACTICE_TEXT = {
  check: 'Check',
  correct: 'Correct',
  notQuite: 'Not quite. Answer:',
  score: 'Score',
  newQuestions: 'New questions',
  loading: 'Loading questions…',
  none: 'No practice questions for this topic yet.',
  yourAnswer: 'Your answer',
  perfect: 'Perfect round!',
  good: 'Great work!',
  keepGoing: 'Keep practising, you are getting there.',
  streak: 'in a row',
}

export function Practice({ topic, subject, title, kind = 'stem_practice' }) {
  const { record, user } = useAuth()
  const { settings } = useApp()
  const ui = useUiText(PRACTICE_TEXT)
  const [qs, setQs] = useState(null)
  const [answers, setAnswers] = useState({})
  const [results, setResults] = useState({})
  const [error, setError] = useState(null)
  const [round, setRound] = useState(0)
  const { content: translated, busy: translating, error: translationError, needsProvider } =
    useTranslatedQuestions(qs, settings.preferredLanguage)
  useEffect(() => {
    setQs(null)
    setAnswers({})
    setResults({})
    api.stemQuestions({ ...(topic ? { topic } : {}), ...(subject ? { subject } : {}), n: 5, seed: Date.now() % 1e9 })
      .then((r) => setQs(r.questions))
      .catch(setError)
  }, [topic, subject, round])
  const displayQuestions = qs?.map((question, index) => ({
    ...question,
    ...(translated?.questions?.[index] || {}),
    unit: question.unit,
  }))
  const done = qs && qs.length > 0 && qs.every((q) => results[q.id])
  const correctCount = qs ? qs.filter((q) => results[q.id]?.correct).length : 0
  // Current streak of correct answers, in the order they were checked.
  const streak = useMemo(() => {
    let n = 0
    for (const r of Object.values(results).reverse()) { if (!r.correct) break; n += 1 }
    return n
  }, [results])
  useEffect(() => {
    if (!done) return
    const roundTopic = title || topic || subject
    awardLocal({ kind, topic: roundTopic, score: correctCount, total: qs.length })
    if (user) Promise.resolve(record(kind, roundTopic, correctCount, qs.length)).finally(notifyRewards)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [done])
  if (error) return <ErrorNotice error={error} />
  if (!qs) return <p className="text-sm text-ink-800/75">{ui.loading}</p>
  if (!qs.length) return <p className="text-sm text-ink-800/75">{ui.none}</p>
  const stars = done ? starsFor(correctCount, qs.length) : 0
  return (
    <div className="space-y-2">
      <TranslationStatus targetLanguage={settings.preferredLanguage} busy={translating} error={translationError} needsProvider={needsProvider} />
      <div className="flex flex-wrap items-center gap-3 rounded-xl bg-marigold-50 px-3 py-2 text-sm" aria-live="polite">
        <span className="font-semibold tabular-nums">{correctCount * XP_PER_CORRECT} XP</span>
        <span>{Object.keys(results).length} / {qs.length}</span>
        {streak >= 2 && <span className="font-semibold text-marigold-600">{streak} {ui.streak}</span>}
      </div>
      <div className="space-y-4">
      {qs.map((q, i) => {
        const shown = displayQuestions[i]
        const res = results[q.id]
        return (
          <div key={q.id} className="rounded-xl border border-line p-3">
            <p className="font-semibold">{i + 1}. {shown.q}</p>
            {q.type === 'mcq' ? (
              <fieldset className="mt-2 space-y-1" disabled={!!res}>
                <legend className="sr-only">Choose an answer</legend>
                {shown.options.map((o, optionIndex) => (
                  <label key={optionIndex} className="flex min-h-9 items-center gap-2">
                    <input type="radio" name={`q-${q.id}`} checked={answers[q.id] === optionIndex} onChange={() => setAnswers({ ...answers, [q.id]: optionIndex })} />
                    {o}
                  </label>
                ))}
              </fieldset>
            ) : (
              <div className="mt-2 flex items-center gap-2">
                <label className="sr-only" htmlFor={`ans-${q.id}`}>{ui.yourAnswer}</label>
                <input id={`ans-${q.id}`} className={`${inputClass} max-w-48`} inputMode={q.type === 'num' ? 'decimal' : 'text'} disabled={!!res} value={answers[q.id] || ''} onChange={(e) => setAnswers({ ...answers, [q.id]: e.target.value })} />
                {q.unit && <span>{q.unit}</span>}
              </div>
            )}
            {!res ? (
              <Button
                size="sm"
                variant="secondary"
                className="mt-2"
                disabled={answers[q.id] == null || answers[q.id] === ''}
                onClick={async () => {
                  try {
                    const response = q.type === 'mcq' ? q.options[answers[q.id]] : answers[q.id]
                    const r = await api.stemCheck(q, response)
                    setResults((prev) => ({ ...prev, [q.id]: r }))
                  } catch (e) {
                    setError(e)
                  }
                }}
              >
                {ui.check}
              </Button>
            ) : (
              <Notice kind={res.correct ? 'success' : 'warning'} className="mt-2" title={res.correct ? `${ui.correct} · +${XP_PER_CORRECT} XP` : `${ui.notQuite} ${shown.answer}`}>
                {shown.explain || res.explain}
              </Notice>
            )}
          </div>
        )
      })}
      {done && (
        <div className="space-y-2 rounded-2xl border border-marigold-100 bg-marigold-50 p-4 text-center">
          <p className="text-3xl" aria-label={`${stars} of 3 stars`}>{'★'.repeat(stars)}<span className="text-ink-800/25">{'★'.repeat(3 - stars)}</span></p>
          <p className="text-lg font-semibold">{stars === 3 ? ui.perfect : stars === 2 ? ui.good : ui.keepGoing}</p>
          <p className="font-semibold">{ui.score}: {correctCount} / {qs.length} · +{correctCount * XP_PER_CORRECT} XP</p>
          <Button variant="secondary" onClick={() => setRound((r) => r + 1)}>{ui.newQuestions}</Button>
        </div>
      )}
      </div>
    </div>
  )
}

const REWARD_TEXT = {
  title: 'Your science rewards',
  level: 'Level',
  rounds: 'practice rounds',
  perfect: 'perfect',
  toNext: 'XP to the next level',
  guest: 'Saved on this device. Log in as a student to keep your XP and show it to your teacher.',
}

/** XP, level and badges for STEM practice. Server profile for students; a device tally for everyone else. */
export function StemRewards({ compact = false }) {
  const { user } = useAuth()
  const ui = useUiText(REWARD_TEXT)
  const [profile, setProfile] = useState(() => localProfile())
  useEffect(() => {
    let active = true
    const load = () => {
      if (user?.role === 'student') {
        api.gamificationProfile().then((p) => { if (active) setProfile(p) }).catch(() => { if (active) setProfile(localProfile()) })
      } else {
        setProfile(localProfile())
      }
    }
    load()
    window.addEventListener(REWARDS_EVENT, load)
    return () => { active = false; window.removeEventListener(REWARDS_EVENT, load) }
  }, [user])
  const base = (profile.level - 1) * 100
  const pct = Math.min(100, Math.max(0, ((profile.experience - base) / 100) * 100))
  const stem = profile.stem || {}
  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-semibold">{ui.title}</h2>
        <p className="text-sm font-semibold">{ui.level} {profile.level} · {profile.experience} XP</p>
      </div>
      <div className="h-3 overflow-hidden rounded-full bg-ink-50" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(pct)} aria-label={ui.toNext}>
        <div className="h-full rounded-full bg-marigold-400 transition-all" style={{ width: `${pct}%` }} />
      </div>
      <p className="text-xs text-ink-800/75">
        {profile.next_level_experience - profile.experience} {ui.toNext} · {stem.rounds || 0} {ui.rounds} · {stem.perfect_rounds || 0} {ui.perfect}
      </p>
      {!compact && (
        <div className="flex flex-wrap gap-2">
          {profile.badges.map((badge) => (
            <span key={badge.id} className={`rounded-full border px-3 py-1 text-sm ${badge.earned ? 'border-leaf-100 bg-leaf-100/60' : 'border-line bg-ink-50 text-ink-800/60'}`}>
              {badge.name}{badge.earned ? '' : ' (locked)'}
            </span>
          ))}
        </div>
      )}
      {profile.local && <p className="text-xs text-ink-800/75">{ui.guest}</p>}
    </Card>
  )
}

// STEM topics whose title does not name a 3D model directly, mapped to words the 3D search knows.
const MODEL_HINTS = {
  p_gravity: 'solar system planets',
  c_organic: 'methane hydrocarbon carbon compounds',
  b_plant: 'plant cell',
  c_periodic: 'atom atomic number',
  c_states: 'water molecule',
}
const MODEL_TEXT = {
  title: 'See it in 3D',
  intro: 'Turn, zoom and tap the parts, then play the challenges to earn XP.',
  open: 'Explore and play',
  shapes: 'Build solids in the 3D Shapes lab and get exact volume and surface area.',
  shapesOpen: 'Open the Shapes lab',
}

/** Links a STEM or village topic to matching 3D models (keyword search on the server, no AI). */
export function Model3DLinks({ query, hintKey }) {
  const ui = useUiText(MODEL_TEXT)
  const [models, setModels] = useState(null)
  const hint = MODEL_HINTS[hintKey] || ''
  const isShapes = /mensuration|3d shapes|geometry/i.test(query || '')
  useEffect(() => {
    let active = true
    setModels(null)
    api.search3d(`${query} ${hint}`.trim())
      .then((r) => { if (active) setModels(r.matches || []) })
      .catch(() => { if (active) setModels([]) })
    return () => { active = false }
  }, [query, hint])
  if (!isShapes && (!models || !models.length)) return null
  return (
    <Card className="space-y-2">
      <h2 className="font-semibold">{ui.title}</h2>
      <p className="text-sm text-ink-800/80">{isShapes && !models?.length ? ui.shapes : ui.intro}</p>
      <ul className="space-y-2">
        {models?.map((m) => (
          <li key={m.id}>
            <Link to={`/explore3d/${m.id}`} className="flex min-h-11 items-center justify-between gap-2 rounded-xl border border-line px-3 py-2 hover:border-ink-600">
              <span className="font-semibold">{m.title}</span>
              <span className="text-sm text-marigold-600">{ui.open} →</span>
            </Link>
          </li>
        ))}
        {isShapes && (
          <li>
            <Link to="/explore3d?tab=shapes" className="flex min-h-11 items-center justify-between gap-2 rounded-xl border border-line px-3 py-2 hover:border-ink-600">
              <span className="font-semibold">{ui.shapesOpen}</span>
              <span className="text-sm text-marigold-600">→</span>
            </Link>
          </li>
        )}
      </ul>
    </Card>
  )
}
