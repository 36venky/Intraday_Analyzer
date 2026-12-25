import { useEffect, useRef } from 'react'
import axios from 'axios'
import useDashboardStore from '../store/dashboardStore'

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

export const usePreferences = () => {
  const indicators = useDashboardStore((state) => state.indicators)
  const setAllIndicators = useDashboardStore((state) => state.setAllIndicators)
  const loaded = useRef(false)
  
  // Load global preferences on mount (once)
  useEffect(() => {
    if (loaded.current) return
    
    const loadPreferences = async () => {
      try {
        const response = await axios.get(`${API_BASE}/api/preferences/indicators`)
        
        if (response.data.indicators) {
          setAllIndicators(response.data.indicators)
          console.log('Loaded global indicator preferences')
        }
        
        loaded.current = true
      } catch (error) {
        console.error('Failed to load preferences:', error)
        loaded.current = true
      }
    }
    
    loadPreferences()
  }, [setAllIndicators])
  
  // Save global preferences when indicators change (debounced)
  const savePreferences = useDebounce(async () => {
    if (!loaded.current) return
    
    try {
      await axios.post(`${API_BASE}/api/preferences/indicators`, {
        indicators
      })
      console.log('Saved global indicator preferences')
    } catch (error) {
      console.error('Failed to save preferences:', error)
    }
  }, 2000) // Save 2 seconds after last change
  
  // Watch for indicator changes
  useEffect(() => {
    if (!loaded.current) return
    savePreferences()
  }, [indicators, savePreferences])
  
  return { loaded: loaded.current }
}
