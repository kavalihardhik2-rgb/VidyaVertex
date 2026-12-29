// LiveTalk browser side: room API calls, the WebSocket session (with automatic reconnection), microphone capture
// and playback of translated speech. No API keys are used or stored here: the server talks to the translation
// provider. Audio is streamed only, never saved.
import { EDUCATION_API_BASE_URL } from './config'
import { createClient } from './httpClient'
import { FRAME_SAMPLES, INPUT_RATE, OUTPUT_RATE, nextStartTime, pcm16ToFloat32, reconnectDelay } from './liveTalkAudio'

// A plain static file (public/), not bundled: audio worklets must load from a real URL.
const WORKLET_URL = `${import.meta.env.BASE_URL || '/'}livetalk-capture-worklet.js`

const client = createClient({
  baseUrl: EDUCATION_API_BASE_URL,
  prefix: '/api/livetalk',
  service: 'education',
  downMessage: 'The Vidya Vertex backend is not reachable, so LiveTalk cannot start. Start the unified server on port 8000.',
})

export const liveTalkApi = {
  config: () => client.get('/config'),
  createRoom: (body) => client.post('/rooms', body),
  joinRoom: (code, body) => client.post(`/rooms/${encodeURIComponent(code)}/join`, body),
}

export function socketUrl(roomId) {
  const url = new URL(`/api/livetalk/ws/${encodeURIComponent(roomId)}`, EDUCATION_API_BASE_URL || window.location.origin)
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
  return url.toString()
}

/** What this browser is missing for LiveTalk, as messages a person can act on. Empty when everything works. */
export function browserProblems() {
  const problems = []
  if (typeof window === 'undefined') return problems
  if (!window.isSecureContext) {
    problems.push('Browsers only allow the microphone on secure pages. On this computer open http://localhost:5173/livetalk; ' +
      'on another device use the https:// address of this app.')
  }
  if (!navigator.mediaDevices?.getUserMedia) problems.push('This browser cannot use a microphone. Try a recent Chrome, Edge, Firefox or Safari.')
  if (!window.AudioWorkletNode || !window.AudioContext) problems.push('This browser cannot process live audio. Try a recent Chrome, Edge, Firefox or Safari.')
  if (!window.WebSocket) problems.push('This browser does not support live connections (WebSocket).')
  return problems
}

// Close codes the server uses when reconnecting would not help.
const FINAL_CLOSE = new Set([4000, 4401, 4404, 4409])
const MAX_RECONNECTS = 6

/**
 * One person's live connection to a room. Calls onMessage(msg) for JSON events, onAudio(arrayBuffer) for translated
 * speech, and onState({state, attempt}) with: connecting | connected | reconnecting | offline | closed.
 */
export class LiveTalkSession {
  constructor({ roomId, token, onMessage, onAudio, onState }) {
    Object.assign(this, { roomId, token, onMessage, onAudio, onState })
    this.ws = null
    this.attempt = 0
    this.stopped = false
    this.timer = null
    this.ping = null
    this.handleOnline = () => {
      if (!this.stopped && (!this.ws || this.ws.readyState > 1)) {
        clearTimeout(this.timer)
        this.open()
      }
    }
    this.handleOffline = () => this.onState({ state: 'offline' })
    window.addEventListener('online', this.handleOnline)
    window.addEventListener('offline', this.handleOffline)
  }

  open() {
    if (this.stopped) return
    this.onState({ state: this.attempt ? 'reconnecting' : 'connecting', attempt: this.attempt })
    let ws
    try {
      ws = new WebSocket(socketUrl(this.roomId))
    } catch {
      this.retry()
      return
    }
    ws.binaryType = 'arraybuffer'
    this.ws = ws
    ws.onopen = () => ws.send(JSON.stringify({ type: 'hello', token: this.token }))
    ws.onmessage = (ev) => {
      if (typeof ev.data !== 'string') {
        this.onAudio(ev.data)
        return
      }
      let msg
      try {
        msg = JSON.parse(ev.data)
      } catch {
        return
      }
      if (msg.type === 'welcome') {
        this.attempt = 0
        this.onState({ state: 'connected' })
        clearInterval(this.ping)
        this.ping = setInterval(() => this.send({ type: 'ping' }), 20000)
      }
      this.onMessage(msg)
    }
    ws.onclose = (ev) => {
      clearInterval(this.ping)
      if (this.ws !== ws) return
      if (this.stopped || FINAL_CLOSE.has(ev.code)) {
        this.stopped = true
        this.onState({ state: 'closed', code: ev.code })
        return
      }
      this.retry()
    }
  }

  retry() {
    if (this.attempt >= MAX_RECONNECTS) {
      this.stopped = true
      this.onState({ state: 'closed', code: 'gave_up' })
      return
    }
    const delay = reconnectDelay(this.attempt++)
    this.onState({ state: navigator.onLine === false ? 'offline' : 'reconnecting', attempt: this.attempt, delay })
    this.timer = setTimeout(() => this.open(), delay)
  }

  get ready() {
    return this.ws?.readyState === WebSocket.OPEN
  }

  send(msg) {
    if (this.ready) this.ws.send(JSON.stringify(msg))
  }

  sendAudio(buffer) {
    // Drop audio rather than queue it when the connection is busy: late speech is worse than a short gap.
    if (this.ready && this.ws.bufferedAmount < 64000) this.ws.send(buffer)
  }

  close(end = true) {
    if (end) this.send({ type: 'end' })
    this.stopped = true
    clearTimeout(this.timer)
    clearInterval(this.ping)
    window.removeEventListener('online', this.handleOnline)
    window.removeEventListener('offline', this.handleOffline)
    const ws = this.ws
    this.ws = null
    if (ws && ws.readyState <= 1) setTimeout(() => ws.close(1000), end ? 150 : 0)
  }
}

const MIC_ERRORS = {
  NotAllowedError: 'Microphone permission was refused. Allow the microphone for this site in the browser (the icon in the address bar) and try again.',
  SecurityError: 'The browser blocked the microphone on this page. Open the app on localhost or an https:// address.',
  NotFoundError: 'No microphone was found. Connect one and try again.',
  NotReadableError: 'The microphone is being used by another app. Close that app and try again.',
  OverconstrainedError: 'The microphone could not be set up. Try another microphone.',
  AbortError: 'The microphone stopped unexpectedly. Try again.',
}

export function microphoneErrorMessage(err) {
  return MIC_ERRORS[err?.name] || `The microphone could not be started (${err?.message || 'unknown error'}).`
}

/** Microphone -> 16 kHz PCM16 frames of 100 ms. Permission is asked only when start() is called. */
export class MicCapture {
  async start({ onFrame, onEnded }) {
    this.stream = await navigator.mediaDevices.getUserMedia({
      // Echo cancellation keeps the translated speech coming out of the speaker from being sent back.
      audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
    })
    try {
      this.ctx = new AudioContext()
      await this.ctx.audioWorklet.addModule(WORKLET_URL)
      this.source = this.ctx.createMediaStreamSource(this.stream)
      this.node = new AudioWorkletNode(this.ctx, 'vidya-capture', {
        processorOptions: { targetRate: INPUT_RATE, frameSamples: FRAME_SAMPLES },
      })
      this.node.port.onmessage = (e) => onFrame(e.data.pcm, e.data.level)
      // A silent output keeps the worklet running in every browser without playing the microphone back.
      this.mute = this.ctx.createGain()
      this.mute.gain.value = 0
      this.source.connect(this.node).connect(this.mute).connect(this.ctx.destination)
      if (this.ctx.state === 'suspended') await this.ctx.resume()
    } catch (err) {
      this.stop()
      throw err
    }
    this.stream.getAudioTracks().forEach((t) => {
      t.onended = () => onEnded?.()
    })
  }

  stop() {
    this.stream?.getTracks().forEach((t) => t.stop())
    try {
      this.source?.disconnect()
      this.node?.disconnect()
      this.mute?.disconnect()
    } catch {
      /* already disconnected */
    }
    if (this.node) this.node.port.onmessage = null
    this.ctx?.close().catch(() => {})
    this.stream = this.ctx = this.source = this.node = this.mute = null
  }
}

/**
 * Plays translated speech (PCM16 24 kHz) in arrival order with no gaps inside a phrase. Each chunk is played once;
 * the last phrase is kept so it can be replayed on request.
 */
export class TranslatedAudioPlayer {
  constructor() {
    this.ctx = new AudioContext()
    this.gain = this.ctx.createGain()
    this.gain.connect(this.ctx.destination)
    this.queuedUntil = 0
    this.lastPhrase = []
    this.phrase = []
    this.volume = 1
    this.muted = false
    this.sources = new Set()
  }

  resume() {
    if (this.ctx.state === 'suspended') return this.ctx.resume()
    return Promise.resolve()
  }

  get playing() {
    return this.ctx.currentTime < this.queuedUntil
  }

  schedule(samples) {
    const buffer = this.ctx.createBuffer(1, samples.length, OUTPUT_RATE)
    buffer.copyToChannel(samples, 0)
    const { start, newPhrase } = nextStartTime(this.ctx.currentTime, this.queuedUntil)
    const src = this.ctx.createBufferSource()
    src.buffer = buffer
    src.connect(this.gain)
    src.onended = () => this.sources.delete(src)
    this.sources.add(src)
    src.start(start)
    this.queuedUntil = start + buffer.duration
    return newPhrase
  }

  enqueue(arrayBuffer) {
    const samples = pcm16ToFloat32(arrayBuffer)
    if (!samples.length) return
    if (this.schedule(samples) && this.phrase.length) {
      this.lastPhrase = this.phrase
      this.phrase = []
    }
    this.phrase.push(samples)
    if (this.phrase.length > 600) this.phrase.shift() // keep at most about a minute
  }

  /** Play the most recent phrase again, after anything still queued. */
  replay() {
    const phrase = this.phrase.length ? this.phrase : this.lastPhrase
    this.resume()
    phrase.forEach((samples) => this.schedule(samples))
  }

  setVolume(v) {
    this.volume = v
    this.applyGain()
  }

  setMuted(m) {
    this.muted = m
    this.applyGain()
  }

  applyGain() {
    this.gain.gain.setTargetAtTime(this.muted ? 0 : this.volume, this.ctx.currentTime, 0.02)
  }

  stopAll() {
    this.sources.forEach((s) => {
      try {
        s.stop()
      } catch {
        /* already stopped */
      }
    })
    this.sources.clear()
    this.queuedUntil = 0
  }

  close() {
    this.stopAll()
    this.ctx.close().catch(() => {})
  }
}
