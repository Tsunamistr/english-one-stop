// Keys written by earlier versions used the legacy "linjian-" prefix.
// Reads fall back to the legacy key once and copy the value forward.
const PREFIX = 'english-one-stop-'
const LEGACY_PREFIX = 'linjian-'

function readFrom(storage: Storage, name: string, legacyName: string): string | null {
  const current = storage.getItem(PREFIX + name)
  if (current !== null) return current
  const legacy = storage.getItem(legacyName)
  if (legacy !== null) {
    try {
      storage.setItem(PREFIX + name, legacy)
    } catch {
      // A full or restricted storage still lets the legacy value apply.
    }
    return legacy
  }
  return null
}

function removeFrom(storage: Storage, name: string, legacyName: string) {
  storage.removeItem(PREFIX + name)
  storage.removeItem(legacyName)
}

export function readLocal(name: string, legacyName = `${LEGACY_PREFIX}${name}`): string | null {
  return readFrom(localStorage, name, legacyName)
}

export function writeLocal(name: string, value: string) {
  localStorage.setItem(PREFIX + name, value)
}

export function removeLocal(name: string, legacyName = `${LEGACY_PREFIX}${name}`) {
  removeFrom(localStorage, name, legacyName)
}

export function readSession(name: string, legacyName = `${LEGACY_PREFIX}${name}`): string | null {
  return readFrom(sessionStorage, name, legacyName)
}

export function writeSession(name: string, value: string) {
  sessionStorage.setItem(PREFIX + name, value)
}
