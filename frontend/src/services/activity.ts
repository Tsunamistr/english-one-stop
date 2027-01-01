import { reactive } from 'vue'
import { get, post } from '../api'

export type ActivitySummary = {
  today: string
  current_streak: number
  longest_streak: number
  total_days: number
  window_days: number
  weeks: number
  window_start: string
  window_end: string
  days: string[]
  month_days: string[]
}

export type ActivityYear = {
  year: number
  days: string[]
}

export async function loadActivityYear(year: number): Promise<ActivityYear> {
  return get<ActivityYear>(`/activity/year?year=${year}`)
}

const state = reactive({
  summary: null as ActivitySummary | null,
  loading: false,
  error: '',
})

let pending: Promise<void> | null = null
let pendingDay = ''

/** Local calendar day as YYYY-MM-DD (never UTC, so late-night visits stay on the right day). */
export function localDayString(value = new Date()): string {
  const year = value.getFullYear()
  const month = String(value.getMonth() + 1).padStart(2, '0')
  const day = String(value.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

export function useActivity() {
  async function checkIn(): Promise<void> {
    const day = localDayString()
    if (state.summary?.today === day) return
    if (pending && pendingDay === day) return pending
    pendingDay = day
    state.loading = true
    state.error = ''
    pending = (async () => {
      try {
        const result = await post<ActivitySummary>('/activity/check-in', { day })
        state.summary = result
        state.error = ''
      } catch {
        // The app remains usable if local check-in fails; keep the previous day's card
        // if there was one and retry silently on the next day rollover or page load.
        state.error = 'check_in_failed'
      } finally {
        if (pendingDay === day) {
          state.loading = false
          pending = null
          pendingDay = ''
        }
      }
    })()
    return pending
  }

  return { activity: state, checkIn }
}
