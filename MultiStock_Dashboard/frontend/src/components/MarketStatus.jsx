import React from 'react'
import { Activity } from 'lucide-react'
import useDashboardStore from '../store/dashboardStore'

const MarketStatus = () => {
  const isMarketOpen = useDashboardStore((state) => state.isMarketOpen)
  const refreshRate = useDashboardStore((state) => state.refreshRate)

  return (
    <div className="flex items-center gap-2 text-sm">
      <Activity 
        size={16} 
        className={isMarketOpen ? 'text-chart-up' : 'text-chart-down'} 
      />
      <span className="text-chart-text-secondary">
        Market: 
      </span>
      <span className={isMarketOpen ? 'text-chart-up' : 'text-chart-down'}>
        {isMarketOpen ? 'OPEN' : 'CLOSED'}
      </span>
      {isMarketOpen && (
        <>
          <span className="text-chart-text-secondary mx-2">•</span>
          <span className="text-chart-text-secondary">
            Auto-refresh: {refreshRate}s
          </span>
        </>
      )}
    </div>
  )
}

export default MarketStatus
