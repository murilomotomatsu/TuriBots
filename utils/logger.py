# -*- coding: utf-8 -*-
"""
TuriBaixador - Custom Logger with UI Callback Support
"""

import logging
import sys
from datetime import datetime
from typing import Callable, Optional
from queue import Queue


class LogLevel:
    """Log level constants."""
    DEBUG = "DEBUG"
    INFO = "INFO"
    SUCCESS = "SUCCESS"
    WARNING = "WARNING"
    ERROR = "ERROR"


class TuriLogger:
    """
    Custom logger that supports:
    - Console output with colors
    - File logging
    - UI callback for real-time display
    - Thread-safe queue for UI updates
    """
    
    COLORS = {
        LogLevel.DEBUG: "\033[90m",     # Gray
        LogLevel.INFO: "\033[94m",      # Blue
        LogLevel.SUCCESS: "\033[92m",   # Green
        LogLevel.WARNING: "\033[93m",   # Yellow
        LogLevel.ERROR: "\033[91m",     # Red
    }
    RESET = "\033[0m"
    
    def __init__(
        self,
        name: str = "TuriBaixador",
        log_file: Optional[str] = None,
        ui_queue: Optional[Queue] = None
    ):
        """
        Initialize the logger.
        
        Args:
            name: Logger name
            log_file: Path to log file (optional)
            ui_queue: Thread-safe queue for UI updates (optional)
        """
        self.name = name
        self.log_file = log_file
        self.ui_queue = ui_queue
        self._callbacks: list[Callable] = []
        
        # Setup file logging
        if log_file:
            logging.basicConfig(
                filename=log_file,
                level=logging.DEBUG,
                format='%(asctime)s | %(levelname)s | %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S',
                encoding='utf-8'
            )
            self._file_logger = logging.getLogger(name)
        else:
            self._file_logger = None
    
    def add_callback(self, callback: Callable[[str, str, str], None]):
        """
        Add a callback function for log events.
        
        Args:
            callback: Function(level, message, timestamp)
        """
        self._callbacks.append(callback)
    
    def _log(self, level: str, message: str):
        """Internal logging method."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        
        # Console output with color
        color = self.COLORS.get(level, "")
        print(f"{color}[{timestamp}] [{level}] {message}{self.RESET}")
        
        # File logging
        if self._file_logger:
            log_level = getattr(logging, level if level != LogLevel.SUCCESS else "INFO", logging.INFO)
            self._file_logger.log(log_level, message)
        
        # UI queue
        if self.ui_queue:
            self.ui_queue.put((level, message, timestamp))
        
        # Callbacks
        for callback in self._callbacks:
            try:
                callback(level, message, timestamp)
            except Exception:
                pass
    
    def debug(self, message: str):
        """Log debug message."""
        self._log(LogLevel.DEBUG, message)
    
    def info(self, message: str):
        """Log info message."""
        self._log(LogLevel.INFO, message)
    
    def success(self, message: str):
        """Log success message."""
        self._log(LogLevel.SUCCESS, message)
    
    def warning(self, message: str):
        """Log warning message."""
        self._log(LogLevel.WARNING, message)
    
    def error(self, message: str):
        """Log error message."""
        self._log(LogLevel.ERROR, message)


# Global logger instance
_logger: Optional[TuriLogger] = None


def get_logger() -> TuriLogger:
    """Get or create the global logger instance."""
    global _logger
    if _logger is None:
        from config import LOG_FILE
        _logger = TuriLogger(log_file=LOG_FILE)
    return _logger


def setup_logger(log_file: Optional[str] = None, ui_queue: Optional[Queue] = None) -> TuriLogger:
    """
    Setup and return the global logger instance.
    
    Args:
        log_file: Path to log file
        ui_queue: Thread-safe queue for UI updates
        
    Returns:
        Configured TuriLogger instance
    """
    global _logger
    _logger = TuriLogger(log_file=log_file, ui_queue=ui_queue)
    return _logger
