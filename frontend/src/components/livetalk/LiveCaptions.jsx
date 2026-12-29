import { useEffect, useRef, useState } from 'react'
import { captionsAsText } from '../../services/liveTalkAudio'
import { Button } from '../ui'

/**
 * Live captions for both directions: what each person said (original) and the translation. Captions exist only in
 * this page; they are not stored anywhere unless the person downloads a copy after confirming consent.
 */
export default function LiveCaptions({ rows, names, langOf, onClear }) {
  const end = useRef(null)
  const [consent, setConsent] = useState(false)
  useEffect(() => {
    end.current?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
  }, [rows])

  const download = () => {
    const blob = new Blob([captionsAsText(rows, names)], { type: 'text/plain;charset=utf-8' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `livetalk-captions-${new Date().toISOString().slice(0, 16).replace(/[:T]/g, '-')}.txt`
    a.click()
    setTimeout(() => URL.revokeObjectURL(a.href), 1000)
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold text-ink-900">Live captions</h2>
        <Button variant="ghost" size="sm" onClick={onClear} disabled={!rows.length}>Clear captions</Button>
      </div>
      <div
        className="max-h-[26rem] min-h-40 space-y-3 overflow-y-auto rounded-xl bg-ink-50 p-3"
        aria-live="polite"
        aria-relevant="additions text"
        aria-label="Live captions"
      >
        {!rows.length && <p className="text-sm text-ink-800/70">Captions appear here while either of you talks.</p>}
        {rows.map((r) => {
          const mine = r.who === 'me'
          return (
            <div key={r.id} className={`rounded-xl border p-3 ${mine ? 'ml-6 border-ink-100 bg-white' : 'mr-6 border-marigold-100 bg-marigold-50'}`}>
              <p className="text-xs font-semibold text-ink-800/70">{names[r.who]}</p>
              {r.said && (
                <p className="text-lg font-semibold leading-snug text-ink-950" lang={langOf(r.saidLang)}>
                  {r.said.trim()}
                </p>
              )}
              {r.heard && (
                <p className="mt-0.5 text-sm text-ink-800/75" lang={langOf(r.heardLang)}>
                  <span className="sr-only">Original: </span>
                  {r.heard.trim()}
                </p>
              )}
            </div>
          )
        })}
        <div ref={end} />
      </div>
      <details className="text-sm text-ink-900">
        <summary className="cursor-pointer font-semibold">Keep a copy of the captions</summary>
        <div className="mt-2 space-y-2">
          <label className="flex items-start gap-2">
            <input type="checkbox" className="mt-1 h-4 w-4 accent-ink-900" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
            <span>The other person has agreed that I may keep a copy of this conversation.</span>
          </label>
          <Button variant="secondary" size="sm" onClick={download} disabled={!consent || !rows.length}>
            Download captions (.txt)
          </Button>
          <p className="text-xs text-ink-800/70">The file is saved only on this device. Vidya Vertex does not store conversations.</p>
        </div>
      </details>
    </div>
  )
}
