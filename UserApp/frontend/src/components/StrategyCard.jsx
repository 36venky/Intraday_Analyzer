import { Trash2, Play, Pause, ChevronDown, ChevronUp } from 'lucide-react'
import { useState } from 'react'
import clsx from 'clsx'

export default function StrategyCard({ strategy, onToggle, onDelete }) {
  const [expanded, setExpanded] = useState(false)

  const {
    id, name, raw_text, signal, active,
    stock_group, condition_count, condition_logic,
    last_triggered, created_at, alert_whatsapp,
  } = strategy

  return (
    <div className={clsx(
      'card transition-all duration-200',
      active ? 'border-dark-600' : 'border-dark-700 opacity-60'
    )}>
      <div className="flex items-start justify-between gap-4">
        {/* Left */}
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="font-semibold text-dark-100 truncate">{name}</span>
            {signal === 'BUY'  && <span className="badge-buy">📈 BUY</span>}
            {signal === 'SELL' && <span className="badge-sell">📉 SELL</span>}
            <span className="badge-info">{stock_group}</span>
            <span className="badge-info">{condition_logic}</span>
            {alert_whatsapp && <span className="badge-info">📱 WhatsApp</span>}
          </div>

          <p className="mt-1.5 text-xs text-dark-400 italic truncate">"{raw_text}"</p>

          <div className="mt-2 flex items-center gap-3 text-[11px] text-dark-500">
            <span>{condition_count} condition{condition_count !== 1 ? 's' : ''}</span>
            <span>·</span>
            <span>Created {new Date(created_at).toLocaleDateString()}</span>
            {last_triggered && (
              <>
                <span>·</span>
                <span className="text-brand-500">
                  Last fired {new Date(last_triggered).toLocaleString()}
                </span>
              </>
            )}
          </div>
        </div>

        {/* Actions */}
        <div className="flex items-center gap-2 flex-shrink-0">
          <button
            onClick={() => setExpanded(e => !e)}
            className="p-1.5 text-dark-400 hover:text-dark-100 hover:bg-dark-800 rounded-lg transition-colors"
            title="Details"
          >
            {expanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
          </button>

          <button
            onClick={() => onToggle(id, !active)}
            className={clsx(
              'p-1.5 rounded-lg transition-colors',
              active
                ? 'text-brand-400 hover:text-brand-300 hover:bg-brand-900/30'
                : 'text-dark-500 hover:text-dark-300 hover:bg-dark-800'
            )}
            title={active ? 'Pause strategy' : 'Activate strategy'}
          >
            {active ? <Pause size={16} /> : <Play size={16} />}
          </button>

          <button
            onClick={() => onDelete(id, name)}
            className="p-1.5 text-dark-500 hover:text-red-400 hover:bg-red-900/20 rounded-lg transition-colors"
            title="Delete strategy"
          >
            <Trash2 size={16} />
          </button>
        </div>
      </div>

      {/* Status indicator */}
      <div className="mt-3 flex items-center gap-1.5">
        <span className={active ? 'status-dot-green' : 'status-dot-gray'} />
        <span className="text-xs text-dark-400">
          {active ? 'Active — scanning every 15 min candle' : 'Paused — not scanning'}
        </span>
      </div>

      {/* Expanded raw text */}
      {expanded && (
        <div className="mt-3 pt-3 border-t border-dark-700 animate-fade-in">
          <p className="text-xs text-dark-400 mb-1">Strategy description:</p>
          <p className="text-sm text-dark-200 bg-dark-800 rounded-lg px-3 py-2 font-mono">
            {raw_text}
          </p>
        </div>
      )}
    </div>
  )
}
