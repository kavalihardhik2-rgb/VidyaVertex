import { useEffect, useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { SpeakButton } from '../components/common'
import { ContentLanguagePicker, Model3DLinks, Practice, StemRewards, TranslationStatus, useTranslatedContent, useUiText } from '../components/stem'
import { Card, ErrorNotice, Notice, PageHeader, Select, Spinner, Tabs } from '../components/ui'
import { useApp } from '../context/AppContext'
import { api } from '../services/api'

const levelFor = (g) => (g <= 8 ? 'explorer' : g <= 10 ? 'discoverer' : 'innovator')

// Fixed page text; translated into the learning language when an AI provider is available.
const TEXT = {
  eyebrow: 'STEM Lab',
  listTitle: 'Science and maths topics',
  listIntro: 'Physics, Chemistry, Biology and Maths for Classes 6 to 12. Each topic has three levels of explanation, formulas, an everyday example, practice questions, 3D models and, where it helps, a simulation. Earn XP and badges as you practise.',
  allLevels: 'All levels',
  explorer: 'Explorer (Classes 6 to 8)',
  discoverer: 'Discoverer (Classes 9 and 10)',
  innovator: 'Innovator (Classes 11 and 12)',
  fromClass: 'From Class',
  hasSim: 'has a simulation',
  allTopics: '← All topics',
  learn: 'Learn',
  practice: 'Practice',
  formulas: 'Formulas',
  everyday: 'In everyday life',
  tryIt: 'Try it',
  openSim: 'Open the simulation',
  textbook: 'In your NCERT textbook',
  chapter: 'Chapter',
  bankNote: "Questions come from a built-in bank, not AI. Each correct answer earns 10 XP. Logged-in students' scores are shared with their teacher.",
  physics: 'Physics',
  chemistry: 'Chemistry',
  biology: 'Biology',
  math: 'Maths',
}

const levels = (ui) => [
  { value: 'explorer', label: ui.explorer },
  { value: 'discoverer', label: ui.discoverer },
  { value: 'innovator', label: ui.innovator },
]

export function useStemCatalogue() {
  const [cat, setCat] = useState(null)
  const [error, setError] = useState(null)
  useEffect(() => {
    api.stemCatalogue().then(setCat).catch(setError)
  }, [])
  return { cat, error }
}

function TopicList() {
  const { settings, getLang } = useApp()
  const ui = useUiText(TEXT)
  const { cat, error } = useStemCatalogue()
  const [subject, setSubject] = useState('physics')
  const [band, setBand] = useState('all')
  const topics = useMemo(() => {
    if (!cat) return []
    return cat.topics.filter((t) => t.subject === subject && (band === 'all' || levelFor(t.grade) === band || (band === 'mine' && t.grade <= Math.max(settings.grade, 6) + 2)))
  }, [cat, subject, band, settings.grade])
  // All topic titles and subject taglines in one translation request (cached per language).
  const listSource = useMemo(() => cat && ({
    titles: cat.topics.map((t) => t.title),
    taglines: cat.subjects.map((s) => s.tagline || ''),
  }), [cat])
  const { content: listT, busy } = useTranslatedContent(listSource, settings.preferredLanguage)
  const titleOf = (t) => listT?.titles?.[cat.topics.indexOf(t)] || t.title
  const subjectIndex = cat ? cat.subjects.findIndex((s) => s.id === subject) : -1
  const lang = getLang(settings.preferredLanguage)?.bcp47
  return (
    <div className="space-y-6">
      <PageHeader eyebrow={ui.eyebrow} title={ui.listTitle}>{ui.listIntro}</PageHeader>
      <StemRewards />
      <ErrorNotice error={error} />
      {!cat ? (
        <Spinner label="Loading topics" />
      ) : (
        <>
          <div className="flex flex-wrap items-end gap-3">
            <Tabs label="Subject" value={subject} onChange={setSubject} tabs={cat.subjects.map((s) => ({ value: s.id, label: ui[s.id] || s.name }))} />
            <div>
              <label htmlFor="stem-band" className="sr-only">Level</label>
              <Select id="stem-band" value={band} onChange={setBand} className="w-auto" options={[{ value: 'all', label: ui.allLevels }, ...levels(ui)]} />
            </div>
          </div>
          {busy && <Notice kind="info">Translating topic names…</Notice>}
          <p className="text-sm text-ink-800/75" lang={lang}>{listT?.taglines?.[subjectIndex] || cat.subjects[subjectIndex]?.tagline}</p>
          <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {topics.map((t) => (
              <li key={t.id}>
                <Link to={`/stem/${t.id}`} className="block h-full rounded-2xl border border-line bg-white p-4 hover:border-ink-600">
                  <p className="font-display text-lg font-semibold" lang={lang}>{titleOf(t)}</p>
                  {titleOf(t) !== t.title && <p className="text-xs text-ink-800/60">{t.title}</p>}
                  <p className="text-sm text-ink-800/75">{ui.fromClass} {t.grade}{t.sim ? ` · ${ui.hasSim}` : ''}</p>
                </Link>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  )
}

function TopicView({ id }) {
  const { settings } = useApp()
  const [t, setT] = useState(null)
  const [error, setError] = useState(null)
  const [level, setLevel] = useState(levelFor(settings.grade))
  const [tab, setTab] = useState('learn')
  useEffect(() => {
    setT(null)
    api.stemTopic(id).then(setT).catch(setError)
  }, [id])
  if (error) return <ErrorNotice error={error} />
  if (!t) return <Spinner label="Loading topic" />
  return <TopicContent topic={t} level={level} setLevel={setLevel} tab={tab} setTab={setTab} />
}

function TopicContent({ topic: t, level, setLevel, tab, setTab }) {
  const { settings, getLang } = useApp()
  const ui = useUiText(TEXT)
  const translationSource = useMemo(() => ({
    title: t.title,
    subject: t.subject,
    levels: t.levels,
    formulas: t.formulas,
    example: t.example,
    textbook: t.textbook,
    textbook_note: t.textbook_note,
  }), [t])
  const { content: translated, busy, error, needsProvider, meta } =
    useTranslatedContent(translationSource, settings.preferredLanguage)
  const shown = translated || translationSource
  const language = settings.preferredLanguage
  const lang = getLang(language)?.bcp47
  const subjectLabel = ui[t.subject] || `${shown.subject[0].toUpperCase()}${shown.subject.slice(1)}`
  return (
    <div className="space-y-6">
      <p><Link to="/stem" className="font-semibold underline">{ui.allTopics}</Link></p>
      <PageHeader eyebrow={`${ui.eyebrow} · ${subjectLabel}`} title={shown.title} />
      {shown.title !== t.title && <p className="-mt-5 text-sm text-ink-800/70">{t.title}</p>}
      <Tabs label="Topic sections" value={tab} onChange={setTab} tabs={[{ value: 'learn', label: ui.learn }, { value: 'practice', label: `${ui.practice} ⭐` }]} />
      {tab === 'learn' ? (
        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="space-y-3 lg:col-span-2">
            <Tabs label="Explanation level" value={level} onChange={setLevel} tabs={levels(ui)} />
            <p className="text-lg leading-relaxed" lang={lang}>{shown.levels[level]}</p>
            <SpeakButton text={shown.levels[level]} language={language} />
            <TranslationStatus targetLanguage={language} busy={busy} error={error} needsProvider={needsProvider} meta={meta} />
          </Card>
          <div className="space-y-4">
            <Model3DLinks query={t.title} hintKey={t.id} />
            {shown.formulas.length > 0 && (
              <Card>
                <h2 className="mb-2 font-semibold">{ui.formulas}</h2>
                <ul className="space-y-1 font-mono text-sm">{shown.formulas.map((f, index) => <li key={`${index}-${f}`}>{f}</li>)}</ul>
              </Card>
            )}
            {shown.example && (
              <Card>
                <h2 className="mb-1 font-semibold">{ui.everyday}</h2>
                <p lang={lang}>{shown.example}</p>
              </Card>
            )}
            {t.sim && (
              <Card>
                <h2 className="mb-1 font-semibold">{ui.tryIt}</h2>
                <Link to={`/sims/${t.sim}`} className="inline-flex min-h-11 items-center rounded-xl bg-ink-900 px-4 font-semibold text-white">{ui.openSim}</Link>
              </Card>
            )}
            {shown.textbook?.length > 0 && (
              <Card>
                <h2 className="mb-1 font-semibold">{ui.textbook}</h2>
                <ul className="space-y-1 text-sm">
                  {shown.textbook.map((b, index) => (
                    <li key={`${index}-${b.chapter}`}><span className="font-semibold">{b.book}</span>, {ui.chapter} {b.chapter}: {b.title}</li>
                  ))}
                </ul>
                <p className="mt-1 text-xs text-ink-800/75">{shown.textbook_note}</p>
              </Card>
            )}
          </div>
        </div>
      ) : (
        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <Notice kind="info" className="mb-3">{ui.bankNote}</Notice>
            <Practice topic={t.id} title={t.title} />
          </Card>
          <div className="space-y-4">
            <StemRewards />
            <Model3DLinks query={t.title} hintKey={t.id} />
          </div>
        </div>
      )}
    </div>
  )
}

export default function StemLab() {
  const { topicId } = useParams()
  return (
    <div className="space-y-5">
      <Card><ContentLanguagePicker /></Card>
      {topicId ? <TopicView key={topicId} id={topicId} /> : <TopicList />}
    </div>
  )
}
