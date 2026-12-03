import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { useSave, useTeachers } from '../api/hooks'
import type { Teacher } from '../api/types'
import { Empty, ErrorBox, Loading, Modal, PageHead, StatusBadge } from '../components/ui'

function TeacherForm({ teacher, onClose }: { teacher: Teacher | null; onClose: () => void }) {
  const [name, setName] = useState(teacher?.name ?? '')
  const save = useSave((n: string) =>
    teacher ? api.patch(`/api/teachers/${teacher.id}`, { name: n }) : api.post('/api/teachers', { name: n }),
  )
  function submit(e: FormEvent) {
    e.preventDefault()
    save.mutate(name, { onSuccess: onClose })
  }
  return (
    <Modal title={teacher ? 'Edit teacher' : 'Add teacher'} onClose={onClose}>
      <form className="stack" onSubmit={submit}>
        <label className="field">
          <span>Teacher name</span>
          <input autoFocus value={name} onChange={(e) => setName(e.target.value)} required maxLength={120} />
        </label>
        <ErrorBox error={save.error} />
        <div className="row">
          <span className="spacer" />
          <button type="button" className="btn" onClick={onClose}>
            Cancel
          </button>
          <button className="btn btn-primary" disabled={save.isPending}>
            Save
          </button>
        </div>
      </form>
    </Modal>
  )
}

export default function Teachers() {
  const teachers = useTeachers()
  const [search, setSearch] = useState('')
  const [editing, setEditing] = useState<Teacher | null | undefined>(undefined)
  const toggle = useSave((t: Teacher) => api.patch(`/api/teachers/${t.id}`, { is_active: !t.is_active }))
  const remove = useSave((t: Teacher) => api.del(`/api/teachers/${t.id}`))
  const rows = (teachers.data ?? []).filter((t) => t.name.toLowerCase().includes(search.toLowerCase()))

  return (
    <div>
      <PageHead title="Teachers" sub="Teachers are used to detect scheduling conflicts.">
        <button className="btn btn-primary" onClick={() => setEditing(null)}>
          + Add teacher
        </button>
      </PageHead>
      <div className="filters">
        <label className="field">
          <span>Search</span>
          <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Name…" />
        </label>
      </div>
      <ErrorBox error={toggle.error || remove.error} />
      <div className="card mt">
        {teachers.isLoading ? (
          <Loading />
        ) : !rows.length ? (
          <Empty>No teachers found.</Empty>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Name</th>
                  <th>Status</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {rows.map((t) => (
                  <tr key={t.id}>
                    <td className="muted">{t.id}</td>
                    <td>{t.name}</td>
                    <td>
                      <StatusBadge active={t.is_active} />
                    </td>
                    <td>
                      <div className="actions">
                        <Link className="btn btn-sm" to={`/timetables?view=teacher&id=${t.id}`}>
                          Timetable
                        </Link>
                        <button className="btn btn-sm" onClick={() => setEditing(t)}>
                          Edit
                        </button>
                        <button className="btn btn-sm" onClick={() => toggle.mutate(t)}>
                          {t.is_active ? 'Deactivate' : 'Activate'}
                        </button>
                        <button
                          className="btn btn-sm btn-danger"
                          onClick={() => confirm(`Delete teacher "${t.name}"?`) && remove.mutate(t)}
                        >
                          Delete
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
      {editing !== undefined && <TeacherForm teacher={editing} onClose={() => setEditing(undefined)} />}
    </div>
  )
}
