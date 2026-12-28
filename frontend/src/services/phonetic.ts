/** Display a dictionary phonetic between slashes: kən'tinju: → /kən'tinju:/. */
export function formatPhonetic(value?: string | null) {
  const text = String(value || '').trim()
  if (!text) return ''
  // Strip existing slash/bracket delimiters first so the result never doubles up.
  const core = text.replace(/^[/[]+/, '').replace(/[/\]]+$/, '').trim()
  if (!core) return text
  return `/${core}/`
}
