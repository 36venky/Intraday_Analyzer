import React from 'react'
import { TrendingUp, Activity, BarChart3, Layers } from 'lucide-react'
import useDashboardStore from '../store/dashboardStore'

const IndicatorPanel = () => {
  const indicators = useDashboardStore((state) => state.indicators)
  const toggleIndicator = useDashboardStore((state) => state.toggleIndicator)

  const sections = [
    {
      title: 'Price Overlays',
      icon: TrendingUp,
      items: [
        { key: 'ema5', label: 'EMA 5' },
        { key: 'ema9', label: 'EMA 9' },
        { key: 'ema15', label: 'EMA 15' },
        { key: 'ema21', label: 'EMA 21' },
        { key: 'ema50', label: 'EMA 50' },
        { key: 'ema200', label: 'EMA 200' },
        { key: 'vwap', label: 'VWAP' },
      ]
    },
    {
      title: 'Market Structure',
      icon: Activity,
      items: [
        { key: 'swingHighLow', label: 'Swing High/Low' },
        { key: 'swingZones', label: 'Swing Zones' },
        { key: 'supportResistance', label: 'Support/Resistance' },
        { key: 'trendlines', label: 'Trendlines' },
      ]
    },
    {
      title: 'Level Analysis',
      icon: Layers,
      items: [
        { key: 'pdhPdl', label: 'PDH/PDL' },
        { key: 'hwLevels', label: 'HW Confluence' },
      ]
    },
    {
      title: 'Advanced Structure',
      icon: Layers,
      items: [
        { key: 'fvg', label: 'Fair Value Gaps' },
        { key: 'demandSupply', label: 'Demand/Supply Zones' },
      ]
    },
    {
      title: 'Volume',
      icon: BarChart3,
      items: [
        { key: 'showVolume', label: 'Volume Bars' },
        { key: 'volumeEma', label: 'Volume 20 EMA' },
      ]
    },
    {
      title: 'Chart Type',
      icon: BarChart3,
      items: [
        { key: 'candlestick', label: 'Candlestick' },
      ]
    }
  ]

  return (
    <div className="space-y-4">
      <h2 className="text-sm font-semibold text-chart-text">Indicators</h2>
      
      {sections.map((section) => (
        <div key={section.title} className="space-y-2">
          <div className="flex items-center gap-2 text-xs font-medium text-chart-text-secondary uppercase tracking-wide">
            <section.icon size={12} />
            <span>{section.title}</span>
          </div>
          
          <div className="space-y-1">
            {section.items.map((item) => (
              <label
                key={item.key}
                className="flex items-center gap-2 cursor-pointer hover:bg-chart-hover p-1.5 rounded transition-colors"
              >
                <input
                  type="checkbox"
                  checked={indicators[item.key]}
                  onChange={() => toggleIndicator(item.key)}
                  className="indicator-checkbox"
                />
                <span className="text-xs text-chart-text">
                  {item.label}
                </span>
              </label>
            ))}
          </div>
        </div>
      ))}
    </div>
  )
}

export default IndicatorPanel
