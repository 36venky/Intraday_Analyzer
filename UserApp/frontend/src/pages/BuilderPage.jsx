import { useState, useEffect } from 'react'
import { toast } from 'react-hot-toast'
import { Sparkles, Save, RotateCcw, BookOpen, ChevronDown, ChevronUp } from 'lucide-react'
import { parseStrategy, saveStrategy, getGroups } from '../api/strategies'
import ConditionPreview from '../components/ConditionPreview'

const KEYWORD_SECTIONS = [
  {
    title: 'Indicators',
    items: [
      ['r2 / trending / strongly trending / flat', 'Linear regression R²'],
      ['volume spike / high volume / above average volume', 'Volume ratio vs average'],
      ['rsi / overbought / oversold', 'RSI (14-period)'],
      ['above vwap / below vwap', 'Price vs VWAP'],
      ['ema cross bullish / ema cross bearish', 'EMA5 × EMA21 crossover'],
      ['pdh / pdl', 'Previous day high / low'],
      ['4h resistance / 4h support', '4-hour swing levels'],
      ['candle body / strong bullish candle / doji', 'Candle anatomy'],
    ],
  },
  {
    title: 'Zone & Level Keywords',
    items: [
      ['in the zone / above the zone / below the zone', 'Swing zone position'],
      ['near the level / near', 'Within 0.3% of a key level'],
      ['broke above / broke below', 'Candle close breakout'],
      ['swept the line / bounced from / rejected from', 'Wick interactions'],
    ],
  },
  {
    title: 'Comparisons',
    items: [
      ['above / greater than / at least', 'Greater than or equal'],
      ['below / less than / at most', 'Less than or equal'],
    ],
  },
  {
    title: 'Logic & Signal',
    items: [
      ['and (default) / or', 'Combine conditions'],
      ['buy / long', 'BUY signal'],
      ['sell / short', 'SELL signal'],
    ],
  },
]

export default function BuilderPage() {
  const [name,       setName]       = useState('')
  const [text,       setText]       = useState('')
  const [group,      setGroup]      = useState('ALL')
  const [alertWA,    setAlertWA]    = useState(true)
  const [groups,     setGroups]     = useState([])
  const [parsed,     setParsed]     = useState(null)
  const [parsing,    setParsing]    = useState(false)
  const [saving,     setSaving]     = useState(false)
  const [showRef,    setShowRef]    = useState(false)

  useEffect(() => {
    getGroups()
      .then(r => setGroups(r.data))
      .catch(() => {})
  }, [])

  const handleParse = async () => {
    if (!text.trim()) { toast.error('Enter a strategy description first.'); return }
    setParsing(true)
    setParsed(null)
    try {
      const res = await parseStrategy(text, name || 'My Strategy')
      setParsed(res.data)
    } catch (err) {
      toast.error(err.response?.data?.detail ?? 'Parse failed.')
    } finally {
      setParsing(false)
    }
  }

  const handleSave = async () => {
    if (!parsed) return
    if (!name.trim()) { toast.error('Give your strategy a name.'); return }
    setSaving(true)
    try {
      await saveStrategy({
        name           : name.trim(),
        raw_text       : text,
        strategy_json  : parsed,
        stock_group    : group,
        alert_whatsapp : alertWA,
      })
      toast.success('Strategy saved! It will scan on the next 15-min candle.')
      // Reset
      setName(''); setText(''); setParsed(null)
    } catch (err) {
      toast.error(err.response?.data?.detail ?? 'Save failed.')
    } finally {
      setSaving(false)
    }
  }

  const hasValidConditions = parsed?.conditions?.some(c => ['parsed', 'llm_fixed'].includes(c.status))
  const canSave = parsed && parsed.signal && hasValidConditions && name.trim()

  return (
    <div className="max-w-3xl mx-auto space-y-5">
      {/* Header */}
      <div>
        <h2 className="text-xl font-semibold text-dark-50">Build a Strategy</h2>
        <p className="text-sm text-dark-400 mt-1">
          Describe your trading strategy in plain English. The system parses it,
          shows you what it understood, and scans 1000+ NSE tickers every 15 minutes.
          You get a WhatsApp alert when conditions are met.
        </p>
      </div>

      {/* Form card */}
      <div className="card space-y-4">
        {/* Name */}
        <div>
          <label className="label">Strategy Name</label>
          <input
            className="input"
            placeholder="e.g. High R² Volume Surge"
            value={name}
            onChange={e => setName(e.target.value)}
          />
        </div>

        {/* Strategy text */}
        <div>
          <label className="label">Strategy Description</label>
          <textarea
            className="input h-28 resize-none leading-relaxed"
            placeholder={
              'Examples:\n' +
              '  r2 above 0.90 and volume spike, buy\n' +
              '  trending and above vwap and ema cross bullish, buy\n' +
              '  price broke above pdh and above average volume, buy\n' +
              '  overbought and bearish candle and below vwap, sell'
            }
            value={text}
            onChange={e => setText(e.target.value)}
          />
        </div>

        {/* Group + WhatsApp row */}
        <div className="flex gap-4 flex-wrap">
          <div className="flex-1 min-w-[160px]">
            <label className="label">Stock Group</label>
            <select
              className="input"
              value={group}
              onChange={e => setGroup(e.target.value)}
            >
              {groups.map(g => (
                <option key={g.value} value={g.value}>{g.label}</option>
              ))}
            </select>
          </div>

          <div className="flex items-end gap-3 pb-0.5">
            <label className="flex items-center gap-2 cursor-pointer select-none">
              <div className="relative">
                <input
                  type="checkbox"
                  className="sr-only peer"
                  checked={alertWA}
                  onChange={e => setAlertWA(e.target.checked)}
                />
                <div className="w-9 h-5 bg-dark-700 rounded-full peer peer-checked:bg-brand-600 transition-colors" />
                <div className="absolute left-0.5 top-0.5 w-4 h-4 bg-white rounded-full shadow transition-transform peer-checked:translate-x-4" />
              </div>
              <span className="text-sm text-dark-300">WhatsApp Alerts</span>
            </label>
          </div>
        </div>

        {/* Action buttons */}
        <div className="flex gap-3 pt-1">
          <button
            onClick={handleParse}
            disabled={parsing || !text.trim()}
            className="btn-primary flex items-center gap-2 flex-1"
          >
            {parsing
              ? <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
              : <Sparkles size={16} />
            }
            {parsing ? 'Parsing…' : 'Parse Strategy'}
          </button>

          {parsed && (
            <button
              onClick={() => { setParsed(null); setText(''); setName('') }}
              className="btn-secondary flex items-center gap-2"
            >
              <RotateCcw size={14} />
              Reset
            </button>
          )}
        </div>
      </div>

      {/* Parse result */}
      {parsed && (
        <div className="card space-y-4 animate-slide-up">
          <h3 className="text-sm font-semibold text-dark-200 uppercase tracking-wide">
            Parse Preview
          </h3>
          <ConditionPreview result={parsed} />

          {/* Save button — always visible after parsing, disabled with reason when not ready */}
          <div className="pt-2 border-t border-dark-700 space-y-2">
            {!canSave && (
              <div className="flex flex-col gap-1">
                {!parsed.signal && (
                  <p className="text-xs text-amber-400 flex items-center gap-1.5">
                    <span className="text-amber-500">⚠</span>
                    No BUY/SELL signal detected — add <code className="bg-dark-800 px-1 rounded">buy</code> or <code className="bg-dark-800 px-1 rounded">sell</code> at the end of your strategy.
                  </p>
                )}
                {parsed.signal && !parsed.conditions?.some(c => ['parsed', 'llm_fixed'].includes(c.status)) && (
                  <p className="text-xs text-amber-400 flex items-center gap-1.5">
                    <span className="text-amber-500">⚠</span>
                    No conditions were understood — rephrase using keywords from the reference below.
                  </p>
                )}
              </div>
            )}

            <button
              onClick={handleSave}
              disabled={saving || !canSave}
              title={!canSave ? 'Fix the issues above before saving' : 'Save and activate this strategy'}
              className="btn-primary w-full flex items-center justify-center gap-2 disabled:opacity-40 disabled:cursor-not-allowed"
            >
              {saving
                ? <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                : <Save size={16} />
              }
              {saving ? 'Saving…' : 'Save & Activate Strategy'}
            </button>

            {!name.trim() && parsed && (
              <p className="text-xs text-amber-400 text-center">
                ⚠ Give your strategy a name above before saving.
              </p>
            )}
          </div>
        </div>
      )}

      {/* Keyword reference (collapsible) */}
      <div className="card">
        <button
          onClick={() => setShowRef(r => !r)}
          className="w-full flex items-center justify-between text-sm font-medium text-dark-300 hover:text-dark-100 transition-colors"
        >
          <span className="flex items-center gap-2"><BookOpen size={15} /> Keyword Reference</span>
          {showRef ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
        </button>

        {showRef && (
          <div className="mt-4 space-y-5 animate-fade-in">
            {KEYWORD_SECTIONS.map(sec => (
              <div key={sec.title}>
                <h4 className="text-xs font-semibold text-dark-400 uppercase tracking-wide mb-2">
                  {sec.title}
                </h4>
                <div className="space-y-1">
                  {sec.items.map(([kw, desc]) => (
                    <div key={kw} className="flex gap-3 text-sm">
                      <code className="text-brand-400 font-mono text-xs bg-dark-800 px-2 py-0.5 rounded min-w-0 flex-shrink-0">
                        {kw}
                      </code>
                      <span className="text-dark-400 text-xs mt-0.5">{desc}</span>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
