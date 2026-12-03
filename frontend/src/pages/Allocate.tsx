import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ApiError, api } from '../api/client'
import { useFaculties, useLectures, useSave } from '../api/hooks'
import { DAYS, DAY_NAMES, type Lecture, type Recommendations, type RoomOption, type Warning } from '../api/types'
import { Empty, ErrorBox, Loading, Modal, PageHead } from '../components/ui'
import { WarningList } from '../components/WarningList'

function warningsFor(option: RoomOption, lecture: Lecture): Warning[] {
  const w: Warning[] = []
  if (option.shortfall > 0) {
    w.push({
      type: 'capacity',
      shortfall: option.shortfall,
      message: `${option.classroom.name} seats ${option.classroom.capacity}, but the lecture has ${lecture.student_count} students (${option.shortfall} more than capacity).`,
    })
  }
  if (option.conflicts.length) {
    w.push({
      type: 'classroom_conflict',
      conflicts: option.conflicts,
      message: `${option.classroom.name} is already allocated to another lecture at an overlapping time.`,
    })
  }
  return w
}

function ConfirmAllocation({
  lecture,
  option,
  onClose,
  onDone,
}: {
  lecture: Lecture
  option: RoomOption
  onClose: () => void
  onDone: (msg: string) => void
}) {
  const [serverWarnings, setServerWarnings] = useState<Warning[] | null>(null)
  const warnings = serverWarnings ?? warningsFor(option, lecture)
  const hasCap = warnings.some((w) => w.type === 'capacity')
  const hasConf = warnings.some((w) => w.type === 'classroom_conflict')
  const [ackCap, setAckCap] = useState(false)
  const [ackConf, setAckConf] = useState(false)
  const save = useSave(() =>
    api.post<Lecture>('/api/allocations', {
      lecture_id: lecture.id,
      classroom_id: option.classroom.id,
      acknowledge_capacity: ackCap,
      confirm_conflict: ackConf,
    }),
  )
  const ready = (!hasCap || ackCap) && (!hasConf || ackConf)

  function confirm() {
    save.mutate(undefined, {
      onSuccess: () =>
        onDone(
          `${lecture.subject_name} (${DAY_NAMES[lecture.day]} ${lecture.start_time}) allocated to ${option.classroom.name}.`,
        ),
      onError: (err) => {
        // Data changed since the list was loaded: show the server's current warnings.
        if (err instanceof ApiError && err.code === 'confirmation_required') {
          setServerWarnings(err.detail?.warnings as Warning[])
        }
      },
    })
  }

  return (
    <Modal
      title="Confirm allocation"
      onClose={onClose}
      footer={
        <>
          <button className="btn" onClick={onClose}>
            Cancel
          </button>
          <button
            className={warnings.length ? 'btn btn-warning' : 'btn btn-primary'}
            disabled={!ready || save.isPending}
            onClick={confirm}
          >
            {warnings.length ? 'Confirm despite warnings' : 'Confirm allocation'}
          </button>
        </>
      }
    >
      <table>
        <tbody>
          <tr>
            <th>Lecture</th>
            <td>
              {lecture.subject_name} · {lecture.teacher.name} · {lecture.faculty.name}
            </td>
          </tr>
          <tr>
            <th>When</th>
            <td>
              {DAY_NAMES[lecture.day]} {lecture.start_time}–{lecture.end_time}
            </td>
          </tr>
          <tr>
            <th>Classroom</th>
            <td>
              {option.classroom.name} ({option.classroom.capacity} seats,{' '}
              {option.classroom.is_shared ? 'shared' : option.classroom.faculty?.name}) for {lecture.student_count} students
            </td>
          </tr>
          {lecture.classroom && (
            <tr>
              <th>Replaces</th>
              <td>{lecture.classroom.name}</td>
            </tr>
          )}
        </tbody>
      </table>
      {warnings.length > 0 && (
        <>
          <WarningList warnings={warnings} />
          {hasCap && (
            <label className="checkbox">
              <input type="checkbox" checked={ackCap} onChange={(e) => setAckCap(e.target.checked)} />I acknowledge
              the capacity shortfall.
            </label>
          )}
          {hasConf && (
            <label className="checkbox">
              <input type="checkbox" checked={ackConf} onChange={(e) => setAckConf(e.target.checked)} />I confirm
              the classroom double-booking (this override is recorded in the history).
            </label>
          )}
        </>
      )}
      {!(save.error instanceof ApiError && save.error.code === 'confirmation_required') && (
        <ErrorBox error={save.error} />
      )}
    </Modal>
  )
}

function RoomRow({ option, best, onSelect }: { option: RoomOption; best?: boolean; onSelect: () => void }) {
  const c = option.classroom
  return (
    <div className={best ? 'room-option best' : 'room-option'}>
      <div className="name">{c.name}</div>
      <div className="stack" style={{ gap: 2, flex: 1 }}>
        <div className="row">
          <span>{c.capacity} seats</span>
          {c.is_shared ? (
            <span className="badge badge-primary">Shared</span>
          ) : (
            <span className="badge">{c.faculty?.name}</span>
          )}
          {best && <span className="badge badge-success">Best match</span>}
          {option.is_current && <span className="badge badge-success">✓ Current</span>}
          {option.shortfall > 0 ? (
            <span className="badge badge-warning">{option.shortfall} seats short</span>
          ) : (
            <span className="muted small">{option.spare_seats} spare seats</span>
          )}
        </div>
        {option.conflicts.map((x) => (
          <div key={x.lecture_id} className="small" style={{ color: 'var(--danger)' }}>
            Busy: {x.subject_name} ({x.teacher}) {x.start_time}–{x.end_time}, overlap {x.overlap}
          </div>
        ))}
      </div>
      <button
        className={option.conflicts.length || option.shortfall ? 'btn btn-sm' : 'btn btn-sm btn-primary'}
        disabled={option.is_current}
        onClick={onSelect}
      >
        Select
      </button>
    </div>
  )
}

function RecommendationPanel({ lectureId, onDone }: { lectureId: number; onDone: (msg: string) => void }) {
  const rec = useQuery({
    queryKey: ['recommendations', lectureId],
    queryFn: () => api.get<Recommendations>(`/api/allocations/recommendations/${lectureId}`),
  })
  const [chosen, setChosen] = useState<RoomOption | null>(null)
  const cancel = useSave(() => api.del(`/api/allocations/${lectureId}`))

  if (rec.isLoading) return <Loading />
  if (rec.error) return <ErrorBox error={rec.error} />
  const r = rec.data!
  const lec = r.lecture

  return (
    <div className="card">
      <div className="row">
        <div>
          <h2 style={{ marginBottom: 2 }}>{lec.subject_name}</h2>
          <div className="muted">
            {lec.teacher.name} · {lec.faculty.name} · {DAY_NAMES[lec.day]} {lec.start_time}–{lec.end_time} ·{' '}
            {lec.student_count} students
          </div>
        </div>
        <span className="spacer" />
        {lec.classroom && (
          <>
            <span className="badge badge-success">✓ Assigned to {lec.classroom.name}</span>
            <button
              className="btn btn-sm btn-danger"
              disabled={cancel.isPending}
              onClick={() =>
                confirm(`Cancel the allocation of ${lec.classroom!.name}? The lecture returns to the unassigned list.`) &&
                cancel.mutate(undefined, { onSuccess: () => onDone(`Allocation cancelled for ${lec.subject_name}.`) })
              }
            >
              Cancel allocation
            </button>
          </>
        )}
      </div>
      <ErrorBox error={cancel.error} />

      <div className="section-title">Recommended classrooms</div>
      {r.suitable.length ? (
        r.suitable.map((o, i) => <RoomRow key={o.classroom.id} option={o} best={i === 0} onSelect={() => setChosen(o)} />)
      ) : (
        <div className="alert alert-warning">No free classroom has enough seats for {lec.student_count} students.</div>
      )}

      {r.undersized.length > 0 && (
        <>
          <div className="section-title">Closest options (not enough seats)</div>
          {r.undersized.map((o) => (
            <RoomRow key={o.classroom.id} option={o} onSelect={() => setChosen(o)} />
          ))}
        </>
      )}

      {r.with_conflict.length > 0 && (
        <details className="mt">
          <summary className="section-title" style={{ display: 'list-item' }}>
            With time conflict ({r.with_conflict.length})
          </summary>
          {r.with_conflict.map((o) => (
            <RoomRow key={o.classroom.id} option={o} onSelect={() => setChosen(o)} />
          ))}
        </details>
      )}

      {!r.suitable.length && !r.undersized.length && !r.with_conflict.length && (
        <Empty>No active classroom belongs to {lec.faculty.name} or is shared.</Empty>
      )}

      {chosen && (
        <ConfirmAllocation
          lecture={lec}
          option={chosen}
          onClose={() => setChosen(null)}
          onDone={(msg) => {
            setChosen(null)
            onDone(msg)
          }}
        />
      )}
    </div>
  )
}

export default function Allocate() {
  const [params, setParams] = useSearchParams()
  const selected = params.get('lecture') ? Number(params.get('lecture')) : null
  const faculties = useFaculties()
  const [faculty, setFaculty] = useState('')
  const [day, setDay] = useState('')
  const [search, setSearch] = useState('')
  const [flash, setFlash] = useState<string | null>(null)
  const lectures = useLectures({ status: 'unassigned', faculty_id: faculty, day })
  const list = (lectures.data ?? []).filter((l) =>
    `${l.subject_name} ${l.teacher.name}`.toLowerCase().includes(search.toLowerCase()),
  )

  function select(id: number | null) {
    setFlash(null)
    setParams(id ? { lecture: String(id) } : {})
  }

  return (
    <div>
      <PageHead
        title="Allocate classrooms"
        sub="Pick an unassigned lecture, review the recommendations, and confirm. Nothing is allocated without your confirmation."
      />
      {flash && <div className="alert alert-success" style={{ marginBottom: 12 }}>{flash}</div>}
      <div className="alloc">
        <div className="card" style={{ padding: 0 }}>
          <div style={{ padding: 12, borderBottom: '1px solid var(--border)' }} className="stack">
            <div className="row">
              <h2 style={{ margin: 0 }}>Unassigned lectures</h2>
              <span className="spacer" />
              <span className="badge badge-warning">{lectures.data?.length ?? 0}</span>
            </div>
            <div className="row">
              <select value={faculty} onChange={(e) => setFaculty(e.target.value)} style={{ flex: 1 }}>
                <option value="">All faculties</option>
                {faculties.data?.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.name}
                  </option>
                ))}
              </select>
              <select value={day} onChange={(e) => setDay(e.target.value)} style={{ flex: 1 }}>
                <option value="">All days</option>
                {DAYS.map((d) => (
                  <option key={d} value={d}>
                    {DAY_NAMES[d]}
                  </option>
                ))}
              </select>
            </div>
            <input placeholder="Search subject or teacher…" value={search} onChange={(e) => setSearch(e.target.value)} />
          </div>
          <div className="lecture-list">
            {lectures.isLoading ? (
              <Loading />
            ) : !list.length ? (
              <Empty>All lectures are assigned. ✓</Empty>
            ) : (
              list.map((l) => (
                <div
                  key={l.id}
                  className={l.id === selected ? 'lecture-item selected' : 'lecture-item'}
                  onClick={() => select(l.id)}
                >
                  <div className="title">{l.subject_name}</div>
                  <div className="muted small">
                    {DAY_NAMES[l.day]} {l.start_time}–{l.end_time} · {l.teacher.name} · {l.faculty.name} ·{' '}
                    {l.student_count} students
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
        <div>
          {selected ? (
            <RecommendationPanel
              key={selected}
              lectureId={selected}
              onDone={(msg) => {
                setParams({})
                setFlash(msg)
              }}
            />
          ) : (
            <div className="card">
              <Empty>Select a lecture on the left to see classroom recommendations.</Empty>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
