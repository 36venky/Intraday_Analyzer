from queue import Queue
from threading import Thread
import logging
import os

# =========================================================
# ASYNC FILE WRITER WITH SIGNAL PROCESSOR INTEGRATION
# =========================================================

_write_queue = Queue()

# Project root: Dependencies/Utils/ -> Dependencies/ -> project root
_PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), '..', '..')
)
_SIGNALS_DIR = os.path.join(_PROJECT_ROOT, "Signals")


def _writer_worker():
    while True:
        try:
            filepath, text, strategy = _write_queue.get()
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            with open(filepath, "a", encoding="utf-8") as f:
                f.write(text)
            
            # Send to signal processor for grouping/ordering
            if strategy:
                try:
                    from Dependencies.SignalProcessor import get_signal_processor
                    processor = get_signal_processor()
                    # Remove trailing newline for processing
                    processor.process_signal(text.rstrip('\n'), strategy)
                except Exception as e:
                    logging.debug(f"SignalProcessor integration error: {e}")
        except Exception as e:
            logging.error(f"Writer error: {e}")
        finally:
            _write_queue.task_done()


# Start writer thread once at import
Thread(target=_writer_worker, daemon=True, name="FileWriter").start()


def write(filename: str, text: str):
    """
    Async append text to a file inside the project's Signals/ folder.
    Automatically integrates with SignalProcessor for real-time grouping/ordering.
    """
    os.makedirs(_SIGNALS_DIR, exist_ok=True)
    filepath = os.path.join(_SIGNALS_DIR, filename)
    
    # Extract strategy name from filename (remove .txt extension)
    strategy = filename.replace('.txt', '') if filename.endswith('.txt') else filename
    
    _write_queue.put((filepath, text, strategy))


# =========================================================
# TRAIL RUN
# =========================================================

if __name__ == "__main__":
    write("test.txt", "Hello World !!\n")
    _write_queue.join()   # wait for write to complete before exit
    print("✅ Written to Signals/test.txt")
