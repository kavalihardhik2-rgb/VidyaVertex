const STATES = {
  connecting: { dot: 'bg-marigold-400', label: 'Connecting…' },
  connected: { dot: 'bg-leaf-600', label: 'Connected' },
  reconnecting: { dot: 'bg-marigold-400 animate-pulse', label: 'Connection lost. Reconnecting…' },
  offline: { dot: 'bg-brick-700', label: 'You are offline. Waiting for the internet…' },
  closed: { dot: 'bg-ink-800/40', label: 'Disconnected' },
}

/** The live connection's state, announced to screen readers when it changes. */
export default function ConnectionStatus({ state, attempt }) {
  const s = STATES[state] || STATES.connecting
  return (
    <p role="status" aria-live="polite" className="inline-flex items-center gap-2 text-sm font-semibold text-ink-900">
      <span aria-hidden="true" className={`h-2.5 w-2.5 rounded-full ${s.dot}`} />
      {s.label}
      {state === 'reconnecting' && attempt > 1 ? ` (try ${attempt})` : ''}
    </p>
  )
}

const STREAM = {
  idle: 'Ready',
  connecting: 'Starting translation…',
  translating: 'Translating live',
  reconnecting: 'Translation reconnecting…',
  failed: 'Translation stopped',
}

export function streamLabel(state) {
  return STREAM[state] || STREAM.idle
}
