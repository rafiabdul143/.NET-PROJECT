#!/bin/bash

# =============================================================================
# Stock Prediction System - Bootstrap Script
# =============================================================================
# This script sets up the development environment and initializes the system

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Check prerequisites
check_prerequisites() {
    log_info "Checking prerequisites..."
    
    local missing_deps=()
    
    if ! command_exists docker; then
        missing_deps+=("docker")
    fi
    
    if ! command_exists docker-compose; then
        missing_deps+=("docker-compose")
    fi
    
    if ! command_exists python3; then
        missing_deps+=("python3")
    fi
    
    if ! command_exists node; then
        missing_deps+=("node")
    fi
    
    if [ ${#missing_deps[@]} -ne 0 ]; then
        log_error "Missing dependencies: ${missing_deps[*]}"
        log_error "Please install the missing dependencies and try again."
        exit 1
    fi
    
    log_success "All prerequisites are installed"
}

# Setup environment file
setup_environment() {
    log_info "Setting up environment configuration..."
    
    if [ ! -f .env ]; then
        if [ -f .env.example ]; then
            cp .env.example .env
            log_success "Created .env file from .env.example"
            log_warning "Please edit .env file with your actual configuration values"
        else
            log_error ".env.example file not found"
            exit 1
        fi
    else
        log_info ".env file already exists"
    fi
}

# Create necessary directories
create_directories() {
    log_info "Creating necessary directories..."
    
    local dirs=(
        "logs"
        "data"
        "models"
        "notebooks/output"
        "monitoring/grafana/dashboards"
        "monitoring/grafana/datasources"
        "nginx/ssl"
    )
    
    for dir in "${dirs[@]}"; do
        if [ ! -d "$dir" ]; then
            mkdir -p "$dir"
            log_info "Created directory: $dir"
        fi
    done
    
    log_success "Directory structure created"
}

# Setup Python virtual environment
setup_python_env() {
    log_info "Setting up Python virtual environment..."
    
    if [ ! -d "venv" ]; then
        python3 -m venv venv
        log_success "Created Python virtual environment"
    fi
    
    source venv/bin/activate
    
    # Upgrade pip
    pip install --upgrade pip
    
    # Install common dependencies
    if [ -f "requirements.txt" ]; then
        pip install -r requirements.txt
        log_success "Installed Python dependencies"
    fi
    
    # Install service-specific dependencies
    for service in services/*/; do
        if [ -f "$service/requirements.txt" ]; then
            log_info "Installing dependencies for $(basename "$service")"
            pip install -r "$service/requirements.txt"
        fi
    done
    
    deactivate
}

# Setup Node.js environment
setup_node_env() {
    log_info "Setting up Node.js environment..."
    
    if [ -d "frontend" ] && [ -f "frontend/package.json" ]; then
        cd frontend
        
        if command_exists yarn; then
            yarn install
            log_success "Installed Node.js dependencies with Yarn"
        elif command_exists npm; then
            npm install
            log_success "Installed Node.js dependencies with npm"
        else
            log_error "Neither yarn nor npm found"
            exit 1
        fi
        
        cd ..
    fi
}

# Initialize database
init_database() {
    log_info "Initializing database..."
    
    # Start only PostgreSQL and MinIO for initialization
    docker-compose up -d postgres minio redis
    
    # Wait for services to be ready
    log_info "Waiting for services to be ready..."
    sleep 30
    
    # Run database migrations
    if [ -f "sql/migrations/001_create_tables.sql" ]; then
        log_info "Running database migrations..."
        docker-compose exec -T postgres psql -U postgres -d stockpred -f /docker-entrypoint-initdb.d/001_create_tables.sql
        log_success "Database migrations completed"
    fi
    
    # Create MinIO bucket (handled by minio-setup service)
    log_info "MinIO bucket setup handled by docker-compose"
}

# Build Docker images
build_images() {
    log_info "Building Docker images..."
    
    # Build all services
    docker-compose build
    
    log_success "Docker images built successfully"
}

# Run tests
run_tests() {
    log_info "Running tests..."
    
    # Activate virtual environment
    source venv/bin/activate
    
    # Run Python tests
    if command_exists pytest; then
        pytest tests/ -v --tb=short
        log_success "Python tests passed"
    else
        log_warning "pytest not found, skipping Python tests"
    fi
    
    # Run frontend tests
    if [ -d "frontend" ] && [ -f "frontend/package.json" ]; then
        cd frontend
        if command_exists yarn; then
            yarn test --watchAll=false
        elif command_exists npm; then
            npm test -- --watchAll=false
        fi
        cd ..
        log_success "Frontend tests passed"
    fi
    
    deactivate
}

# Setup monitoring
setup_monitoring() {
    log_info "Setting up monitoring configuration..."
    
    # Create Prometheus config if it doesn't exist
    if [ ! -f "monitoring/prometheus.yml" ]; then
        cat > monitoring/prometheus.yml << EOF
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: 'prometheus'
    static_configs:
      - targets: ['localhost:9090']

  - job_name: 'stock-prediction-api'
    static_configs:
      - targets: ['api:8000']
    metrics_path: '/metrics'

  - job_name: 'stock-prediction-ingestion'
    static_configs:
      - targets: ['ingestion:9100']
    metrics_path: '/metrics'
EOF
        log_success "Created Prometheus configuration"
    fi
    
    # Create Grafana datasource config
    mkdir -p monitoring/grafana/datasources
    if [ ! -f "monitoring/grafana/datasources/prometheus.yml" ]; then
        cat > monitoring/grafana/datasources/prometheus.yml << EOF
apiVersion: 1

datasources:
  - name: Prometheus
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
EOF
        log_success "Created Grafana datasource configuration"
    fi
}

# Setup Nginx configuration
setup_nginx() {
    log_info "Setting up Nginx configuration..."
    
    if [ ! -f "nginx/nginx.conf" ]; then
        cat > nginx/nginx.conf << EOF
events {
    worker_connections 1024;
}

http {
    upstream api {
        server api:8000;
    }
    
    upstream frontend {
        server frontend:3000;
    }
    
    server {
        listen 80;
        server_name localhost;
        
        # API routes
        location /api/ {
            proxy_pass http://api/;
            proxy_set_header Host \$host;
            proxy_set_header X-Real-IP \$remote_addr;
            proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto \$scheme;
        }
        
        location /docs {
            proxy_pass http://api/docs;
            proxy_set_header Host \$host;
            proxy_set_header X-Real-IP \$remote_addr;
            proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto \$scheme;
        }
        
        # Frontend routes
        location / {
            proxy_pass http://frontend/;
            proxy_set_header Host \$host;
            proxy_set_header X-Real-IP \$remote_addr;
            proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto \$scheme;
        }
    }
}
EOF
        log_success "Created Nginx configuration"
    fi
}

# Display next steps
show_next_steps() {
    log_success "Bootstrap completed successfully!"
    echo
    log_info "Next steps:"
    echo "1. Edit .env file with your API keys and configuration"
    echo "2. Start the system: docker-compose up -d"
    echo "3. Access the application:"
    echo "   - Frontend: http://localhost:3000"
    echo "   - API Documentation: http://localhost:8000/docs"
    echo "   - MinIO Console: http://localhost:9001 (admin/password)"
    echo "   - Grafana: http://localhost:3001 (admin/admin)"
    echo
    log_info "To start with monitoring: docker-compose --profile monitoring up -d"
    log_info "To start production setup: docker-compose --profile production up -d"
    echo
    log_info "For development:"
    echo "   - Activate Python env: source venv/bin/activate"
    echo "   - Run tests: pytest tests/"
    echo "   - View logs: docker-compose logs -f [service_name]"
}

# Main execution
main() {
    log_info "Starting Stock Prediction System bootstrap..."
    echo
    
    check_prerequisites
    setup_environment
    create_directories
    setup_python_env
    setup_node_env
    setup_monitoring
    setup_nginx
    build_images
    init_database
    
    # Optionally run tests
    if [ "${RUN_TESTS:-false}" = "true" ]; then
        run_tests
    fi
    
    show_next_steps
}

# Handle command line arguments
case "${1:-}" in
    --help|-h)
        echo "Stock Prediction System Bootstrap Script"
        echo
        echo "Usage: $0 [options]"
        echo
        echo "Options:"
        echo "  --help, -h     Show this help message"
        echo "  --test         Run tests after setup"
        echo "  --no-docker    Skip Docker operations"
        echo
        echo "Environment variables:"
        echo "  RUN_TESTS=true     Run tests during bootstrap"
        echo "  SKIP_DOCKER=true   Skip Docker operations"
        exit 0
        ;;
    --test)
        export RUN_TESTS=true
        main
        ;;
    --no-docker)
        export SKIP_DOCKER=true
        main
        ;;
    "")
        main
        ;;
    *)
        log_error "Unknown option: $1"
        echo "Use --help for usage information"
        exit 1
        ;;
esac

