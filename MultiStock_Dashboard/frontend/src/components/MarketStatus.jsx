import React from 'react'
import { Activity } from 'lucide-react'
import useDashboardStore from '../store/dashboardStore'

const MarketStatus = () => {
  const isMarketOpen = useDashboardStore((state) => state.isMarketOpen)

  return (
    <div className="flex items-center gap-1.5 text-xs">
      <Activity 
        size={12} 
        className={isMarketOpen ? 'text-chart-up' : 'text-chart-down'} 
      />
      <span className={isMarketOpen ? 'text-chart-up' : 'text-chart-down'}>
        {isMarketOpen ? 'OPEN' : 'CLOSED'}
      </span>
    </div>
  )
}

export default MarketStatus
