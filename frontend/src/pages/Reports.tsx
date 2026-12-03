import { useQuery } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'
import { api } from '../api/client'
import { useClassrooms, useFaculties, useTeachers } from '../api/hooks'
import { DAYS, DAY_NAMES, type Day } from '../api/types'
import { Empty, ErrorBox, Loading, PageHead } from '../components/ui'

type Filter = 'faculty_id' | 'teacher_id' | 'classroom_id' | 'day'

interface LectureRow {
  lecture_id: number
  subject_name: string
  faculty: string
  teacher: string
  day: Day
  start_time: string
  end_time: string
  student_count: number
  status: 'assigned' | 'unassigned'
  classroom: string | null
  capacity: number | null
  shortfall?: number
  acknowledged?: boolean
}

const REPORTS: { key: string; label: string; path: string; filters: Filter[] }[] = [
  { key: 'faculty', label: 'Faculty allocation', path: 'faculty-allocation', filters: ['faculty_id'] },
  { key: 'util', label: 'Classroom utilization', path: 'classroom-utilization', filters: ['faculty_id', 'classroom_id', 'day'] },
  { key: 'teacher', label: 'Teacher schedules', path: 'teacher-schedule', filters: ['teacher_id', 'day'] },
  { key: 'weekly', label: 'Weekly allocation', path: 'weekly-allocation', filters: ['faculty_id', 'teacher_id', 'classroom_id', 'day'] },
  { key: 'status', label: 'Assigned / unassigned', path: 'assignment-status', filters: ['faculty_id', 'teacher_id', 'day'] },
  { key: 'capacity', label: 'Capacity mismatches', path: 'capacity-mismatch', filters: ['faculty_id', 'classroom_id', 'day'] },
  { key: 'conflicts', label: 'Classroom conflicts', path: 'classroom-conflicts', filters: ['faculty_id', 'classroom_id', 'day'] },
]

function LectureTable({ rows, extra }: { rows: LectureRow[]; extra?: (r: LectureRow) => ReactNode }) {
  if (!rows.length) return <Empty>No lectures match.</Empty>
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Day</th>
            <th>Time</th>
            <th>Subject</th>
            <th>Teacher</th>
            <th>Faculty</th>
            <th className="num">Students</th>
            <th>Classroom</th>
            {extra && <th />}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.lecture_id}>
              <td>{DAY_NAMES[r.day]}</td>
              <td className="nowrap">{r.start_time}–{r.end_time}</td>
              <td>{r.subject_name}</td>
              <td>{r.teacher}</td>
              <td>{r.faculty}</td>
              <td className="num">{r.student_count}</td>
              <td>
                {r.classroom ? (
                  <span className="badge badge-success">✓ {r.classroom} ({r.capacity})</span>
                ) : (
                  <span className="badge badge-warning">Unassigned</span>
                )}
              </td>
              {extra && <td>{extra(r)}</td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function ReportBody({ kind, data }: { kind: string; data: any }) {
  switch (kind) {
    case 'faculty':
      return data.length ? (
        <table>
          <thead>
            <tr>
              <th>Faculty</th><th className="num">Own rooms</th><th className="num">Lectures</th>
              <th className="num">Assigned</th><th className="num">Unassigned</th>
              <th className="num">In own rooms</th><th className="num">In shared rooms</th><th className="num">Rooms used</th>
            </tr>
          </thead>
          <tbody>
            {data.map((r: any) => (
              <tr key={r.faculty_id}>
                <td>{r.faculty}{!r.is_active && <span className="badge" style={{ marginLeft: 6 }}>Inactive</span>}</td>
                <td className="num">{r.own_classrooms}</td><td className="num">{r.lectures}</td>
                <td className="num">{r.assigned}</td><td className="num">{r.unassigned}</td>
                <td className="num">{r.in_own_classrooms}</td><td className="num">{r.in_shared_classrooms}</td>
                <td className="num">{r.classrooms_used}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : <Empty>No faculties.</Empty>
    case 'util':
      return (
        <>
          <div className="row" style={{ marginBottom: 12 }}>
            <span className="muted">Overall utilization</span>
            <b>{data.overall_utilization_pct}%</b>
            <span className="muted small">(booked minutes ÷ available minutes, 08:30–17:35)</span>
          </div>
          {data.rows.length ? (
            <table>
              <thead>
                <tr>
                  <th>Classroom</th><th>Belongs to</th><th className="num">Capacity</th><th className="num">Lectures</th>
                  <th className="num">Booked (h)</th><th>Utilization</th><th className="num">Avg seat occupancy</th>
                </tr>
              </thead>
              <tbody>
                {data.rows.map((r: any) => (
                  <tr key={r.classroom_id}>
                    <td>{r.classroom}</td><td>{r.faculty}</td><td className="num">{r.capacity}</td>
                    <td className="num">{r.lectures}</td>
                    <td className="num">{(r.booked_minutes / 60).toFixed(1)}</td>
                    <td>
                      <div className="row">
                        <div className="bar"><div style={{ width: `${Math.min(100, r.utilization_pct)}%` }} /></div>
                        <span className="small">{r.utilization_pct}%</span>
                      </div>
                    </td>
                    <td className="num">{r.avg_seat_occupancy_pct == null ? '—' : `${r.avg_seat_occupancy_pct}%`}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : <Empty>No active classrooms.</Empty>}
        </>
      )
    case 'status':
      return (
        <>
          <div className="row" style={{ marginBottom: 12 }}>
            <span className="badge badge-success">{data.assigned} assigned</span>
            <span className="badge badge-warning">{data.unassigned} unassigned</span>
          </div>
          <LectureTable rows={data.rows} />
        </>
      )
    case 'capacity':
      return (
        <LectureTable
          rows={data}
          extra={(r) => (
            <span className="row" style={{ gap: 4 }}>
              <span className="badge badge-danger">{r.shortfall} short</span>
              {r.acknowledged && <span className="badge">Acknowledged</span>}
            </span>
          )}
        />
      )
    case 'conflicts':
      return data.length ? (
        <table>
          <thead>
            <tr><th>Classroom</th><th>Day</th><th>Overlap</th><th>First lecture</th><th>Second lecture</th></tr>
          </thead>
          <tbody>
            {data.map((r: any, i: number) => (
              <tr key={i}>
                <td>{r.classroom}</td><td>{DAY_NAMES[r.day as Day]}</td>
                <td><span className="badge badge-danger">{r.overlap}</span></td>
                <td>{r.first.subject_name} <span className="muted small">{r.first.start_time}–{r.first.end_time} · {r.first.teacher}</span></td>
                <td>{r.second.subject_name} <span className="muted small">{r.second.start_time}–{r.second.end_time} · {r.second.teacher}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : <Empty>No classroom is double-booked. ✓</Empty>
    default:
      return <LectureTable rows={data} />
  }
}

export default function Reports() {
  const [kind, setKind] = useState('faculty')
  const [f, setF] = useState<Record<Filter, string>>({ faculty_id: '', teacher_id: '', classroom_id: '', day: '' })
  const report = REPORTS.find((r) => r.key === kind)!
  const query = Object.fromEntries(report.filters.map((k) => [k, f[k]]))
  const q = useQuery({
    queryKey: ['report', report.path, query],
    queryFn: () => api.get<unknown>(`/api/reports/${report.path}`, query),
  })
  const faculties = useFaculties()
  const teachers = useTeachers()
  const classrooms = useClassrooms()

  const select = (key: Filter, label: string, opts: { id: number | string; name: string }[] | undefined) =>
    report.filters.includes(key) && (
      <label className="field" key={key}>
        <span>{label}</span>
        <select value={f[key]} onChange={(e) => setF({ ...f, [key]: e.target.value })}>
          <option value="">All</option>
          {opts?.map((o) => (
            <option key={o.id} value={o.id}>{o.name}</option>
          ))}
        </select>
      </label>
    )

  return (
    <div>
      <PageHead title="Reports" sub="Classroom usage and allocation reports.">
        <button className="btn" onClick={() => window.print()}>Print</button>
      </PageHead>
      <div className="tabs">
        {REPORTS.map((r) => (
          <button key={r.key} className={r.key === kind ? 'tab active' : 'tab'} onClick={() => setKind(r.key)}>
            {r.label}
          </button>
        ))}
      </div>
      <div className="filters">
        {select('faculty_id', 'Faculty', faculties.data)}
        {select('teacher_id', 'Teacher', teachers.data)}
        {select('classroom_id', 'Classroom', classrooms.data)}
        {select('day', 'Day', DAYS.map((d) => ({ id: d, name: DAY_NAMES[d] })))}
      </div>
      <div className="card">
        <h2>{report.label}</h2>
        {q.isLoading ? <Loading /> : q.error ? <ErrorBox error={q.error} /> : <ReportBody kind={kind} data={q.data} />}
      </div>
    </div>
  )
}
