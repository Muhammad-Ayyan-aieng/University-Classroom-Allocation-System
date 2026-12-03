import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../api/client'
import { useClassrooms, useFaculties, useTeachers } from '../api/hooks'
import { DAYS, DAY_NAMES, type Day, type Lecture, type Timetable } from '../api/types'
import { Empty, ErrorBox, Loading, Modal, PageHead } from '../components/ui'

type View = 'faculty' | 'classroom' | 'teacher'
const PX_PER_MIN = 1.1

const toMin = (hhmm: string) => {
  const [h, m] = hhmm.split(':').map(Number)
  return h * 60 + m
}

/** Greedy lane assignment so overlapping lectures sit side by side instead of on top of each other. */
function layout(lectures: Lecture[]) {
  const sorted = [...lectures].sort((a, b) => toMin(a.start_time) - toMin(b.start_time))
  const laneEnds: number[] = []
  const placed = sorted.map((l) => {
    const s = toMin(l.start_time)
    let lane = laneEnds.findIndex((end) => end <= s)
    if (lane === -1) {
      lane = laneEnds.length
      laneEnds.push(0)
    }
    laneEnds[lane] = toMin(l.end_time)
    return { l, lane }
  })
  return { placed, lanes: Math.max(1, laneEnds.length) }
}

function LectureDetails({ lecture, onClose }: { lecture: Lecture; onClose: () => void }) {
  return (
    <Modal
      title={lecture.subject_name}
      onClose={onClose}
      footer={
        <Link className="btn btn-primary" to={`/allocate?lecture=${lecture.id}`}>
          {lecture.classroom ? 'Change classroom' : 'Allocate classroom'}
        </Link>
      }
    >
      <table>
        <tbody>
          <tr><th>Teacher</th><td>{lecture.teacher.name}</td></tr>
          <tr><th>Faculty</th><td>{lecture.faculty.name}</td></tr>
          <tr><th>When</th><td>{DAY_NAMES[lecture.day]} {lecture.start_time}–{lecture.end_time}</td></tr>
          <tr><th>Students</th><td>{lecture.student_count}</td></tr>
          <tr>
            <th>Classroom</th>
            <td>
              {lecture.classroom ? (
                <span className="badge badge-success">✓ {lecture.classroom.name} ({lecture.classroom.capacity} seats)</span>
              ) : (
                <span className="badge badge-warning">Unassigned</span>
              )}
            </td>
          </tr>
        </tbody>
      </table>
    </Modal>
  )
}

function Grid({ tt, view, days }: { tt: Timetable; view: View; days: Day[] }) {
  const [open, setOpen] = useState<Lecture | null>(null)
  const start = toMin(tt.day_start)
  const end = toMin(tt.day_end)
  const height = (end - start) * PX_PER_MIN
  const hours: number[] = []
  for (let h = Math.ceil(start / 60) * 60; h <= end; h += 60) hours.push(h)
  const y = (hhmm: string) => (toMin(hhmm) - start) * PX_PER_MIN
  const cols = tt.days.filter((d) => days.includes(d.day))

  return (
    <>
      <div className="tt" style={{ gridTemplateColumns: `56px repeat(${cols.length}, minmax(140px, 1fr))` }}>
        <div className="tt-head" />
        {cols.map((d) => (
          <div key={d.day} className="tt-head">
            {DAY_NAMES[d.day]}
            <div className="muted small" style={{ fontWeight: 400 }}>
              {d.lectures.length} lecture{d.lectures.length === 1 ? '' : 's'}
            </div>
          </div>
        ))}
        <div className="tt-times" style={{ height }}>
          {hours.map((h) => (
            <div key={h} className="tt-time" style={{ top: (h - start) * PX_PER_MIN }}>
              {String(h / 60).padStart(2, '0')}:00
            </div>
          ))}
        </div>
        {cols.map((d) => {
          const { placed, lanes } = layout(d.lectures)
          return (
            <div key={d.day} className="tt-col" style={{ height }}>
              {hours.map((h) => (
                <div key={h} className="tt-hour" style={{ top: (h - start) * PX_PER_MIN }} />
              ))}
              {d.free_slots?.map((f) => (
                <div
                  key={f.start}
                  className="tt-free"
                  style={{ top: y(f.start), height: y(f.end) - y(f.start) }}
                  title={`Free ${f.start}–${f.end}`}
                />
              ))}
              {placed.map(({ l, lane }) => (
                <div
                  key={l.id}
                  className={l.classroom ? 'tt-block' : 'tt-block unassigned'}
                  style={{
                    top: y(l.start_time),
                    height: Math.max(18, y(l.end_time) - y(l.start_time) - 2),
                    left: `calc(${(100 / lanes) * lane}% + 2px)`,
                    width: `calc(${100 / lanes}% - 4px)`,
                  }}
                  title={`${l.subject_name} ${l.start_time}–${l.end_time}`}
                  onClick={() => setOpen(l)}
                >
                  <div className="t">
                    {l.classroom ? '✓ ' : ''}
                    {l.subject_name}
                  </div>
                  <div className="s">
                    {l.start_time}–{l.end_time}
                  </div>
                  <div className="s">
                    {view === 'teacher'
                      ? l.classroom?.name ?? 'No room'
                      : view === 'classroom'
                        ? l.teacher.name
                        : `${l.teacher.name} · ${l.classroom?.name ?? 'No room'}`}
                  </div>
                </div>
              ))}
            </div>
          )
        })}
      </div>
      {open && <LectureDetails lecture={open} onClose={() => setOpen(null)} />}
    </>
  )
}

export default function Timetables() {
  const [params, setParams] = useSearchParams()
  const view = (params.get('view') as View) || 'faculty'
  const id = params.get('id') ? Number(params.get('id')) : null
  const [day, setDay] = useState<'' | Day>('')

  const faculties = useFaculties()
  const classrooms = useClassrooms()
  const teachers = useTeachers()
  const options =
    view === 'faculty'
      ? faculties.data?.map((f) => ({ id: f.id, label: f.name }))
      : view === 'classroom'
        ? classrooms.data?.map((c) => ({ id: c.id, label: `${c.name} (${c.capacity}, ${c.faculty?.name ?? 'shared'})` }))
        : teachers.data?.map((t) => ({ id: t.id, label: t.name }))

  const tt = useQuery({
    queryKey: ['timetable', view, id],
    queryFn: () => api.get<Timetable>(`/api/timetables/${view}/${id}`),
    enabled: id !== null,
  })

  const setView = (v: View) => setParams({ view: v })
  const setId = (v: string) => setParams(v ? { view, id: v } : { view })

  return (
    <div>
      <PageHead title="Weekly timetables" sub="Faculty, classroom and teacher views of the teaching week (08:30–17:35)." />
      <div className="tabs">
        {(['faculty', 'classroom', 'teacher'] as View[]).map((v) => (
          <button key={v} className={v === view ? 'tab active' : 'tab'} onClick={() => setView(v)}>
            {v[0].toUpperCase() + v.slice(1)}
          </button>
        ))}
      </div>
      <div className="filters">
        <label className="field" style={{ minWidth: 260 }}>
          <span>{view[0].toUpperCase() + view.slice(1)}</span>
          <select value={id ?? ''} onChange={(e) => setId(e.target.value)}>
            <option value="">Select…</option>
            {options?.map((o) => (
              <option key={o.id} value={o.id}>
                {o.label}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>Day</span>
          <select value={day} onChange={(e) => setDay(e.target.value as '' | Day)}>
            <option value="">Whole week</option>
            {DAYS.map((d) => (
              <option key={d} value={d}>
                {DAY_NAMES[d]}
              </option>
            ))}
          </select>
        </label>
        <span className="spacer" />
        <div className="legend">
          <span><i style={{ background: 'var(--primary-soft)', borderLeft: '3px solid var(--primary)' }} />Assigned</span>
          <span><i style={{ background: 'var(--warning-soft)', borderLeft: '3px solid var(--warning)' }} />Unassigned</span>
          {view === 'classroom' && <span><i style={{ background: '#e9f6ee' }} />Free</span>}
        </div>
      </div>

      {id === null ? (
        <div className="card">
          <Empty>Select a {view} to see its weekly timetable.</Empty>
        </div>
      ) : tt.isLoading ? (
        <Loading />
      ) : tt.error ? (
        <ErrorBox error={tt.error} />
      ) : (
        tt.data && (
          <>
            <div className="row" style={{ marginBottom: 12 }}>
              <h2 style={{ margin: 0 }}>{tt.data.title}</h2>
              <span className="muted">{tt.data.subtitle}</span>
              <span className="spacer" />
              <span className="badge">{tt.data.total} lectures</span>
              <span className="badge badge-success">{tt.data.assigned} assigned</span>
              <span className="badge badge-warning">{tt.data.unassigned} unassigned</span>
            </div>
            <div className="table-wrap">
              <Grid tt={tt.data} view={view} days={day ? [day] : DAYS} />
            </div>
          </>
        )
      )}
    </div>
  )
}
