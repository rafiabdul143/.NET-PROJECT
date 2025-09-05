# Stock Prediction System - Data Ingestion Service

The data ingestion service is responsible for fetching real-time and historical stock market data from various providers, validating the data, and storing it in both S3 and PostgreSQL for further processing.

## Features

- **Multiple Provider Support**: Alpha Vantage, Polygon.io, and Finnhub
- **Configurable Ingestion**: Flexible scheduling and symbol configuration
- **Data Validation**: Comprehensive OHLCV data validation
- **Retry Logic**: Exponential backoff with configurable retry attempts
- **WAL Buffer**: Write-ahead logging for reliability
- **Rate Limiting**: Respects provider rate limits
- **Health Monitoring**: Built-in health checks and metrics
- **S3 Storage**: Partitioned Parquet storage in S3
- **Database Integration**: Real-time data loading into PostgreSQL

## Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Data Provider │    │   Ingestion     │    │   WAL Buffer    │
│  (Alpha Vantage,│───▶│    Service      │───▶│   (Reliability) │
│   Polygon, etc.)│    │                 │    │                 │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                │                        │
                                ▼                        ▼
                       ┌─────────────────┐    ┌─────────────────┐
                       │   PostgreSQL    │    │       S3        │
                       │   (Real-time    │    │   (Partitioned  │
                       │     Access)     │    │    Archives)    │
                       └─────────────────┘    └─────────────────┘
```

## Configuration

### Environment Variables

```bash
# Data Provider
PROVIDER=alphavantage
PROVIDER_KEY=your_api_key_here

# AWS/S3 Configuration
AWS_ACCESS_KEY_ID=your_access_key
AWS_SECRET_ACCESS_KEY=your_secret_key
S3_BUCKET=stock-pred-bucket-dev
AWS_ENDPOINT_URL=http://minio:9000  # For local MinIO

# Database
DB_HOST=postgres
DB_PORT=5432
DB_NAME=stockpred
DB_USER=postgres
DB_PASSWORD=postgres

# Redis (optional)
REDIS_URL=redis://redis:6379

# Logging
LOG_LEVEL=INFO
LOG_FORMAT=json
```

### Configuration File

The service uses `/app/config/config.yaml` for detailed configuration:

```yaml
providers:
  alphavantage:
    name: "Alpha Vantage"
    base_url: "https://www.alphavantage.co/query"
    rate_limit: 5  # requests per minute
    timeout: 30
    retry_attempts: 3

data:
  symbols:
    - "AAPL"
    - "GOOGL"
    - "MSFT"
  timeframes:
    - "1min"
    - "5min"
    - "1day"

ingestion:
  interval_seconds: 300  # 5 minutes
  batch_size: 100
  buffer:
    max_size: 10000
    flush_interval: 60
```

## Data Providers

### Alpha Vantage

- **Free Tier**: 5 requests per minute, 500 requests per day
- **Supported Intervals**: 1min, 5min, 15min, 30min, 60min, daily, weekly, monthly
- **Features**: Adjusted prices, company overview, symbol search

```python
from providers.alphavantage import AlphaVantageProvider

provider = AlphaVantageProvider(
    api_key="your_key",
    config=config['providers']['alphavantage']
)

data = await provider.get_historical_data('AAPL', '1day')
```

### Polygon.io

- **Free Tier**: 5 requests per minute
- **Supported Intervals**: 1min, 5min, 15min, 30min, 1hour, 1day, 1week, 1month
- **Features**: Real-time quotes, company details, market status

```python
from providers.polygon import PolygonProvider

provider = PolygonProvider(
    api_key="your_key",
    config=config['providers']['polygon']
)

data = await provider.get_historical_data('AAPL', '1day')
```

### Finnhub

- **Free Tier**: 60 requests per minute
- **Supported Intervals**: 1, 5, 15, 30, 60, D, W, M
- **Features**: Company profiles, financial metrics, market news

```python
from providers.finnhub import FinnhubProvider

provider = FinnhubProvider(
    api_key="your_key",
    config=config['providers']['finnhub']
)

data = await provider.get_historical_data('AAPL', '1day')
```

## Data Storage

### S3 Partitioning Scheme

Raw data is stored in S3 with the following partitioning:

```
s3://bucket/raw/provider=alphavantage/symbol=AAPL/timeframe=1day/date=2024-01-15/data.parquet
s3://bucket/raw/provider=polygon/symbol=GOOGL/timeframe=5min/date=2024-01-15/data.parquet
```

### Database Schema

Data is stored in the `prices` table with the following structure:

```sql
CREATE TABLE prices (
    id BIGSERIAL PRIMARY KEY,
    symbol VARCHAR(10) NOT NULL,
    timeframe VARCHAR(10) NOT NULL,
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
    open DECIMAL(12, 4) NOT NULL,
    high DECIMAL(12, 4) NOT NULL,
    low DECIMAL(12, 4) NOT NULL,
    close DECIMAL(12, 4) NOT NULL,
    volume BIGINT NOT NULL DEFAULT 0,
    adj_close DECIMAL(12, 4),
    data_source VARCHAR(50) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT unique_price_record UNIQUE (symbol, timeframe, timestamp)
);
```

## Running the Service

### Local Development

```bash
# Install dependencies
pip install -r requirements.txt

# Set environment variables
export PROVIDER=alphavantage
export PROVIDER_KEY=your_key
export DB_HOST=localhost
# ... other variables

# Run the service
python main.py
```

### Docker

```bash
# Build the image
docker build -t stock-ingestion .

# Run the container
docker run -d \
  --name stock-ingestion \
  -e PROVIDER=alphavantage \
  -e PROVIDER_KEY=your_key \
  -e DB_HOST=postgres \
  stock-ingestion
```

### Docker Compose

```bash
# Start all services
docker-compose up -d

# View logs
docker-compose logs -f ingestion

# Check health
docker-compose exec ingestion python -c "
import asyncio
from main import DataIngestionService
service = DataIngestionService()
health = asyncio.run(service.health_check())
print(health)
"
```

## Monitoring and Health Checks

### Health Check Endpoint

The service provides health check functionality:

```python
health = await service.health_check()
print(health)
# {
#   "status": "healthy",
#   "timestamp": "2024-01-15T10:30:00Z",
#   "service": "ingestion",
#   "provider_status": "healthy",
#   "database_status": "healthy",
#   "s3_status": "healthy",
#   "metrics": {
#     "records_ingested": 1500,
#     "errors": 2,
#     "last_ingestion": "2024-01-15T10:25:00Z"
#   }
# }
```

### Metrics

The service tracks various metrics:

- `records_ingested`: Total number of records processed
- `errors`: Number of errors encountered
- `provider_calls`: Number of API calls made
- `buffer_flushes`: Number of buffer flush operations
- `last_ingestion`: Timestamp of last successful ingestion

### Logging

Structured logging with configurable formats:

```json
{
  "timestamp": "2024-01-15T10:30:00Z",
  "level": "INFO",
  "logger": "ingestion.main",
  "message": "Successfully fetched 100 records for AAPL",
  "symbol": "AAPL",
  "timeframe": "1day",
  "records": 100
}
```

## Data Quality

### Validation Rules

The service performs comprehensive data validation:

1. **Required Fields**: Ensures OHLCV fields are present
2. **Data Types**: Validates numeric types for prices and volume
3. **Value Ranges**: Checks for positive prices and non-negative volume
4. **OHLC Relationships**: Validates high >= low, high >= open/close, etc.
5. **Extreme Movements**: Flags price changes > 50% in one period

### Quality Scoring

Data quality is scored from 0-1 based on:

- Missing data percentage
- Duplicate timestamps
- Outlier detection using z-scores
- OHLC relationship violations

## Error Handling

### Retry Logic

The service implements exponential backoff retry logic:

```python
@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=4, max=10),
    retry=retry_if_exception_type((aiohttp.ClientError, asyncio.TimeoutError))
)
async def _make_request(self, url, params):
    # Request implementation
```

### WAL Buffer

Write-ahead logging ensures data reliability:

1. Data is first written to an in-memory buffer
2. Buffer is periodically flushed to storage
3. Failed operations are retried up to 3 times
4. Persistent failures are logged and dropped

## Testing

### Unit Tests

```bash
# Run all tests
pytest tests/

# Run with coverage
pytest tests/ --cov=services/ingestion --cov-report=html

# Run specific test file
pytest tests/test_providers.py -v
```

### Integration Tests

```bash
# Test with real providers (requires API keys)
pytest tests/integration/ -v

# Test database integration
pytest tests/test_database.py -v
```

### Load Testing

```bash
# Simulate high-frequency ingestion
python tests/load_test.py --symbols 100 --interval 1min --duration 300
```

## Troubleshooting

### Common Issues

1. **Rate Limit Exceeded**
   - Check provider rate limits
   - Increase `interval_seconds` in configuration
   - Use multiple API keys with load balancing

2. **Database Connection Errors**
   - Verify database credentials
   - Check network connectivity
   - Ensure database is running and accessible

3. **S3 Upload Failures**
   - Verify AWS credentials
   - Check bucket permissions
   - Ensure bucket exists

4. **Data Validation Failures**
   - Check provider data quality
   - Review validation rules
   - Enable debug logging for details

### Debug Mode

Enable debug logging for detailed troubleshooting:

```bash
export LOG_LEVEL=DEBUG
python main.py
```

### Performance Tuning

1. **Batch Size**: Adjust `batch_size` based on memory and network
2. **Buffer Size**: Increase `max_buffer_size` for high-throughput scenarios
3. **Parallel Workers**: Use multiple ingestion processes for different symbols
4. **Connection Pooling**: Configure database connection pool settings

## API Reference

### DataIngestionService

Main service class that orchestrates data ingestion.

#### Methods

- `fetch_data_for_symbol(symbol, timeframe)`: Fetch data for a single symbol
- `store_data_s3(data, symbol, timeframe)`: Store data in S3
- `store_data_db(data)`: Store data in PostgreSQL
- `ingest_all_symbols()`: Ingest data for all configured symbols
- `health_check()`: Perform health check
- `start()`: Start the ingestion service
- `stop()`: Stop the ingestion service

### BaseProvider

Abstract base class for all data providers.

#### Methods

- `get_historical_data(symbol, interval, start_date, end_date)`: Get historical data
- `get_real_time_data(symbol)`: Get real-time quote
- `get_multiple_symbols(symbols, interval)`: Get data for multiple symbols
- `test_connection()`: Test provider connection

### S3Helper

Utility class for S3 operations.

#### Methods

- `upload_dataframe(df, key)`: Upload DataFrame as Parquet
- `download_dataframe(key)`: Download Parquet as DataFrame
- `list_objects(prefix)`: List objects with prefix
- `generate_key(data_type, symbol, timeframe, date)`: Generate S3 key

## Contributing

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Ensure all tests pass
5. Submit a pull request

## License

This project is licensed under the MIT License.

