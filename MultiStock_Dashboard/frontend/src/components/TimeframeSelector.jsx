import React from 'react'
import { Clock, Calendar, Activity } from 'lucide-react'
import useDashboardStore from '../store/dashboardStore'

const TimeframeSelector = () => {
  const interval = useDashboardStore((state) => state.interval)
  const period = useDashboardStore((state) => state.period)
  const setInterval = useDashboardStore((state) => state.setInterval)
  const setPeriod = useDashboardStore((state) => state.setPeriod)
  const refreshRate = useDashboardStore((state) => state.refreshRate)
  const setRefreshRate = useDashboardStore((state) => state.setRefreshRate)

  const intervals = [
    { value: '1m', label: '1m' },
    { value: '5m', label: '5m' },
    { value: '15m', label: '15m' },
    { value: '1h', label: '1h' },
    { value: '4h', label: '4h' },
    { value: '1d', label: '1d' },
  ]

  const getPeriods = (interval) => {
    if (interval === '1m') {
      return ['1d', '5d']
    } else if (interval === '5m' || interval === '15m') {
      return ['1d', '5d', '1mo']
    } else if (interval === '1h' || interval === '4h') {
      return ['1d', '5d', '1mo', '3mo']
    }
    return ['1d', '5d', '1mo', '3mo', '6mo', '1y']
  }

  const handleIntervalChange = (newInterval) => {
    setInterval(newInterval)
    const validPeriods = getPeriods(newInterval)
    if (!validPeriods.includes(period)) {
      setPeriod(validPeriods[0])
    }
  }

  return (
    <div className="flex items-center gap-6 flex-wrap">
      <div className="flex items-center gap-2">
        <Clock size={14} className="text-chart-text-secondary" />
        <span className="text-xs text-chart-text-secondary">Interval:</span>
        <div className="flex gap-1">
          {intervals.map((item) => (
            <button
              key={item.value}
              onClick={() => handleIntervalChange(item.value)}
              className={`px-2 py-1 text-xs rounded transition-colors ${
                interval === item.value 
                  ? 'bg-chart-up text-white' 
                  : 'bg-chart-surface border border-chart-border text-chart-text hover:bg-chart-hover'
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>
      </div>

      <div className="flex items-center gap-2">
        <Calendar size={14} className="text-chart-text-secondary" />
        <span className="text-xs text-chart-text-secondary">Period:</span>
        <div className="flex gap-1 flex-wrap">
          {getPeriods(interval).map((item) => (
            <button
              key={item}
              onClick={() => setPeriod(item)}
              className={`px-2 py-1 text-xs rounded transition-colors ${
                period === item 
                  ? 'bg-chart-up text-white' 
                  : 'bg-chart-surface border border-chart-border text-chart-text hover:bg-chart-hover'
              }`}
            >
              {item}
            </button>
          ))}
        </div>
      </div>

      <div className="flex items-center gap-2">
        <Activity size={14} className="text-chart-text-secondary" />
        <span className="text-xs text-chart-text-secondary">Refresh:</span>
        <input
          type="number"
          min="5"
          max="120"
          step="5"
          value={refreshRate}
          onChange={(e) => setRefreshRate(Number(e.target.value))}
          className="input w-16 text-xs py-1 px-2"
        />
        <span className="text-xs text-chart-text-secondary">s</span>
      </div>
    </div>
  )
}

export default TimeframeSelector
