import { Button } from '../ui'

/** The big microphone button. The browser asks for microphone permission only when it is first pressed. */
export function MicButton({ on, busy, disabled, onToggle, speaking }) {
  return (
    <button
      type="button"
      onClick={onToggle}
      disabled={disabled || busy}
      aria-pressed={on}
      className={`flex min-h-20 w-full items-center justify-center gap-3 rounded-2xl px-6 py-4 text-xl font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${
        on ? 'bg-brick-700 text-white hover:bg-brick-700/90' : 'bg-ink-900 text-white hover:bg-ink-800'
      }`}
    >
      <span aria-hidden="true" className={`relative flex h-10 w-10 items-center justify-center rounded-full ${on ? 'bg-white/20' : 'bg-white/15'}`}>
        {on && speaking && <span className="absolute inset-0 animate-ping rounded-full bg-white/40" />}
        <svg viewBox="0 0 24 24" className="h-6 w-6" fill="currentColor" aria-hidden="true">
          <path d="M12 14a3 3 0 0 0 3-3V5a3 3 0 1 0-6 0v6a3 3 0 0 0 3 3Zm5-3a5 5 0 0 1-10 0H5a7 7 0 0 0 6 6.92V21h2v-3.08A7 7 0 0 0 19 11h-2Z" />
        </svg>
      </span>
      {busy ? 'Starting microphone…' : on ? 'Pause my microphone' : 'Start talking'}
    </button>
  )
}

/** Translated-speech controls: sound on/off, volume, replay, and the feedback guard for speakers. */
export default function AudioControls({ audioOn, onAudioOn, volume, onVolume, onReplay, canReplay, gate, onGate }) {
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <Button variant={audioOn ? 'secondary' : 'accent'} size="sm" onClick={() => onAudioOn(!audioOn)} aria-pressed={!audioOn}>
          {audioOn ? 'Mute translated speech' : 'Unmute translated speech'}
        </Button>
        <Button variant="secondary" size="sm" onClick={onReplay} disabled={!canReplay}>
          ↺ Replay last translation
        </Button>
      </div>
      <label className="flex items-center gap-3 text-sm font-semibold text-ink-900">
        Volume
        <input
          type="range"
          min="0"
          max="1"
          step="0.05"
          value={volume}
          onChange={(e) => onVolume(Number(e.target.value))}
          className="w-40 accent-ink-900"
          aria-valuetext={`${Math.round(volume * 100)}%`}
        />
      </label>
      <label className="flex items-start gap-2 text-sm text-ink-900">
        <input type="checkbox" className="mt-1 h-4 w-4 accent-ink-900" checked={gate} onChange={(e) => onGate(e.target.checked)} />
        <span>
          <span className="font-semibold">Pause my microphone while a translation is playing.</span>{' '}
          Keep this on when using a speaker, so the translation is not picked up and sent back. With headphones you can
          turn it off and both talk at the same time.
        </span>
      </label>
    </div>
  )
}
