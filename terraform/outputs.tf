# =============================================================================
# Stock Prediction System - Terraform Outputs
# =============================================================================

# =============================================================================
# Network Outputs
# =============================================================================

output "vpc_id" {
  description = "ID of the VPC"
  value       = aws_vpc.main.id
}

output "vpc_cidr_block" {
  description = "CIDR block of the VPC"
  value       = aws_vpc.main.cidr_block
}

output "public_subnet_ids" {
  description = "IDs of the public subnets"
  value       = aws_subnet.public[*].id
}

output "private_subnet_ids" {
  description = "IDs of the private subnets"
  value       = aws_subnet.private[*].id
}

output "internet_gateway_id" {
  description = "ID of the Internet Gateway"
  value       = aws_internet_gateway.main.id
}

output "nat_gateway_id" {
  description = "ID of the NAT Gateway"
  value       = aws_nat_gateway.main.id
}

# =============================================================================
# Security Group Outputs
# =============================================================================

output "alb_security_group_id" {
  description = "ID of the ALB security group"
  value       = aws_security_group.alb.id
}

output "ecs_security_group_id" {
  description = "ID of the ECS security group"
  value       = aws_security_group.ecs.id
}

output "rds_security_group_id" {
  description = "ID of the RDS security group"
  value       = aws_security_group.rds.id
}

output "redis_security_group_id" {
  description = "ID of the Redis security group"
  value       = aws_security_group.redis.id
}

# =============================================================================
# Storage Outputs
# =============================================================================

output "s3_bucket_name" {
  description = "Name of the S3 bucket for data storage"
  value       = aws_s3_bucket.data.bucket
}

output "s3_bucket_arn" {
  description = "ARN of the S3 bucket for data storage"
  value       = aws_s3_bucket.data.arn
}

output "s3_bucket_domain_name" {
  description = "Domain name of the S3 bucket"
  value       = aws_s3_bucket.data.bucket_domain_name
}

# =============================================================================
# Database Outputs
# =============================================================================

output "rds_endpoint" {
  description = "RDS instance endpoint"
  value       = aws_db_instance.postgres.endpoint
}

output "rds_port" {
  description = "RDS instance port"
  value       = aws_db_instance.postgres.port
}

output "rds_database_name" {
  description = "RDS database name"
  value       = aws_db_instance.postgres.db_name
}

output "rds_username" {
  description = "RDS master username"
  value       = aws_db_instance.postgres.username
  sensitive   = true
}

output "rds_instance_id" {
  description = "RDS instance ID"
  value       = aws_db_instance.postgres.id
}

# =============================================================================
# Cache Outputs
# =============================================================================

output "redis_endpoint" {
  description = "Redis cluster endpoint"
  value       = aws_elasticache_cluster.redis.cache_nodes[0].address
}

output "redis_port" {
  description = "Redis cluster port"
  value       = aws_elasticache_cluster.redis.cache_nodes[0].port
}

output "redis_cluster_id" {
  description = "Redis cluster ID"
  value       = aws_elasticache_cluster.redis.cluster_id
}

# =============================================================================
# ECS Outputs
# =============================================================================

output "ecs_cluster_id" {
  description = "ID of the ECS cluster"
  value       = aws_ecs_cluster.main.id
}

output "ecs_cluster_arn" {
  description = "ARN of the ECS cluster"
  value       = aws_ecs_cluster.main.arn
}

output "ecs_cluster_name" {
  description = "Name of the ECS cluster"
  value       = aws_ecs_cluster.main.name
}

# =============================================================================
# Load Balancer Outputs
# =============================================================================

output "alb_dns_name" {
  description = "DNS name of the load balancer"
  value       = aws_lb.main.dns_name
}

output "alb_zone_id" {
  description = "Zone ID of the load balancer"
  value       = aws_lb.main.zone_id
}

output "alb_arn" {
  description = "ARN of the load balancer"
  value       = aws_lb.main.arn
}

output "api_target_group_arn" {
  description = "ARN of the API target group"
  value       = aws_lb_target_group.api.arn
}

output "frontend_target_group_arn" {
  description = "ARN of the frontend target group"
  value       = aws_lb_target_group.frontend.arn
}

# =============================================================================
# IAM Outputs
# =============================================================================

output "ecs_task_execution_role_arn" {
  description = "ARN of the ECS task execution role"
  value       = aws_iam_role.ecs_task_execution.arn
}

output "ecs_task_role_arn" {
  description = "ARN of the ECS task role"
  value       = aws_iam_role.ecs_task.arn
}

# =============================================================================
# Secrets Manager Outputs
# =============================================================================

output "secrets_manager_secret_arn" {
  description = "ARN of the Secrets Manager secret"
  value       = aws_secretsmanager_secret.app_secrets.arn
}

output "secrets_manager_secret_name" {
  description = "Name of the Secrets Manager secret"
  value       = aws_secretsmanager_secret.app_secrets.name
}

# =============================================================================
# CloudWatch Outputs
# =============================================================================

output "cloudwatch_log_group_name" {
  description = "Name of the CloudWatch log group"
  value       = aws_cloudwatch_log_group.ecs.name
}

output "cloudwatch_log_group_arn" {
  description = "ARN of the CloudWatch log group"
  value       = aws_cloudwatch_log_group.ecs.arn
}

# =============================================================================
# ECR Outputs
# =============================================================================

output "ecr_repository_urls" {
  description = "URLs of the ECR repositories"
  value = {
    ingestion = aws_ecr_repository.ingestion.repository_url
    etl       = aws_ecr_repository.etl.repository_url
    ml        = aws_ecr_repository.ml.repository_url
    api       = aws_ecr_repository.api.repository_url
    frontend  = aws_ecr_repository.frontend.repository_url
  }
}

output "ecr_repository_arns" {
  description = "ARNs of the ECR repositories"
  value = {
    ingestion = aws_ecr_repository.ingestion.arn
    etl       = aws_ecr_repository.etl.arn
    ml        = aws_ecr_repository.ml.arn
    api       = aws_ecr_repository.api.arn
    frontend  = aws_ecr_repository.frontend.arn
  }
}

# =============================================================================
# Application URLs
# =============================================================================

output "application_url" {
  description = "URL to access the application"
  value       = "http://${aws_lb.main.dns_name}"
}

output "api_url" {
  description = "URL to access the API"
  value       = "http://${aws_lb.main.dns_name}/api"
}

output "api_docs_url" {
  description = "URL to access the API documentation"
  value       = "http://${aws_lb.main.dns_name}/docs"
}

# =============================================================================
# Connection Strings
# =============================================================================

output "database_connection_string" {
  description = "Database connection string (without password)"
  value       = "postgresql://${aws_db_instance.postgres.username}@${aws_db_instance.postgres.endpoint}/${aws_db_instance.postgres.db_name}"
  sensitive   = true
}

output "redis_connection_string" {
  description = "Redis connection string"
  value       = "redis://${aws_elasticache_cluster.redis.cache_nodes[0].address}:${aws_elasticache_cluster.redis.cache_nodes[0].port}"
}

# =============================================================================
# Environment Configuration
# =============================================================================

output "environment_variables" {
  description = "Environment variables for application deployment"
  value = {
    AWS_REGION                = var.aws_region
    S3_BUCKET                = aws_s3_bucket.data.bucket
    DB_HOST                  = aws_db_instance.postgres.endpoint
    DB_PORT                  = aws_db_instance.postgres.port
    DB_NAME                  = aws_db_instance.postgres.db_name
    DB_USER                  = aws_db_instance.postgres.username
    REDIS_HOST               = aws_elasticache_cluster.redis.cache_nodes[0].address
    REDIS_PORT               = aws_elasticache_cluster.redis.cache_nodes[0].port
    ECS_CLUSTER_NAME         = aws_ecs_cluster.main.name
    ALB_DNS_NAME             = aws_lb.main.dns_name
    SECRETS_MANAGER_SECRET   = aws_secretsmanager_secret.app_secrets.name
    CLOUDWATCH_LOG_GROUP     = aws_cloudwatch_log_group.ecs.name
  }
  sensitive = true
}

# =============================================================================
# Deployment Information
# =============================================================================

output "deployment_info" {
  description = "Information needed for deployment"
  value = {
    project_name    = var.project_name
    environment     = var.environment
    aws_region      = var.aws_region
    vpc_id          = aws_vpc.main.id
    cluster_name    = aws_ecs_cluster.main.name
    s3_bucket       = aws_s3_bucket.data.bucket
    alb_dns_name    = aws_lb.main.dns_name
    db_endpoint     = aws_db_instance.postgres.endpoint
    redis_endpoint  = aws_elasticache_cluster.redis.cache_nodes[0].address
  }
}

# =============================================================================
# Resource Summary
# =============================================================================

output "resource_summary" {
  description = "Summary of created resources"
  value = {
    vpc = {
      id         = aws_vpc.main.id
      cidr_block = aws_vpc.main.cidr_block
    }
    subnets = {
      public_count  = length(aws_subnet.public)
      private_count = length(aws_subnet.private)
    }
    database = {
      engine         = aws_db_instance.postgres.engine
      instance_class = aws_db_instance.postgres.instance_class
      allocated_storage = aws_db_instance.postgres.allocated_storage
    }
    cache = {
      engine    = aws_elasticache_cluster.redis.engine
      node_type = aws_elasticache_cluster.redis.node_type
    }
    storage = {
      bucket_name = aws_s3_bucket.data.bucket
    }
    compute = {
      cluster_name = aws_ecs_cluster.main.name
    }
    load_balancer = {
      dns_name = aws_lb.main.dns_name
      type     = aws_lb.main.load_balancer_type
    }
  }
}

