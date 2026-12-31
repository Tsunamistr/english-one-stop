// Shared AudioContext for AI Tutor. Creating/resuming it inside the click that
// enters the room lets the opening line play without an extra user gesture.
let context: AudioContext | null = null

function AudioContextCtor(): typeof AudioContext | null {
  if (typeof window === 'undefined') return null
  const candidate = window.AudioContext || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext
  return candidate || null
}

export function primeTutorAudio(): AudioContext | null {
  const Ctor = AudioContextCtor()
  if (!Ctor) return null
  if (!context) context = new Ctor({ latencyHint: 'interactive' })
  if (context.state === 'suspended') void context.resume().catch(() => undefined)
  return context
}

export function getTutorAudio(): AudioContext | null {
  const Ctor = AudioContextCtor()
  if (!Ctor) return null
  if (!context) context = new Ctor({ latencyHint: 'interactive' })
  return context
}
