export type Day = 'MON' | 'TUE' | 'WED' | 'THU' | 'FRI'
export const DAYS: Day[] = ['MON', 'TUE', 'WED', 'THU', 'FRI']
export const DAY_NAMES: Record<Day, string> = {
  MON: 'Monday',
  TUE: 'Tuesday',
  WED: 'Wednesday',
  THU: 'Thursday',
  FRI: 'Friday',
}
export const DAY_START = '08:30'
export const DAY_END = '17:35'

export interface Ref {
  id: number
  name: string
}

export interface Faculty {
  id: number
  name: string
  is_active: boolean
  created_at: string
  classroom_count: number
}

export interface Classroom {
  id: number
  name: string
  capacity: number
  faculty_id: number | null
  faculty: Ref | null
  is_shared: boolean
  is_active: boolean
  created_at: string
}

export interface Teacher {
  id: number
  name: string
  is_active: boolean
  created_at: string
}

export interface Lecture {
  id: number
  subject_name: string
  teacher: Ref
  faculty: Ref
  student_count: number
  day: Day
  start_time: string
  end_time: string
  status: 'assigned' | 'unassigned'
  classroom: { id: number; name: string; capacity: number } | null
  created_at: string
  updated_at: string
}

export interface ConflictInfo {
  lecture_id: number
  subject_name: string
  teacher: string
  faculty: string
  day: Day
  start_time: string
  end_time: string
  overlap: string
}

export interface RoomOption {
  classroom: { id: number; name: string; capacity: number; is_shared: boolean; faculty: Ref | null }
  is_own_faculty: boolean
  shortfall: number
  spare_seats: number
  conflicts: ConflictInfo[]
  is_current: boolean
}

export interface Recommendations {
  lecture: Lecture
  suitable: RoomOption[]
  undersized: RoomOption[]
  with_conflict: RoomOption[]
}

export interface Warning {
  type: 'capacity' | 'classroom_conflict' | 'faculty'
  message: string
  shortfall?: number
  capacity?: number
  student_count?: number
  conflicts?: ConflictInfo[]
}

export interface HistoryItem {
  id: number
  action_type: 'ALLOCATE' | 'CHANGE' | 'CANCEL' | 'REVALIDATE_KEEP'
  action_timestamp: string
  lecture_id: number
  lecture: string
  day: Day
  time: string
  previous_classroom: string | null
  new_classroom: string | null
  conflict_override: boolean
  capacity_acknowledged: boolean
  administrator: string
  note: string | null
}

export interface Timetable {
  view: 'faculty' | 'classroom' | 'teacher'
  id: number
  title: string
  subtitle: string
  day_start: string
  day_end: string
  days: {
    day: Day
    lectures: Lecture[]
    free_slots: { start: string; end: string }[] | null
    booked_minutes: number | null
  }[]
  total: number
  assigned: number
  unassigned: number
}
