#!/usr/bin/env python3
"""
Stock Prediction System - Data Ingestion Service

This service handles real-time data ingestion from various stock data providers.
It fetches OHLCV data, validates it, and stores it in S3 and PostgreSQL.

Features:
- Multiple provider support (Alpha Vantage, Polygon, Finnhub)
- Configurable ingestion intervals
- Data validation and quality checks
- Retry logic with exponential backoff
- Local WAL buffer for reliability
- Batch processing for efficiency
"""

import asyncio
import json
import logging
import os
import signal
import sys
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import uuid

import pandas as pd
import psycopg2
from psycopg2.extras import RealDictCursor
import redis
import yaml
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from providers.base import BaseProvider
from providers.alphavantage import AlphaVantageProvider
from providers.polygon import PolygonProvider
from providers.finnhub import FinnhubProvider
from s3_helper import S3Helper
from utils import setup_logging, load_config, validate_price_data

# Configure logging
logger = setup_logging(__name__)

class DataIngestionService:
    """Main data ingestion service class."""
    
    def __init__(self, config_path: str = "/app/config/config.yaml"):
        """Initialize the ingestion service."""
        self.config = load_config(config_path)
        self.running = False
        self.scheduler = AsyncIOScheduler()
        
        # Initialize components
        self._init_providers()
        self._init_storage()
        self._init_database()
        self._init_cache()
        
        # WAL buffer for reliability
        self.wal_buffer = []
        self.max_buffer_size = self.config.get('ingestion', {}).get('buffer', {}).get('max_size', 10000)
        
        # Metrics
        self.metrics = {
            'records_ingested': 0,
            'errors': 0,
            'last_ingestion': None,
            'provider_calls': 0,
            'buffer_flushes': 0
        }
        
    def _init_providers(self):
        """Initialize data providers."""
        self.providers = {}
        provider_configs = self.config.get('providers', {})
        
        # Alpha Vantage
        if 'alphavantage' in provider_configs:
            self.providers['alphavantage'] = AlphaVantageProvider(
                api_key=os.getenv('PROVIDER_KEY'),
                config=provider_configs['alphavantage']
            )
            
        # Polygon
        if 'polygon' in provider_configs:
            self.providers['polygon'] = PolygonProvider(
                api_key=os.getenv('PROVIDER_KEY'),
                config=provider_configs['polygon']
            )
            
        # Finnhub
        if 'finnhub' in provider_configs:
            self.providers['finnhub'] = FinnhubProvider(
                api_key=os.getenv('PROVIDER_KEY'),
                config=provider_configs['finnhub']
            )
            
        # Set active provider
        self.active_provider_name = os.getenv('PROVIDER', 'alphavantage')
        if self.active_provider_name not in self.providers:
            raise ValueError(f"Provider {self.active_provider_name} not configured")
            
        self.active_provider = self.providers[self.active_provider_name]
        logger.info(f"Initialized provider: {self.active_provider_name}")
        
    def _init_storage(self):
        """Initialize S3 storage."""
        self.s3_helper = S3Helper(
            bucket=os.getenv('S3_BUCKET'),
            endpoint_url=os.getenv('AWS_ENDPOINT_URL'),
            access_key=os.getenv('AWS_ACCESS_KEY_ID'),
            secret_key=os.getenv('AWS_SECRET_ACCESS_KEY')
        )
        logger.info("Initialized S3 storage")
        
    def _init_database(self):
        """Initialize PostgreSQL connection."""
        self.db_config = {
            'host': os.getenv('DB_HOST'),
            'port': int(os.getenv('DB_PORT', 5432)),
            'database': os.getenv('DB_NAME'),
            'user': os.getenv('DB_USER'),
            'password': os.getenv('DB_PASSWORD')
        }
        
        # Test connection
        try:
            conn = psycopg2.connect(**self.db_config)
            conn.close()
            logger.info("Database connection successful")
        except Exception as e:
            logger.error(f"Database connection failed: {e}")
            raise
            
    def _init_cache(self):
        """Initialize Redis cache."""
        redis_url = os.getenv('REDIS_URL', 'redis://redis:6379')
        self.redis_client = redis.from_url(redis_url, decode_responses=True)
        
        # Test connection
        try:
            self.redis_client.ping()
            logger.info("Redis connection successful")
        except Exception as e:
            logger.error(f"Redis connection failed: {e}")
            # Redis is optional, continue without it
            self.redis_client = None
            
    async def fetch_data_for_symbol(self, symbol: str, timeframe: str = '1day') -> Optional[pd.DataFrame]:
        """Fetch data for a single symbol."""
        try:
            logger.info(f"Fetching data for {symbol} ({timeframe})")
            
            # Check cache first
            cache_key = f"last_fetch:{symbol}:{timeframe}"
            if self.redis_client:
                last_fetch = self.redis_client.get(cache_key)
                if last_fetch:
                    last_fetch_time = datetime.fromisoformat(last_fetch)
                    if datetime.utcnow() - last_fetch_time < timedelta(minutes=5):
                        logger.debug(f"Skipping {symbol} - recently fetched")
                        return None
            
            # Fetch from provider
            data = await self.active_provider.get_historical_data(
                symbol=symbol,
                interval=timeframe,
                outputsize='compact'  # Get recent data only
            )
            
            if data is None or data.empty:
                logger.warning(f"No data received for {symbol}")
                return None
                
            # Validate data
            if not validate_price_data(data):
                logger.error(f"Data validation failed for {symbol}")
                return None
                
            # Add metadata
            data['symbol'] = symbol
            data['timeframe'] = timeframe
            data['data_source'] = self.active_provider_name
            data['ingestion_timestamp'] = datetime.utcnow()
            
            # Update cache
            if self.redis_client:
                self.redis_client.setex(
                    cache_key, 
                    300,  # 5 minutes
                    datetime.utcnow().isoformat()
                )
                
            self.metrics['provider_calls'] += 1
            logger.info(f"Successfully fetched {len(data)} records for {symbol}")
            return data
            
        except Exception as e:
            logger.error(f"Error fetching data for {symbol}: {e}")
            self.metrics['errors'] += 1
            return None
            
    async def store_data_s3(self, data: pd.DataFrame, symbol: str, timeframe: str):
        """Store data in S3."""
        try:
            # Generate S3 key with partitioning
            date_str = datetime.utcnow().strftime('%Y-%m-%d')
            s3_key = f"raw/provider={self.active_provider_name}/symbol={symbol}/timeframe={timeframe}/date={date_str}/data.parquet"
            
            # Convert to parquet and upload
            await self.s3_helper.upload_dataframe(data, s3_key)
            logger.info(f"Stored data in S3: {s3_key}")
            
        except Exception as e:
            logger.error(f"Error storing data in S3: {e}")
            raise
            
    async def store_data_db(self, data: pd.DataFrame):
        """Store data in PostgreSQL."""
        try:
            conn = psycopg2.connect(**self.db_config)
            cursor = conn.cursor()
            
            # Prepare data for insertion
            records = []
            for _, row in data.iterrows():
                record = (
                    row['symbol'],
                    row['timeframe'],
                    row.name,  # timestamp (index)
                    float(row['open']),
                    float(row['high']),
                    float(row['low']),
                    float(row['close']),
                    int(row['volume']),
                    float(row.get('adj_close', row['close'])),
                    row['data_source']
                )
                records.append(record)
            
            # Batch insert with conflict resolution
            insert_query = """
                INSERT INTO prices (
                    symbol, timeframe, timestamp, open, high, low, close, 
                    volume, adj_close, data_source
                ) VALUES %s
                ON CONFLICT (symbol, timeframe, timestamp) 
                DO UPDATE SET
                    open = EXCLUDED.open,
                    high = EXCLUDED.high,
                    low = EXCLUDED.low,
                    close = EXCLUDED.close,
                    volume = EXCLUDED.volume,
                    adj_close = EXCLUDED.adj_close,
                    data_source = EXCLUDED.data_source,
                    updated_at = CURRENT_TIMESTAMP
            """
            
            from psycopg2.extras import execute_values
            execute_values(cursor, insert_query, records)
            
            conn.commit()
            cursor.close()
            conn.close()
            
            logger.info(f"Stored {len(records)} records in database")
            self.metrics['records_ingested'] += len(records)
            
        except Exception as e:
            logger.error(f"Error storing data in database: {e}")
            if 'conn' in locals():
                conn.rollback()
                conn.close()
            raise
            
    async def add_to_buffer(self, data: pd.DataFrame, symbol: str, timeframe: str):
        """Add data to WAL buffer."""
        buffer_entry = {
            'id': str(uuid.uuid4()),
            'timestamp': datetime.utcnow().isoformat(),
            'symbol': symbol,
            'timeframe': timeframe,
            'data': data.to_dict('records'),
            'retries': 0
        }
        
        self.wal_buffer.append(buffer_entry)
        
        # Flush buffer if it's getting full
        if len(self.wal_buffer) >= self.max_buffer_size:
            await self.flush_buffer()
            
    async def flush_buffer(self):
        """Flush WAL buffer to storage."""
        if not self.wal_buffer:
            return
            
        logger.info(f"Flushing buffer with {len(self.wal_buffer)} entries")
        
        failed_entries = []
        
        for entry in self.wal_buffer:
            try:
                # Reconstruct DataFrame
                data = pd.DataFrame(entry['data'])
                data.set_index('timestamp', inplace=True)
                
                # Store in S3 and database
                await self.store_data_s3(data, entry['symbol'], entry['timeframe'])
                await self.store_data_db(data)
                
            except Exception as e:
                logger.error(f"Error processing buffer entry {entry['id']}: {e}")
                entry['retries'] += 1
                
                # Retry up to 3 times
                if entry['retries'] < 3:
                    failed_entries.append(entry)
                else:
                    logger.error(f"Dropping buffer entry {entry['id']} after 3 retries")
                    
        # Keep failed entries for retry
        self.wal_buffer = failed_entries
        self.metrics['buffer_flushes'] += 1
        
        logger.info(f"Buffer flush complete. {len(failed_entries)} entries remain")
        
    async def ingest_all_symbols(self):
        """Ingest data for all configured symbols."""
        symbols = self.config.get('data', {}).get('symbols', [])
        timeframes = self.config.get('data', {}).get('timeframes', ['1day'])
        
        logger.info(f"Starting ingestion for {len(symbols)} symbols")
        
        for symbol in symbols:
            for timeframe in timeframes:
                try:
                    # Fetch data
                    data = await self.fetch_data_for_symbol(symbol, timeframe)
                    
                    if data is not None and not data.empty:
                        # Add to buffer for reliable processing
                        await self.add_to_buffer(data, symbol, timeframe)
                        
                    # Rate limiting
                    await asyncio.sleep(1)  # 1 second between requests
                    
                except Exception as e:
                    logger.error(f"Error ingesting {symbol} ({timeframe}): {e}")
                    self.metrics['errors'] += 1
                    
        # Flush buffer after processing all symbols
        await self.flush_buffer()
        
        self.metrics['last_ingestion'] = datetime.utcnow().isoformat()
        logger.info("Ingestion cycle complete")
        
    async def log_system_event(self, level: str, message: str, **kwargs):
        """Log system event to database."""
        try:
            conn = psycopg2.connect(**self.db_config)
            cursor = conn.cursor()
            
            insert_query = """
                INSERT INTO system_logs (
                    service, level, message, metadata, request_id
                ) VALUES (%s, %s, %s, %s, %s)
            """
            
            cursor.execute(insert_query, (
                'ingestion',
                level,
                message,
                json.dumps(kwargs),
                str(uuid.uuid4())
            ))
            
            conn.commit()
            cursor.close()
            conn.close()
            
        except Exception as e:
            logger.error(f"Error logging system event: {e}")
            
    async def health_check(self) -> Dict[str, Any]:
        """Perform health check."""
        health = {
            'status': 'healthy',
            'timestamp': datetime.utcnow().isoformat(),
            'service': 'ingestion',
            'metrics': self.metrics.copy()
        }
        
        # Check provider
        try:
            # Simple test call
            test_data = await self.active_provider.get_historical_data('AAPL', '1day', outputsize='compact')
            health['provider_status'] = 'healthy' if test_data is not None else 'degraded'
        except Exception as e:
            health['provider_status'] = 'unhealthy'
            health['provider_error'] = str(e)
            
        # Check database
        try:
            conn = psycopg2.connect(**self.db_config)
            conn.close()
            health['database_status'] = 'healthy'
        except Exception as e:
            health['database_status'] = 'unhealthy'
            health['database_error'] = str(e)
            
        # Check S3
        try:
            await self.s3_helper.test_connection()
            health['s3_status'] = 'healthy'
        except Exception as e:
            health['s3_status'] = 'unhealthy'
            health['s3_error'] = str(e)
            
        # Overall status
        if any(status == 'unhealthy' for key, status in health.items() if key.endswith('_status')):
            health['status'] = 'unhealthy'
        elif any(status == 'degraded' for key, status in health.items() if key.endswith('_status')):
            health['status'] = 'degraded'
            
        return health
        
    async def start(self):
        """Start the ingestion service."""
        logger.info("Starting data ingestion service")
        self.running = True
        
        # Schedule regular ingestion
        interval_seconds = self.config.get('ingestion', {}).get('interval_seconds', 300)
        self.scheduler.add_job(
            self.ingest_all_symbols,
            trigger=IntervalTrigger(seconds=interval_seconds),
            id='ingest_job',
            max_instances=1,
            coalesce=True
        )
        
        # Schedule buffer flush
        self.scheduler.add_job(
            self.flush_buffer,
            trigger=IntervalTrigger(seconds=60),  # Every minute
            id='flush_job',
            max_instances=1,
            coalesce=True
        )
        
        # Start scheduler
        self.scheduler.start()
        
        # Log startup
        await self.log_system_event('INFO', 'Ingestion service started', 
                                   provider=self.active_provider_name,
                                   interval_seconds=interval_seconds)
        
        # Keep running
        try:
            while self.running:
                await asyncio.sleep(1)
        except KeyboardInterrupt:
            logger.info("Received interrupt signal")
        finally:
            await self.stop()
            
    async def stop(self):
        """Stop the ingestion service."""
        logger.info("Stopping data ingestion service")
        self.running = False
        
        # Stop scheduler
        if self.scheduler.running:
            self.scheduler.shutdown(wait=True)
            
        # Flush remaining buffer
        await self.flush_buffer()
        
        # Log shutdown
        await self.log_system_event('INFO', 'Ingestion service stopped')
        
        logger.info("Data ingestion service stopped")

def signal_handler(signum, frame):
    """Handle shutdown signals."""
    logger.info(f"Received signal {signum}")
    # The main loop will handle the actual shutdown
    
async def main():
    """Main entry point."""
    # Set up signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    try:
        # Initialize and start service
        service = DataIngestionService()
        await service.start()
        
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())

