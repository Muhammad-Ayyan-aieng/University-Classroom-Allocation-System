import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { api } from '../api/client'
import { useClassrooms, useFaculties } from '../api/hooks'
import { DAYS, DAY_END, DAY_NAMES, DAY_START, type Day, type Timetable } from '../api/types'
import { Empty, ErrorBox, Loading, PageHead } from '../components/ui'

interface Booking {
  lecture_id: number
  subject_name: string
  teacher: string
  start_time: string
  end_time: string
}

interface RoomAvailability {
  id: number
  name: string
  capacity: number
  faculty: string | null
  free_from: string | null
  free_until: string | null
  bookings: Booking[]
}

interface FreeRoomsResult {
  free: RoomAvailability[]
  busy: RoomAvailability[]
}

type Tab = 'time' | 'room'

const toMin = (hhmm: string) => {
  const [h, m] = hhmm.split(':').map(Number)
  return h * 60 + m
}

const duration = (start: string, end: string) => {
  const mins = toMin(end) - toMin(start)
  const h = Math.floor(mins / 60)
  const m = mins % 60
  return h ? (m ? `${h} h ${m} min` : `${h} h`) : `${m} min`
}

function todayOrMonday(): Day {
  const d = DAYS[new Date().getDay() - 1]
  return d ?? 'MON'
}

function ByTime({ onShowRoom }: { onShowRoom: (id: number) => void }) {
  const faculties = useFaculties()
  const [day, setDay] = useState<Day>(todayOrMonday())
  const [start, setStart] = useState('08:30')
  const [end, setEnd] = useState('10:00')
  const [facultyId, setFacultyId] = useState('')
  const [minSeats, setMinSeats] = useState('')

  const valid = /^\d\d:\d\d$/.test(start) && /^\d\d:\d\d$/.test(end) && start < end
  const result = useQuery({
    queryKey: ['free-rooms', day, start, end, facultyId, minSeats],
    queryFn: () =>
      api.get<FreeRoomsResult>('/api/availability/free-rooms', {
        day,
        start,
        end,
        faculty_id: facultyId || undefined,
        min_capacity: minSeats || undefined,
      }),
    enabled: valid,
  })

  return (
    <div>
      <div className="filters">
        <label className="field">
          <span>Day</span>
          <select value={day} onChange={(e) => setDay(e.target.value as Day)}>
            {DAYS.map((d) => (
              <option key={d} value={d}>
                {DAY_NAMES[d]}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>From</span>
          <input type="time" min={DAY_START} max={DAY_END} value={start} onChange={(e) => setStart(e.target.value)} />
        </label>
        <label className="field">
          <span>To</span>
          <input type="time" min={DAY_START} max={DAY_END} value={end} onChange={(e) => setEnd(e.target.value)} />
        </label>
        <label className="field">
          <span>Usable by faculty</span>
          <select value={facultyId} onChange={(e) => setFacultyId(e.target.value)}>
            <option value="">All classrooms</option>
            {faculties.data
              ?.filter((f) => f.is_active)
              .map((f) => (
                <option key={f.id} value={f.id}>
                  {f.name} (own + shared)
                </option>
              ))}
          </select>
        </label>
        <label className="field">
          <span>Minimum seats</span>
          <input type="number" min={1} value={minSeats} onChange={(e) => setMinSeats(e.target.value)} placeholder="Any" />
        </label>
      </div>

      {!valid ? (
        <div className="alert alert-warning">"To" must be later than "From".</div>
      ) : result.isLoading ? (
        <Loading />
      ) : result.error ? (
        <ErrorBox error={result.error} />
      ) : (
        result.data && (
          <>
            <div className="card">
              <h2>
                {result.data.free.length} empty classroom{result.data.free.length === 1 ? '' : 's'} · {DAY_NAMES[day]} {start}–{end}
              </h2>
              {result.data.free.length ? (
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Classroom</th>
                        <th className="num">Seats</th>
                        <th>Belongs to</th>
                        <th>Empty from – until</th>
                        <th />
                      </tr>
                    </thead>
                    <tbody>
                      {result.data.free.map((r) => (
                        <tr key={r.id}>
                          <td><strong>{r.name}</strong></td>
                          <td className="num">{r.capacity}</td>
                          <td>{r.faculty ?? <span className="badge">Shared</span>}</td>
                          <td>
                            {r.free_from}–{r.free_until}{' '}
                            <span className="muted small">({duration(r.free_from!, r.free_until!)})</span>
                          </td>
                          <td className="num">
                            <button className="btn btn-sm" onClick={() => onShowRoom(r.id)}>
                              Week
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <Empty>No classroom is empty for the whole of this time.</Empty>
              )}
            </div>

            {result.data.busy.length > 0 && (
              <details className="card">
                <summary>
                  {result.data.busy.length} classroom{result.data.busy.length === 1 ? ' is' : 's are'} in use at this time
                </summary>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Classroom</th>
                        <th className="num">Seats</th>
                        <th>In use by</th>
                      </tr>
                    </thead>
                    <tbody>
                      {result.data.busy.map((r) => (
                        <tr key={r.id}>
                          <td>{r.name}</td>
                          <td className="num">{r.capacity}</td>
                          <td>
                            {r.bookings.map((b) => (
                              <div key={b.lecture_id}>
                                {b.start_time}–{b.end_time} {b.subject_name} <span className="muted">({b.teacher})</span>
                              </div>
                            ))}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </details>
            )}
          </>
        )
      )}
    </div>
  )
}

function ByRoom({ roomId, setRoomId }: { roomId: string; setRoomId: (id: string) => void }) {
  const rooms = useClassrooms()
  const tt = useQuery({
    queryKey: ['timetable', 'classroom', roomId],
    queryFn: () => api.get<Timetable>(`/api/timetables/classroom/${roomId}`),
    enabled: roomId !== '',
  })
  const active = rooms.data?.filter((r) => r.is_active) ?? []

  return (
    <div>
      <div className="filters">
        <label className="field">
          <span>Classroom</span>
          <select value={roomId} onChange={(e) => setRoomId(e.target.value)}>
            <option value="">Choose a classroom…</option>
            {active.map((r) => (
              <option key={r.id} value={r.id}>
                {r.name} · {r.capacity} seats · {r.faculty?.name ?? 'Shared'}
              </option>
            ))}
          </select>
        </label>
      </div>

      {roomId === '' ? (
        <Empty>Choose a classroom to see when it is empty during the week.</Empty>
      ) : tt.isLoading ? (
        <Loading />
      ) : tt.error ? (
        <ErrorBox error={tt.error} />
      ) : (
        tt.data && (
          <div className="card">
            <h2>
              {tt.data.title} <span className="muted small">{tt.data.subtitle}</span>
            </h2>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Day</th>
                    <th>Empty</th>
                    <th>In use</th>
                  </tr>
                </thead>
                <tbody>
                  {tt.data.days.map((d) => {
                    const used = d.lectures.filter((l) => l.status === 'assigned')
                    return (
                      <tr key={d.day}>
                        <td><strong>{DAY_NAMES[d.day]}</strong></td>
                        <td>
                          {d.free_slots?.length ? (
                            <div className="row">
                              {d.free_slots.map((s) => (
                                <span key={s.start} className="badge badge-success">
                                  {s.start}–{s.end}
                                </span>
                              ))}
                            </div>
                          ) : (
                            <span className="muted">Fully booked</span>
                          )}
                        </td>
                        <td>
                          {used.length ? (
                            used.map((l) => (
                              <div key={l.id} className="small">
                                {l.start_time}–{l.end_time} {l.subject_name}
                              </div>
                            ))
                          ) : (
                            <span className="muted small">Not used</span>
                          )}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          </div>
        )
      )}
    </div>
  )
}

export default function FreeRooms() {
  const [tab, setTab] = useState<Tab>('time')
  const [roomId, setRoomId] = useState('')

  return (
    <div>
      <PageHead title="Free classrooms" sub="Find empty classrooms at a given time, or see when a classroom is empty." />
      <div className="tabs">
        <button className={tab === 'time' ? 'tab active' : 'tab'} onClick={() => setTab('time')}>
          Empty at a time
        </button>
        <button className={tab === 'room' ? 'tab active' : 'tab'} onClick={() => setTab('room')}>
          When is a classroom empty?
        </button>
      </div>
      {tab === 'time' ? (
        <ByTime
          onShowRoom={(id) => {
            setRoomId(String(id))
            setTab('room')
          }}
        />
      ) : (
        <ByRoom roomId={roomId} setRoomId={setRoomId} />
      )}
    </div>
  )
}
