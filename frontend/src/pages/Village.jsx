import { useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { SpeakButton } from '../components/common'
import { ContentLanguagePicker, Model3DLinks, StemRewards, TranslationStatus, fmt, useTranslatedContent, useUiText } from '../components/stem'
import { XP_PER_CORRECT, awardLocal, notifyRewards } from '../services/rewards'
import { Button, Card, ErrorNotice, Notice, PageHeader, Spinner, Tabs } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import { useApp } from '../context/AppContext'
import { api } from '../services/api'

const TEXT = {
  eyebrow: 'STEM Lab',
  title: 'Science in my village',
  intro: 'Science you can see around you: rain on the roof, the solar light, the pump in the field. Read each topic at your level, work out real numbers, try the activity and answer the check to earn XP.',
  beginner: 'Beginner',
  student: 'Student',
  advanced: 'Advanced',
  workItOut: 'Work it out',
  estimate: 'A simplified learning estimate, not engineering advice.',
  quickCheck: 'Quick check',
  checkAnswer: 'Check answer',
  correct: 'Correct',
  notQuite: 'Not quite. Answer:',
  tryThis: 'Try this',
}
const levels = (ui) => [
  { value: 'beginner', label: ui.beginner },
  { value: 'student', label: ui.student },
  { value: 'advanced', label: ui.advanced },
]

function Calculator({ topic, calc, labels, ui }) {
  const [values, setValues] = useState(() => Object.fromEntries(calc.inputs.map((i) => [i.name, i.default])))
  const [out, setOut] = useState(null)
  const [error, setError] = useState(null)
  const reqNo = useRef(0)
  useEffect(() => {
    const n = ++reqNo.current
    const t = setTimeout(() => {
      api.villageCalc(topic, values)
        .then((r) => { if (n === reqNo.current) { setOut(r); setError(null) } })
        .catch((e) => { if (n === reqNo.current) setError(e) })
    }, 150)
    return () => clearTimeout(t)
  }, [topic, values])
  return (
    <Card className="space-y-3">
      <h2 className="font-semibold">{ui.workItOut}</h2>
      {calc.inputs.map((i, index) => (
        <div key={i.name}>
          <label htmlFor={`v-${i.name}`} className="flex justify-between text-sm font-semibold">
            <span>{labels?.[index]?.label || i.label}</span><span>{values[i.name]} {i.unit}</span>
          </label>
          <input id={`v-${i.name}`} type="range" className="w-full accent-ink-900" min={i.min} max={i.max} step={i.step} value={values[i.name]}
            onChange={(e) => setValues({ ...values, [i.name]: Number(e.target.value) })} />
        </div>
      ))}
      <ErrorNotice error={error} />
      {out && (
        <>
          <dl className="grid gap-2 sm:grid-cols-2">
            {out.results.map((r) => (
              <div key={r.label} className="rounded-xl bg-leaf-100/60 p-3">
                <dt className="text-xs">{r.label}</dt>
                <dd className="text-xl font-semibold">{fmt(r.value)} {r.unit}</dd>
              </div>
            ))}
          </dl>
          <p className="font-mono text-xs">{out.formula}</p>
        </>
      )}
      <p className="text-xs text-ink-800/75">{ui.estimate}</p>
    </Card>
  )
}

function Check({ topic, check, ui }) {
  const { record, user } = useAuth()
  const [pick, setPick] = useState(null)
  const [done, setDone] = useState(false)
  return (
    <Card>
      <h2 className="mb-1 font-semibold">{ui.quickCheck}</h2>
      <fieldset disabled={done}>
        <legend className="mb-2">{check.question}</legend>
        {check.options.map((o, i) => (
          <label key={o} className="flex min-h-9 items-center gap-2">
            <input type="radio" name={`chk-${topic}`} checked={pick === i} onChange={() => setPick(i)} /> {o}
          </label>
        ))}
      </fieldset>
      {!done ? (
        <Button size="sm" variant="secondary" className="mt-2" disabled={pick == null}
          onClick={() => {
            setDone(true)
            const score = pick === check.answer_index ? 1 : 0
            awardLocal({ kind: 'village_check', topic, score, total: 1 })
            if (user) Promise.resolve(record('village_check', topic, score, 1)).finally(notifyRewards)
          }}>
          {ui.checkAnswer}
        </Button>
      ) : (
        <Notice kind={pick === check.answer_index ? 'success' : 'warning'} className="mt-2" title={pick === check.answer_index ? `${ui.correct} · +${XP_PER_CORRECT} XP` : `${ui.notQuite} ${check.options[check.answer_index]}`}>
          {check.explain}
        </Notice>
      )}
    </Card>
  )
}

export default function Village() {
  const { settings, getLang } = useApp()
  const ui = useUiText(TEXT)
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [topic, setTopic] = useState(null)
  const [level, setLevel] = useState('beginner')
  useEffect(() => {
    api.village().then((r) => { setData(r); setTopic(r.topics[0].name) }).catch(setError)
  }, [])
  const translationSource = useMemo(() => data && ({
    topics: data.topics.map((item) => ({
      name: item.name,
      subject: item.subject,
      levels: item.levels,
      example: item.example,
      activity: item.activity,
      calculator: item.calculator ? {
        inputs: item.calculator.inputs.map((input) => ({ label: input.label, unit: input.unit })),
      } : null,
      check: item.check ? { question: item.check.question, options: item.check.options, explain: item.check.explain } : null,
    })),
  }), [data])
  const { content: translated, busy, error: translationError, needsProvider, meta } =
    useTranslatedContent(translationSource, settings.preferredLanguage)
  const topicIndex = data?.topics.findIndex((item) => item.name === topic) ?? -1
  const originalTopic = topicIndex >= 0 ? data.topics[topicIndex] : null
  const translatedTopic = translated?.topics?.[topicIndex]
  const t = originalTopic ? {
    ...originalTopic,
    displayName: translatedTopic?.name || originalTopic.name,
    subject: translatedTopic?.subject || originalTopic.subject,
    levels: translatedTopic?.levels || originalTopic.levels,
    example: translatedTopic?.example || originalTopic.example,
    activity: translatedTopic?.activity || originalTopic.activity,
    calculatorLabels: translatedTopic?.calculator?.inputs,
    check: originalTopic.check && translatedTopic?.check
      ? { ...originalTopic.check, ...translatedTopic.check }
      : originalTopic.check,
  } : null
  return (
    <div className="space-y-6">
      <PageHeader eyebrow={ui.eyebrow} title={ui.title}>{ui.intro}</PageHeader>
      <Notice kind="info" title="New: interactive village simulations">
        Bicycle, hand pump, solar panel, pressure cooker and irrigation, with controls, formulas and a knowledge check.{' '}
        <Link className="font-semibold underline" to="/village-sims">Open the simulations</Link>
      </Notice>
      <Card><ContentLanguagePicker /></Card>
      <StemRewards compact />
      <TranslationStatus targetLanguage={settings.preferredLanguage} busy={busy} error={translationError} needsProvider={needsProvider} meta={meta} />
      <ErrorNotice error={error} />
      {!data ? (
        <Spinner label="Loading topics" />
      ) : (
        <>
          <div role="tablist" aria-label="Village topics" className="flex flex-wrap gap-2">
            {data.topics.map((x, index) => (
              <button key={x.name} role="tab" aria-selected={x.name === topic} onClick={() => setTopic(x.name)}
                className={`min-h-10 rounded-xl border px-3 py-2 text-sm font-semibold ${x.name === topic ? 'border-ink-900 bg-ink-900 text-white' : 'border-line bg-white'}`}>
                {translated?.topics?.[index]?.name || x.name}
              </button>
            ))}
          </div>
          {t && (
            <div className="grid gap-4 lg:grid-cols-2" key={t.name}>
              <div className="space-y-4">
                <Card className="space-y-3">
                  <p className="text-sm text-ink-800/75">{t.subject}</p>
                  <Tabs label="Explanation level" value={level} onChange={setLevel} tabs={levels(ui)} />
                  <p className="text-lg leading-relaxed" lang={getLang(settings.preferredLanguage)?.bcp47}>{t.levels[level]}</p>
                  <SpeakButton text={t.levels[level]} language={settings.preferredLanguage} />
                </Card>
                <Card>
                  <h2 className="mb-1 font-semibold">{t.displayName}</h2>
                  <p lang={getLang(settings.preferredLanguage)?.bcp47}>{t.example}</p>
                  <h2 className="mb-1 mt-3 font-semibold">{ui.tryThis}</h2>
                  <p lang={getLang(settings.preferredLanguage)?.bcp47}>{t.activity}</p>
                </Card>
              </div>
              <div className="space-y-4">
                {t.calculator && <Calculator topic={t.name} calc={t.calculator} labels={t.calculatorLabels} ui={ui} />}
                {t.check && <Check key={t.name} topic={t.name} check={t.check} ui={ui} />}
                <Model3DLinks query={`${t.name} ${originalTopic.subject || ''}`} />
              </div>
            </div>
          )}
        </>
      )}
    </div>
  )
}
