import axios from 'axios'

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8001'

const api = axios.create({
  baseURL: API_BASE,
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
})

// API endpoints
export const fetchStockData = async (ticker, interval, period) => {
  const response = await api.get('/api/data', {
    params: { ticker, interval, period }
  })
  return response.data
}

export const fetchIndicators = async (ticker, interval, period, indicatorTypes) => {
  const response = await api.post('/api/indicators', {
    ticker,
    interval,
    period,
    indicators: indicatorTypes
  })
  return response.data
}

export const checkMarketStatus = async () => {
  const response = await api.get('/api/market/status')
  return response.data
}

export default api
