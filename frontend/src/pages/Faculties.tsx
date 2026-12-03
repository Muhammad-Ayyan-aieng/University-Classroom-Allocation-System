import { useState, type FormEvent } from 'react'
import { api } from '../api/client'
import { useClassrooms, useFaculties, useSave } from '../api/hooks'
import type { Faculty } from '../api/types'
import { Empty, ErrorBox, Loading, Modal, PageHead, StatusBadge } from '../components/ui'

function FacultyForm({ faculty, onClose }: { faculty: Faculty | null; onClose: () => void }) {
  const [name, setName] = useState(faculty?.name ?? '')
  const save = useSave((n: string) =>
    faculty ? api.patch(`/api/faculties/${faculty.id}`, { name: n }) : api.post('/api/faculties', { name: n }),
  )
  function submit(e: FormEvent) {
    e.preventDefault()
    save.mutate(name, { onSuccess: onClose })
  }
  return (
    <Modal title={faculty ? 'Edit faculty' : 'Add faculty'} onClose={onClose}>
      <form className="stack" onSubmit={submit}>
        <label className="field">
          <span>Faculty name</span>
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

function FacultyClassrooms({ faculty, onClose }: { faculty: Faculty; onClose: () => void }) {
  const rooms = useClassrooms({ faculty_id: faculty.id })
  return (
    <Modal title={`${faculty.name} — classrooms`} onClose={onClose}>
      {rooms.isLoading ? (
        <Loading />
      ) : rooms.data?.length ? (
        <table>
          <thead>
            <tr>
              <th>Classroom</th>
              <th className="num">Capacity</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {rooms.data.map((r) => (
              <tr key={r.id}>
                <td>{r.name}</td>
                <td className="num">{r.capacity}</td>
                <td>
                  <StatusBadge active={r.is_active} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <Empty>No classrooms belong to this faculty.</Empty>
      )}
    </Modal>
  )
}

export default function Faculties() {
  const faculties = useFaculties()
  const [editing, setEditing] = useState<Faculty | null | undefined>(undefined)
  const [viewing, setViewing] = useState<Faculty | null>(null)
  const toggle = useSave((f: Faculty) => api.patch(`/api/faculties/${f.id}`, { is_active: !f.is_active }))
  const remove = useSave((f: Faculty) => api.del(`/api/faculties/${f.id}`))

  return (
    <div>
      <PageHead title="Faculties" sub="Register faculties and see the classrooms each one owns.">
        <button className="btn btn-primary" onClick={() => setEditing(null)}>
          + Add faculty
        </button>
      </PageHead>
      <ErrorBox error={toggle.error || remove.error} />
      <div className="card mt">
        {faculties.isLoading ? (
          <Loading />
        ) : !faculties.data?.length ? (
          <Empty>No faculties yet. Add the first one.</Empty>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Name</th>
                  <th className="num">Classrooms</th>
                  <th>Status</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {faculties.data.map((f) => (
                  <tr key={f.id}>
                    <td className="muted">{f.id}</td>
                    <td>{f.name}</td>
                    <td className="num">
                      <button className="btn btn-ghost btn-sm" onClick={() => setViewing(f)}>
                        {f.classroom_count} view
                      </button>
                    </td>
                    <td>
                      <StatusBadge active={f.is_active} />
                    </td>
                    <td>
                      <div className="actions">
                        <button className="btn btn-sm" onClick={() => setEditing(f)}>
                          Edit
                        </button>
                        <button className="btn btn-sm" onClick={() => toggle.mutate(f)}>
                          {f.is_active ? 'Deactivate' : 'Activate'}
                        </button>
                        <button
                          className="btn btn-sm btn-danger"
                          onClick={() => confirm(`Delete faculty "${f.name}"?`) && remove.mutate(f)}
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
      {editing !== undefined && <FacultyForm faculty={editing} onClose={() => setEditing(undefined)} />}
      {viewing && <FacultyClassrooms faculty={viewing} onClose={() => setViewing(null)} />}
    </div>
  )
}
