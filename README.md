# Stock Prediction System - Production MLOps Pipeline

A comprehensive end-to-end stock prediction system built with Python, React, and AWS infrastructure. This system provides real-time data ingestion, ETL processing, LSTM/GRU model training, and a responsive web interface for stock price predictions.

## 🏗️ Architecture Overview

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Data Sources  │    │   Ingestion     │    │      S3         │
│  (Alpha Vantage,│───▶│    Service      │───▶│   Raw Data      │
│   Polygon, etc.)│    │                 │    │                 │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                                        │
                                                        ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   React UI      │    │   FastAPI       │    │   ETL Pipeline  │
│  (Predictions,  │◀───│   Backend       │◀───│  (Cleaning &    │
│   Charts, etc.) │    │                 │    │   Features)     │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                │                        │
                                ▼                        ▼
                       ┌─────────────────┐    ┌─────────────────┐
                       │   PostgreSQL    │    │   ML Training   │
                       │   (Processed    │    │   & Inference   │
                       │     Data)       │    │   (LSTM/GRU)    │
                       └─────────────────┘    └─────────────────┘
```

## 🚀 Quick Start

### Local Development (Docker Compose)

1. **Clone and setup environment:**
```bash
git clone <repo-url>
cd stock-prediction-system
cp .env.example .env
# Edit .env with your API keys
```

2. **Start all services:**
```bash
docker-compose up --build
```

3. **Access the application:**
- Frontend: http://localhost:3000
- API Documentation: http://localhost:8000/docs
- MinIO Console: http://localhost:9001 (admin/password)
- PostgreSQL: localhost:5432

### AWS Deployment

1. **Deploy infrastructure:**
```bash
cd terraform
terraform init
terraform plan
terraform apply
```

2. **Deploy services:**
```bash
./scripts/deploy.sh production
```

## 📁 Project Structure

```
stock-prediction-system/
├── services/
│   ├── ingestion/          # Real-time data ingestion
│   ├── etl/               # Data cleaning & feature engineering
│   ├── ml/                # Model training & inference
│   └── api/               # FastAPI backend
├── frontend/              # React application
├── terraform/             # Infrastructure as code
├── sql/                   # Database migrations
├── tests/                 # Test suites
├── scripts/               # Deployment & utility scripts
├── config/                # Configuration files
├── docs/                  # Documentation
└── docker-compose.yml     # Local development setup
```

## 🔧 Services Overview

### 1. Ingestion Service
- Fetches real-time stock data from multiple providers
- Configurable provider adapters (Alpha Vantage, Polygon, etc.)
- Stores raw data in S3 with partitioning

### 2. ETL Pipeline
- Cleans and validates raw data
- Computes technical indicators
- Handles corporate actions
- Loads processed data into PostgreSQL

### 3. ML Service
- Trains LSTM/GRU models with walk-forward validation
- Provides inference endpoints
- Manages model versioning and artifacts

### 4. API Service
- FastAPI backend with OpenAPI documentation
- Endpoints for prices, features, and predictions
- Authentication and rate limiting

### 5. Frontend
- Responsive React application
- Interactive candlestick charts with Plotly
- Real-time prediction overlays
- Date range and symbol filtering

## 🔐 Environment Variables

Copy `.env.example` to `.env` and configure:

```bash
# Data Provider
PROVIDER=alphavantage
PROVIDER_KEY=your_api_key_here

# AWS Configuration
AWS_ACCESS_KEY_ID=your_access_key
AWS_SECRET_ACCESS_KEY=your_secret_key
AWS_REGION=us-east-1
S3_BUCKET=stock-pred-bucket-dev

# Database
DB_HOST=postgres
DB_PORT=5432
DB_NAME=stockpred
DB_USER=postgres
DB_PASSWORD=postgres

# API Configuration
API_HOST=0.0.0.0
API_PORT=8000
JWT_SECRET=your_jwt_secret_here

# Frontend
REACT_APP_API_URL=http://localhost:8000
```

## 🧪 Testing

```bash
# Run all tests
pytest

# Run specific test suites
pytest tests/unit/
pytest tests/integration/
pytest tests/e2e/

# Run with coverage
pytest --cov=services --cov-report=html
```

## 📊 Data Flow

1. **Ingestion**: Raw OHLCV data → S3 (`raw/provider=*/symbol=*/date=*`)
2. **ETL**: Raw data → Cleaned data → S3 (`curated/timeframe=*/symbol=*`)
3. **Features**: Curated data → Technical indicators → S3 (`features/timeframe=*/symbol=*`)
4. **ML**: Features → Trained models → S3 (`models/rnn/version=*`)
5. **API**: Models + Data → Predictions → JSON responses
6. **UI**: API responses → Interactive charts

## 🔍 Monitoring & Observability

- Data quality checks with alerting
- Model performance monitoring
- API metrics and health checks
- Infrastructure monitoring with CloudWatch

## 📚 Documentation

- [Architecture Details](docs/architecture.md)
- [Deployment Guide](docs/deployment.md)
- [API Documentation](docs/api.md)
- [Troubleshooting](docs/troubleshooting.md)

## 🚨 Disclaimer

This system is for educational purposes only. Not financial advice. Do not redistribute tick-level data if provider terms of service forbid it.

## 📄 License

MIT License - see LICENSE file for details.

---

**Built with ❤️ for production MLOps workflows**

