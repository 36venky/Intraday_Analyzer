import { useState, useEffect, useCallback } from 'react'
import { toast } from 'react-hot-toast'
import { RefreshCw, Bell, BellOff, TrendingUp, TrendingDown } from 'lucide-react'
import { getSignals } from '../api/signals'
import clsx from 'clsx'

const PAGE_SIZE = 30

function SignalRow({ signal }) {
  const isBuy  = signal.signal === 'BUY'
  const firedAt = new Date(signal.fired_at)
  const timeStr = firedAt.toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })
  const dateStr = firedAt.toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })
  const isToday = firedAt.toDateString() === new Date().toDateString()

  return (
    <div className={clsx(
      'flex items-start gap-4 px-4 py-3 rounded-lg border transition-all duration-150 hover:bg-dark-800/50',
      isBuy
        ? 'border-green-900/40 bg-green-950/10'
        : 'border-red-900/40 bg-red-950/10'
    )}>
      {/* Icon */}
      <div className={clsx(
        'w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0 mt-0.5',
        isBuy ? 'bg-green-900/50 text-green-400' : 'bg-red-900/50 text-red-400'
      )}>
        {isBuy ? <TrendingUp size={16} /> : <TrendingDown size={16} />}
      </div>

      {/* Main */}
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2 flex-wrap">
          <span className="font-semibold text-dark-100 text-sm">{signal.ticker}</span>
          {isBuy
            ? <span className="badge-buy">📈 BUY</span>
            : <span className="badge-sell">📉 SELL</span>}
          <span className="badge-info text-xs">{signal.strategy_name}</span>
        </div>
        {signal.reason && (
          <p className="text-xs text-dark-400 mt-0.5 truncate">{signal.reason}</p>
        )}
      </div>

      {/* Time */}
      <div className="text-right flex-shrink-0">
        <div className="text-sm font-medium text-dark-200">{timeStr}</div>
        <div className="text-xs text-dark-500">{isToday ? 'Today' : dateStr}</div>
      </div>
    </div>
  )
}

export default function SignalsFeedPage() {
  const [signals,  setSignals]  = useState([])
  const [total,    setTotal]    = useState(0)
  const [page,     setPage]     = useState(0)
  const [loading,  setLoading]  = useState(true)
  const [autoRef,  setAutoRef]  = useState(true)

  const load = useCallback(async (pageNum = 0) => {
    setLoading(true)
    try {
      const res = await getSignals(PAGE_SIZE, pageNum * PAGE_SIZE)
      if (pageNum === 0) {
        setSignals(res.data.signals)
      } else {
        setSignals(prev => [...prev, ...res.data.signals])
      }
      setTotal(res.data.total)
    } catch {
      toast.error('Failed to load signals.')
    } finally {
      setLoading(false)
    }
  }, [])

  // Initial load
  useEffect(() => { load(0) }, [load])

  // Auto-refresh every 15 seconds during market hours
  useEffect(() => {
    if (!autoRef) return
    const interval = setInterval(() => load(0), 15_000)
    return () => clearInterval(interval)
  }, [autoRef, load])

  const loadMore = () => {
    const next = page + 1
    setPage(next)
    load(next)
  }

  const hasMore = signals.length < total

  return (
    <div className="max-w-3xl mx-auto space-y-5">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-semibold text-dark-50">Signals Feed</h2>
          <p className="text-sm text-dark-400 mt-0.5">
            {total} total signal{total !== 1 ? 's' : ''} received
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => setAutoRef(a => !a)}
            className={clsx(
              'flex items-center gap-1.5 text-sm py-1.5 px-3 rounded-lg border transition-colors',
              autoRef
                ? 'bg-brand-900/30 text-brand-400 border-brand-700/40'
                : 'bg-dark-800 text-dark-400 border-dark-600'
            )}
            title={autoRef ? 'Auto-refresh ON (every 15s)' : 'Auto-refresh OFF'}
          >
            {autoRef ? <Bell size={14} /> : <BellOff size={14} />}
            {autoRef ? 'Live' : 'Paused'}
          </button>
          <button
            onClick={() => { setPage(0); load(0) }}
            className="btn-secondary flex items-center gap-1.5 text-sm py-1.5"
          >
            <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
            Refresh
          </button>
        </div>
      </div>

      {/* Feed */}
      {loading && signals.length === 0 && (
        <div className="space-y-2">
          {[1,2,3,4,5].map(i => (
            <div key={i} className="card animate-pulse flex gap-4">
              <div className="w-8 h-8 bg-dark-700 rounded-lg flex-shrink-0" />
              <div className="flex-1 space-y-2">
                <div className="h-3 bg-dark-700 rounded w-1/3" />
                <div className="h-2.5 bg-dark-800 rounded w-2/3" />
              </div>
            </div>
          ))}
        </div>
      )}

      {!loading && signals.length === 0 && (
        <div className="card flex flex-col items-center py-16 text-center">
          <Bell size={40} className="text-dark-600 mb-4" />
          <p className="text-dark-300 font-medium">No signals yet</p>
          <p className="text-dark-500 text-sm mt-1">
            Signals appear here when your active strategies trigger during market hours (9:15–15:15 IST).
          </p>
        </div>
      )}

      {signals.length > 0 && (
        <div className="space-y-2">
          {signals.map(s => (
            <SignalRow key={s.id} signal={s} />
          ))}
        </div>
      )}

      {hasMore && !loading && (
        <button onClick={loadMore} className="btn-secondary w-full">
          Load more
        </button>
      )}

      {autoRef && (
        <p className="text-xs text-dark-500 text-center">
          Auto-refreshing every 15 seconds
        </p>
      )}
    </div>
  )
}
