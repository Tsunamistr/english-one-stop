// Two-note "ding-dong" bell played when a word is marked as known.
// Synthesised with Web Audio so the feedback stays offline-friendly (no audio
// asset to ship) and can be tuned without touching the study flow.

let shared: AudioContext | null = null

function audioContext(): AudioContext | null {
  if (shared) return shared
  if (typeof window === 'undefined') return null
  const Ctor = window.AudioContext
    || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext
  if (!Ctor) return null
  try {
    shared = new Ctor()
  } catch {
    shared = null
  }
  return shared
}

/** Prime the audio graph from the click/keypress so the chime is allowed to play. */
export function unlockFeedbackSound() {
  const ctx = audioContext()
  if (!ctx) return
  if (ctx.state === 'suspended') void ctx.resume().catch(() => {})
}

function strike(ctx: AudioContext, frequency: number, at: number, peak: number, decay: number) {
  const envelope = ctx.createGain()
  envelope.gain.setValueAtTime(0.0001, at)
  envelope.gain.exponentialRampToValueAtTime(peak, at + 0.004)
  envelope.gain.exponentialRampToValueAtTime(0.0001, at + decay)
  envelope.connect(ctx.destination)

  // Triangle fundamental for a soft body; two quiet sine partials give the
  // glassy "ding" edge without turning into a harsh beep.
  const partials: Array<[number, number, OscillatorType]> = [
    [1, 1, 'triangle'],
    [2, 0.22, 'sine'],
    [3.01, 0.07, 'sine'],
  ]
  for (const [ratio, level, type] of partials) {
    const osc = ctx.createOscillator()
    const gain = ctx.createGain()
    osc.type = type
    osc.frequency.setValueAtTime(frequency * ratio, at)
    gain.gain.setValueAtTime(level, at)
    osc.connect(gain)
    gain.connect(envelope)
    osc.start(at)
    osc.stop(at + decay + 0.03)
  }
}

/** Crisp descending third: ding (B5) then dong (G5). */
export function playKnownChime() {
  const ctx = audioContext()
  if (!ctx) return
  if (ctx.state === 'suspended') void ctx.resume().catch(() => {})
  try {
    const at = ctx.currentTime + 0.02
    strike(ctx, 987.77, at, 0.13, 0.32)
    strike(ctx, 783.99, at + 0.13, 0.12, 0.55)
  } catch {
    // Sound is a progressive enhancement; never block rating a word on it.
  }
}
