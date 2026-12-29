// Pure helpers for LiveTalk audio (no browser APIs), so they can be unit-tested with `node --test`.

export const INPUT_RATE = 16000
export const OUTPUT_RATE = 24000
export const FRAME_SAMPLES = 1600 // 100 ms at 16 kHz

/** 16-bit little-endian PCM (as received from the server) to the float samples Web Audio plays. */
export function pcm16ToFloat32(arrayBuffer) {
  const view = new DataView(arrayBuffer)
  const n = Math.floor(arrayBuffer.byteLength / 2)
  const out = new Float32Array(n)
  for (let i = 0; i < n; i++) out[i] = view.getInt16(i * 2, true) / 0x8000
  return out
}

/**
 * When to start the next chunk of translated speech. Chunks of one phrase play back to back with no gap; after a
 * pause (the queue ran dry) playback restarts a little ahead of "now" so the first chunk is not clipped.
 * Returns { start, newPhrase }.
 */
export function nextStartTime(now, queuedUntil, lead = 0.12) {
  if (queuedUntil < now + 0.02) return { start: now + lead, newPhrase: true }
  return { start: queuedUntil, newPhrase: false }
}

/** Is the person speaking? Loudness (RMS 0..1) with hysteresis, so the indicator does not flicker. */
export function speakingState(level, wasSpeaking, on = 0.03, off = 0.015) {
  return wasSpeaking ? level > off : level > on
}

/** Group caption events into rows: one row per speaker and phrase, with the original and the translation. */
export function addCaption(rows, msg, max = 200) {
  const id = `${msg.who}-${msg.segment}`
  const idx = rows.findIndex((r) => r.id === id)
  const field = msg.kind === 'heard' ? 'heard' : 'said'
  const langField = msg.kind === 'heard' ? 'heardLang' : 'saidLang'
  if (idx >= 0) {
    const row = rows[idx]
    const next = [...rows]
    next[idx] = { ...row, [field]: row[field] + msg.text, [langField]: row[langField] || msg.lang || null }
    return next
  }
  const row = { id, who: msg.who, heard: '', said: '', heardLang: null, saidLang: null, at: Date.now() }
  row[field] = msg.text
  row[langField] = msg.lang || null
  return [...rows, row].slice(-max)
}

/** Plain-text copy of the captions, made only when the person explicitly asks (and has consent). */
export function captionsAsText(rows, names) {
  return rows
    .map((r) => {
      const who = names[r.who] || r.who
      const lines = [`${who}:`]
      if (r.heard) lines.push(`  Said: ${r.heard.trim()}`)
      if (r.said) lines.push(`  Translation: ${r.said.trim()}`)
      return lines.join('\n')
    })
    .join('\n\n')
}

/** Room codes are 6 letters/digits; people may type them with spaces, dashes or in lower case. */
export function normaliseRoomCode(code) {
  return (code || '').toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 12)
}

/** Reconnection delay in ms for attempt 0, 1, 2 ... (1 s, 2 s, 4 s, then 8 s). */
export function reconnectDelay(attempt) {
  return Math.min(8000, 1000 * 2 ** attempt)
}
