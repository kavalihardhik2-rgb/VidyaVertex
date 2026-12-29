import { Field, Select } from '../ui'

export const languageLabel = (l) => (l ? (l.native_name && l.native_name !== l.name ? `${l.native_name} (${l.name})` : l.name) : '')

/**
 * "I speak" and "I want to hear" pickers, limited to the languages LiveTalk supports.
 * Changing "I speak" also changes "I want to hear" while the two were the same (the usual case).
 */
export default function LanguageSelector({ languages, speak, listen, onChange, idPrefix = 'lt', disabled = false, compact = false }) {
  const options = languages.map((l) => ({ value: l.code, label: languageLabel(l) + (l.status === 'verified' ? '' : ' · not yet checked') }))
  const setSpeak = (value) => onChange({ speak: value, listen: listen === speak ? value : listen })
  return (
    <div className={`grid gap-3 ${compact ? 'sm:grid-cols-2' : 'sm:grid-cols-2'}`}>
      <Field label="I speak" htmlFor={`${idPrefix}-speak`} hint={compact ? undefined : 'The language you will talk in.'}>
        <Select id={`${idPrefix}-speak`} value={speak} onChange={setSpeak} options={options} disabled={disabled} />
      </Field>
      <Field label="I want to hear" htmlFor={`${idPrefix}-listen`} hint={compact ? undefined : 'The other person’s speech is translated into this language.'}>
        <Select id={`${idPrefix}-listen`} value={listen} onChange={(value) => onChange({ speak, listen: value })} options={options} disabled={disabled} />
      </Field>
    </div>
  )
}
