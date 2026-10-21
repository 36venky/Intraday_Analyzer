import { NavLink } from 'react-router-dom'
import { TrendingUp, LayoutList, Bell, User, LogOut, Activity } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import clsx from 'clsx'

const NAV = [
  { to: '/builder',    icon: TrendingUp,  label: 'Strategy Builder' },
  { to: '/strategies', icon: LayoutList,  label: 'My Strategies'    },
  { to: '/signals',    icon: Bell,        label: 'Signals Feed'     },
  { to: '/profile',    icon: User,        label: 'Profile'          },
]

export default function Sidebar() {
  const { user, logout } = useAuth()

  return (
    <aside className="w-60 flex-shrink-0 bg-dark-900 border-r border-dark-700 flex flex-col">
      {/* Logo */}
      <div className="h-16 flex items-center gap-2.5 px-5 border-b border-dark-700">
        <div className="w-8 h-8 bg-brand-600 rounded-lg flex items-center justify-center">
          <Activity className="w-4.5 h-4.5 text-white" size={18} />
        </div>
        <div>
          <div className="text-sm font-bold text-dark-50 leading-tight">Intraday</div>
          <div className="text-[10px] text-dark-400 uppercase tracking-widest leading-tight">Analyzer</div>
        </div>
      </div>

      {/* Nav */}
      <nav className="flex-1 py-4 px-3 space-y-0.5">
        {NAV.map(({ to, icon: Icon, label }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) => clsx(
              'flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors duration-150',
              isActive
                ? 'bg-brand-600/20 text-brand-400 border border-brand-600/30'
                : 'text-dark-400 hover:text-dark-100 hover:bg-dark-800'
            )}
          >
            <Icon size={16} />
            {label}
          </NavLink>
        ))}
      </nav>

      {/* User footer */}
      <div className="p-3 border-t border-dark-700">
        <div className="flex items-center gap-3 px-2 py-2 rounded-lg">
          <div className="w-8 h-8 bg-brand-700 rounded-full flex items-center justify-center text-sm font-bold text-white flex-shrink-0">
            {user?.name?.[0]?.toUpperCase() ?? 'U'}
          </div>
          <div className="flex-1 min-w-0">
            <div className="text-sm font-medium text-dark-100 truncate">{user?.name}</div>
            <div className="text-xs text-dark-400 truncate">{user?.email}</div>
          </div>
        </div>
        <button
          onClick={logout}
          className="mt-1 w-full flex items-center gap-2 px-3 py-2 text-sm text-dark-400 hover:text-red-400 hover:bg-red-900/20 rounded-lg transition-colors duration-150"
        >
          <LogOut size={14} />
          Sign out
        </button>
      </div>
    </aside>
  )
}
