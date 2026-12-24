import { create } from 'zustand'
import { persist } from 'zustand/middleware'

const useDashboardStore = create((set) => ({
  // Watchlist
  tickers: [],
  setTickers: (tickers) => set({ tickers }),

  // Timeframe
  interval: '15m',
  period: '1d',
  setInterval: (interval) => set({ interval }),
  setPeriod: (period) => set({ period }),

  // Refresh rate (seconds)
  refreshRate: 30,
  setRefreshRate: (rate) => set({ refreshRate: rate }),

  // Indicator toggles
  indicators: {
    // Price overlays
    ema5: false,
    ema9: true,
    ema15: false,
    ema21: true,
    ema50: false,
    ema200: false,
    vwap: false,
    
    // Market structure
    swingHighLow: true,
    swingZones: false,
    supportResistance: false,
    trendlines: false,
    pdhPdl: false,
    
    // Advanced structure
    fvg: false,
    demandSupply: false,
    hwLevels: false,
    
    // Volume
    showVolume: true,
    volumeEma: true,
    
    // Chart type
    candlestick: true, // false = line chart
  },
  
  toggleIndicator: (key) => set((state) => ({
    indicators: {
      ...state.indicators,
      [key]: !state.indicators[key]
    }
  })),
  
  setIndicator: (key, value) => set((state) => ({
    indicators: {
      ...state.indicators,
      [key]: value
    }
  })),

  // Chart expansion state (ticker => height)
  expandedCharts: {},
  
  toggleChartExpansion: (ticker) => set((state) => {
    const currentHeight = state.expandedCharts[ticker] || 400
    const newHeight = currentHeight === 400 ? 600 : currentHeight === 600 ? 800 : 400
    
    return {
      expandedCharts: {
        ...state.expandedCharts,
        [ticker]: newHeight
      }
    }
  }),

  // Market status
  isMarketOpen: false,
  setMarketOpen: (isOpen) => set({ isMarketOpen: isOpen }),
  
  // Sidebar state
  sidebarOpen: true,
  toggleSidebar: () => set((state) => ({ sidebarOpen: !state.sidebarOpen })),
  setSidebarOpen: (isOpen) => set({ sidebarOpen: isOpen }),
}))

export default useDashboardStore
