import { useEffect } from 'react'
import useDashboardStore from '../store/dashboardStore'

const isMarketOpen = () => {
  const now = new Date()
  
  // Convert to IST (UTC+5:30)
  const istOffset = 5.5 * 60 * 60 * 1000
  const istTime = new Date(now.getTime() + istOffset)
  
  const day = istTime.getUTCDay()
  const hours = istTime.getUTCHours()
  const minutes = istTime.getUTCMinutes()
  
  // Weekend check
  if (day === 0 || day === 6) return false
  
  // Market hours: 09:15 - 15:30 IST
  const currentMinutes = hours * 60 + minutes
  const marketOpen = 9 * 60 + 15  // 09:15
  const marketClose = 15 * 60 + 30 // 15:30
  
  return currentMinutes >= marketOpen && currentMinutes <= marketClose
}

export const useMarketHours = () => {
  const setMarketOpen = useDashboardStore((state) => state.setMarketOpen)
  
  useEffect(() => {
    // Check immediately
    setMarketOpen(isMarketOpen())
    
    // Check every minute
    const interval = setInterval(() => {
      setMarketOpen(isMarketOpen())
    }, 60000)
    
    return () => clearInterval(interval)
  }, [setMarketOpen])
}
