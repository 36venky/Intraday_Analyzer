import React from 'react'
import { RefreshCw, Menu, X } from 'lucide-react'
import { useQueryClient } from '@tanstack/react-query'
import useDashboardStore from './store/dashboardStore'
import { useMarketHours } from './hooks/useMarketHours'
import { useStatePersistence } from './hooks/useStatePersistence'
import MarketStatus from './components/MarketStatus'
import WatchlistInput from './components/WatchlistInput'
import TimeframeSelector from './components/TimeframeSelector'
import IndicatorPanel from './components/IndicatorPanel'
import StockChart from './components/StockChart'

function App() {
  const tickers = useDashboardStore((state) => state.tickers)
  const sidebarOpen = useDashboardStore((state) => state.sidebarOpen)
  const toggleSidebar = useDashboardStore((state) => state.toggleSidebar)
  const queryClient = useQueryClient()
  const { clearAll } = useStatePersistence()
  
  // Monitor market hours
  useMarketHours()

  const handleRefresh = () => {
    queryClient.invalidateQueries()
  }

  return (
    <div className="min-h-screen bg-chart-bg flex flex-col">
      {/* Header */}
      <header className="border-b border-chart-border bg-chart-surface">
        <div className="container mx-auto px-4 py-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <button 
                onClick={toggleSidebar} 
                className="p-2 hover:bg-chart-hover rounded transition-colors"
                title={sidebarOpen ? "Hide Sidebar" : "Show Sidebar"}
              >
                {sidebarOpen ? <X size={20} /> : <Menu size={20} />}
              </button>
              <h1 className="text-xl font-bold text-chart-text">
                Multi-Stock Dashboard
              </h1>
            </div>
            <div className="flex items-center gap-4">
              <MarketStatus />
              <button
                onClick={handleRefresh}
                className="btn flex items-center gap-2"
              >
                <RefreshCw size={16} />
                <span>Refresh</span>
              </button>
            </div>
          </div>
        </div>
      </header>

      {/* Top Bar with Controls */}
      <div className="border-b border-chart-border bg-chart-surface">
        <div className="container mx-auto px-4 py-3">
          <div className="space-y-3">
            <WatchlistInput onClearAll={clearAll} />
            <TimeframeSelector />
          </div>
        </div>
      </div>

      {/* Main Content */}
      <div className="flex flex-1 overflow-hidden">
        {/* Sidebar */}
        <aside 
          className={`
            transition-all duration-300 ease-in-out
            ${sidebarOpen ? 'w-64 flex-shrink-0' : 'w-0'}
            overflow-hidden border-r border-chart-border bg-chart-surface
          `}
        >
          {sidebarOpen && (
            <div className="p-4 h-full overflow-y-auto">
              <IndicatorPanel />
            </div>
          )}
        </aside>

        {/* Chart Area */}
        <main className="flex-1 overflow-y-auto">
          <div className="w-full px-4 py-4">
            <div className="space-y-4">
              {tickers.length === 0 ? (
                <div className="card h-96 flex items-center justify-center">
                  <div className="text-center">
                    <p className="text-chart-text-secondary text-lg mb-2">
                      No stocks added to watchlist
                    </p>
                    <p className="text-chart-text-secondary text-sm">
                      Add up to 9 tickers to start monitoring
                    </p>
                  </div>
                </div>
              ) : (
                tickers.map((ticker) => (
                  <StockChart key={ticker} ticker={ticker} />
                ))
              )}
            </div>
          </div>
        </main>
      </div>
    </div>
  )
}

export default App
