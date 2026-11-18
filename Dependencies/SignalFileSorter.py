"""
Dependencies/SignalFileSorter.py
=================================
In-place signal file sorter - sorts signal files by r2 value (descending)
within each 15-minute candle group.

Sorts files in-place, maintaining candle grouping but ordering by quality.
"""

import os
import re
import logging
from pathlib import Path
from collections import defaultdict
from typing import List, Tuple, Optional


class SignalFileSorter:
    """
    Sorts signal files in-place by r2 value (descending) within candle groups.
    """
    
    def __init__(self, signals_dir: str):
        self.signals_dir = Path(signals_dir)
        # Auto-detect all signal files (exclude Invalid_* and T(N).txt)
        self.strategies_to_sort = self._discover_signal_files()
    
    def _discover_signal_files(self) -> List[str]:
        """
        Auto-discover all signal files in the Signals directory.
        Excludes Invalid_* files and T(N).txt.
        """
        if not self.signals_dir.exists():
            logging.warning(f"[SignalFileSorter] Signals directory not found: {self.signals_dir}")
            return []
        
        signal_files = []
        for file in self.signals_dir.glob("*.txt"):
            # Skip Invalid_* files and T(N).txt
            if file.name.startswith("Invalid_") or file.name == "T(N).txt":
                continue
            signal_files.append(file.name)
        
        logging.info(f"[SignalFileSorter] Discovered {len(signal_files)} signal files to sort")
        return sorted(signal_files)
    
    # ═══════════════════════════════════════════════════════
    # EXTRACTION METHODS (same as SignalProcessor)
    # ═══════════════════════════════════════════════════════
    
    def _extract_candle_time(self, line: str, strategy: str) -> Optional[str]:
        """Extract candle time from signal line."""
        parts = line.strip().split(',')
        
        if not parts:
            return None
        
        strategy_base = strategy.replace('.txt', '')
        
        if strategy_base in ("Breakout_15m", "Breakout_5m_Confirmation"):
            if len(parts) >= 2:
                event_time = parts[1].strip()
                match = re.search(r'(\d{2}:\d{2}):', event_time)
                return match.group(1) if match else None
        else:
            if len(parts) >= 2:
                second_col = parts[1].strip()
                
                # Check if it's already in HH:MM format (like opening_sweep.txt, ranges.txt)
                if re.match(r'^\d{2}:\d{2}$', second_col):
                    return second_col
                
                # Check if it contains full timestamp with date
                if ' ' in second_col and ':' in second_col:
                    match = re.search(r'(\d{2}:\d{2}):', second_col)
                    if match:
                        return match.group(1)
                
                # Otherwise, first column might be the candle time (HH:MM)
                first_col = parts[0].strip()
                if ':' in first_col and len(first_col) <= 5:
                    return first_col
        
        return None
    
    def _extract_r2_value(self, line: str, strategy: str) -> Optional[float]:
        """Extract r2 value from signal line."""
        strategy_base = strategy.replace('.txt', '')
        
        if strategy_base == "Breakout_15m":
            parts = line.strip().split(',')
            if len(parts) >= 7:
                try:
                    return float(parts[6])
                except (ValueError, IndexError):
                    pass
        
        elif strategy_base == "Breakout_5m_Confirmation":
            parts = line.strip().split(',')
            if len(parts) >= 12:
                try:
                    return float(parts[11])
                except (ValueError, IndexError):
                    pass
        
        else:
            match = re.search(r'r2=([\d.]+)', line)
            if match:
                try:
                    return float(match.group(1))
                except ValueError:
                    pass
        
        return None
    
    # ═══════════════════════════════════════════════════════
    # SORTING LOGIC
    # ═══════════════════════════════════════════════════════
    
    def sort_file(self, filename: str) -> bool:
        """
        Sort a single signal file in-place by r2 (descending) within candle groups.
        
        Returns True if sorted successfully, False otherwise.
        """
        filepath = self.signals_dir / filename
        
        if not filepath.exists():
            logging.debug(f"[SignalFileSorter] File not found: {filename}")
            return False
        
        try:
            # Read all lines
            with open(filepath, 'r', encoding='utf-8') as f:
                lines = [line for line in f if line.strip()]
            
            if not lines:
                return True  # Empty file, nothing to sort
            
            # Group by candle time
            candle_groups = defaultdict(list)
            strategy = filename
            
            for line in lines:
                candle_time = self._extract_candle_time(line, strategy)
                r2_value = self._extract_r2_value(line, strategy)
                
                if candle_time is None:
                    logging.debug(f"[SignalFileSorter] {strategy}: No candle time extracted from: {line[:80]}")
                    candle_groups['_UNSORTABLE'].append((0.0, line))
                elif r2_value is None:
                    logging.debug(f"[SignalFileSorter] {strategy}: No r2 value extracted from: {line[:80]}")
                    candle_groups['_UNSORTABLE'].append((0.0, line))
                else:
                    candle_groups[candle_time].append((r2_value, line))
            
            # Sort each group by r2 (descending)
            sorted_lines = []
            for candle_time in sorted(candle_groups.keys()):
                if candle_time == '_UNSORTABLE':
                    continue
                
                group = candle_groups[candle_time]
                sorted_group = sorted(group, key=lambda x: x[0], reverse=True)
                sorted_lines.extend([line for r2, line in sorted_group])
            
            # Append unsortable lines at the end
            if '_UNSORTABLE' in candle_groups:
                sorted_lines.extend([line for r2, line in candle_groups['_UNSORTABLE']])
            
            # Write back to file
            with open(filepath, 'w', encoding='utf-8') as f:
                f.writelines(sorted_lines)
            
            logging.info(f"[SignalFileSorter] Sorted {filename}: {len(lines)} lines in {len([k for k in candle_groups.keys() if k != '_UNSORTABLE'])} candle groups")
            return True
        
        except Exception as e:
            logging.error(f"[SignalFileSorter] Error sorting {filename}: {e}")
            return False
    
    def sort_all_files(self) -> dict:
        """
        Sort all signal files in-place.
        
        Returns dict with results: {filename: success_bool}
        """
        results = {}
        
        for filename in self.strategies_to_sort:
            success = self.sort_file(filename)
            results[filename] = success
        
        return results
    
    def sort_file_if_exists(self, filename: str) -> bool:
        """Sort a file only if it exists."""
        filepath = self.signals_dir / filename
        if filepath.exists():
            return self.sort_file(filename)
        return False


# ═══════════════════════════════════════════════════════
# CONVENIENCE FUNCTIONS
# ═══════════════════════════════════════════════════════

def sort_signal_files(signals_dir: str = None) -> dict:
    """
    Sort all signal files in the given directory.
    
    Parameters
    ----------
    signals_dir : str, optional
        Path to Signals directory. If None, uses default project location.
    
    Returns
    -------
    dict
        {filename: success_bool}
    """
    if signals_dir is None:
        # Default to project Signals directory
        project_root = Path(__file__).parent.parent
        signals_dir = project_root / "Signals"
    
    sorter = SignalFileSorter(signals_dir)
    return sorter.sort_all_files()


def sort_single_file(filename: str, signals_dir: str = None) -> bool:
    """
    Sort a single signal file.
    
    Parameters
    ----------
    filename : str
        Name of the file to sort (e.g., "Liquid.txt")
    signals_dir : str, optional
        Path to Signals directory. If None, uses default project location.
    
    Returns
    -------
    bool
        True if sorted successfully, False otherwise.
    """
    if signals_dir is None:
        project_root = Path(__file__).parent.parent
        signals_dir = project_root / "Signals"
    
    sorter = SignalFileSorter(signals_dir)
    return sorter.sort_file(filename)


# ═══════════════════════════════════════════════════════
# TESTING
# ═══════════════════════════════════════════════════════

if __name__ == "__main__":
    import sys
    
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )
    
    print("="*80)
    print("SIGNAL FILE SORTER - IN-PLACE SORTING")
    print("="*80)
    
    # Get signals directory
    if len(sys.argv) > 1:
        signals_dir = sys.argv[1]
    else:
        signals_dir = Path(__file__).parent.parent / "Signals"
    
    print(f"\nSignals Directory: {signals_dir}")
    print(f"\nSorting all signal files by r2 (descending) within candle groups...")
    print("-"*80)
    
    # Sort all files
    sorter = SignalFileSorter(signals_dir)
    results = sorter.sort_all_files()
    
    # Display results
    print("\nResults:")
    print("-"*80)
    
    success_count = 0
    for filename, success in results.items():
        status = "[OK]" if success else "[FAILED]"
        print(f"{status} {filename}")
        if success:
            success_count += 1
    
    print("-"*80)
    print(f"\n[SUCCESS] Sorted {success_count}/{len(results)} files")
    print("="*80)
    
    # Verify one file
    print("\nVerifying Liquid.txt (first 10 lines):")
    print("-"*80)
    
    liquid_path = Path(signals_dir) / "Liquid.txt"
    if liquid_path.exists():
        with open(liquid_path, 'r', encoding='utf-8') as f:
            for i, line in enumerate(f):
                if i >= 10:
                    break
                # Extract and display r2
                match = re.search(r'r2=([\d.]+)', line)
                if match:
                    r2 = match.group(1)
                    print(f"  Line {i+1}: r2={r2} | {line[:80].strip()}...")
    
    print("\n[DONE] Files sorted in-place.")
