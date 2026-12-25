import React, { useState, useRef, useEffect } from 'react'
import { ChevronDown } from 'lucide-react'
import useDashboardStore from '../store/dashboardStore'

const InlineControls = () => {
  const interval = useDashboardStore((state) => state.interval)
  const setInterval = useDashboardStore((state) => state.setInterval)
  const indicators = useDashboardStore((state) => state.indicators)
  const toggleIndicator = useDashboardStore((state) => state.toggleIndicator)
  
  const [showIndicators, setShowIndicators] = useState(false)
  const [showStructure, setShowStructure] = useState(false)
  
  const indicatorsRef = useRef(null)
  const structureRef = useRef(null)

  // Close dropdowns on click outside
  useEffect(() => {
    const handleClickOutside = (event) => {
      if (indicatorsRef.current && !indicatorsRef.current.contains(event.target)) {
        setShowIndicators(false)
      }
      if (structureRef.current && !structureRef.current.contains(event.target)) {
        setShowStructure(false)
      }
    }
    
    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [])

  const intervals = ['1m', '5m', '15m', '1h', '4h', '1d']

  return (
    <div className="flex items-center gap-6 flex-wrap">
      {/* Interval Selector */}
      <div className="flex items-center gap-2">
        <span className="text-xs text-chart-text-secondary">Interval:</span>
        <div className="flex gap-1">
          {intervals.map((int) => (
            <button
              key={int}
              onClick={() => setInterval(int)}
              className={`px-2 py-1 text-xs font-medium rounded transition-colors ${
                interval === int
                  ? 'bg-chart-up text-white'
                  : 'bg-chart-surface text-chart-text hover:bg-chart-hover'
              }`}
            >
              {int}
            </button>
          ))}
        </div>
      </div>

      {/* Candle Type Toggle */}
      <div className="flex items-center gap-2">
        <span className="text-xs text-chart-text-secondary">Chart:</span>
        <div className="flex gap-1">
          <button
            onClick={() => !indicators.candlestick && toggleIndicator('candlestick')}
            className={`px-2 py-1 text-xs font-medium rounded transition-colors ${
              indicators.candlestick
                ? 'bg-chart-up text-white'
                : 'bg-chart-surface text-chart-text hover:bg-chart-hover'
            }`}
          >
            Candle
          </button>
          <button
            onClick={() => indicators.candlestick && toggleIndicator('candlestick')}
            className={`px-2 py-1 text-xs font-medium rounded transition-colors ${
              !indicators.candlestick
                ? 'bg-chart-up text-white'
                : 'bg-chart-surface text-chart-text hover:bg-chart-hover'
            }`}
          >
            Line
          </button>
        </div>
      </div>

      {/* Indicators Dropdown */}
      <div className="relative" ref={indicatorsRef}>
        <button
          onClick={() => {
            setShowIndicators(!showIndicators)
            setShowStructure(false)
          }}
          className="flex items-center gap-1 px-2 py-1 text-xs font-medium bg-chart-surface hover:bg-chart-hover rounded transition-colors"
        >
          <span>Indicators</span>
          <ChevronDown size={14} className={`transition-transform ${showIndicators ? 'rotate-180' : ''}`} />
        </button>
        
        {showIndicators && (
          <div className="absolute top-full left-0 mt-1 bg-chart-surface border border-chart-border rounded shadow-lg z-50 p-2 min-w-[180px]">
            <div className="space-y-1">
              <label className="flex items-center gap-2 text-xs hover:bg-chart-hover px-2 py-1 rounded cursor-pointer">
                <input type="checkbox" checked={indicators.ema5} onChange={() => toggleIndicator('ema5')} className="indicator-checkbox" />
                <span className="text-chart-text">EMA 5</span>
              </label>
              <label className="flex items-center gap-2 text-xs hover:bg-chart-hover px-2 py-1 rounded cursor-pointer">
                <input type="checkbox" checked={indicators.ema9} onChange={() => toggleIndicator('ema9')} className="indicator-checkbox" />
                <span className="text-chart-text">EMA 9</span>
              </label>
              <label className="flex items-center gap-2 text-xs hover:bg-chart-hover px-2 py-1 rounded cursor-pointer">
                <input type="checkbox" checked={indicators.ema15} onChange={() => toggleIndicator('ema15')} className="indicator-checkbox" />
                <span className="text-chart-text">EMA 15</span>
              </label>
              <label className="flex items-center gap-2 text-xs hover:bg-chart-hover px-2 py-1 rounded cursor-pointer">
                <input type="checkbox" checked={indicators.ema21} onChange={() => toggleIndicator('ema21')} className="indicator-checkbox" />
                <span className="text-chart-text">EMA 21</span>
              </label>
              <label className="flex items-center gap-2 text-xs hover:bg-chart-hover px-2 py-1 rounded cursor-pointer">
                <input type="checkbox" checked={indicators.ema50} onChange={() => toggleIndicator('ema50')} className="indicator-checkbox" />
                <span className="text-chart-text">EMA 50</span>
              </label>
              <label className="flex items-center gap-2 text-xs hover:bg-chart-hover px-2 py-1 rounded cursor-pointer">
                <input type="checkbox" checked={indicators.ema200} onChange={() => toggleIndicator('ema200')} className="indicator-checkbox" />
                <span className="text-chart-text">EMA 200</span>
              </label>
              <label className="flex items-center gap-2 text-xs hover:bg-chart-hover px-2 py-1 rounded cursor-pointer">
                <input type="checkbox" checked={indicators.vwap} onChange={() => toggleIndicator('vwap')} className="indicator-checkbox" />
                <span className="text-chart-text">VWAP</span>
              </label>
            </div>
          </div>
        )}
      </div>

      {/* Structure Dropdown */}
      <div className="relative" ref={structureRef}>
        <button
          onClick={() => {
            setShowStructure(!showStructure)
            setShowIndicators(false)
          }}
          className="flex items-center gap-1 px-2 py-1 text-xs font-medium bg-chart-surface hover:bg-chart-hover rounded transition-colors"
        >
          <span>Structure</span>
          <ChevronDown size={14} className={`transition-transform ${showStructure ? 'rotate-180' : ''}`} />
        </button>
        
        {showStructure && (
          <div className="absolute top-full left-0 mt-1 bg-chart-surface border border-chart-border rounded shadow-lg z-50 p-2 min-w-[180px]">
            <div className="space-y-1">
              <label className="flex items-center gap-2 text-xs hover:bg-chart-hover px-2 py-1 rounded cursor-pointer">
                <input type="checkbox" checked={indicators.swingHighLow} onChange={() => toggleIndicator('swingHighLow')} className="indicator-checkbox" />
                <span className="text-chart-text">Swing High/Low</span>
              </label>
              <label className="flex items-center gap-2 text-xs hover:bg-chart-hover px-2 py-1 rounded cursor-pointer">
                <input type="checkbox" checked={indicators.trendlines} onChange={() => toggleIndicator('trendlines')} className="indicator-checkbox" />
                <span className="text-chart-text">Trendlines</span>
              </label>
              <label className="flex items-center gap-2 text-xs hover:bg-chart-hover px-2 py-1 rounded cursor-pointer">
                <input type="checkbox" checked={indicators.pdhPdl} onChange={() => toggleIndicator('pdhPdl')} className="indicator-checkbox" />
                <span className="text-chart-text">PDH/PDL</span>
              </label>
              <label className="flex items-center gap-2 text-xs hover:bg-chart-hover px-2 py-1 rounded cursor-pointer">
                <input type="checkbox" checked={indicators.hwLevels} onChange={() => toggleIndicator('hwLevels')} className="indicator-checkbox" />
                <span className="text-chart-text">H&W Levels</span>
              </label>
              <label className="flex items-center gap-2 text-xs hover:bg-chart-hover px-2 py-1 rounded cursor-pointer">
                <input type="checkbox" checked={indicators.fvg} onChange={() => toggleIndicator('fvg')} className="indicator-checkbox" />
                <span className="text-chart-text">Fair Value Gap</span>
              </label>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

export default InlineControls
