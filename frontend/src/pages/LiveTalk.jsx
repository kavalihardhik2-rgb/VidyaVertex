import { useCallback, useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import ConversationRoom from '../components/livetalk/ConversationRoom'
import LanguageSelector from '../components/livetalk/LanguageSelector'
import { Button, Card, ErrorNotice, Field, Notice, PageHeader, Spinner, inputClass } from '../components/ui'
import { useApp } from '../context/AppContext'
import { useAuth } from '../context/AuthContext'
import { browserProblems, liveTalkApi } from '../services/liveTalk'
import { normaliseRoomCode } from '../services/liveTalkAudio'

// The seat survives a page reload in this tab only (sessionStorage), so a refresh rejoins the same conversation.
const SEAT_KEY = 'vidya.livetalk.seat'

function loadSeat() {
  try {
    return JSON.parse(sessionStorage.getItem(SEAT_KEY) || 'null')
  } catch {
    return null
  }
}

function saveSeat(seat) {
  try {
    if (seat) sessionStorage.setItem(SEAT_KEY, JSON.stringify(seat))
    else sessionStorage.removeItem(SEAT_KEY)
  } catch {
    /* storage blocked: a reload will simply need a new join */
  }
}

export default function LiveTalk() {
  const { settings } = useApp()
  const { user } = useAuth()
  const [params, setParams] = useSearchParams()
  const [config, setConfig] = useState(null)
  const [configError, setConfigError] = useState(null)
  const [seat, setSeat] = useState(loadSeat)
  const [ended, setEnded] = useState(null)
  const [name, setName] = useState(user?.name || '')
  const [langs, setLangs] = useState({ speak: '', listen: '' })
  const [code, setCode] = useState(normaliseRoomCode(params.get('room') || ''))
  const [busy, setBusy] = useState(null)
  const [error, setError] = useState(null)
  const problems = useMemo(() => browserProblems(), [])

  const loadConfig = useCallback(() => {
    setConfigError(null)
    liveTalkApi.config().then(setConfig).catch(setConfigError)
  }, [])
  useEffect(loadConfig, [loadConfig])

  useEffect(() => {
    if (user?.name) setName((n) => n || user.name)
  }, [user])

  // Default to the app's learning language when LiveTalk supports it, otherwise English.
  useEffect(() => {
    if (!config || langs.speak) return
    const offered = config.languages.map((l) => l.code)
    const first = offered.includes(settings.preferredLanguage) ? settings.preferredLanguage : offered.includes('en') ? 'en' : offered[0]
    setLangs({ speak: first, listen: first })
  }, [config, langs.speak, settings.preferredLanguage])

  const enter = (res) => {
    const s = { ...res, name: name.trim(), speak: langs.speak, listen: langs.listen }
    saveSeat(s)
    setSeat(s)
    setEnded(null)
    if (params.get('room')) setParams({}, { replace: true })
  }

  const create = async () => {
    setBusy('create')
    setError(null)
    try {
      enter(await liveTalkApi.createRoom({ name: name.trim(), speak: langs.speak, listen: langs.listen }))
    } catch (err) {
      setError(err)
    } finally {
      setBusy(null)
    }
  }

  const join = async (e) => {
    e.preventDefault()
    const room = normaliseRoomCode(code)
    if (room.length < 6) {
      setError({ message: 'Enter the 6-character code the other person shared with you.' })
      return
    }
    setBusy('join')
    setError(null)
    try {
      enter(await liveTalkApi.joinRoom(room, { name: name.trim(), speak: langs.speak, listen: langs.listen }))
    } catch (err) {
      setError(err)
    } finally {
      setBusy(null)
    }
  }

  const leave = useCallback((info) => {
    saveSeat(null)
    setSeat(null)
    setEnded(info)
  }, [])

  const header = (
    <PageHeader eyebrow="LiveTalk" title="Talk across languages">
      Two people, two languages, one conversation. Each of you speaks your own language and hears the other person
      translated into yours, live, with captions.
    </PageHeader>
  )

  if (seat && config) {
    return (
      <div>
        {header}
        <ConversationRoom seat={seat} languages={config.languages} maxMinutes={config.max_session_minutes} onLeave={leave} />
      </div>
    )
  }

  const ready = config?.configured && langs.speak && !problems.length
  const unsupported = config?.unsupported_languages?.map((l) => l.name).join(', ')

  return (
    <div className="space-y-5">
      {header}
      {ended && (
        <Notice kind={ended.reason === 'you_left' ? 'success' : 'info'} title="Conversation ended">
          {ended.message || 'The conversation has ended.'} You can start or join another one below.
        </Notice>
      )}
      {problems.map((p) => <Notice key={p} kind="warning">{p}</Notice>)}
      <ErrorNotice error={configError} onRetry={loadConfig} />
      {!config && !configError && <Spinner label="Loading LiveTalk" />}
      {config && !config.configured && (
        <Notice kind="error" title="Speech translation is not set up">
          The server needs a Gemini API key (GEMINI_API_KEY or LIVETALK_API_KEY in backend/.env). Ask whoever runs this
          Vidya Vertex server to add one and restart it.
        </Notice>
      )}
      {config && (
        <>
          <Card className="space-y-4">
            <h2 className="text-lg font-semibold text-ink-900">1. About you</h2>
            <Field label="Your name (shown to the other person)" htmlFor="lt-name" hint="Optional. A first name is enough.">
              <input id="lt-name" className={inputClass} value={name} maxLength={40} onChange={(e) => setName(e.target.value)} placeholder="e.g. Asha" autoComplete="given-name" />
            </Field>
            {langs.speak && <LanguageSelector languages={config.languages} speak={langs.speak} listen={langs.listen} onChange={setLangs} />}
            {unsupported && (
              <p className="text-xs text-ink-800/70">
                Not available in LiveTalk yet (the speech service does not support them): {unsupported}.
              </p>
            )}
          </Card>

          <div className="grid gap-4 md:grid-cols-2">
            <Card className="space-y-3">
              <h2 className="text-lg font-semibold text-ink-900">2a. Start a conversation</h2>
              <p className="text-sm text-ink-800/80">You get a code to share. The other person joins with it on their own phone or computer.</p>
              <Button size="lg" className="w-full" onClick={create} loading={busy === 'create'} disabled={!ready || !!busy}>
                Start a new conversation
              </Button>
            </Card>
            <Card>
              <form className="space-y-3" onSubmit={join}>
                <h2 className="text-lg font-semibold text-ink-900">2b. Join a conversation</h2>
                <Field label="Conversation code" htmlFor="lt-code">
                  <input
                    id="lt-code"
                    className={`${inputClass} font-mono text-xl uppercase tracking-[0.3em]`}
                    value={code}
                    onChange={(e) => setCode(normaliseRoomCode(e.target.value))}
                    placeholder="ABC123"
                    autoComplete="off"
                    inputMode="text"
                    maxLength={12}
                  />
                </Field>
                <Button type="submit" size="lg" variant="accent" className="w-full" loading={busy === 'join'} disabled={!ready || !!busy}>
                  Join
                </Button>
              </form>
            </Card>
          </div>
          <ErrorNotice error={error} />
          <p className="text-xs text-ink-800/70">
            Up to {config.max_session_minutes} minutes per conversation, two people. Audio is streamed for translation
            and never recorded; captions stay on your screen unless you choose to download them.
            {config.provider ? ` Speech translation by ${config.provider.model}.` : ''}
          </p>
        </>
      )}
    </div>
  )
}
