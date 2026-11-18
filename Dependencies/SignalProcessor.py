"""
Dependencies/SignalProcessor.py
================================
Universal signal processor for grouping and ordering signals by 15-minute
candle intervals, sorted by r2 value (descending).

Handles all signal file formats and processes signals in real-time.
"""

import re
import logging
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from datetime import datetime


class UniversalSignalProcessor:
    """
    Universal signal processor that:
    1. Groups signals by 15-minute interval (candle time)
    2. Orders each group by r2 value (descending)
    3. Works in real-time - processes new signals as they arrive
    4. Handles all signal file formats dynamically
    """
    
    def __init__(self):
        # {strategy_name: {candle_time: [(r2, full_line), ...]}}
        self.signal_groups: Dict[str, Dict[str, List[Tuple[float, str]]]] = defaultdict(lambda: defaultdict(list))
        self.flushed_candles: Dict[str, set] = defaultdict(set)  # Track already-output candles
        self.last_candle: Dict[str, str] = {}  # Track last candle time per strategy
    
    # ═══════════════════════════════════════════════════════
    # CORE EXTRACTION LOGIC
    # ═══════════════════════════════════════════════════════
    
    def extract_candle_time(self, line: str, strategy: str) -> Optional[str]:
        """
        Extract candle time from any signal format.
        Returns normalized 15-minute interval string (HH:MM).
        """
        parts = line.strip().split(',')
        
        if not parts:
            return None
        
        # Strategy-specific extraction
        if strategy in ("Breakout_15m", "Breakout_5m_Confirmation"):
            # Format: timestamp,event_time,... (event_time has timezone)
            # Example: 2026-11-12 09:15:00+05:30
            if len(parts) >= 2:
                event_time = parts[1].strip()
                # Extract HH:MM from datetime
                match = re.search(r'(\d{2}:\d{2}):', event_time)
                return match.group(1) if match else None
        
        else:
            # Most other strategies: candle_time,event_time,... or candle_time,timestamp,...
            # Check second column first (event_time)
            if len(parts) >= 2:
                second_col = parts[1].strip()
                
                # Check if it contains full timestamp with date
                if ' ' in second_col and ':' in second_col:
                    # Format: 2026-11-12 09:15:00
                    match = re.search(r'(\d{2}:\d{2}):', second_col)
                    if match:
                        return match.group(1)
                
                # Otherwise, first column is the candle time (HH:MM)
                first_col = parts[0].strip()
                if ':' in first_col and len(first_col) <= 5:
                    return first_col
        
        return None
    
    def extract_r2_value(self, line: str, strategy: str) -> Optional[float]:
        """
        Extract r2 value from any signal format.
        """
        if strategy == "Breakout_15m":
            # Format: ...,prev_high,prev_low,r2,TICKER
            # r2 is 7th column (index 6)
            parts = line.strip().split(',')
            if len(parts) >= 7:
                try:
                    return float(parts[6])
                except (ValueError, IndexError):
                    pass
        
        elif strategy == "Breakout_5m_Confirmation":
            # Format: ...,bd_label,r2,cf_tag,TICKER
            # r2 is 12th column (index 11)
            parts = line.strip().split(',')
            if len(parts) >= 12:
                try:
                    return float(parts[11])
                except (ValueError, IndexError):
                    pass
        
        else:
            # Most strategies use r2=0.XX format
            match = re.search(r'r2=([\d.]+)', line)
            if match:
                try:
                    return float(match.group(1))
                except ValueError:
                    pass
        
        return None
    
    # ═══════════════════════════════════════════════════════
    # REAL-TIME PROCESSING
    # ═══════════════════════════════════════════════════════
    
    def process_signal(self, line: str, strategy: str) -> None:
        """
        Process a single signal line in real-time.
        Adds it to the appropriate candle group.
        Auto-flushes previous candle when a new candle is detected.
        """
        candle_time = self.extract_candle_time(line, strategy)
        r2_value = self.extract_r2_value(line, strategy)
        
        if candle_time is None or r2_value is None:
            logging.debug(f"[SignalProcessor] Skipped malformed line for {strategy}: {line[:80]}")
            return
        
        # Check if we've moved to a new candle
        last_candle = self.last_candle.get(strategy)
        if last_candle and candle_time != last_candle:
            # New candle detected - flush previous candle
            self._auto_flush_candle(strategy, last_candle)
        
        # Update last candle
        self.last_candle[strategy] = candle_time
        
        # Add to group
        self.signal_groups[strategy][candle_time].append((r2_value, line))
        
        logging.debug(f"[SignalProcessor] Added signal to {strategy} @ {candle_time} (r2={r2_value:.2f})")
    
    def _auto_flush_candle(self, strategy: str, candle_time: str) -> None:
        """
        Automatically flush and display a completed candle.
        Called internally when a new candle is detected.
        """
        if candle_time in self.flushed_candles[strategy]:
            return  # Already flushed
        
        signals = self.signal_groups[strategy].get(candle_time, [])
        if not signals:
            return
        
        # Sort by r2 descending
        sorted_signals = sorted(signals, key=lambda x: x[0], reverse=True)
        
        # Mark as flushed
        self.flushed_candles[strategy].add(candle_time)
        
        # Display output
        print(f"\n{'='*80}")
        print(f"[SIGNAL] {strategy.upper()} | Candle: {candle_time} | {len(sorted_signals)} signals (ordered by r2)")
        print('='*80)
        
        for r2, line in sorted_signals[:10]:  # Show top 10
            print(f"  r2={r2:.2f} | {line}")
        
        if len(sorted_signals) > 10:
            print(f"  ... and {len(sorted_signals) - 10} more signals")
        
        logging.info(f"[SignalProcessor] Flushed {strategy} @ {candle_time}: {len(sorted_signals)} signals")
    
    def flush_candle(self, strategy: str, candle_time: str) -> List[str]:
        """
        Manually flush and return all signals for a specific candle time.
        Returns sorted list of signal lines.
        """
        if candle_time in self.flushed_candles[strategy]:
            return []  # Already flushed
        
        signals = self.signal_groups[strategy].get(candle_time, [])
        if not signals:
            return []
        
        # Sort by r2 descending
        sorted_signals = sorted(signals, key=lambda x: x[0], reverse=True)
        
        # Mark as flushed
        self.flushed_candles[strategy].add(candle_time)
        
        return [line for r2, line in sorted_signals]
    
    def flush_all_ready_candles(self, strategy: str, current_candle: str) -> Dict[str, List[str]]:
        """
        Flush all candles before current_candle (they're complete).
        Returns {candle_time: [sorted_lines]}.
        """
        result = {}
        
        for candle_time in sorted(self.signal_groups[strategy].keys()):
            if candle_time < current_candle and candle_time not in self.flushed_candles[strategy]:
                result[candle_time] = self.flush_candle(strategy, candle_time)
        
        return result
    
    def get_current_signals(self, strategy: str, candle_time: str) -> List[Tuple[float, str]]:
        """
        Get current (unsorted) signals for a candle without flushing.
        Useful for monitoring in-progress candles.
        """
        return self.signal_groups[strategy].get(candle_time, [])
    
    # ═══════════════════════════════════════════════════════
    # BATCH PROCESSING (for existing files)
    # ═══════════════════════════════════════════════════════
    
    def process_file(self, file_path: Path, display: bool = True) -> Dict[str, List[str]]:
        """
        Process an entire signal file and return grouped/sorted results.
        Returns {candle_time: [sorted_lines]}.
        """
        strategy = file_path.stem  # Filename without extension
        
        with open(file_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                self.process_signal(line, strategy)
        
        # Sort and group all candles
        result = {}
        for candle_time in sorted(self.signal_groups[strategy].keys()):
            if candle_time not in self.flushed_candles[strategy]:
                signals = self.flush_candle(strategy, candle_time)
                if signals:
                    result[candle_time] = signals
                    
                    # Display if requested
                    if display:
                        print(f"\n{'='*80}")
                        print(f"[SIGNAL] {strategy.upper()} | Candle: {candle_time} | {len(signals)} signals")
                        print('='*80)
                        for line in signals[:10]:
                            print(f"  {line}")
                        if len(signals) > 10:
                            print(f"  ... and {len(signals) - 10} more signals")
        
        return result
    
    def process_all_files(self, signals_dir: Path, display: bool = True) -> Dict[str, Dict[str, List[str]]]:
        """
        Process all .txt files in Signals directory.
        Returns {strategy_name: {candle_time: [sorted_lines]}}.
        """
        all_results = {}
        
        for txt_file in sorted(signals_dir.glob("*.txt")):
            # Skip Invalid_* and T(N).txt files
            if txt_file.name.startswith("Invalid_") or txt_file.name == "T(N).txt":
                continue
            
            strategy = txt_file.stem
            logging.info(f"[SignalProcessor] Processing {txt_file.name}...")
            all_results[strategy] = self.process_file(txt_file, display=display)
        
        return all_results
    
    # ═══════════════════════════════════════════════════════
    # SUMMARY & STATISTICS
    # ═══════════════════════════════════════════════════════
    
    def get_summary(self) -> Dict[str, Dict[str, int]]:
        """
        Get summary statistics for all strategies.
        Returns {strategy: {candle_time: count}}.
        """
        summary = {}
        for strategy, candles in self.signal_groups.items():
            summary[strategy] = {
                candle: len(signals)
                for candle, signals in candles.items()
            }
        return summary
    
    def print_summary(self) -> None:
        """Print a summary of all signals processed."""
        summary = self.get_summary()
        
        print(f"\n{'='*80}")
        print("[SUMMARY] SIGNAL PROCESSOR SUMMARY")
        print('='*80)
        
        for strategy, candles in sorted(summary.items()):
            total = sum(candles.values())
            print(f"\n{strategy}: {total} total signals across {len(candles)} candles")
            for candle, count in sorted(candles.items()):
                flushed = "[X]" if candle in self.flushed_candles[strategy] else "[ ]"
                print(f"  {flushed} {candle}: {count} signals")


# ═══════════════════════════════════════════════════════
# GLOBAL SINGLETON INSTANCE
# ═══════════════════════════════════════════════════════

# Create a single global instance to be used across all strategies
_global_processor = UniversalSignalProcessor()


def get_signal_processor() -> UniversalSignalProcessor:
    """
    Get the global signal processor instance.
    Use this in all strategy files and Analyzer.py.
    """
    return _global_processor


# ═══════════════════════════════════════════════════════
# TESTING & DEBUGGING
# ═══════════════════════════════════════════════════════

if __name__ == "__main__":
    # Test with existing signal files
    processor = UniversalSignalProcessor()
    signals_dir = Path(r"c:\Users\91702\OneDrive\Desktop\Intraday_Analyzer\Signals")
    
    print("Processing all signal files...\n")
    results = processor.process_all_files(signals_dir, display=True)
    
    print("\n" + "="*80)
    print("PROCESSING COMPLETE")
    print("="*80)
    processor.print_summary()
