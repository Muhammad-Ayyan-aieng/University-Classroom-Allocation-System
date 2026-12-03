import { useState, type FormEvent } from 'react'
import { api } from '../api/client'
import { useClassrooms, useFaculties, useSave } from '../api/hooks'
import type { Classroom } from '../api/types'
import { Empty, ErrorBox, Loading, Modal, PageHead, StatusBadge } from '../components/ui'

interface FormState {
  name: string
  capacity: string
  faculty_id: string // '' = shared
}

function ClassroomForm({ room, onClose }: { room: Classroom | null; onClose: () => void }) {
  const faculties = useFaculties({ include_inactive: false })
  const [f, setF] = useState<FormState>({
    name: room?.name ?? '',
    capacity: room ? String(room.capacity) : '',
    faculty_id: room?.faculty_id ? String(room.faculty_id) : '',
  })
  const save = useSave((s: FormState) => {
    const capacity = Number(s.capacity)
    const facultyId = s.faculty_id ? Number(s.faculty_id) : null
    if (!room) return api.post('/api/classrooms', { name: s.name, capacity, faculty_id: facultyId })
    return api.patch(`/api/classrooms/${room.id}`, {
      name: s.name,
      capacity,
      ...(facultyId === null ? { make_shared: room.faculty_id !== null } : { faculty_id: facultyId }),
    })
  })
  function submit(e: FormEvent) {
    e.preventDefault()
    save.mutate(f, { onSuccess: onClose })
  }
  return (
    <Modal title={room ? 'Edit classroom' : 'Add classroom'} onClose={onClose}>
      <form className="stack" onSubmit={submit}>
        <div className="form-grid">
          <label className="field">
            <span>Name / number</span>
            <input autoFocus value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} required />
          </label>
          <label className="field">
            <span>Capacity (seats)</span>
            <input
              type="number"
              min={1}
              max={10000}
              value={f.capacity}
              onChange={(e) => setF({ ...f, capacity: e.target.value })}
              required
            />
          </label>
        </div>
        <label className="field">
          <span>Belongs to</span>
          <select value={f.faculty_id} onChange={(e) => setF({ ...f, faculty_id: e.target.value })}>
            <option value="">Shared — any faculty can use it</option>
            {faculties.data?.map((fac) => (
              <option key={fac.id} value={fac.id}>
                {fac.name} only
              </option>
            ))}
          </select>
          <span className="hint">A faculty classroom can only be allocated to lectures of that faculty.</span>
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

export default function Classrooms() {
  const faculties = useFaculties()
  const [filter, setFilter] = useState('') // '', 'shared', or faculty id
  const params = filter === 'shared' ? { shared: true } : filter ? { faculty_id: Number(filter) } : undefined
  const rooms = useClassrooms(params)
  const [editing, setEditing] = useState<Classroom | null | undefined>(undefined)
  const toggle = useSave((r: Classroom) => api.patch(`/api/classrooms/${r.id}`, { is_active: !r.is_active }))
  const remove = useSave((r: Classroom) => api.del(`/api/classrooms/${r.id}`))

  return (
    <div>
      <PageHead title="Classrooms" sub="Faculty-specific and shared classrooms with their capacities.">
        <button className="btn btn-primary" onClick={() => setEditing(null)}>
          + Add classroom
        </button>
      </PageHead>
      <div className="filters">
        <label className="field">
          <span>Show</span>
          <select value={filter} onChange={(e) => setFilter(e.target.value)}>
            <option value="">All classrooms</option>
            <option value="shared">Shared only</option>
            {faculties.data?.map((f) => (
              <option key={f.id} value={f.id}>
                {f.name}
              </option>
            ))}
          </select>
        </label>
      </div>
      <ErrorBox error={toggle.error || remove.error} />
      <div className="card mt">
        {rooms.isLoading ? (
          <Loading />
        ) : !rooms.data?.length ? (
          <Empty>No classrooms found.</Empty>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Name</th>
                  <th className="num">Capacity</th>
                  <th>Type</th>
                  <th>Status</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {rooms.data.map((r) => (
                  <tr key={r.id}>
                    <td className="muted">{r.id}</td>
                    <td>{r.name}</td>
                    <td className="num">{r.capacity}</td>
                    <td>
                      {r.is_shared ? (
                        <span className="badge badge-primary">Shared</span>
                      ) : (
                        <span className="badge">{r.faculty?.name}</span>
                      )}
                    </td>
                    <td>
                      <StatusBadge active={r.is_active} />
                    </td>
                    <td>
                      <div className="actions">
                        <button className="btn btn-sm" onClick={() => setEditing(r)}>
                          Edit
                        </button>
                        <button className="btn btn-sm" onClick={() => toggle.mutate(r)}>
                          {r.is_active ? 'Deactivate' : 'Activate'}
                        </button>
                        <button
                          className="btn btn-sm btn-danger"
                          onClick={() => confirm(`Delete classroom "${r.name}"?`) && remove.mutate(r)}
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
      {editing !== undefined && <ClassroomForm room={editing} onClose={() => setEditing(undefined)} />}
    </div>
  )
}
