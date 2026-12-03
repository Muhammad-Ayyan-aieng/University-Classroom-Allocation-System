import type { ConflictInfo, Warning } from '../api/types'

export function WarningList({ warnings }: { warnings: Warning[] }) {
  return (
    <div className="alert alert-warning">
      <ul style={{ margin: 0 }}>
        {warnings.map((w, i) => (
          <li key={i}>
            {w.message}
            {w.conflicts && (
              <ul>
                {w.conflicts.map((c: ConflictInfo) => (
                  <li key={c.lecture_id}>
                    {c.subject_name} ({c.teacher}, {c.faculty}) {c.start_time}–{c.end_time}, overlapping {c.overlap}
                  </li>
                ))}
              </ul>
            )}
          </li>
        ))}
      </ul>
    </div>
  )
}
