import { useEffect, type ReactNode } from 'react'
import { ApiError } from '../api/client'

export function Modal({
  title,
  onClose,
  children,
  footer,
}: {
  title: string
  onClose: () => void
  children: ReactNode
  footer?: ReactNode
}) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])
  return (
    <div className="modal-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={title}>
        <div className="modal-head">
          <h2>{title}</h2>
          <span className="spacer" />
          <button className="btn btn-ghost btn-sm" onClick={onClose} aria-label="Close">
            ✕
          </button>
        </div>
        <div className="modal-body">{children}</div>
        {footer && <div className="modal-foot">{footer}</div>}
      </div>
    </div>
  )
}

interface Affected {
  lecture_id: number
  subject_name: string
  day: string
  start_time: string
  end_time: string
  classroom: string
}

/** Shows an API error; when the backend lists affected lectures (D3), shows them too. */
export function ErrorBox({ error }: { error: unknown }) {
  if (!error) return null
  const message = error instanceof Error ? error.message : String(error)
  const affected = error instanceof ApiError ? (error.detail?.affected as Affected[] | undefined) : undefined
  return (
    <div className="alert alert-error">
      {message}
      {affected && affected.length > 0 && (
        <ul>
          {affected.map((a) => (
            <li key={a.lecture_id}>
              {a.subject_name} — {a.day} {a.start_time}–{a.end_time} in {a.classroom}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export function StatusBadge({ active }: { active: boolean }) {
  return active ? <span className="badge badge-success">Active</span> : <span className="badge">Inactive</span>
}

export function Loading() {
  return <div className="empty">Loading…</div>
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="empty">{children}</div>
}

export function PageHead({ title, sub, children }: { title: string; sub?: string; children?: ReactNode }) {
  return (
    <div className="page-head">
      <div>
        <h1>{title}</h1>
        {sub && <div className="muted">{sub}</div>}
      </div>
      <span className="spacer" />
      {children}
    </div>
  )
}
