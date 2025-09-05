# =============================================================================
# Stock Prediction System - Terraform Variables
# =============================================================================

variable "project_name" {
  description = "Name of the project"
  type        = string
  default     = "stock-prediction-system"
}

variable "environment" {
  description = "Environment name (dev, staging, prod)"
  type        = string
  default     = "dev"
  
  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "Environment must be one of: dev, staging, prod."
  }
}

variable "aws_region" {
  description = "AWS region"
  type        = string
  default     = "us-east-1"
}

# =============================================================================
# Network Configuration
# =============================================================================

variable "vpc_cidr" {
  description = "CIDR block for VPC"
  type        = string
  default     = "10.0.0.0/16"
}

# =============================================================================
# Database Configuration
# =============================================================================

variable "db_instance_class" {
  description = "RDS instance class"
  type        = string
  default     = "db.t3.micro"
  
  validation {
    condition = can(regex("^db\\.", var.db_instance_class))
    error_message = "DB instance class must start with 'db.'."
  }
}

variable "db_allocated_storage" {
  description = "Initial allocated storage for RDS instance (GB)"
  type        = number
  default     = 20
  
  validation {
    condition     = var.db_allocated_storage >= 20 && var.db_allocated_storage <= 65536
    error_message = "DB allocated storage must be between 20 and 65536 GB."
  }
}

variable "db_max_allocated_storage" {
  description = "Maximum allocated storage for RDS instance (GB)"
  type        = number
  default     = 100
  
  validation {
    condition     = var.db_max_allocated_storage >= 20 && var.db_max_allocated_storage <= 65536
    error_message = "DB max allocated storage must be between 20 and 65536 GB."
  }
}

variable "db_name" {
  description = "Name of the database"
  type        = string
  default     = "stockpred"
  
  validation {
    condition     = can(regex("^[a-zA-Z][a-zA-Z0-9_]*$", var.db_name))
    error_message = "Database name must start with a letter and contain only alphanumeric characters and underscores."
  }
}

variable "db_username" {
  description = "Database master username"
  type        = string
  default     = "postgres"
  
  validation {
    condition     = length(var.db_username) >= 1 && length(var.db_username) <= 63
    error_message = "Database username must be between 1 and 63 characters."
  }
}

variable "db_password" {
  description = "Database master password"
  type        = string
  sensitive   = true
  
  validation {
    condition     = length(var.db_password) >= 8
    error_message = "Database password must be at least 8 characters long."
  }
}

# =============================================================================
# Cache Configuration
# =============================================================================

variable "redis_node_type" {
  description = "ElastiCache Redis node type"
  type        = string
  default     = "cache.t3.micro"
  
  validation {
    condition = can(regex("^cache\\.", var.redis_node_type))
    error_message = "Redis node type must start with 'cache.'."
  }
}

# =============================================================================
# Storage Configuration
# =============================================================================

variable "raw_data_retention_days" {
  description = "Number of days to retain raw data in S3"
  type        = number
  default     = 30
  
  validation {
    condition     = var.raw_data_retention_days >= 1 && var.raw_data_retention_days <= 365
    error_message = "Raw data retention must be between 1 and 365 days."
  }
}

variable "curated_data_retention_days" {
  description = "Number of days to retain curated data in S3"
  type        = number
  default     = 365
  
  validation {
    condition     = var.curated_data_retention_days >= 30 && var.curated_data_retention_days <= 2555
    error_message = "Curated data retention must be between 30 and 2555 days."
  }
}

# =============================================================================
# Application Configuration
# =============================================================================

variable "jwt_secret" {
  description = "JWT secret key for authentication"
  type        = string
  sensitive   = true
  
  validation {
    condition     = length(var.jwt_secret) >= 32
    error_message = "JWT secret must be at least 32 characters long."
  }
}

variable "provider_key" {
  description = "API key for data provider (Alpha Vantage, Polygon, etc.)"
  type        = string
  sensitive   = true
  default     = ""
}

variable "api_key" {
  description = "API key for application authentication"
  type        = string
  sensitive   = true
  default     = ""
}

# =============================================================================
# ECS Configuration
# =============================================================================

variable "ecs_cpu" {
  description = "CPU units for ECS tasks"
  type        = number
  default     = 256
  
  validation {
    condition = contains([256, 512, 1024, 2048, 4096], var.ecs_cpu)
    error_message = "ECS CPU must be one of: 256, 512, 1024, 2048, 4096."
  }
}

variable "ecs_memory" {
  description = "Memory (MB) for ECS tasks"
  type        = number
  default     = 512
  
  validation {
    condition = contains([512, 1024, 2048, 3072, 4096, 5120, 6144, 7168, 8192], var.ecs_memory)
    error_message = "ECS memory must be a valid value for the specified CPU."
  }
}

variable "ecs_desired_count" {
  description = "Desired number of ECS tasks"
  type        = number
  default     = 1
  
  validation {
    condition     = var.ecs_desired_count >= 0 && var.ecs_desired_count <= 10
    error_message = "ECS desired count must be between 0 and 10."
  }
}

# =============================================================================
# Monitoring Configuration
# =============================================================================

variable "enable_monitoring" {
  description = "Enable CloudWatch monitoring and alerting"
  type        = bool
  default     = true
}

variable "log_retention_days" {
  description = "CloudWatch log retention in days"
  type        = number
  default     = 30
  
  validation {
    condition = contains([1, 3, 5, 7, 14, 30, 60, 90, 120, 150, 180, 365, 400, 545, 731, 1827, 3653], var.log_retention_days)
    error_message = "Log retention days must be a valid CloudWatch retention period."
  }
}

# =============================================================================
# Security Configuration
# =============================================================================

variable "allowed_cidr_blocks" {
  description = "CIDR blocks allowed to access the application"
  type        = list(string)
  default     = ["0.0.0.0/0"]
  
  validation {
    condition = alltrue([
      for cidr in var.allowed_cidr_blocks : can(cidrhost(cidr, 0))
    ])
    error_message = "All CIDR blocks must be valid."
  }
}

variable "enable_deletion_protection" {
  description = "Enable deletion protection for critical resources"
  type        = bool
  default     = false
}

# =============================================================================
# Feature Flags
# =============================================================================

variable "enable_ssl" {
  description = "Enable SSL/TLS termination at load balancer"
  type        = bool
  default     = false
}

variable "ssl_certificate_arn" {
  description = "ARN of SSL certificate for HTTPS"
  type        = string
  default     = ""
}

variable "enable_waf" {
  description = "Enable AWS WAF for additional security"
  type        = bool
  default     = false
}

variable "enable_backup" {
  description = "Enable automated backups"
  type        = bool
  default     = true
}

# =============================================================================
# Cost Optimization
# =============================================================================

variable "use_spot_instances" {
  description = "Use Spot instances for ECS tasks (cost optimization)"
  type        = bool
  default     = false
}

variable "enable_auto_scaling" {
  description = "Enable auto scaling for ECS services"
  type        = bool
  default     = true
}

variable "min_capacity" {
  description = "Minimum number of ECS tasks for auto scaling"
  type        = number
  default     = 1
  
  validation {
    condition     = var.min_capacity >= 0 && var.min_capacity <= 10
    error_message = "Minimum capacity must be between 0 and 10."
  }
}

variable "max_capacity" {
  description = "Maximum number of ECS tasks for auto scaling"
  type        = number
  default     = 5
  
  validation {
    condition     = var.max_capacity >= 1 && var.max_capacity <= 20
    error_message = "Maximum capacity must be between 1 and 20."
  }
}

# =============================================================================
# Data Configuration
# =============================================================================

variable "symbols" {
  description = "List of stock symbols to track"
  type        = list(string)
  default     = ["AAPL", "GOOGL", "MSFT", "AMZN", "TSLA"]
  
  validation {
    condition = alltrue([
      for symbol in var.symbols : can(regex("^[A-Z]{1,5}$", symbol))
    ])
    error_message = "All symbols must be 1-5 uppercase letters."
  }
}

variable "data_provider" {
  description = "Data provider to use (alphavantage, polygon, finnhub)"
  type        = string
  default     = "alphavantage"
  
  validation {
    condition     = contains(["alphavantage", "polygon", "finnhub"], var.data_provider)
    error_message = "Data provider must be one of: alphavantage, polygon, finnhub."
  }
}

# =============================================================================
# ML Configuration
# =============================================================================

variable "ml_model_type" {
  description = "Type of ML model to use (lstm, gru, transformer)"
  type        = string
  default     = "lstm"
  
  validation {
    condition     = contains(["lstm", "gru", "transformer"], var.ml_model_type)
    error_message = "ML model type must be one of: lstm, gru, transformer."
  }
}

variable "ml_sequence_length" {
  description = "Sequence length for ML model input"
  type        = number
  default     = 60
  
  validation {
    condition     = var.ml_sequence_length >= 10 && var.ml_sequence_length <= 200
    error_message = "ML sequence length must be between 10 and 200."
  }
}

variable "ml_prediction_horizon" {
  description = "Number of days to predict ahead"
  type        = number
  default     = 1
  
  validation {
    condition     = var.ml_prediction_horizon >= 1 && var.ml_prediction_horizon <= 30
    error_message = "ML prediction horizon must be between 1 and 30 days."
  }
}

# =============================================================================
# Tags
# =============================================================================

variable "additional_tags" {
  description = "Additional tags to apply to all resources"
  type        = map(string)
  default     = {}
}

