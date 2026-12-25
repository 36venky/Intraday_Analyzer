import { create } from 'zustand'
import { persist } from 'zustand/middleware'

const useDashboardStore = create((set, get) => ({
  // Timeframe - no period, auto-calculated based on interval
  interval: '15m',
  setInterval: (interval) => set({ interval }),

  // Helper to get max period for interval
  getPeriod: (interval) => {
    const periodMap = {
      '1m': '60d',   // 60 days for 1min
      '5m': '60d',   // 60 days for 5min
      '15m': '60d',  // 60 days for 15min
      '1h': '60d',   // 60 days for 1hr
      '4h': '60d',   // 60 days for 4hr
      '1d': '1y',    // 1 year for daily
    }
    return periodMap[interval] || '60d'
  },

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
    
    // Chart type
    candlestick: true, // false = line chart
  },
  
  toggleIndicator: (key) => set((state) => {
    const newIndicators = {
      ...state.indicators,
      [key]: !state.indicators[key]
    }
    return { indicators: newIndicators }
  }),
  
  setIndicator: (key, value) => set((state) => ({
    indicators: {
      ...state.indicators,
      [key]: value
    }
  })),
  
  setAllIndicators: (indicators) => set({ indicators }),

  // Chart expansion state (ticker => boolean)
  expandedCharts: {},
  
  toggleChartExpansion: (ticker) => set((state) => ({
    expandedCharts: {
      ...state.expandedCharts,
      [ticker]: !state.expandedCharts[ticker]
    }
  })),

  // Market status
  isMarketOpen: false,
  setMarketOpen: (isOpen) => set({ isMarketOpen: isOpen }),
}))

export default useDashboardStore
