import { Navigate, Route, Routes } from 'react-router-dom'
import { useAuth } from './auth'
import Layout from './components/Layout'
import Login from './pages/Login'
import Allocate from './pages/Allocate'
import Classrooms from './pages/Classrooms'
import Dashboard from './pages/Dashboard'
import Faculties from './pages/Faculties'
import FreeRooms from './pages/FreeRooms'
import History from './pages/History'
import Lectures from './pages/Lectures'
import Reports from './pages/Reports'
import Semester from './pages/Semester'
import Teachers from './pages/Teachers'
import Timetables from './pages/Timetables'

export default function App() {
  const { username, ready } = useAuth()
  if (!ready) return <div className="center muted">Loading…</div>
  if (!username) return <Login />

  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="allocate" element={<Allocate />} />
        <Route path="timetables" element={<Timetables />} />
        <Route path="free-rooms" element={<FreeRooms />} />
        <Route path="lectures" element={<Lectures />} />
        <Route path="classrooms" element={<Classrooms />} />
        <Route path="faculties" element={<Faculties />} />
        <Route path="teachers" element={<Teachers />} />
        <Route path="reports" element={<Reports />} />
        <Route path="history" element={<History />} />
        <Route path="semester" element={<Semester />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}
