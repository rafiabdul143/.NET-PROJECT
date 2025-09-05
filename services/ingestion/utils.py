"""
Utility functions for the ingestion service.

This module provides common utility functions used across the ingestion service,
including logging setup, configuration loading, and data validation.
"""

import logging
import os
import sys
from datetime import datetime
from typing import Dict, Any, Optional
import json

import pandas as pd
import yaml

def setup_logging(name: str, level: str = None) -> logging.Logger:
    """
    Set up logging configuration.
    
    Args:
        name: Logger name
        level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        
    Returns:
        Configured logger
    """
    if level is None:
        level = os.getenv('LOG_LEVEL', 'INFO')
        
    # Create logger
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper()))
    
    # Avoid duplicate handlers
    if logger.handlers:
        return logger
        
    # Create formatter
    log_format = os.getenv('LOG_FORMAT', 'standard')
    
    if log_format == 'json':
        formatter = JsonFormatter()
    else:
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # File handler (if specified)
    log_file = os.getenv('LOG_FILE')
    if log_file:
        try:
            # Create directory if it doesn't exist
            os.makedirs(os.path.dirname(log_file), exist_ok=True)
            
            file_handler = logging.FileHandler(log_file)
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)
        except Exception as e:
            logger.warning(f"Could not create file handler: {e}")
    
    return logger

class JsonFormatter(logging.Formatter):
    """JSON log formatter."""
    
    def format(self, record):
        """Format log record as JSON."""
        log_entry = {
            'timestamp': datetime.utcnow().isoformat(),
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'module': record.module,
            'function': record.funcName,
            'line': record.lineno
        }
        
        # Add exception info if present
        if record.exc_info:
            log_entry['exception'] = self.formatException(record.exc_info)
            
        # Add extra fields
        for key, value in record.__dict__.items():
            if key not in ['name', 'msg', 'args', 'levelname', 'levelno', 'pathname',
                          'filename', 'module', 'lineno', 'funcName', 'created',
                          'msecs', 'relativeCreated', 'thread', 'threadName',
                          'processName', 'process', 'getMessage', 'exc_info',
                          'exc_text', 'stack_info']:
                log_entry[key] = value
                
        return json.dumps(log_entry)

def load_config(config_path: str) -> Dict[str, Any]:
    """
    Load configuration from YAML file.
    
    Args:
        config_path: Path to configuration file
        
    Returns:
        Configuration dictionary
        
    Raises:
        FileNotFoundError: If config file doesn't exist
        yaml.YAMLError: If config file is invalid
    """
    try:
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
            
        # Environment variable substitution
        config = _substitute_env_vars(config)
        
        return config
        
    except FileNotFoundError:
        raise FileNotFoundError(f"Configuration file not found: {config_path}")
    except yaml.YAMLError as e:
        raise yaml.YAMLError(f"Invalid YAML configuration: {e}")

def _substitute_env_vars(obj):
    """Recursively substitute environment variables in configuration."""
    if isinstance(obj, dict):
        return {key: _substitute_env_vars(value) for key, value in obj.items()}
    elif isinstance(obj, list):
        return [_substitute_env_vars(item) for item in obj]
    elif isinstance(obj, str):
        # Simple environment variable substitution
        if obj.startswith('${') and obj.endswith('}'):
            env_var = obj[2:-1]
            # Support default values: ${VAR:-default}
            if ':-' in env_var:
                var_name, default_value = env_var.split(':-', 1)
                return os.getenv(var_name, default_value)
            else:
                return os.getenv(env_var, obj)
        return obj
    else:
        return obj

def validate_price_data(df: pd.DataFrame) -> bool:
    """
    Validate OHLCV price data.
    
    Args:
        df: DataFrame with price data
        
    Returns:
        True if data is valid, False otherwise
    """
    if df is None or df.empty:
        return False
        
    # Check required columns
    required_columns = ['open', 'high', 'low', 'close', 'volume']
    missing_columns = [col for col in required_columns if col not in df.columns]
    
    if missing_columns:
        logging.getLogger(__name__).error(f"Missing required columns: {missing_columns}")
        return False
        
    # Check for null values in critical columns
    critical_columns = ['open', 'high', 'low', 'close']
    null_counts = df[critical_columns].isnull().sum()
    
    if null_counts.any():
        logging.getLogger(__name__).warning(f"Null values found: {null_counts.to_dict()}")
        
    # Check data types
    numeric_columns = ['open', 'high', 'low', 'close', 'volume']
    for col in numeric_columns:
        if not pd.api.types.is_numeric_dtype(df[col]):
            logging.getLogger(__name__).error(f"Column {col} is not numeric")
            return False
            
    # Check for negative prices
    price_columns = ['open', 'high', 'low', 'close']
    for col in price_columns:
        if (df[col] <= 0).any():
            logging.getLogger(__name__).error(f"Non-positive values found in {col}")
            return False
            
    # Check for negative volume
    if (df['volume'] < 0).any():
        logging.getLogger(__name__).error("Negative volume values found")
        return False
        
    # Check OHLC relationships
    invalid_ohlc = (
        (df['high'] < df['low']) |
        (df['high'] < df['open']) |
        (df['high'] < df['close']) |
        (df['low'] > df['open']) |
        (df['low'] > df['close'])
    )
    
    if invalid_ohlc.any():
        logging.getLogger(__name__).error("Invalid OHLC relationships found")
        return False
        
    # Check for extreme price movements (more than 50% in one period)
    if len(df) > 1:
        price_changes = df['close'].pct_change().abs()
        extreme_changes = price_changes > 0.5
        
        if extreme_changes.any():
            logging.getLogger(__name__).warning(f"Extreme price changes detected: {extreme_changes.sum()} periods")
            
    return True

def validate_symbol(symbol: str) -> bool:
    """
    Validate stock symbol format.
    
    Args:
        symbol: Stock symbol to validate
        
    Returns:
        True if valid, False otherwise
    """
    if not symbol or not isinstance(symbol, str):
        return False
        
    symbol = symbol.strip().upper()
    
    # Basic validation: 1-10 alphabetic characters
    if not symbol.isalpha() or len(symbol) < 1 or len(symbol) > 10:
        return False
        
    return True

def calculate_data_quality_score(df: pd.DataFrame) -> float:
    """
    Calculate data quality score for a DataFrame.
    
    Args:
        df: DataFrame to evaluate
        
    Returns:
        Quality score between 0 and 1
    """
    if df is None or df.empty:
        return 0.0
        
    score = 1.0
    
    # Penalize missing data
    total_cells = len(df) * len(df.columns)
    missing_cells = df.isnull().sum().sum()
    missing_ratio = missing_cells / total_cells
    score -= missing_ratio * 0.5
    
    # Penalize duplicate timestamps
    if hasattr(df.index, 'duplicated'):
        duplicate_ratio = df.index.duplicated().sum() / len(df)
        score -= duplicate_ratio * 0.3
        
    # Check for outliers in price data
    if 'close' in df.columns:
        # Calculate z-scores for close prices
        close_prices = df['close'].dropna()
        if len(close_prices) > 1:
            z_scores = abs((close_prices - close_prices.mean()) / close_prices.std())
            outlier_ratio = (z_scores > 3).sum() / len(close_prices)
            score -= outlier_ratio * 0.2
            
    # Ensure score is between 0 and 1
    return max(0.0, min(1.0, score))

def format_bytes(bytes_value: int) -> str:
    """
    Format bytes as human-readable string.
    
    Args:
        bytes_value: Number of bytes
        
    Returns:
        Formatted string (e.g., "1.5 MB")
    """
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if bytes_value < 1024.0:
            return f"{bytes_value:.1f} {unit}"
        bytes_value /= 1024.0
    return f"{bytes_value:.1f} PB"

def format_duration(seconds: float) -> str:
    """
    Format duration in seconds as human-readable string.
    
    Args:
        seconds: Duration in seconds
        
    Returns:
        Formatted string (e.g., "2m 30s")
    """
    if seconds < 60:
        return f"{seconds:.1f}s"
    elif seconds < 3600:
        minutes = int(seconds // 60)
        remaining_seconds = seconds % 60
        return f"{minutes}m {remaining_seconds:.0f}s"
    else:
        hours = int(seconds // 3600)
        remaining_minutes = int((seconds % 3600) // 60)
        return f"{hours}h {remaining_minutes}m"

def create_request_id() -> str:
    """
    Create a unique request ID.
    
    Returns:
        Unique request ID string
    """
    import uuid
    return str(uuid.uuid4())

def safe_float(value: Any, default: float = 0.0) -> float:
    """
    Safely convert value to float.
    
    Args:
        value: Value to convert
        default: Default value if conversion fails
        
    Returns:
        Float value or default
    """
    try:
        return float(value)
    except (ValueError, TypeError):
        return default

def safe_int(value: Any, default: int = 0) -> int:
    """
    Safely convert value to integer.
    
    Args:
        value: Value to convert
        default: Default value if conversion fails
        
    Returns:
        Integer value or default
    """
    try:
        return int(value)
    except (ValueError, TypeError):
        return default

def get_trading_days_between(start_date: datetime, end_date: datetime) -> int:
    """
    Calculate number of trading days between two dates.
    
    Args:
        start_date: Start date
        end_date: End date
        
    Returns:
        Number of trading days (approximate)
    """
    total_days = (end_date - start_date).days
    
    # Rough approximation: 5/7 of days are trading days
    # This doesn't account for holidays but gives a reasonable estimate
    trading_days = int(total_days * 5 / 7)
    
    return max(0, trading_days)

def chunk_list(lst: list, chunk_size: int) -> list:
    """
    Split list into chunks of specified size.
    
    Args:
        lst: List to chunk
        chunk_size: Size of each chunk
        
    Returns:
        List of chunks
    """
    return [lst[i:i + chunk_size] for i in range(0, len(lst), chunk_size)]

def retry_on_exception(max_retries: int = 3, delay: float = 1.0):
    """
    Decorator for retrying functions on exception.
    
    Args:
        max_retries: Maximum number of retries
        delay: Delay between retries in seconds
        
    Returns:
        Decorator function
    """
    def decorator(func):
        def wrapper(*args, **kwargs):
            import time
            
            last_exception = None
            
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    if attempt < max_retries:
                        logging.getLogger(__name__).warning(
                            f"Attempt {attempt + 1} failed: {e}. Retrying in {delay}s..."
                        )
                        time.sleep(delay)
                    else:
                        logging.getLogger(__name__).error(
                            f"All {max_retries + 1} attempts failed. Last error: {e}"
                        )
                        
            raise last_exception
            
        return wrapper
    return decorator

