// LiveTalk frontend tests (run with `npm test`, Node's built-in test runner; no browser needed).
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import {
  addCaption, captionsAsText, nextStartTime, normaliseRoomCode, pcm16ToFloat32, reconnectDelay, speakingState,
} from '../src/services/liveTalkAudio.js'

// Run the real AudioWorklet file with stand-ins for the audio-thread globals.
function loadWorklet(rate) {
  const source = readFileSync(new URL('../public/livetalk-capture-worklet.js', import.meta.url), 'utf8')
  let Processor
  class AudioWorkletProcessor {
    constructor() {
      this.port = { messages: [], postMessage(msg) { this.messages.push(msg) } }
    }
  }
  new Function('AudioWorkletProcessor', 'registerProcessor', 'sampleRate', source)(
    AudioWorkletProcessor, (name, cls) => { Processor = cls }, rate,
  )
  return Processor
}

function sine(rate, seconds, freq = 440, amp = 0.5) {
  const out = new Float32Array(Math.round(rate * seconds))
  for (let i = 0; i < out.length; i++) out[i] = amp * Math.sin((2 * Math.PI * freq * i) / rate)
  return out
}

function feed(proc, samples, block = 128) {
  for (let i = 0; i < samples.length; i += block) proc.process([[samples.subarray(i, i + block)]])
}

for (const rate of [48000, 44100, 16000, 8000]) {
  test(`worklet turns ${rate} Hz microphone audio into 100 ms frames of 16 kHz PCM16`, () => {
    const Processor = loadWorklet(rate)
    const proc = new Processor({ processorOptions: { targetRate: 16000, frameSamples: 1600 } })
    feed(proc, sine(rate, 1.0))
    const frames = proc.port.messages
    assert.equal(frames.length, 10) // 1 s of audio = 10 frames of 100 ms
    for (const f of frames) {
      assert.equal(f.pcm.byteLength, 3200) // 1600 samples x 2 bytes
      assert.ok(f.level > 0.3 && f.level < 0.4, `RMS of a 0.5 sine is ~0.35, got ${f.level}`)
    }
    const pcm = new Int16Array(frames[5].pcm)
    const peak = Math.max(...pcm.map(Math.abs))
    assert.ok(peak > 14000 && peak <= 16500, `peak ${peak}`)
  })
}

test('worklet clips out-of-range samples instead of wrapping around', () => {
  const Processor = loadWorklet(16000)
  const proc = new Processor({ processorOptions: { targetRate: 16000, frameSamples: 1600 } })
  feed(proc, new Float32Array(1600).fill(3))
  const pcm = new Int16Array(proc.port.messages[0].pcm)
  assert.equal(pcm[0], 32767)
})

test('pcm16ToFloat32 decodes little-endian 16-bit samples', () => {
  const buf = new ArrayBuffer(6)
  const v = new DataView(buf)
  v.setInt16(0, 16384, true)
  v.setInt16(2, -32768, true)
  v.setInt16(4, 0, true)
  assert.deepEqual(Array.from(pcm16ToFloat32(buf)), [0.5, -1, 0])
})

test('playback: chunks of a phrase follow each other; after a pause a new phrase starts just ahead of now', () => {
  assert.deepEqual(nextStartTime(10, 0), { start: 10.12, newPhrase: true })
  assert.deepEqual(nextStartTime(10, 10.5), { start: 10.5, newPhrase: false }) // queued: no gap, no overlap
  assert.deepEqual(nextStartTime(10, 9.0), { start: 10.12, newPhrase: true }) // queue ran dry
})

test('speaking indicator has hysteresis', () => {
  assert.equal(speakingState(0.02, false), false)
  assert.equal(speakingState(0.04, false), true)
  assert.equal(speakingState(0.02, true), true)
  assert.equal(speakingState(0.01, true), false)
})

test('captions are grouped per speaker and phrase, original and translation together', () => {
  let rows = []
  rows = addCaption(rows, { who: 'me', segment: 1, kind: 'heard', text: 'Good morning', lang: 'en' })
  rows = addCaption(rows, { who: 'me', segment: 1, kind: 'said', text: 'ಶುಭೋದಯ', lang: 'kn' })
  rows = addCaption(rows, { who: 'me', segment: 1, kind: 'heard', text: ' class.', lang: 'en' })
  rows = addCaption(rows, { who: 'peer', segment: 1, kind: 'heard', text: 'ನಮಸ್ಕಾರ', lang: 'kn' })
  assert.equal(rows.length, 2)
  assert.equal(rows[0].heard, 'Good morning class.')
  assert.equal(rows[0].said, 'ಶುಭೋದಯ')
  assert.equal(rows[0].saidLang, 'kn')
  assert.equal(rows[1].who, 'peer')
  const text = captionsAsText(rows, { me: 'Asha', peer: 'Ravi' })
  assert.match(text, /Asha:\n {2}Said: Good morning class\.\n {2}Translation: ಶುಭೋದಯ/)
})

test('caption history is capped', () => {
  let rows = []
  for (let i = 0; i < 250; i++) rows = addCaption(rows, { who: 'me', segment: i, kind: 'said', text: 'x' })
  assert.equal(rows.length, 200)
})

test('room codes are normalised', () => {
  assert.equal(normaliseRoomCode(' ab-c 12 3 '), 'ABC123')
  assert.equal(normaliseRoomCode(null), '')
})

test('reconnection backs off to 8 seconds', () => {
  assert.deepEqual([0, 1, 2, 3, 4, 9].map(reconnectDelay), [1000, 2000, 4000, 8000, 8000, 8000])
})
