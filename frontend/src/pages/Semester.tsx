import { useState, type FormEvent } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { useSave } from '../api/hooks'
import { ErrorBox, Loading, PageHead } from '../components/ui'

interface Summary {
  lectures: number
  assigned_lectures: number
  occupied_classrooms: number
}

interface CloseResult {
  freed_allocations: number
  deleted_lectures: number
}

type LectureChoice = 'keep' | 'delete'

const CONFIRM = 'CLOSE SEMESTER'

export default function Semester() {
  const summary = useQuery({ queryKey: ['semester-summary'], queryFn: () => api.get<Summary>('/api/semester/summary') })
  const [label, setLabel] = useState('')
  const [lectures, setLectures] = useState<LectureChoice>('keep')
  const [confirm, setConfirm] = useState('')
  const [result, setResult] = useState<CloseResult | null>(null)
  const close = useSave((body: { label: string; lectures: LectureChoice; confirm: string }) =>
    api.post<CloseResult>('/api/semester/close', body),
  )

  function submit(e: FormEvent) {
    e.preventDefault()
    setResult(null)
    close.mutate(
      { label, lectures, confirm },
      {
        onSuccess: (r) => {
          setResult(r)
          setConfirm('')
        },
      },
    )
  }

  const s = summary.data
  const ready = label.trim() !== '' && confirm.trim().toUpperCase() === CONFIRM

  return (
    <div>
      <PageHead title="End of semester" sub="Free every classroom in one step when the semester is over." />

      {summary.isLoading ? (
        <Loading />
      ) : summary.error ? (
        <ErrorBox error={summary.error} />
      ) : (
        s && (
          <div className="stats">
            <div className="stat"><div className="label">Lectures</div><div className="value">{s.lectures}</div></div>
            <div className="stat"><div className="label">Assigned lectures</div><div className="value">{s.assigned_lectures}</div></div>
            <div className="stat"><div className="label">Classrooms in use</div><div className="value">{s.occupied_classrooms}</div></div>
          </div>
        )
      )}

      {result && (
        <div className="alert alert-success">
          Semester closed. {result.freed_allocations} classroom allocation(s) freed
          {result.deleted_lectures > 0 && `, ${result.deleted_lectures} lecture(s) deleted`}. History was kept.
        </div>
      )}

      <div className="card">
        <form className="stack" onSubmit={submit}>
          <div className="alert alert-warning">
            Make a backup first (<code>scripts\backup.ps1</code>). This cannot be undone from the app.
          </div>

          <label className="field">
            <span>Semester name (written into the history)</span>
            <input value={label} onChange={(e) => setLabel(e.target.value)} placeholder="e.g. Fall 2026" maxLength={60} required />
          </label>

          <fieldset className="stack" style={{ border: 0, padding: 0, margin: 0 }}>
            <legend className="muted small">What happens to the lectures?</legend>
            <label className="choice">
              <input type="radio" name="lectures" checked={lectures === 'keep'} onChange={() => setLectures('keep')} />
              <span>
                <strong>Keep lectures, free the rooms.</strong> Lectures stay as unassigned, ready to allocate again next
                semester. Edit or delete individual ones as needed.
              </span>
            </label>
            <label className="choice">
              <input type="radio" name="lectures" checked={lectures === 'delete'} onChange={() => setLectures('delete')} />
              <span>
                <strong>Delete all lectures.</strong> Start the next semester with an empty lecture list.
              </span>
            </label>
          </fieldset>

          <div className="muted small">
            Always kept: faculties, classrooms, teachers and the allocation history. After closing, classrooms and teachers
            can be deactivated freely on their own pages.
          </div>

          <label className="field">
            <span>
              Type <strong>{CONFIRM}</strong> to confirm
            </span>
            <input value={confirm} onChange={(e) => setConfirm(e.target.value)} autoComplete="off" />
          </label>

          <ErrorBox error={close.error} />
          <div className="row">
            <span className="spacer" />
            <button className="btn btn-danger" disabled={!ready || close.isPending}>
              {close.isPending ? 'Closing…' : 'Close semester'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
