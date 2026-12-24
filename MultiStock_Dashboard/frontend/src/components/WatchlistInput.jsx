import React, { useState } from 'react'
import { Plus, X, Trash2 } from 'lucide-react'
import useDashboardStore from '../store/dashboardStore'

const WatchlistInput = ({ onClearAll }) => {
  const tickers = useDashboardStore((state) => state.tickers)
  const setTickers = useDashboardStore((state) => state.setTickers)
  const [input, setInput] = useState('')

  const normalizeSymbol = (symbol) => {
    // Remove whitespace and convert to uppercase
    let normalized = symbol.trim().toUpperCase()
    
    // Auto-append .NS if not present
    if (normalized && !normalized.includes('.')) {
      normalized += '.NS'
    }
    
    return normalized
  }

  const handleAdd = () => {
    if (!input.trim()) return
    
    const newTickers = input
      .split(',')
      .map(t => normalizeSymbol(t))
      .filter(t => t && !tickers.includes(t))
    
    if (newTickers.length > 0 && tickers.length + newTickers.length <= 9) {
      setTickers([...tickers, ...newTickers])
      setInput('')
    } else if (tickers.length + newTickers.length > 9) {
      alert('Maximum 9 stocks allowed')
    }
  }

  const handleRemove = (ticker) => {
    setTickers(tickers.filter(t => t !== ticker))
  }

  const handleKeyPress = (e) => {
    if (e.key === 'Enter') {
      handleAdd()
    }
  }

  return (
    <div className="flex items-center gap-3 flex-wrap">
      <input
        type="text"
        value={input}
        onChange={(e) => setInput(e.target.value)}
        onKeyPress={handleKeyPress}
        placeholder="Add tickers (e.g., reliance, tcs, infy)"
        className="input flex-1 min-w-[200px]"
        disabled={tickers.length >= 9}
      />
      <button
        onClick={handleAdd}
        disabled={tickers.length >= 9 || !input.trim()}
        className="btn btn-primary disabled:opacity-50 disabled:cursor-not-allowed px-3"
        title="Add Ticker"
      >
        <Plus size={16} />
      </button>
      
      {tickers.length > 0 && (
        <button
          onClick={onClearAll}
          className="btn flex items-center gap-2"
          title="Clear All"
        >
          <Trash2 size={14} />
          <span className="text-sm">Clear All</span>
        </button>
      )}

      <div className="flex flex-wrap gap-2">
        {tickers.map((ticker) => (
          <div
            key={ticker}
            className="flex items-center gap-2 px-2 py-1 bg-chart-surface border border-chart-border rounded text-xs"
          >
            <span className="text-chart-text">{ticker}</span>
            <button
              onClick={() => handleRemove(ticker)}
              className="text-chart-text-secondary hover:text-chart-down transition-colors"
            >
              <X size={12} />
            </button>
          </div>
        ))}
      </div>

      <span className="text-xs text-chart-text-secondary ml-auto">
        {tickers.length} / 9 stocks
      </span>
    </div>
  )
}

export default WatchlistInput
