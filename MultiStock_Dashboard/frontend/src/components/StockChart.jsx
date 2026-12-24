import React, { useEffect, useRef, useState } from 'react'
import { createChart } from 'lightweight-charts'
import { Maximize2, Minimize2, Loader2 } from 'lucide-react'
import { useStockData } from '../hooks/useStockData'
import useDashboardStore from '../store/dashboardStore'

const StockChart = ({ ticker }) => {
  const chartContainerRef = useRef(null)
  const volumeContainerRef = useRef(null)
  const chartRef = useRef(null)
  const volumeChartRef = useRef(null)
  const candlestickSeriesRef = useRef(null)
  const lineSeriesRef = useRef(null)
  const volumeSeriesRef = useRef(null)
  const emaSeriesRefs = useRef({})
  
  const { stockData, indicatorData, isLoading, error } = useStockData(ticker)
  const expandedCharts = useDashboardStore((state) => state.expandedCharts)
  const toggleChartExpansion = useDashboardStore((state) => state.toggleChartExpansion)
  const indicators = useDashboardStore((state) => state.indicators)
  
  const priceChartHeight = expandedCharts[ticker] || 400
  const volumeChartHeight = indicators.showVolume ? 100 : 0

  // Initialize price chart
  useEffect(() => {
    if (!chartContainerRef.current) return

    const chart = createChart(chartContainerRef.current, {
      width: chartContainerRef.current.clientWidth,
      height: priceChartHeight,
      layout: {
        background: { color: '#131722' },
        textColor: '#d1d4dc',
      },
      grid: {
        vertLines: { color: '#1e222d' },
        horzLines: { color: '#1e222d' },
      },
      crosshair: {
        mode: 1,
        vertLine: {
          width: 1,
          color: '#758696',
          style: 3,
        },
        horzLine: {
          width: 1,
          color: '#758696',
          style: 3,
        },
      },
      rightPriceScale: {
        borderColor: '#2a2e39',
        visible: true,
        scaleMargins: {
          top: 0.1,
          bottom: 0.2,
        },
      },
      timeScale: {
        borderColor: '#2a2e39',
        timeVisible: true,
        secondsVisible: false,
        visible: !indicators.showVolume,
      },
      handleScale: {
        axisPressedMouseMove: {
          time: true,
          price: true, // Enable price axis scaling with mouse
        },
        axisDoubleClickReset: {
          time: true,
          price: true,
        },
        mouseWheel: true,
        pinch: true,
      },
      handleScroll: {
        mouseWheel: true,
        pressedMouseMove: true,
        horzTouchDrag: true,
        vertTouchDrag: true,
      },
    })

    chartRef.current = chart

    // Handle resize
    const handleResize = () => {
      if (chartContainerRef.current && chartRef.current) {
        chartRef.current.applyOptions({
          width: chartContainerRef.current.clientWidth,
        })
      }
    }

    // Use ResizeObserver for better responsiveness
    const resizeObserver = new ResizeObserver(handleResize)
    resizeObserver.observe(chartContainerRef.current)

    window.addEventListener('resize', handleResize)

    return () => {
      window.removeEventListener('resize', handleResize)
      resizeObserver.disconnect()
      chart.remove()
    }
  }, [])
  
  // Initialize volume chart
  useEffect(() => {
    if (!volumeContainerRef.current || !indicators.showVolume) return

    const volumeChart = createChart(volumeContainerRef.current, {
      width: volumeContainerRef.current.clientWidth,
      height: volumeChartHeight,
      layout: {
        background: { color: '#131722' },
        textColor: '#d1d4dc',
      },
      grid: {
        vertLines: { color: '#1e222d' },
        horzLines: { color: '#1e222d' },
      },
      rightPriceScale: {
        borderColor: '#2a2e39',
        visible: true,
      },
      timeScale: {
        borderColor: '#2a2e39',
        timeVisible: true,
        secondsVisible: false,
      },
      handleScale: {
        axisPressedMouseMove: {
          time: true,
          price: true, // Enable price axis scaling with mouse
        },
        axisDoubleClickReset: {
          time: true,
          price: true,
        },
        mouseWheel: true,
        pinch: true,
      },
      handleScroll: {
        mouseWheel: true,
        pressedMouseMove: true,
        horzTouchDrag: true,
        vertTouchDrag: true,
      },
    })

    volumeChartRef.current = volumeChart

    // Sync time scales and crosshair (with null check)
    if (chartRef.current) {
      // Sync visible time range changes
      chartRef.current.timeScale().subscribeVisibleTimeRangeChange((timeRange) => {
        if (timeRange && volumeChart) {
          try {
            volumeChart.timeScale().setVisibleRange(timeRange)
          } catch (e) {
            // Ignore errors during synchronization
          }
        }
      })
      
      volumeChart.timeScale().subscribeVisibleTimeRangeChange((timeRange) => {
        if (timeRange && chartRef.current) {
          try {
            chartRef.current.timeScale().setVisibleRange(timeRange)
          } catch (e) {
            // Ignore errors during synchronization
          }
        }
      })

      // Sync crosshair position for tooltip synchronization
      chartRef.current.subscribeCrosshairMove((param) => {
        if (!param || !param.time) {
          volumeChart.clearCrosshairPosition()
          return
        }
        
        // Synchronize the crosshair position to the volume chart
        try {
          volumeChart.setCrosshairPosition(param.point?.y || 0, param.time, volumeSeriesRef.current)
        } catch (e) {
          // Ignore errors during crosshair sync
        }
      })

      volumeChart.subscribeCrosshairMove((param) => {
        if (!param || !param.time) {
          chartRef.current.clearCrosshairPosition()
          return
        }
        
        // Synchronize the crosshair position to the price chart
        try {
          const mainSeries = candlestickSeriesRef.current || lineSeriesRef.current
          if (mainSeries) {
            chartRef.current.setCrosshairPosition(param.point?.y || 0, param.time, mainSeries)
          }
        } catch (e) {
          // Ignore errors during crosshair sync
        }
      })
    }

    // Handle resize
    const handleResize = () => {
      if (volumeContainerRef.current && volumeChartRef.current) {
        volumeChartRef.current.applyOptions({
          width: volumeContainerRef.current.clientWidth,
        })
      }
    }

    const resizeObserver = new ResizeObserver(handleResize)
    resizeObserver.observe(volumeContainerRef.current)

    window.addEventListener('resize', handleResize)

    return () => {
      window.removeEventListener('resize', handleResize)
      resizeObserver.disconnect()
      volumeChart.remove()
    }
  }, [indicators.showVolume, volumeChartHeight])

  // Update chart height when expanded
  useEffect(() => {
    if (chartRef.current) {
      chartRef.current.applyOptions({ height: priceChartHeight })
    }
  }, [priceChartHeight])

  // Update chart data
  useEffect(() => {
    if (!chartRef.current || !stockData || !stockData.data) return

    // Clear existing series
    if (candlestickSeriesRef.current) {
      chartRef.current.removeSeries(candlestickSeriesRef.current)
      candlestickSeriesRef.current = null
    }
    if (lineSeriesRef.current) {
      chartRef.current.removeSeries(lineSeriesRef.current)
      lineSeriesRef.current = null
    }

    // Add candlestick or line series
    if (indicators.candlestick) {
      const candlestickSeries = chartRef.current.addCandlestickSeries({
        upColor: '#26a69a',
        downColor: '#ef5350',
        borderVisible: false,
        wickUpColor: '#26a69a',
        wickDownColor: '#ef5350',
      })
      candlestickSeries.setData(stockData.data)
      candlestickSeriesRef.current = candlestickSeries
    } else {
      const lineSeries = chartRef.current.addLineSeries({
        color: '#2962FF',
        lineWidth: 2,
      })
      const lineData = stockData.data.map(d => ({
        time: d.time,
        value: d.close
      }))
      lineSeries.setData(lineData)
      lineSeriesRef.current = lineSeries
    }

    // Fit content
    chartRef.current.timeScale().fitContent()
  }, [stockData, indicators.candlestick])

  // Update indicators
  useEffect(() => {
    if (!chartRef.current || !indicatorData) return

    // Clear existing series (with null checks)
    Object.entries(emaSeriesRefs.current).forEach(([key, series]) => {
      if (series && chartRef.current) {
        try {
          chartRef.current.removeSeries(series)
        } catch (e) {
          // Series might already be removed
        }
      }
    })
    emaSeriesRefs.current = {}

    // EMA indicators with price scale labels
    const emaColors = {
      ema5: '#ff6b6b',
      ema9: '#4ecdc4',
      ema15: '#ffa500',
      ema21: '#ffe66d',
      ema50: '#a8dadc',
      ema200: '#f1faee',
    }

    Object.entries(emaColors).forEach(([key, color]) => {
      if (indicators[key] && indicatorData[key]) {
        const series = chartRef.current.addLineSeries({
          color,
          lineWidth: 1.5,
          priceLineVisible: false, // No horizontal line
          lastValueVisible: true,
          title: '', // Empty title - only show price value
        })
        series.setData(indicatorData[key])
        emaSeriesRefs.current[key] = series
      }
    })

    // VWAP with price scale label (no name, just value, no horizontal line)
    if (indicators.vwap && indicatorData.vwap) {
      const vwapSeries = chartRef.current.addLineSeries({
        color: '#bb86fc',
        lineWidth: 2,
        lineStyle: 2, // dashed
        priceLineVisible: false, // No horizontal line
        lastValueVisible: true,
        title: '', // Empty title - only show price value
      })
      vwapSeries.setData(indicatorData.vwap)
      emaSeriesRefs.current.vwap = vwapSeries
    }

    // PDH/PDL Lines with labels
    if (indicators.pdhPdl && indicatorData.pdhPdl && stockData?.data) {
      const { pdh, pdl } = indicatorData.pdhPdl
      
      if (pdh && stockData.data.length > 0) {
        const pdhSeries = chartRef.current.addLineSeries({
          color: '#ffb74d',
          lineWidth: 1.2,
          lineStyle: 2,
          priceLineVisible: false,
          lastValueVisible: false,
        })
        pdhSeries.setData([
          { time: stockData.data[0].time, value: pdh },
          { time: stockData.data[stockData.data.length - 1].time, value: pdh }
        ])
        
        // Add marker for label
        pdhSeries.setMarkers([{
          time: stockData.data[0].time,
          position: 'aboveBar',
          color: '#ffb74d',
          shape: 'arrowDown',
          text: `PDH: ${pdh.toFixed(2)}`
        }])
        
        emaSeriesRefs.current.pdh = pdhSeries
      }
      
      if (pdl && stockData.data.length > 0) {
        const pdlSeries = chartRef.current.addLineSeries({
          color: '#81d4fa',
          lineWidth: 1.2,
          lineStyle: 2,
          priceLineVisible: false,
          lastValueVisible: false,
        })
        pdlSeries.setData([
          { time: stockData.data[0].time, value: pdl },
          { time: stockData.data[stockData.data.length - 1].time, value: pdl }
        ])
        
        // Add marker for label
        pdlSeries.setMarkers([{
          time: stockData.data[0].time,
          position: 'belowBar',
          color: '#81d4fa',
          shape: 'arrowUp',
          text: `PDL: ${pdl.toFixed(2)}`
        }])
        
        emaSeriesRefs.current.pdl = pdlSeries
      }
    }

    // HW Confluence Levels with inline labels (22% filtered)
    if (indicators.hwLevels && indicatorData.hwLevels && stockData?.data && stockData.data.length > 0) {
      const colors = {
        '1h': '#2196F3',
        '4h': '#FF9800',
        '1d': '#F44336'
      }
      
      const widths = {
        '1h': 1.0,
        '4h': 1.3,
        '1d': 1.8
      }
      
      const lineStyles = {
        '1h': 0, // Solid line for 1h
        '4h': 0,
        '1d': 0
      }
      
      Object.entries(indicatorData.hwLevels).forEach(([timeframe, levels]) => {
        // Resistance levels (highs)
        if (levels.highs && Array.isArray(levels.highs)) {
          levels.highs.forEach((price, idx) => {
            const series = chartRef.current.addLineSeries({
              color: colors[timeframe],
              lineWidth: widths[timeframe],
              lineStyle: lineStyles[timeframe],
              priceLineVisible: false,
              lastValueVisible: false,
            })
            series.setData([
              { time: stockData.data[0].time, value: price },
              { time: stockData.data[stockData.data.length - 1].time, value: price }
            ])
            
            // Create price line for label that stays with the line
            series.createPriceLine({
              price: price,
              color: colors[timeframe],
              lineWidth: widths[timeframe],
              lineStyle: lineStyles[timeframe],
              axisLabelVisible: true,
              title: `${timeframe} R: ${price.toFixed(2)}`,
            })
            
            emaSeriesRefs.current[`hw_${timeframe}_high_${idx}`] = series
          })
        }
        
        // Support levels (lows)
        if (levels.lows && Array.isArray(levels.lows)) {
          levels.lows.forEach((price, idx) => {
            const series = chartRef.current.addLineSeries({
              color: colors[timeframe],
              lineWidth: widths[timeframe],
              lineStyle: lineStyles[timeframe],
              priceLineVisible: false,
              lastValueVisible: false,
            })
            series.setData([
              { time: stockData.data[0].time, value: price },
              { time: stockData.data[stockData.data.length - 1].time, value: price }
            ])
            
            // Create price line for label that stays with the line
            series.createPriceLine({
              price: price,
              color: colors[timeframe],
              lineWidth: widths[timeframe],
              lineStyle: lineStyles[timeframe],
              axisLabelVisible: true,
              title: `${timeframe} S: ${price.toFixed(2)}`,
            })
            
            emaSeriesRefs.current[`hw_${timeframe}_low_${idx}`] = series
          })
        }
      })
    }

    // Swing High/Low markers
    if (indicators.swingHighLow && indicatorData.swingHighLow) {
      const { highs, lows } = indicatorData.swingHighLow
      
      if (highs && highs.length > 0) {
        const markers = highs.map(h => ({
          time: h.time,
          position: 'aboveBar',
          color: '#ef5350',
          shape: 'arrowDown',
          text: 'H'
        }))
        
        // Create invisible series just for markers
        const swingHighSeries = chartRef.current.addLineSeries({
          color: 'transparent',
          lineWidth: 0,
          priceLineVisible: false,
          lastValueVisible: false,
        })
        swingHighSeries.setMarkers(markers)
        emaSeriesRefs.current.swingHighs = swingHighSeries
      }
      
      if (lows && lows.length > 0) {
        const markers = lows.map(l => ({
          time: l.time,
          position: 'belowBar',
          color: '#26a69a',
          shape: 'arrowUp',
          text: 'L'
        }))
        
        const swingLowSeries = chartRef.current.addLineSeries({
          color: 'transparent',
          lineWidth: 0,
          priceLineVisible: false,
          lastValueVisible: false,
        })
        swingLowSeries.setMarkers(markers)
        emaSeriesRefs.current.swingLows = swingLowSeries
      }
    }

  }, [indicatorData, indicators, stockData])

  // Update volume chart
  useEffect(() => {
    if (!volumeChartRef.current || !indicatorData || !indicators.showVolume) return

    // Clear existing volume series (with null check)
    if (volumeSeriesRef.current && volumeChartRef.current) {
      try {
        volumeChartRef.current.removeSeries(volumeSeriesRef.current)
      } catch (e) {
        // Series might already be removed
      }
      volumeSeriesRef.current = null
    }

    // Clear volume EMA series if it exists
    if (emaSeriesRefs.current.volumeEma && volumeChartRef.current) {
      try {
        volumeChartRef.current.removeSeries(emaSeriesRefs.current.volumeEma)
      } catch (e) {
        // Series might already be removed
      }
      delete emaSeriesRefs.current.volumeEma
    }

    // Add volume bars
    if (indicatorData.volume) {
      const volumeSeries = volumeChartRef.current.addHistogramSeries({
        priceFormat: {
          type: 'volume',
        },
        priceScaleId: '',
      })
      
      volumeSeries.setData(indicatorData.volume.map(v => ({
        time: v.time,
        value: v.value,
        color: v.color
      })))
      
      volumeSeriesRef.current = volumeSeries
    }

    // Add Volume 20 EMA (white line)
    if (indicators.volumeEma && indicatorData.volumeEma) {
      const volumeEmaSeries = volumeChartRef.current.addLineSeries({
        color: '#ffffff',
        lineWidth: 2,
        priceLineVisible: false,
        lastValueVisible: false,
        priceScaleId: '',
      })
      volumeEmaSeries.setData(indicatorData.volumeEma)
      emaSeriesRefs.current.volumeEma = volumeEmaSeries
    }

  }, [indicatorData, indicators.showVolume, indicators.volumeEma])

  if (error) {
    return (
      <div className="card" style={{ height: priceChartHeight }}>
        <div className="flex items-center justify-center h-full text-chart-down">
          <p>Error loading {ticker}: {error.message}</p>
        </div>
      </div>
    )
  }

  return (
    <div className="chart-container">
      <div className="card p-0 overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between px-4 py-3 border-b border-chart-border">
          <div className="flex items-center gap-3">
            <h3 className="text-lg font-semibold text-chart-text">{ticker}</h3>
            {stockData?.latest && (
              <span className={`text-sm font-medium ${
                stockData.change >= 0 ? 'text-chart-up' : 'text-chart-down'
              }`}>
                ₹{stockData.latest.toFixed(2)} ({stockData.changePercent >= 0 ? '+' : ''}
                {stockData.changePercent.toFixed(2)}%)
              </span>
            )}
          </div>
          
          <button
            onClick={() => toggleChartExpansion(ticker)}
            className="p-2 hover:bg-chart-hover rounded transition-colors"
            title="Toggle chart size"
          >
            {priceChartHeight > 400 ? (
              <Minimize2 size={16} className="text-chart-text-secondary" />
            ) : (
              <Maximize2 size={16} className="text-chart-text-secondary" />
            )}
          </button>
        </div>

        {/* Price Chart */}
        <div className="relative">
          {isLoading && (
            <div className="absolute inset-0 flex items-center justify-center bg-chart-surface/50 z-10">
              <Loader2 className="animate-spin text-chart-up" size={32} />
            </div>
          )}
          <div
            ref={chartContainerRef}
            style={{ height: priceChartHeight }}
          />
        </div>

        {/* Volume Chart */}
        {indicators.showVolume && (
          <div className="relative border-t border-chart-border">
            <div
              ref={volumeContainerRef}
              style={{ height: volumeChartHeight }}
            />
          </div>
        )}
      </div>
    </div>
  )
}

export default StockChart
