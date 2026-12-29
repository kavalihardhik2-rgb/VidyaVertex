import { useCallback, useEffect, useRef, useState } from 'react'
import { LiveTalkSession, MicCapture, TranslatedAudioPlayer, microphoneErrorMessage } from '../../services/liveTalk'
import { addCaption, speakingState } from '../../services/liveTalkAudio'
import { Button, Card, CopyButton, Notice } from '../ui'
import AudioControls, { MicButton } from './AudioControls'
import ConnectionStatus, { streamLabel } from './ConnectionStatus'
import LanguageSelector, { languageLabel } from './LanguageSelector'
import LiveCaptions from './LiveCaptions'

const QUIET_FRAMES_TO_STOP = 5 // 0.5 s of quiet before "speaking" turns off
const FINAL_ERRORS = new Set(['not_in_room', 'room_not_found'])

function fmt(seconds) {
  const s = Math.max(0, Math.floor(seconds))
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}

function PersonPanel({ title, person, speaking, stream, languages, you = false, children }) {
  const lang = (code) => languageLabel(languages.find((l) => l.code === code)) || code
  return (
    <Card className={`space-y-2 ${speaking ? 'ring-2 ring-marigold-400' : ''}`}>
      <div className="flex items-center justify-between gap-2">
        <p className="text-xs font-semibold text-marigold-600">{title}</p>
        {person && (
          <span className={`inline-flex items-center gap-1.5 text-xs font-semibold ${person.connected || you ? 'text-leaf-700' : 'text-ink-800/60'}`}>
            <span aria-hidden="true" className={`h-2 w-2 rounded-full ${person.connected || you ? 'bg-leaf-600' : 'bg-ink-800/30'}`} />
            {you ? 'You' : person.connected ? 'Connected' : 'Reconnecting…'}
          </span>
        )}
      </div>
      {person ? (
        <>
          <p className="font-display text-xl font-semibold text-ink-900">{person.name}</p>
          <p className="text-sm text-ink-800/80">
            Speaks <span className="font-semibold text-ink-900">{lang(person.speak)}</span> · hears{' '}
            <span className="font-semibold text-ink-900">{lang(person.listen)}</span>
          </p>
          <p className="flex items-center gap-2 text-sm" aria-live="polite">
            <span aria-hidden="true" className={`inline-flex h-3 items-end gap-0.5 ${speaking ? '' : 'opacity-30'}`}>
              {[0, 1, 2, 3].map((i) => (
                <span key={i} className={`w-1 rounded-sm bg-ink-900 ${speaking ? 'animate-pulse' : ''}`} style={{ height: `${[6, 12, 9, 4][i]}px`, animationDelay: `${i * 120}ms` }} />
              ))}
            </span>
            <span className="font-semibold text-ink-900">{speaking ? 'Speaking' : 'Quiet'}</span>
            {stream && <span className="text-ink-800/70">· {streamLabel(stream)}</span>}
          </p>
          {children}
        </>
      ) : (
        <p className="text-ink-800/75">Waiting for the other person to join…</p>
      )}
    </Card>
  )
}

/** A live two-person conversation. `seat` comes from creating or joining a room. */
export default function ConversationRoom({ seat, languages, maxMinutes, onLeave }) {
  const [conn, setConn] = useState({ state: 'connecting' })
  const [me, setMe] = useState({ name: seat.name || 'You', speak: seat.speak, listen: seat.listen, role: seat.role, connected: true })
  const [peer, setPeer] = useState(null)
  const [meSpeaking, setMeSpeaking] = useState(false)
  const [peerSpeaking, setPeerSpeaking] = useState(false)
  const [myStream, setMyStream] = useState('idle')
  const [theirStream, setTheirStream] = useState('idle')
  const [rows, setRows] = useState([])
  const [micOn, setMicOn] = useState(false)
  const [micBusy, setMicBusy] = useState(false)
  const [micError, setMicError] = useState(null)
  const [audioOn, setAudioOn] = useState(true)
  const [volume, setVolume] = useState(1)
  const [gate, setGate] = useState(true)
  const [notice, setNotice] = useState(null)
  const [error, setError] = useState(null)
  const [peerLeft, setPeerLeft] = useState(null)
  const [heardAudio, setHeardAudio] = useState(false)
  const [startedAt, setStartedAt] = useState(null)
  const [now, setNow] = useState(Date.now())

  const sessionRef = useRef(null)
  const playerRef = useRef(null)
  const micRef = useRef(null)
  const micOnRef = useRef(false)
  const gateRef = useRef(true)
  const speakingRef = useRef(false)
  const quietRef = useRef(0)
  const endedRef = useRef(false)
  const onLeaveRef = useRef(onLeave)
  gateRef.current = gate
  onLeaveRef.current = onLeave

  const stopMic = useCallback((tellServer = true) => {
    micRef.current?.stop()
    micRef.current = null
    micOnRef.current = false
    speakingRef.current = false
    setMicOn(false)
    setMeSpeaking(false)
    if (tellServer) sessionRef.current?.send({ type: 'mic', on: false })
  }, [])

  const finish = useCallback((info) => {
    if (endedRef.current) return
    endedRef.current = true
    stopMic(false)
    sessionRef.current?.close(info.reason === 'you_left')
    playerRef.current?.close()
    onLeaveRef.current(info)
  }, [stopMic])

  useEffect(() => {
    const player = new TranslatedAudioPlayer()
    playerRef.current = player
    const session = new LiveTalkSession({
      roomId: seat.room_id,
      token: seat.token,
      onAudio: (buf) => {
        player.enqueue(buf)
        setHeardAudio(true)
      },
      onState: (s) => {
        setConn(s)
        if (s.state === 'closed' && !endedRef.current) {
          if (s.code === 'gave_up') setError({ code: 'connection_lost', message: 'The connection could not be restored. Check the internet connection, then press Reconnect.' })
          else if (s.code === 4401 || s.code === 4404) finish({ reason: 'invalid', message: 'This conversation is no longer available. Start or join a new one.' })
        }
      },
      onMessage: (msg) => {
        switch (msg.type) {
          case 'welcome':
            setMe(msg.you)
            setPeer(msg.peer)
            if (msg.peer?.connected) setStartedAt((t) => t || Date.now())
            if (micOnRef.current) session.send({ type: 'mic', on: true }) // after a reconnection
            setError((e) => (e?.code === 'connection_lost' ? null : e))
            break
          case 'you':
            setMe(msg.you)
            break
          case 'peer':
            if (msg.event === 'left') {
              setPeer(null)
              setPeerSpeaking(false)
              setTheirStream('idle')
              setPeerLeft(msg.peer?.name || 'The other person')
            } else {
              setPeer({ ...msg.peer, connected: msg.event !== 'disconnected' })
              if (msg.event === 'connected') {
                setPeerLeft(null)
                setStartedAt((t) => t || Date.now())
              }
              if (msg.event === 'disconnected') setPeerSpeaking(false)
            }
            break
          case 'peer_speaking':
            setPeerSpeaking(!!msg.on)
            break
          case 'caption':
            setRows((r) => addCaption(r, msg))
            break
          case 'translation':
            if (msg.direction === 'mine') setMyStream(msg.state)
            else setTheirStream(msg.state)
            if (msg.state === 'translating') setError((e) => (e?.scope === 'translation' ? null : e))
            break
          case 'notice':
            setNotice(msg)
            break
          case 'error':
            if (FINAL_ERRORS.has(msg.code)) finish({ reason: 'invalid', message: msg.message })
            else setError(msg)
            break
          case 'ended':
            finish({ reason: msg.reason, message: msg.message })
            break
          default:
        }
      },
    })
    sessionRef.current = session
    session.open()
    return () => {
      // Leaving the page without pressing "End" keeps the seat for a minute, so coming back reconnects.
      micRef.current?.stop()
      micRef.current = null
      micOnRef.current = false
      session.close(false)
      player.close()
    }
  }, [seat.room_id, seat.token, finish])

  useEffect(() => {
    if (!notice) return undefined
    const t = setTimeout(() => setNotice(null), 6000)
    return () => clearTimeout(t)
  }, [notice])

  useEffect(() => {
    if (!startedAt) return undefined
    const t = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(t)
  }, [startedAt])

  useEffect(() => {
    playerRef.current?.setMuted(!audioOn)
  }, [audioOn])
  useEffect(() => {
    playerRef.current?.setVolume(volume)
  }, [volume])

  const onFrame = useCallback((pcm, level) => {
    const session = sessionRef.current
    if (!session || !micOnRef.current) return
    // While translated speech plays from a speaker, send silence instead, so it is not translated back.
    const gated = gateRef.current && playerRef.current?.playing
    const loud = !gated && speakingState(level, speakingRef.current)
    quietRef.current = loud ? 0 : quietRef.current + 1
    const speaking = loud || (speakingRef.current && quietRef.current < QUIET_FRAMES_TO_STOP)
    if (speaking !== speakingRef.current) {
      speakingRef.current = speaking
      setMeSpeaking(speaking)
      session.send({ type: 'speaking', on: speaking })
    }
    session.sendAudio(gated ? new ArrayBuffer(pcm.byteLength) : pcm)
  }, [])

  const startMic = async () => {
    setMicBusy(true)
    setMicError(null)
    try {
      await playerRef.current?.resume() // a click is needed before browsers allow sound
      const mic = new MicCapture()
      await mic.start({
        onFrame,
        onEnded: () => {
          stopMic()
          setMicError('The microphone was disconnected. Check it and press Start talking again.')
        },
      })
      micRef.current = mic
      micOnRef.current = true
      setMicOn(true)
      sessionRef.current?.send({ type: 'mic', on: true })
    } catch (err) {
      setMicError(microphoneErrorMessage(err))
    } finally {
      setMicBusy(false)
    }
  }

  const changeLanguages = ({ speak, listen }) => {
    setMe((m) => ({ ...m, speak, listen }))
    sessionRef.current?.send({ type: 'languages', speak, listen })
  }

  const reconnect = () => {
    const s = sessionRef.current
    if (!s) return
    s.stopped = false
    s.attempt = 0
    setError(null)
    s.open()
  }

  const shareLink = `${window.location.origin}/livetalk?room=${seat.room_id}`
  const elapsed = startedAt ? (now - startedAt) / 1000 : 0
  const peerHere = peer?.connected
  const sameLanguage = peer && peer.speak === me.listen && me.speak === peer.listen
  const names = { me: `${me.name || 'You'} (you)`, peer: peer?.name || peerLeft || 'Other person' }
  const langOf = (code) => (code ? code.split('-')[0] : undefined)

  return (
    <div className="space-y-4">
      <Card className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-1">
          <ConnectionStatus state={conn.state} attempt={conn.attempt} />
          <p className="text-sm text-ink-800/80">
            Conversation code{' '}
            <span className="rounded-lg bg-ink-50 px-2 py-0.5 font-mono text-lg font-semibold tracking-[0.2em] text-ink-900">{seat.room_id}</span>
            {startedAt && <span className="ml-2">· {fmt(elapsed)} of {maxMinutes}:00</span>}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <CopyButton text={seat.room_id} label="Copy code" />
          <CopyButton text={shareLink} label="Copy invite link" />
          <Button variant="danger" onClick={() => finish({ reason: 'you_left', message: 'You ended the conversation.' })}>
            End conversation
          </Button>
        </div>
      </Card>

      {conn.state === 'closed' && error?.code === 'connection_lost' && (
        <Notice kind="error" action={<Button size="sm" onClick={reconnect}>Reconnect</Button>}>{error.message}</Notice>
      )}
      {!peer && !peerLeft && (
        <Notice kind="info" title="Waiting for the other person">
          Ask them to open LiveTalk and join with the code <strong className="font-mono tracking-widest">{seat.room_id}</strong>, or send
          them the invite link.
        </Notice>
      )}
      {peerLeft && !peer && (
        <Notice kind="warning">{peerLeft} left the conversation. They can join again with the same code, or you can end it.</Notice>
      )}
      {peer && !peer.connected && <Notice kind="warning">{peer.name} lost their connection. Waiting for them to come back…</Notice>}
      {sameLanguage && (
        <Notice kind="info">You both speak and hear the same language, so there is nothing to translate. Change a language below if needed.</Notice>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        <PersonPanel title="You" person={me} speaking={meSpeaking} stream={micOn ? myStream : null} languages={languages} you>
          <details className="pt-1">
            <summary className="cursor-pointer text-sm font-semibold text-ink-900">Change my languages</summary>
            <div className="mt-2">
              <LanguageSelector languages={languages} speak={me.speak} listen={me.listen} onChange={changeLanguages} idPrefix="lt-room" compact />
            </div>
          </details>
        </PersonPanel>
        <PersonPanel title="Other person" person={peer} speaking={peerSpeaking} stream={peerHere ? theirStream : null} languages={languages} />
      </div>

      <div className="grid gap-4 lg:grid-cols-5">
        <Card className="space-y-4 lg:col-span-2">
          <MicButton on={micOn} busy={micBusy} speaking={meSpeaking} disabled={conn.state !== 'connected' && !micOn}
            onToggle={() => (micOn ? stopMic() : startMic())} />
          {micError && <Notice kind="error">{micError}</Notice>}
          {micOn && !peerHere && <p className="text-sm text-ink-800/75">Your speech will be translated once the other person is connected.</p>}
          {error && error.code !== 'connection_lost' && <Notice kind="error">{error.message}</Notice>}
          {notice && <Notice kind="warning">{notice.message}</Notice>}
          <AudioControls
            audioOn={audioOn}
            onAudioOn={(on) => {
              setAudioOn(on)
              playerRef.current?.resume()
            }}
            volume={volume}
            onVolume={setVolume}
            onReplay={() => playerRef.current?.replay()}
            canReplay={heardAudio}
            gate={gate}
            onGate={setGate}
          />
          <p className="text-xs text-ink-800/70">
            Tip: headphones give the clearest result. Speech is translated as you talk, usually a second or two behind.
            Nothing is recorded or stored.
          </p>
        </Card>
        <Card className="lg:col-span-3">
          <LiveCaptions rows={rows} names={names} langOf={langOf} onClear={() => setRows([])} />
        </Card>
      </div>
    </div>
  )
}
