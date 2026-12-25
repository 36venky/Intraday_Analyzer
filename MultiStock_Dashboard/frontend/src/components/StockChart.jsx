import React, { useEffect, useRef, useState } from 'react'
import { createChart } from 'lightweight-charts'
import { Maximize2, Minimize2, Loader2 } from 'lucide-react'
import { useStockData } from '../hooks/useStockData'
import useDashboardStore from '../store/dashboardStore'

const StockChart = ({ ticker }) => {
  const chartContainerRef = useRef(null)
  const chartRef = useRef(null)
  const candlestickSeriesRef = useRef(null)
  const lineSeriesRef = useRef(null)
  const emaSeriesRefs = useRef({})
  
  const { stockData, indicatorData, isLoading, error } = useStockData(ticker)
  const expandedCharts = useDashboardStore((state) => state.expandedCharts)
  const toggleChartExpansion = useDashboardStore((state) => state.toggleChartExpansion)
  const indicators = useDashboardStore((state) => state.indicators)

  // Initialize price chart
  useEffect(() => {
    if (!chartContainerRef.current) return

    const chart = createChart(chartContainerRef.current, {
      width: chartContainerRef.current.clientWidth,
      height: chartContainerRef.current.clientHeight,
      layout: {
        background: { color: '#131722' },
        textColor: '#d1d4dc',
        fontSize: 11,
      },
      grid: {
        vertLines: { color: '#1e222d', style: 1 },
        horzLines: { color: '#1e222d', style: 1 },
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
          top: 0.05,
          bottom: 0.1,
        },
      },
      timeScale: {
        borderColor: '#2a2e39',
        timeVisible: true,
        secondsVisible: false,
        tickMarkFormatter: (time) => {
          const date = new Date(time * 1000)
          const hours = date.getHours().toString().padStart(2, '0')
          const minutes = date.getMinutes().toString().padStart(2, '0')
          return `${hours}:${minutes}`
        },
      },
      localization: {
        timeFormatter: (time) => {
          const date = new Date(time * 1000)
          const day = date.getDate().toString().padStart(2, '0')
          const month = (date.getMonth() + 1).toString().padStart(2, '0')
          const year = date.getFullYear()
          const hours = date.getHours().toString().padStart(2, '0')
          const minutes = date.getMinutes().toString().padStart(2, '0')
          return `${day}/${month}/${year} ${hours}:${minutes}`
        },
      },
      handleScale: {
        axisPressedMouseMove: {
          time: true,
          price: true,
        },
        axisDoubleClickReset: {
          time: true,
          price: true,
        },
        mouseWheel: true, // Scroll wheel to zoom in/out
        pinch: true, // Pinch to zoom on touch devices
      },
      handleScroll: {
        mouseWheel: true, // Allow scrolling with mouse wheel when not zooming
        pressedMouseMove: true, // Click and drag to pan the chart
        horzTouchDrag: true, // Horizontal touch drag for mobile
        vertTouchDrag: true, // Vertical touch drag for mobile
      },
      kineticScroll: {
        touch: true, // Enable kinetic scrolling on touch devices
        mouse: false, // Disable kinetic scrolling for mouse (more precise control)
      },
    })

    chartRef.current = chart

    // Handle resize
    const handleResize = () => {
      if (chartContainerRef.current && chartRef.current) {
        chartRef.current.applyOptions({
          width: chartContainerRef.current.clientWidth,
          height: chartContainerRef.current.clientHeight,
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
        lineStyle: 0, // solid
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

    // Swing High/Low markers with price labels (diamond markers with values)
    if (indicators.swingHighLow && indicatorData.swingHighLow) {
      const { highs, lows } = indicatorData.swingHighLow
      
      if (highs && highs.length > 0) {
        // Add scatter series for diamond markers
        const swingHighSeries = chartRef.current.addLineSeries({
          color: 'transparent',
          lineWidth: 0,
          priceLineVisible: false,
          lastValueVisible: false,
        })
        
        const markers = highs.map(h => ({
          time: h.time,
          position: 'aboveBar',
          color: '#ef5350',
          shape: 'arrowDown',
          text: `${h.price.toFixed(2)}`  // Show price value
        }))
        
        swingHighSeries.setMarkers(markers)
        emaSeriesRefs.current.swingHighs = swingHighSeries
      }
      
      if (lows && lows.length > 0) {
        const swingLowSeries = chartRef.current.addLineSeries({
          color: 'transparent',
          lineWidth: 0,
          priceLineVisible: false,
          lastValueVisible: false,
        })
        
        const markers = lows.map(l => ({
          time: l.time,
          position: 'belowBar',
          color: '#26a69a',
          shape: 'arrowUp',
          text: `${l.price.toFixed(2)}`  // Show price value
        }))
        
        swingLowSeries.setMarkers(markers)
        emaSeriesRefs.current.swingLows = swingLowSeries
      }
    }

    // Trendlines - support and resistance lines from swing analysis
    if (indicators.trendlines && indicatorData.trendlines && stockData?.data && stockData.data.length > 0) {
      const supportColor = '#00e676'    // Green for support
      const resistanceColor = '#ff1744' // Red for resistance
      
      // Draw support trendlines
      if (indicatorData.trendlines.support && Array.isArray(indicatorData.trendlines.support)) {
        indicatorData.trendlines.support.forEach((line, idx) => {
          const series = chartRef.current.addLineSeries({
            color: supportColor,
            lineWidth: 1.8,
            lineStyle: 0, // Solid line
            priceLineVisible: false,
            lastValueVisible: false,
          })
          
          // Draw line from start to end
          series.setData([
            { time: line.start_time, value: line.start_price },
            { time: line.end_time, value: line.end_price }
          ])
          
          emaSeriesRefs.current[`trendline_support_${idx}`] = series
        })
      }
      
      // Draw resistance trendlines
      if (indicatorData.trendlines.resistance && Array.isArray(indicatorData.trendlines.resistance)) {
        indicatorData.trendlines.resistance.forEach((line, idx) => {
          const series = chartRef.current.addLineSeries({
            color: resistanceColor,
            lineWidth: 1.8,
            lineStyle: 0, // Solid line
            priceLineVisible: false,
            lastValueVisible: false,
          })
          
          // Draw line from start to end
          series.setData([
            { time: line.start_time, value: line.start_price },
            { time: line.end_time, value: line.end_price }
          ])
          
          emaSeriesRefs.current[`trendline_resistance_${idx}`] = series
        })
      }
    }

  }, [indicatorData, indicators, stockData])

  if (error) {
    return (
      <div className="h-full flex items-center justify-center bg-chart-surface border border-chart-border/30 rounded">
        <p className="text-xs text-chart-down">Error: {error.message}</p>
      </div>
    )
  }

  const isExpanded = expandedCharts[ticker]
  
  return (
    <div className="h-full flex flex-col">
      <div 
        className="bg-chart-surface border border-chart-border/30 rounded overflow-hidden flex flex-col transition-all duration-300" 
        style={{ height: isExpanded ? 'calc(100vh - 80px)' : 'calc(100vh - 140px)' }}
      >
        {/* Minimal Header */}
        <div className="flex items-center justify-between px-3 py-1.5 border-b border-chart-border/30 flex-shrink-0">
          <div className="flex items-center gap-2">
            {stockData?.latest && (
              <span className={`text-xs font-medium ${
                stockData.change >= 0 ? 'text-chart-up' : 'text-chart-down'
              }`}>
                ₹{stockData.latest.toFixed(2)} ({stockData.changePercent >= 0 ? '+' : ''}
                {stockData.changePercent.toFixed(2)}%)
              </span>
            )}
          </div>
          
          <button
            onClick={() => toggleChartExpansion(ticker)}
            className="p-1 hover:bg-chart-hover rounded transition-colors"
            title="Toggle chart size"
          >
            {expandedCharts[ticker] ? (
              <Minimize2 size={12} className="text-chart-text-secondary" />
            ) : (
              <Maximize2 size={12} className="text-chart-text-secondary" />
            )}
          </button>
        </div>

        {/* Price Chart */}
        <div className="relative flex-1">
          {isLoading && (
            <div className="absolute inset-0 flex items-center justify-center bg-chart-surface/50 z-10">
              <Loader2 className="animate-spin text-chart-up" size={24} />
            </div>
          )}
          <div
            ref={chartContainerRef}
            className="w-full h-full"
          />
        </div>
      </div>
    </div>
  )
}

export default StockChart
