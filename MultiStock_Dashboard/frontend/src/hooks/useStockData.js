import { useQuery } from '@tanstack/react-query'
import { fetchStockData, fetchIndicators } from '../services/api'
import useDashboardStore from '../store/dashboardStore'

export const useStockData = (ticker) => {
  const { interval, indicators, isMarketOpen, refreshRate, getPeriod } = useDashboardStore()
  
  // Auto-calculate period based on interval
  const period = getPeriod(interval)

  // Fetch OHLCV data
  const { data: stockData, isLoading: isLoadingData, error: dataError } = useQuery({
    queryKey: ['stockData', ticker, interval, period],
    queryFn: () => fetchStockData(ticker, interval, period),
    refetchInterval: isMarketOpen ? refreshRate * 1000 : false,
    staleTime: isMarketOpen ? refreshRate * 1000 : Infinity,
  })

  // Build list of enabled indicators
  const enabledIndicators = Object.entries(indicators)
    .filter(([key, value]) => value && key !== 'candlestick')
    .map(([key]) => key)

  // Fetch indicators
  const { data: indicatorData, isLoading: isLoadingIndicators } = useQuery({
    queryKey: ['indicators', ticker, interval, period, enabledIndicators.join(',')],
    queryFn: () => fetchIndicators(ticker, interval, period, enabledIndicators),
    enabled: !!stockData && enabledIndicators.length > 0,
    refetchInterval: isMarketOpen ? refreshRate * 1000 : false,
    staleTime: isMarketOpen ? refreshRate * 1000 : Infinity,
  })

  return {
    stockData,
    indicatorData,
    isLoading: isLoadingData || isLoadingIndicators,
    error: dataError,
  }
}
