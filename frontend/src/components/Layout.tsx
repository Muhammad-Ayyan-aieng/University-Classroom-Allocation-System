import { NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../auth'
import BuiltBy from './BuiltBy'

const NAV = [
  { to: '/', label: 'Dashboard', end: true },
  { to: '/allocate', label: 'Allocate classrooms' },
  { to: '/timetables', label: 'Timetables' },
  { to: '/free-rooms', label: 'Free classrooms' },
  { to: '/lectures', label: 'Lectures' },
  { to: '/classrooms', label: 'Classrooms' },
  { to: '/faculties', label: 'Faculties' },
  { to: '/teachers', label: 'Teachers' },
  { to: '/reports', label: 'Reports' },
  { to: '/history', label: 'History' },
  { to: '/semester', label: 'End of semester' },
]

export default function Layout() {
  const { username, logout } = useAuth()
  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark">CA</span>
          <div className="brand-title">Classroom Allocation</div>
        </div>
        <nav>
          {NAV.map((n) => (
            <NavLink key={n.to} to={n.to} end={n.end} className={({ isActive }) => (isActive ? 'nav active' : 'nav')}>
              {n.label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-foot">
          <div className="muted small">Signed in as</div>
          <div className="user">{username}</div>
          <button className="btn btn-ghost btn-sm" onClick={logout}>
            Sign out
          </button>
        </div>
      </aside>
      <main className="content">
        <div>
          <Outlet />
        </div>
        <BuiltBy />
      </main>
    </div>
  )
}
