import React, { useEffect, useRef } from 'react'
import { RefreshCw, Home } from 'lucide-react'
import { useQueryClient } from '@tanstack/react-query'
import axios from 'axios'
import { useMarketHours } from '../hooks/useMarketHours'
import useDashboardStore from '../store/dashboardStore'
import MarketStatus from '../components/MarketStatus'
import InlineControls from '../components/InlineControls'
import StockChart from '../components/StockChart'

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8001'

const ChartPage = ({ ticker }) => {
  const queryClient = useQueryClient()
  const indicators = useDashboardStore((state) => state.indicators)
  const saveTimeoutRef = useRef(null)
  
  // Monitor market hours
  useMarketHours()
  
  // Set document title
  useEffect(() => {
    document.title = `${ticker} - Intraday Analyzer`
    
    return () => {
      document.title = 'Intraday Analyzer'
    }
  }, [ticker])
  
  // Save preferences when indicators change (debounced)
  useEffect(() => {
    // Clear existing timeout
    if (saveTimeoutRef.current) {
      clearTimeout(saveTimeoutRef.current)
    }
    
    // Set new timeout to save after 2 seconds
    saveTimeoutRef.current = setTimeout(async () => {
      try {
        await axios.post(`${API_BASE}/api/preferences/indicators`, {
          indicators
        })
        console.log('Saved global indicator preferences:', indicators)
      } catch (error) {
        console.error('Failed to save preferences:', error)
      }
    }, 2000)
    
    return () => {
      if (saveTimeoutRef.current) {
        clearTimeout(saveTimeoutRef.current)
      }
    }
  }, [indicators])

  const handleRefresh = () => {
    queryClient.invalidateQueries()
  }

  const handleGoHome = () => {
    // Go back to home page (parent window or same tab)
    if (window.opener && !window.opener.closed) {
      window.close()
    } else {
      window.location.href = window.location.pathname
    }
  }

  return (
    <div className="min-h-screen bg-chart-bg flex flex-col">
      {/* Minimal Header */}
      <header className="border-b border-chart-border/50 bg-chart-surface">
        <div className="px-3 py-2">
          <div className="flex items-center justify-between">
            <h1 className="text-sm font-semibold text-chart-text">
              {ticker}
            </h1>
            <div className="flex items-center gap-3">
              <MarketStatus />
              <button
                onClick={handleRefresh}
                className="p-1.5 hover:bg-chart-hover rounded transition-colors"
                title="Refresh"
              >
                <RefreshCw size={14} className="text-chart-text-secondary" />
              </button>
              <button
                onClick={handleGoHome}
                className="p-1.5 hover:bg-chart-hover rounded transition-colors"
                title="Home"
              >
                <Home size={14} className="text-chart-text-secondary" />
              </button>
            </div>
          </div>
        </div>
      </header>

      {/* Inline Controls */}
      <div className="border-b border-chart-border/50 bg-chart-surface">
        <div className="px-3 py-2">
          <InlineControls />
        </div>
      </div>

      {/* Chart Area - Full Width */}
      <main className="flex-1 overflow-hidden">
        <div className="w-full h-full p-2">
          <StockChart ticker={ticker} />
        </div>
      </main>
    </div>
  )
}

export default ChartPage
