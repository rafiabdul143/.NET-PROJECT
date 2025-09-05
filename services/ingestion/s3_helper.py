"""
S3 Helper for Stock Prediction System

This module provides utilities for interacting with S3 (or S3-compatible storage like MinIO).
It handles uploading, downloading, and managing stock market data files.
"""

import asyncio
import io
import logging
from datetime import datetime
from typing import Optional, Dict, Any, List
import os

import boto3
from botocore.exceptions import ClientError, NoCredentialsError
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

logger = logging.getLogger(__name__)

class S3Helper:
    """Helper class for S3 operations."""
    
    def __init__(
        self, 
        bucket: str,
        endpoint_url: Optional[str] = None,
        access_key: Optional[str] = None,
        secret_key: Optional[str] = None,
        region: str = 'us-east-1'
    ):
        """
        Initialize S3 helper.
        
        Args:
            bucket: S3 bucket name
            endpoint_url: S3 endpoint URL (for MinIO or other S3-compatible services)
            access_key: AWS access key ID
            secret_key: AWS secret access key
            region: AWS region
        """
        self.bucket = bucket
        self.endpoint_url = endpoint_url
        self.region = region
        
        # Configure boto3 client
        session = boto3.Session(
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region
        )
        
        # Create S3 client
        client_config = {}
        if endpoint_url:
            client_config['endpoint_url'] = endpoint_url
            
        self.s3_client = session.client('s3', **client_config)
        
        logger.info(f"Initialized S3 helper for bucket: {bucket}")
        
    async def test_connection(self) -> bool:
        """
        Test S3 connection.
        
        Returns:
            True if connection is successful, False otherwise
        """
        try:
            # Try to list objects in the bucket
            response = self.s3_client.list_objects_v2(
                Bucket=self.bucket,
                MaxKeys=1
            )
            logger.info("S3 connection test successful")
            return True
        except Exception as e:
            logger.error(f"S3 connection test failed: {e}")
            return False
            
    async def upload_dataframe(
        self, 
        df: pd.DataFrame, 
        key: str,
        compression: str = 'snappy',
        metadata: Optional[Dict[str, str]] = None
    ) -> bool:
        """
        Upload DataFrame as Parquet to S3.
        
        Args:
            df: DataFrame to upload
            key: S3 key (path)
            compression: Compression algorithm
            metadata: Optional metadata to attach
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Convert DataFrame to Parquet bytes
            buffer = io.BytesIO()
            
            # Create PyArrow table
            table = pa.Table.from_pandas(df)
            
            # Write to buffer
            pq.write_table(
                table, 
                buffer, 
                compression=compression,
                use_dictionary=True,
                row_group_size=10000
            )
            
            # Get bytes
            parquet_bytes = buffer.getvalue()
            buffer.close()
            
            # Prepare metadata
            s3_metadata = {
                'content-type': 'application/octet-stream',
                'compression': compression,
                'rows': str(len(df)),
                'columns': str(len(df.columns)),
                'upload-timestamp': datetime.utcnow().isoformat()
            }
            
            if metadata:
                s3_metadata.update(metadata)
                
            # Upload to S3
            self.s3_client.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=parquet_bytes,
                Metadata=s3_metadata
            )
            
            logger.info(f"Uploaded DataFrame to S3: s3://{self.bucket}/{key} ({len(parquet_bytes)} bytes)")
            return True
            
        except Exception as e:
            logger.error(f"Error uploading DataFrame to S3: {e}")
            return False
            
    async def download_dataframe(self, key: str) -> Optional[pd.DataFrame]:
        """
        Download Parquet file from S3 as DataFrame.
        
        Args:
            key: S3 key (path)
            
        Returns:
            DataFrame or None if error
        """
        try:
            # Download from S3
            response = self.s3_client.get_object(
                Bucket=self.bucket,
                Key=key
            )
            
            # Read Parquet data
            parquet_bytes = response['Body'].read()
            buffer = io.BytesIO(parquet_bytes)
            
            # Convert to DataFrame
            df = pd.read_parquet(buffer)
            buffer.close()
            
            logger.info(f"Downloaded DataFrame from S3: s3://{self.bucket}/{key} ({len(df)} rows)")
            return df
            
        except ClientError as e:
            if e.response['Error']['Code'] == 'NoSuchKey':
                logger.warning(f"S3 key not found: {key}")
            else:
                logger.error(f"Error downloading from S3: {e}")
            return None
        except Exception as e:
            logger.error(f"Error downloading DataFrame from S3: {e}")
            return None
            
    async def upload_json(
        self, 
        data: Dict[str, Any], 
        key: str,
        metadata: Optional[Dict[str, str]] = None
    ) -> bool:
        """
        Upload JSON data to S3.
        
        Args:
            data: Dictionary to upload as JSON
            key: S3 key (path)
            metadata: Optional metadata
            
        Returns:
            True if successful, False otherwise
        """
        try:
            import json
            
            json_bytes = json.dumps(data, indent=2, default=str).encode('utf-8')
            
            # Prepare metadata
            s3_metadata = {
                'content-type': 'application/json',
                'upload-timestamp': datetime.utcnow().isoformat()
            }
            
            if metadata:
                s3_metadata.update(metadata)
                
            # Upload to S3
            self.s3_client.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=json_bytes,
                Metadata=s3_metadata,
                ContentType='application/json'
            )
            
            logger.info(f"Uploaded JSON to S3: s3://{self.bucket}/{key}")
            return True
            
        except Exception as e:
            logger.error(f"Error uploading JSON to S3: {e}")
            return False
            
    async def download_json(self, key: str) -> Optional[Dict[str, Any]]:
        """
        Download JSON file from S3.
        
        Args:
            key: S3 key (path)
            
        Returns:
            Dictionary or None if error
        """
        try:
            import json
            
            # Download from S3
            response = self.s3_client.get_object(
                Bucket=self.bucket,
                Key=key
            )
            
            # Parse JSON
            json_data = json.loads(response['Body'].read().decode('utf-8'))
            
            logger.info(f"Downloaded JSON from S3: s3://{self.bucket}/{key}")
            return json_data
            
        except ClientError as e:
            if e.response['Error']['Code'] == 'NoSuchKey':
                logger.warning(f"S3 key not found: {key}")
            else:
                logger.error(f"Error downloading from S3: {e}")
            return None
        except Exception as e:
            logger.error(f"Error downloading JSON from S3: {e}")
            return None
            
    async def list_objects(
        self, 
        prefix: str = '',
        max_keys: int = 1000
    ) -> List[Dict[str, Any]]:
        """
        List objects in S3 bucket.
        
        Args:
            prefix: Key prefix to filter by
            max_keys: Maximum number of keys to return
            
        Returns:
            List of object metadata dictionaries
        """
        try:
            response = self.s3_client.list_objects_v2(
                Bucket=self.bucket,
                Prefix=prefix,
                MaxKeys=max_keys
            )
            
            objects = []
            if 'Contents' in response:
                for obj in response['Contents']:
                    objects.append({
                        'key': obj['Key'],
                        'size': obj['Size'],
                        'last_modified': obj['LastModified'],
                        'etag': obj['ETag'].strip('"')
                    })
                    
            logger.info(f"Listed {len(objects)} objects with prefix: {prefix}")
            return objects
            
        except Exception as e:
            logger.error(f"Error listing S3 objects: {e}")
            return []
            
    async def delete_object(self, key: str) -> bool:
        """
        Delete object from S3.
        
        Args:
            key: S3 key (path)
            
        Returns:
            True if successful, False otherwise
        """
        try:
            self.s3_client.delete_object(
                Bucket=self.bucket,
                Key=key
            )
            
            logger.info(f"Deleted object from S3: s3://{self.bucket}/{key}")
            return True
            
        except Exception as e:
            logger.error(f"Error deleting S3 object: {e}")
            return False
            
    async def object_exists(self, key: str) -> bool:
        """
        Check if object exists in S3.
        
        Args:
            key: S3 key (path)
            
        Returns:
            True if object exists, False otherwise
        """
        try:
            self.s3_client.head_object(
                Bucket=self.bucket,
                Key=key
            )
            return True
        except ClientError as e:
            if e.response['Error']['Code'] == '404':
                return False
            else:
                logger.error(f"Error checking S3 object existence: {e}")
                return False
        except Exception as e:
            logger.error(f"Error checking S3 object existence: {e}")
            return False
            
    async def get_object_metadata(self, key: str) -> Optional[Dict[str, Any]]:
        """
        Get object metadata from S3.
        
        Args:
            key: S3 key (path)
            
        Returns:
            Metadata dictionary or None if error
        """
        try:
            response = self.s3_client.head_object(
                Bucket=self.bucket,
                Key=key
            )
            
            return {
                'content_length': response.get('ContentLength'),
                'content_type': response.get('ContentType'),
                'last_modified': response.get('LastModified'),
                'etag': response.get('ETag', '').strip('"'),
                'metadata': response.get('Metadata', {})
            }
            
        except ClientError as e:
            if e.response['Error']['Code'] == '404':
                logger.warning(f"S3 object not found: {key}")
            else:
                logger.error(f"Error getting S3 object metadata: {e}")
            return None
        except Exception as e:
            logger.error(f"Error getting S3 object metadata: {e}")
            return None
            
    def generate_key(
        self, 
        data_type: str,
        symbol: str,
        timeframe: str,
        date: Optional[datetime] = None,
        provider: Optional[str] = None,
        version: Optional[str] = None
    ) -> str:
        """
        Generate S3 key following the partitioning scheme.
        
        Args:
            data_type: Type of data (raw, curated, features, models)
            symbol: Stock symbol
            timeframe: Time frame
            date: Date for partitioning
            provider: Data provider name
            version: Version string
            
        Returns:
            Generated S3 key
        """
        if date is None:
            date = datetime.utcnow()
            
        date_str = date.strftime('%Y-%m-%d')
        
        if data_type == 'raw':
            if not provider:
                raise ValueError("Provider required for raw data keys")
            return f"raw/provider={provider}/symbol={symbol}/timeframe={timeframe}/date={date_str}/data.parquet"
            
        elif data_type == 'curated':
            return f"curated/timeframe={timeframe}/symbol={symbol}/date={date_str}/data.parquet"
            
        elif data_type == 'features':
            if not version:
                version = 'v1'
            return f"features/timeframe={timeframe}/symbol={symbol}/version={version}/date={date_str}/features.parquet"
            
        elif data_type == 'models':
            if not version:
                raise ValueError("Version required for model keys")
            return f"models/{symbol}/version={version}/model.pkl"
            
        else:
            raise ValueError(f"Unknown data type: {data_type}")
            
    async def cleanup_old_data(self, data_type: str, retention_days: int) -> int:
        """
        Clean up old data based on retention policy.
        
        Args:
            data_type: Type of data to clean up
            retention_days: Number of days to retain
            
        Returns:
            Number of objects deleted
        """
        try:
            cutoff_date = datetime.utcnow() - pd.Timedelta(days=retention_days)
            
            # List objects with the data type prefix
            objects = await self.list_objects(prefix=f"{data_type}/")
            
            deleted_count = 0
            for obj in objects:
                if obj['last_modified'].replace(tzinfo=None) < cutoff_date:
                    if await self.delete_object(obj['key']):
                        deleted_count += 1
                        
            logger.info(f"Cleaned up {deleted_count} old {data_type} objects")
            return deleted_count
            
        except Exception as e:
            logger.error(f"Error cleaning up old data: {e}")
            return 0

