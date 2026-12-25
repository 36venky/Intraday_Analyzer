import React, { useState, useEffect } from 'react'
import { TrendingUp, Info, AlertCircle, X } from 'lucide-react'
import axios from 'axios'

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8001'

const HomePage = () => {
  const [ticker, setTicker] = useState('')
  const [recentTickers, setRecentTickers] = useState([])
  const [error, setError] = useState('')
  const [isValidating, setIsValidating] = useState(false)
  const [openTabs, setOpenTabs] = useState([])

  // Load recent tickers from database
  useEffect(() => {
    const loadRecent = async () => {
      try {
        const response = await axios.get(`${API_BASE}/api/preferences/recent`)
        setRecentTickers(response.data.tickers || [])
      } catch (err) {
        console.error('Failed to load recent tickers:', err)
      }
    }
    loadRecent()
  }, [])
  
  // Listen for messages from opened tabs
  useEffect(() => {
    const handleMessage = (event) => {
      if (event.data.type === 'TAB_OPENED') {
        setOpenTabs(prev => [...prev, { ticker: event.data.ticker, windowRef: event.source }])
      }
    }
    
    window.addEventListener('message', handleMessage)
    return () => window.removeEventListener('message', handleMessage)
  }, [])

  const normalizeTicker = (tickerSymbol) => {
    // Robust ticker normalization
    let normalized = tickerSymbol.toUpperCase().trim()
    
    // If it doesn't have .NS, .BO, or other exchange suffix, add .NS (NSE default)
    if (!normalized.includes('.')) {
      normalized = `${normalized}.NS`
    }
    
    return normalized
  }

  const validateTicker = async (tickerSymbol) => {
    setIsValidating(true)
    setError('')
    
    try {
      // Try to fetch data for this ticker
      const response = await axios.get(`${API_BASE}/api/data`, {
        params: {
          ticker: tickerSymbol,
          interval: '15m',
          period: '1d'
        }
      })
      
      // Check if we got valid data
      if (response.data && response.data.data && response.data.data.length > 0) {
        return true
      } else {
        setError(`No data available for ${tickerSymbol}. Please check the ticker symbol.`)
        return false
      }
    } catch (err) {
      setError(`Invalid ticker: ${tickerSymbol}. Please enter a valid NSE stock symbol.`)
      return false
    } finally {
      setIsValidating(false)
    }
  }

  const handleOpenChart = async (tickerSymbol) => {
    if (!tickerSymbol.trim()) return
    
    const normalizedTicker = normalizeTicker(tickerSymbol)
    
    // Validate ticker before opening
    const isValid = await validateTicker(normalizedTicker)
    if (!isValid) return
    
    // Add to recent tickers in database
    try {
      await axios.post(`${API_BASE}/api/preferences/recent/${normalizedTicker}`)
      
      // Reload recent list
      const response = await axios.get(`${API_BASE}/api/preferences/recent`)
      setRecentTickers(response.data.tickers || [])
    } catch (err) {
      console.error('Failed to save recent ticker:', err)
    }
    
    // Open chart in new tab
    const chartUrl = `${window.location.origin}${window.location.pathname}?ticker=${encodeURIComponent(normalizedTicker)}`
    const newWindow = window.open(chartUrl, '_blank')
    
    // Track opened tab
    if (newWindow) {
      setOpenTabs(prev => [...prev, { ticker: normalizedTicker, window: newWindow }])
    }
    
    // Clear input and error
    setTicker('')
    setError('')
  }
  
  const handleCloseAllTabs = () => {
    openTabs.forEach(tab => {
      if (tab.window && !tab.window.closed) {
        tab.window.close()
      }
    })
    setOpenTabs([])
  }

  const handleSubmit = (e) => {
    e.preventDefault()
    handleOpenChart(ticker)
  }

  const handleQuickOpen = (t) => {
    handleOpenChart(t)
  }

  const handleRemoveRecent = async (tickerToRemove) => {
    try {
      await axios.delete(`${API_BASE}/api/preferences/recent/${tickerToRemove}`)
      
      // Reload recent list
      const response = await axios.get(`${API_BASE}/api/preferences/recent`)
      setRecentTickers(response.data.tickers || [])
    } catch (err) {
      console.error('Failed to remove recent ticker:', err)
    }
  }

  return (
    <div className="min-h-screen bg-chart-bg flex items-center justify-center p-4">
      <div className="max-w-2xl w-full">
        {/* Header */}
        <div className="text-center mb-8">
          <div className="flex items-center justify-center gap-3 mb-4">
            <TrendingUp size={48} className="text-chart-up" />
            <h1 className="text-4xl font-bold text-chart-text">
              Intraday Analyzer
            </h1>
          </div>
          <p className="text-chart-text-secondary text-lg">
            Monitor stocks with real-time indicators
          </p>
          
          {/* Close All Tabs Button */}
          {openTabs.length > 0 && (
            <div className="mt-4">
              <button
                onClick={handleCloseAllTabs}
                className="inline-flex items-center gap-2 px-4 py-2 bg-chart-surface hover:bg-chart-hover 
                         border border-chart-border text-chart-text rounded-lg transition-colors text-sm font-medium"
              >
                <X size={16} />
                Close All Tabs ({openTabs.length})
              </button>
            </div>
          )}
        </div>

        {/* Main Card */}
        <div className="card p-8 mb-6">
          <form onSubmit={handleSubmit} className="space-y-6">
            <div>
              <label className="block text-sm font-medium text-chart-text mb-2">
                Enter Stock Ticker
              </label>
              <div className="flex gap-3">
                <input
                  type="text"
                  value={ticker}
                  onChange={(e) => {
                    const input = e.target.value.toUpperCase()
                    setTicker(input)
                    setError('') // Clear error on input change
                  }}
                  placeholder="e.g., RELIANCE, TCS, INFY (auto-adds .NS)"
                  className="flex-1 px-4 py-3 bg-chart-surface border border-chart-border rounded-lg 
                           text-chart-text placeholder-chart-text-secondary
                           focus:outline-none focus:ring-2 focus:ring-chart-up focus:border-transparent
                           transition-all"
                  autoFocus
                  disabled={isValidating}
                />
                <button
                  type="submit"
                  className="btn-primary px-8 py-3 font-medium disabled:opacity-50 disabled:cursor-not-allowed"
                  disabled={!ticker.trim() || isValidating}
                >
                  {isValidating ? 'Validating...' : 'Open Chart'}
                </button>
              </div>
              
              {/* Error Alert */}
              {error && (
                <div className="mt-3 p-3 bg-chart-down/10 border border-chart-down/30 rounded-lg flex items-start gap-2">
                  <AlertCircle size={16} className="text-chart-down mt-0.5 flex-shrink-0" />
                  <p className="text-sm text-chart-down">{error}</p>
                </div>
              )}
            </div>

            <div className="flex items-start gap-2 p-4 bg-chart-hover rounded-lg">
              <Info size={16} className="text-chart-text-secondary mt-0.5 flex-shrink-0" />
              <div className="text-sm text-chart-text-secondary">
                <p className="mb-1">Chart opens in a new tab. You can:</p>
                <ul className="list-disc list-inside space-y-1 ml-2">
                  <li>Open multiple stocks simultaneously (no limit)</li>
                  <li>Customize indicators for each stock independently</li>
                  <li>Your indicator preferences are saved automatically</li>
                </ul>
              </div>
            </div>
          </form>
        </div>

        {/* Recent Tickers */}
        {recentTickers.length > 0 && (
          <div className="card p-6">
            <h2 className="text-lg font-semibold text-chart-text mb-4">
              Recent Stocks
            </h2>
            <div className="grid grid-cols-3 gap-3">
              {recentTickers.map((t) => (
                <div
                  key={t}
                  className="relative group"
                >
                  <button
                    onClick={() => handleQuickOpen(t)}
                    className="w-full px-4 py-3 bg-chart-surface border border-chart-border rounded-lg
                             text-chart-text font-medium hover:bg-chart-hover hover:border-chart-up
                             transition-all"
                  >
                    {t}
                  </button>
                  <button
                    onClick={(e) => {
                      e.stopPropagation()
                      handleRemoveRecent(t)
                    }}
                    className="absolute -top-2 -right-2 w-6 h-6 bg-chart-down rounded-full
                             text-white text-xs font-bold opacity-0 group-hover:opacity-100
                             transition-opacity hover:bg-red-600"
                    title="Remove"
                  >
                    ×
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Footer */}
        <div className="text-center mt-8 text-chart-text-secondary text-sm">
          <p>Supports NSE stocks with .NS suffix (e.g., RELIANCE.NS)</p>
          <p className="mt-1">No limit - Monitor as many stocks as you need!</p>
        </div>
      </div>
    </div>
  )
}

export default HomePage
