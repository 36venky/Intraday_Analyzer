import { useState, useEffect, useCallback } from 'react'
import { toast } from 'react-hot-toast'
import { Plus, RefreshCw, SearchX } from 'lucide-react'
import { Link } from 'react-router-dom'
import { listStrategies, toggleStrategy, deleteStrategy } from '../api/strategies'
import StrategyCard from '../components/StrategyCard'

export default function MyStrategiesPage() {
  const [strategies, setStrategies] = useState([])
  const [loading,    setLoading]    = useState(true)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await listStrategies()
      setStrategies(res.data)
    } catch {
      toast.error('Failed to load strategies.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])

  const handleToggle = async (id, active) => {
    try {
      await toggleStrategy(id, active)
      setStrategies(prev => prev.map(s => s.id === id ? { ...s, active } : s))
      toast.success(active ? 'Strategy activated.' : 'Strategy paused.')
    } catch {
      toast.error('Failed to update strategy.')
    }
  }

  const handleDelete = async (id, name) => {
    if (!window.confirm(`Delete "${name}"? This cannot be undone.`)) return
    try {
      await deleteStrategy(id)
      setStrategies(prev => prev.filter(s => s.id !== id))
      toast.success('Strategy deleted.')
    } catch {
      toast.error('Failed to delete strategy.')
    }
  }

  const active   = strategies.filter(s => s.active)
  const inactive = strategies.filter(s => !s.active)

  return (
    <div className="max-w-3xl mx-auto space-y-5">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-semibold text-dark-50">My Strategies</h2>
          <p className="text-sm text-dark-400 mt-0.5">
            {active.length} active · {inactive.length} paused
          </p>
        </div>
        <div className="flex gap-2">
          <button onClick={load} className="btn-secondary flex items-center gap-1.5 text-sm py-1.5">
            <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
            Refresh
          </button>
          <Link to="/builder" className="btn-primary flex items-center gap-1.5 text-sm py-1.5">
            <Plus size={14} />
            New Strategy
          </Link>
        </div>
      </div>

      {loading && (
        <div className="space-y-3">
          {[1,2,3].map(i => (
            <div key={i} className="card animate-pulse">
              <div className="h-4 bg-dark-700 rounded w-1/3 mb-2" />
              <div className="h-3 bg-dark-800 rounded w-2/3" />
            </div>
          ))}
        </div>
      )}

      {!loading && strategies.length === 0 && (
        <div className="card flex flex-col items-center py-16 text-center">
          <SearchX size={40} className="text-dark-600 mb-4" />
          <p className="text-dark-300 font-medium">No strategies yet</p>
          <p className="text-dark-500 text-sm mt-1 mb-4">
            Build your first strategy and it will appear here.
          </p>
          <Link to="/builder" className="btn-primary flex items-center gap-2">
            <Plus size={16} /> Build Strategy
          </Link>
        </div>
      )}

      {!loading && active.length > 0 && (
        <div className="space-y-3">
          <h3 className="text-xs font-semibold text-dark-400 uppercase tracking-wide px-1">
            Active ({active.length})
          </h3>
          {active.map(s => (
            <StrategyCard
              key={s.id}
              strategy={s}
              onToggle={handleToggle}
              onDelete={handleDelete}
            />
          ))}
        </div>
      )}

      {!loading && inactive.length > 0 && (
        <div className="space-y-3">
          <h3 className="text-xs font-semibold text-dark-400 uppercase tracking-wide px-1">
            Paused ({inactive.length})
          </h3>
          {inactive.map(s => (
            <StrategyCard
              key={s.id}
              strategy={s}
              onToggle={handleToggle}
              onDelete={handleDelete}
            />
          ))}
        </div>
      )}
    </div>
  )
}
