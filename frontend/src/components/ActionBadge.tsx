import type { HistoryItem } from '../api/types'

const LABEL: Record<HistoryItem['action_type'], [string, string]> = {
  ALLOCATE: ['Allocated', 'badge-success'],
  CHANGE: ['Changed', 'badge-primary'],
  CANCEL: ['Cancelled', 'badge-danger'],
  REVALIDATE_KEEP: ['Kept after edit', 'badge-warning'],
}

export function ActionBadge({ item }: { item: HistoryItem }) {
  const [label, cls] = LABEL[item.action_type]
  return (
    <span className="row" style={{ gap: 4 }}>
      <span className={`badge ${cls}`}>{label}</span>
      {item.conflict_override && <span className="badge badge-danger">Override</span>}
      {item.capacity_acknowledged && <span className="badge badge-warning">Over capacity</span>}
    </span>
  )
}
