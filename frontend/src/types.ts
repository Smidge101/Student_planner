// Shapes returned by the Django API.

export type ThemeMode = 'light' | 'dark'

export type PastelColor =
  | 'pink'
  | 'peach'
  | 'butter'
  | 'mint'
  | 'sky'
  | 'periwinkle'
  | 'lavender'
  | 'lilac'

export interface Me {
  id: number
  username: string
  email: string
  full_name: string
  display_name: string
  profile: {
    timezone: string
    theme_mode: ThemeMode
    accent_color: PastelColor
    email_reminders: boolean
    reminder_hours_before: number
    event_reminders: boolean
    event_reminder_minutes_before: number
    email_verified: boolean
    is_demo: boolean
    tour_done: boolean
  }
  xp: number
  level: number
  level_xp: number
  next_level_xp: number
}

export interface CourseRef {
  id: number
  name: string
  color: PastelColor
}

export interface DashboardTask {
  id: number
  title: string
  kind: 'homework' | 'quiz' | 'exam'
  due_at: string
  overdue: boolean
  xp: number
  course: CourseRef | null
}

export interface DashboardEvent {
  id: number
  title: string
  location: string
  start_at: string
  end_at: string
  course: CourseRef | null
}

export interface UnlockedAchievement {
  slug: string
  name: string
  description: string
  unlocked_at: string
}

export interface Dashboard {
  upcoming_tasks: DashboardTask[]
  upcoming_events: DashboardEvent[]
  achievements: UnlockedAchievement[]
  has_courses: boolean
}

export interface Meeting {
  weekday: number // 0 = Monday … 6 = Sunday
  start_time: string // "10:00:00"
  end_time: string
  location: string
}

export interface Course {
  id: number
  name: string
  color: PastelColor
  term: number | null
  meetings: Meeting[]
  open_tasks: number
  created_at: string
}

export type TaskKind = 'homework' | 'quiz' | 'exam'

export interface Assignment {
  id: number
  course: number | null
  title: string
  description: string
  kind: TaskKind
  due_at: string
  completed_at: string | null
  xp: number
  created_at: string
  reminder_hours: number | null // null = my default, 0 = none
}

export interface NewAchievement {
  slug: string
  name: string
  description: string
}

export interface CalendarEvent {
  id: number
  course: number | null
  title: string
  description: string
  location: string
  start_at: string
  end_at: string
  completed_at: string | null
  xp: number
  created_at: string
  reminder_minutes: number | null // null = my default, 0 = none
}

export interface AchievementStatus {
  slug: string | null // null while a hidden achievement is still secret
  name: string
  description: string
  hidden: boolean
  unlocked: boolean
  unlocked_at: string | null
  progress: { current: number; target: number } | null
}

export interface ProgressSummary {
  tasks_completed: number
  events_completed: number
  xp_earned: number
  pomodoro_minutes: number
  xp_values: Record<'homework' | 'quiz' | 'exam' | 'event', number>
  recent_xp: { id: number; amount: number; label: string; created_at: string }[]
}

export interface PomodoroSession {
  id: number
  work_minutes: number
  break_minutes: number
  planned_sets: number
  completed_sets: number
  started_at: string
  ended_at: string | null
  stopped_early: boolean
  block_xp: number
  bonus_xp: number
}

export interface Term {
  id: number
  name: string
  start_date: string // "2026-08-24"
  end_date: string
}

export type ReportKind = 'bug' | 'question' | 'idea'

export interface BugReport {
  id: number
  kind: ReportKind
  message: string
  page: string
  created_at: string
}
