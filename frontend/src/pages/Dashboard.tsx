import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { DAY_NAMES, type Day, type HistoryItem } from '../api/types'
import { ErrorBox, Loading, PageHead } from '../components/ui'
import { ActionBadge } from '../components/ActionBadge'

interface DashboardData {
  totals: {
    faculties: number
    classrooms: number
    active_classrooms: number
    shared_classrooms: number
    teachers: number
    lectures: number
    assigned: number
    unassigned: number
    utilization_pct: number
  }
  faculties: {
    faculty_id: number
    faculty: string
    lectures: number
    assigned: number
    unassigned: number
    own_classrooms: number
    in_own_classrooms: number
    in_shared_classrooms: number
  }[]
  availability: { day: Day; lectures: number; unused_classrooms: number; utilization_pct: number }[]
  recent_activity: HistoryItem[]
}

function Bar({ pct }: { pct: number }) {
  return (
    <div className="bar" title={`${pct}%`}>
      <div style={{ width: `${Math.min(100, pct)}%` }} />
    </div>
  )
}

export default function Dashboard() {
  const q = useQuery({ queryKey: ['dashboard'], queryFn: () => api.get<DashboardData>('/api/dashboard') })
  if (q.isLoading) return <Loading />
  if (q.error) return <ErrorBox error={q.error} />
  const d = q.data!
  const t = d.totals
  const pctAssigned = t.lectures ? Math.round((100 * t.assigned) / t.lectures) : 0

  return (
    <div>
      <PageHead title="Dashboard" sub="Overview of classroom allocation for the teaching week.">
        <Link className="btn btn-primary" to="/allocate">
          Allocate classrooms
        </Link>
        <Link className="btn" to="/lectures">
          + Add lecture
        </Link>
      </PageHead>

      <div className="stats">
        <div className="stat"><div className="label">Faculties</div><div className="value">{t.faculties}</div></div>
        <div className="stat"><div className="label">Classrooms</div><div className="value">{t.classrooms}</div></div>
        <div className="stat"><div className="label">Shared classrooms</div><div className="value">{t.shared_classrooms}</div></div>
        <div className="stat"><div className="label">Teachers</div><div className="value">{t.teachers}</div></div>
        <div className="stat"><div className="label">Lectures</div><div className="value">{t.lectures}</div></div>
        <div className="stat good"><div className="label">Assigned</div><div className="value">{t.assigned}</div></div>
        <div className={t.unassigned ? 'stat warn' : 'stat'}>
          <div className="label">Unassigned</div>
          <div className="value">{t.unassigned}</div>
        </div>
        <div className="stat">
          <div className="label">Classroom utilization</div>
          <div className="value">{t.utilization_pct}%</div>
        </div>
      </div>

      <div className="grid grid-2">
        <div className="card">
          <h2>Assigned vs unassigned</h2>
          <div className="row" style={{ marginBottom: 8 }}>
            <span className="badge badge-success">{t.assigned} assigned</span>
            <span className="badge badge-warning">{t.unassigned} unassigned</span>
            <span className="spacer" />
            <b>{pctAssigned}%</b>
          </div>
          <Bar pct={pctAssigned} />
          {t.unassigned > 0 && (
            <div className="mt">
              <Link to="/allocate">Allocate the {t.unassigned} remaining lectures →</Link>
            </div>
          )}
        </div>

        <div className="card">
          <h2>Classroom availability by day</h2>
          <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Day</th>
                <th className="num">Lectures</th>
                <th className="num">Unused rooms</th>
                <th>Utilization</th>
              </tr>
            </thead>
            <tbody>
              {d.availability.map((a) => (
                <tr key={a.day}>
                  <td>{DAY_NAMES[a.day]}</td>
                  <td className="num">{a.lectures}</td>
                  <td className="num">
                    {a.unused_classrooms} / {t.active_classrooms}
                  </td>
                  <td>
                    <div className="row">
                      <Bar pct={a.utilization_pct} />
                      <span className="small muted">{a.utilization_pct}%</span>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          </div>
        </div>

        <div className="card">
          <h2>Faculty allocation</h2>
          {d.faculties.length ? (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Faculty</th>
                    <th className="num">Lectures</th>
                    <th className="num">Assigned</th>
                    <th className="num">Unassigned</th>
                    <th className="num">In own / shared rooms</th>
                  </tr>
                </thead>
                <tbody>
                  {d.faculties.map((f) => (
                    <tr key={f.faculty_id}>
                      <td>
                        <Link to={`/timetables?view=faculty&id=${f.faculty_id}`}>{f.faculty}</Link>
                      </td>
                      <td className="num">{f.lectures}</td>
                      <td className="num">{f.assigned}</td>
                      <td className="num">{f.unassigned}</td>
                      <td className="num">
                        {f.in_own_classrooms} / {f.in_shared_classrooms}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="muted">No faculties yet.</div>
          )}
        </div>

        <div className="card">
          <div className="row">
            <h2>Recent allocation activity</h2>
            <span className="spacer" />
            <Link to="/history" className="small">
              Full history →
            </Link>
          </div>
          {d.recent_activity.length ? (
            <table>
              <tbody>
                {d.recent_activity.map((h) => (
                  <tr key={h.id}>
                    <td>
                      <ActionBadge item={h} />
                    </td>
                    <td>
                      {h.lecture}
                      <div className="muted small">
                        {h.previous_classroom ?? '—'} → {h.new_classroom ?? '—'}
                      </div>
                    </td>
                    <td className="muted small nowrap">{new Date(h.action_timestamp).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <div className="muted">No allocation activity yet.</div>
          )}
        </div>
      </div>
    </div>
  )
}
