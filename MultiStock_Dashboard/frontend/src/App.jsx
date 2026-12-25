import React, { useMemo, useEffect } from 'react'
import axios from 'axios'
import HomePage from './pages/HomePage'
import ChartPage from './pages/ChartPage'
import useDashboardStore from './store/dashboardStore'

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8001'

function App() {
  const setAllIndicators = useDashboardStore((state) => state.setAllIndicators)
  
  // Load global preferences once on app mount
  useEffect(() => {
    const loadPreferences = async () => {
      try {
        const response = await axios.get(`${API_BASE}/api/preferences/indicators`)
        
        if (response.data.indicators) {
          console.log('Loading saved preferences:', response.data.indicators)
          setAllIndicators(response.data.indicators)
        } else {
          console.log('No saved preferences found, using defaults')
        }
      } catch (error) {
        console.error('Failed to load preferences:', error)
      }
    }
    
    loadPreferences()
  }, [setAllIndicators])
  
  // Check URL for ticker parameter
  const ticker = useMemo(() => {
    const params = new URLSearchParams(window.location.search)
    return params.get('ticker')
  }, [])

  // If ticker exists in URL, show chart page, otherwise show home page
  return ticker ? <ChartPage ticker={ticker} /> : <HomePage />
}

export default App
