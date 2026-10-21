import { Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider, useAuth } from './context/AuthContext'

import LoginPage        from './pages/LoginPage'
import RegisterPage     from './pages/RegisterPage'
import DashboardLayout  from './layouts/DashboardLayout'
import BuilderPage      from './pages/BuilderPage'
import MyStrategiesPage from './pages/MyStrategiesPage'
import SignalsFeedPage  from './pages/SignalsFeedPage'
import ProfilePage      from './pages/ProfilePage'

function PrivateRoute({ children }) {
  const { user, loading } = useAuth()
  if (loading) return (
    <div className="h-screen flex items-center justify-center bg-dark-950">
      <div className="w-8 h-8 border-2 border-brand-500 border-t-transparent rounded-full animate-spin" />
    </div>
  )
  return user ? children : <Navigate to="/login" replace />
}

function PublicRoute({ children }) {
  const { user, loading } = useAuth()
  if (loading) return null
  return user ? <Navigate to="/builder" replace /> : children
}

export default function App() {
  return (
    <AuthProvider>
      <Routes>
        {/* Public */}
        <Route path="/login"    element={<PublicRoute><LoginPage /></PublicRoute>} />
        <Route path="/register" element={<PublicRoute><RegisterPage /></PublicRoute>} />

        {/* Private — all inside the dashboard shell */}
        <Route path="/" element={<PrivateRoute><DashboardLayout /></PrivateRoute>}>
          <Route index             element={<Navigate to="/builder" replace />} />
          <Route path="builder"    element={<BuilderPage />} />
          <Route path="strategies" element={<MyStrategiesPage />} />
          <Route path="signals"    element={<SignalsFeedPage />} />
          <Route path="profile"    element={<ProfilePage />} />
        </Route>

        <Route path="*" element={<Navigate to="/builder" replace />} />
      </Routes>
    </AuthProvider>
  )
}
