import { CheckCircle2, XCircle, Bot, AlertTriangle } from 'lucide-react'
import clsx from 'clsx'

/**
 * Renders the parsed strategy conditions in a clear visual table.
 * Used in BuilderPage after parsing.
 */
export default function ConditionPreview({ result }) {
  if (!result) return null

  const { conditions = [], condition_logic, signal, tier, parse_notes = [] } = result

  const tierConfig = {
    rule_based   : { label: '⚡ Rule-based', cls: 'text-brand-400 bg-brand-900/30 border-brand-700/40' },
    llm_assisted : { label: '🤖 AI-assisted', cls: 'text-purple-400 bg-purple-900/30 border-purple-700/40' },
    partial      : { label: '⚠️ Partial', cls: 'text-amber-400 bg-amber-900/30 border-amber-700/40' },
  }

  const tc = tierConfig[tier] ?? { label: tier, cls: 'text-dark-400 bg-dark-800 border-dark-600' }

  return (
    <div className="space-y-4 animate-fade-in">
      {/* Summary row */}
      <div className="flex flex-wrap gap-2">
        {signal === 'BUY'  && <span className="badge-buy text-sm px-3 py-1">📈 BUY Signal</span>}
        {signal === 'SELL' && <span className="badge-sell text-sm px-3 py-1">📉 SELL Signal</span>}
        {!signal           && <span className="badge-info text-sm px-3 py-1">⚠️ No signal detected</span>}

        <span className="badge-info text-sm px-3 py-1">
          Logic: <strong className="text-dark-100 ml-1">{condition_logic}</strong>
        </span>

        <span className={clsx('inline-flex items-center gap-1 px-3 py-1 rounded-full text-xs font-medium border', tc.cls)}>
          {tc.label}
        </span>
      </div>

      {/* Conditions table */}
      {conditions.length > 0 && (
        <div className="rounded-lg border border-dark-700 overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-dark-800 text-dark-400 text-xs uppercase tracking-wide">
                <th className="text-left px-4 py-2 w-8"></th>
                <th className="text-left px-4 py-2">Indicator</th>
                <th className="text-left px-4 py-2">Operator</th>
                <th className="text-left px-4 py-2">Value</th>
                <th className="text-left px-4 py-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-dark-800">
              {conditions.map((c, i) => {
                const parsed = c.status === 'parsed' || c.status === 'llm_fixed'
                return (
                  <tr key={i} className={clsx('transition-colors', parsed ? 'hover:bg-dark-800/50' : 'bg-red-950/20')}>
                    <td className="px-4 py-3">
                      {parsed
                        ? <CheckCircle2 size={15} className="text-brand-500" />
                        : <XCircle      size={15} className="text-red-500" />}
                    </td>
                    <td className="px-4 py-3 font-mono text-dark-200">{c.indicator ?? '—'}</td>
                    <td className="px-4 py-3 text-dark-300">{c.operator  ?? '—'}</td>
                    <td className="px-4 py-3 font-mono text-dark-200">{c.value ?? 'null'}</td>
                    <td className="px-4 py-3">
                      {c.status === 'parsed'    && <span className="text-brand-400 text-xs">parsed</span>}
                      {c.status === 'llm_fixed' && <span className="text-purple-400 text-xs flex items-center gap-1"><Bot size={11} />AI fixed</span>}
                      {c.status === 'failed'    && <span className="text-red-400 text-xs">{c.reason ?? 'failed'}</span>}
                      {c.status === 'unresolved'&& <span className="text-amber-400 text-xs">unresolved</span>}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}

      {/* Parser notes */}
      {parse_notes.length > 0 && (
        <div className="space-y-1.5">
          {parse_notes.map((note, i) => {
            const isOk   = note.startsWith('✅')
            const isErr  = note.startsWith('❌')
            const isWarn = note.startsWith('⚠️')
            return (
              <div key={i} className={clsx(
                'text-xs px-3 py-2 rounded-lg',
                isOk   && 'bg-brand-900/20 text-brand-400',
                isErr  && 'bg-red-900/20 text-red-400',
                isWarn && 'bg-amber-900/20 text-amber-400',
                !isOk && !isErr && !isWarn && 'bg-dark-800 text-dark-300',
              )}>
                {note}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
