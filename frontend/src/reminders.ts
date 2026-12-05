// "Remind me" choices for tasks and events. null = use my default from
// Settings, 0 = no reminder. Must match the server's lists.

export const TASK_REMINDER_HOURS = [1, 3, 6, 12, 24, 48]
export const EVENT_REMINDER_MINUTES = [15, 30, 60, 120, 1440]

export function hoursLabel(h: number) {
  if (h === 1) return '1 hour'
  if (h < 24) return `${h} hours`
  return h === 24 ? '1 day' : `${h / 24} days`
}

export function minutesLabel(m: number) {
  if (m < 60) return `${m} minutes`
  return hoursLabel(m / 60)
}

/** <select> values are strings: '' = default, '0' = none, else the number. */
export function toSelect(value: number | null | undefined) {
  return value === null || value === undefined ? '' : String(value)
}

export function fromSelect(value: string): number | null {
  return value === '' ? null : Number(value)
}
