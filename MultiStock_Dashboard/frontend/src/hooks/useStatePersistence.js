import { useEffect, useRef } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import useDashboardStore from '../store/dashboardStore'
import axios from 'axios'

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8001'

// Debounce helper
function useDebounce(callback, delay) {
  const timeoutRef = useRef(null)
  
  return (...args) => {
    if (timeoutRef.current) {
      clearTimeout(timeoutRef.current)
    }
    timeoutRef.current = setTimeout(() => {
      callback(...args)
    }, delay)
  }
}

export const useStatePersistence = () => {
  const queryClient = useQueryClient()
  const store = useDashboardStore()
  const initialized = useRef(false)
  
  // Load state from backend on mount
  useEffect(() => {
    const loadState = async () => {
      try {
        const response = await axios.get(`${API_BASE}/api/state`)
        const state = response.data
        
        // Update store with loaded state
        store.setTickers(state.tickers || [])
        store.setInterval(state.interval || '15m')
        store.setPeriod(state.period || '1d')
        store.setRefreshRate(state.refreshRate || 30)
        store.setSidebarOpen(state.sidebarOpen !== false)
        
        // Update indicators
        if (state.indicators) {
          Object.entries(state.indicators).forEach(([key, value]) => {
            store.setIndicator(key, value)
          })
        }
        
        initialized.current = true
      } catch (error) {
        console.error('Failed to load state:', error)
        initialized.current = true
      }
    }
    
    loadState()
  }, [])
  
  // Save state to backend (debounced)
  const saveState = useDebounce(async () => {
    if (!initialized.current) return
    
    try {
      const state = {
        tickers: store.tickers,
        interval: store.interval,
        period: store.period,
        refreshRate: store.refreshRate,
        indicators: store.indicators,
        sidebarOpen: store.sidebarOpen,
      }
      
      await axios.post(`${API_BASE}/api/state`, state)
    } catch (error) {
      console.error('Failed to save state:', error)
    }
  }, 1000) // Save 1 second after last change
  
  // Watch for state changes
  useEffect(() => {
    if (!initialized.current) return
    saveState()
  }, [
    store.tickers,
    store.interval,
    store.period,
    store.refreshRate,
    store.indicators,
    store.sidebarOpen,
  ])
  
  // Clear all tickers
  const clearAll = async () => {
    try {
      await axios.delete(`${API_BASE}/api/state/clear`)
      store.setTickers([])
      queryClient.invalidateQueries()
    } catch (error) {
      console.error('Failed to clear state:', error)
    }
  }
  
  return { clearAll }
}
