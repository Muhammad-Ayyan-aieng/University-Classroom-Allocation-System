import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { api } from '../api/client'
import { useClassrooms, useFaculties } from '../api/hooks'
import { DAY_NAMES, type HistoryItem } from '../api/types'
import { ActionBadge } from '../components/ActionBadge'
import { Empty, ErrorBox, Loading, PageHead } from '../components/ui'

const PAGE = 50

export default function History() {
  const faculties = useFaculties()
  const classrooms = useClassrooms()
  const [f, setF] = useState({ faculty_id: '', classroom_id: '', action_type: '', overrides_only: false })
  const [page, setPage] = useState(0)
  const q = useQuery({
    queryKey: ['history', f, page],
    queryFn: () =>
      api.get<{ total: number; items: HistoryItem[] }>('/api/history', {
        ...f,
        overrides_only: f.overrides_only || undefined,
        limit: PAGE,
        offset: page * PAGE,
      }),
    placeholderData: keepPreviousData,
  })
  const update = (patch: Partial<typeof f>) => {
    setF({ ...f, ...patch })
    setPage(0)
  }
  const pages = q.data ? Math.max(1, Math.ceil(q.data.total / PAGE)) : 1

  return (
    <div>
      <PageHead title="Allocation history" sub="Every allocation, change, cancellation and override. Records cannot be edited." />
      <div className="filters">
        <label className="field">
          <span>Faculty</span>
          <select value={f.faculty_id} onChange={(e) => update({ faculty_id: e.target.value })}>
            <option value="">All</option>
            {faculties.data?.map((x) => (
              <option key={x.id} value={x.id}>{x.name}</option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>Classroom</span>
          <select value={f.classroom_id} onChange={(e) => update({ classroom_id: e.target.value })}>
            <option value="">All</option>
            {classrooms.data?.map((x) => (
              <option key={x.id} value={x.id}>{x.name}</option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>Action</span>
          <select value={f.action_type} onChange={(e) => update({ action_type: e.target.value })}>
            <option value="">All</option>
            <option value="ALLOCATE">Allocated</option>
            <option value="CHANGE">Changed</option>
            <option value="CANCEL">Cancelled</option>
            <option value="REVALIDATE_KEEP">Kept after edit</option>
          </select>
        </label>
        <label className="checkbox" style={{ paddingBottom: 8 }}>
          <input type="checkbox" checked={f.overrides_only} onChange={(e) => update({ overrides_only: e.target.checked })} />
          Conflict overrides only
        </label>
      </div>
      <div className="card">
        {q.isLoading ? (
          <Loading />
        ) : q.error ? (
          <ErrorBox error={q.error} />
        ) : !q.data?.items.length ? (
          <Empty>No history records match.</Empty>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>When</th>
                  <th>Action</th>
                  <th>Lecture</th>
                  <th>Previous room</th>
                  <th>New room</th>
                  <th>By</th>
                  <th>Note</th>
                </tr>
              </thead>
              <tbody>
                {q.data.items.map((h) => (
                  <tr key={h.id}>
                    <td className="nowrap small">{new Date(h.action_timestamp).toLocaleString()}</td>
                    <td><ActionBadge item={h} /></td>
                    <td>
                      {h.lecture}
                      <div className="muted small">{DAY_NAMES[h.day]} {h.time}</div>
                    </td>
                    <td>{h.previous_classroom ?? '—'}</td>
                    <td>{h.new_classroom ?? '—'}</td>
                    <td>{h.administrator}</td>
                    <td className="muted small">{h.note}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {q.data && q.data.total > PAGE && (
          <div className="row mt">
            <span className="muted small">{q.data.total} records</span>
            <span className="spacer" />
            <button className="btn btn-sm" disabled={page === 0} onClick={() => setPage(page - 1)}>← Newer</button>
            <span className="small">Page {page + 1} of {pages}</span>
            <button className="btn btn-sm" disabled={page + 1 >= pages} onClick={() => setPage(page + 1)}>Older →</button>
          </div>
        )}
      </div>
    </div>
  )
}
