import { useLocation } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { CheckCircle, AlertCircle } from 'lucide-react'

const TITLES = {
  '/builder'    : 'Strategy Builder',
  '/strategies' : 'My Strategies',
  '/signals'    : 'Signals Feed',
  '/profile'    : 'Profile & Settings',
}

export default function TopBar() {
  const { pathname } = useLocation()
  const { user }     = useAuth()

  return (
    <header className="h-16 flex-shrink-0 border-b border-dark-700 bg-dark-900/50 backdrop-blur flex items-center justify-between px-6">
      <h1 className="text-base font-semibold text-dark-100">
        {TITLES[pathname] ?? 'Intraday Analyzer'}
      </h1>

      <div className="flex items-center gap-3">
        {/* WhatsApp verification badge */}
        {user && (
          user.is_verified
            ? (
              <span className="flex items-center gap-1.5 text-xs text-brand-400 bg-brand-900/30 border border-brand-700/40 px-2.5 py-1 rounded-full">
                <CheckCircle size={12} />
                WhatsApp verified
              </span>
            ) : (
              <span className="flex items-center gap-1.5 text-xs text-amber-400 bg-amber-900/20 border border-amber-700/30 px-2.5 py-1 rounded-full">
                <AlertCircle size={12} />
                Verify WhatsApp
              </span>
            )
        )}

        {/* Live indicator */}
        <div className="flex items-center gap-1.5 text-xs text-dark-400">
          <span className="status-dot-green" />
          Server live
        </div>
      </div>
    </header>
  )
}
