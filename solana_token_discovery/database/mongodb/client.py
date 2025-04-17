"""
MongoDB Client Module

Provides a client for interacting with MongoDB databases.
"""

import time
from typing import Dict, List, Optional, Any, Type, TypeVar, Generic, Union
from datetime import datetime

from pymongo import MongoClient, IndexModel, ASCENDING, DESCENDING, errors
from pymongo.collection import Collection
from pymongo.database import Database
from pydantic import BaseModel

from solana_token_discovery.config.settings import settings
from solana_token_discovery.utils.logger import Logger
from solana_token_discovery.models.schemas import Token, Signal, TokenSnapshot, AuditLog, APIMetrics, PipelineMetrics

logger = Logger("database.mongodb")

# Type variable for generic operations
T = TypeVar('T', bound=BaseModel)

class MongoDBClient:
    """Client for interacting with MongoDB databases"""
    
    def __init__(self, db_name: Optional[str] = None, uri: Optional[str] = None):
        """
        Initialize the MongoDB client.
        
        Args:
            db_name: Database name
            uri: MongoDB URI
        """
        # Use settings if not provided
        self.db_name = db_name or settings.database.mongodb_db_name
        self.uri = uri or settings.database.mongodb_uri
        
        # Connect to MongoDB
        self.client = MongoClient(self.uri)
        self.db = self.client[self.db_name]
        
        # Set up collections
        self.tokens = self.db.tokens
        self.signals = self.db.signals
        self.snapshots = self.db.token_snapshots
        self.audit_logs = self.db.audit_logs
        self.api_metrics = self.db.api_metrics
        self.pipeline_metrics = self.db.pipeline_metrics
        
        # Set up indexes
        self._setup_indexes()
        
        logger.info(f"Initialized MongoDB client", db_name=self.db_name)
    
    def _setup_indexes(self) -> None:
        """Set up indexes for collections"""
        # Tokens collection
        self.tokens.create_indexes([
            IndexModel([("address", ASCENDING)], unique=True),
            IndexModel([("symbol", ASCENDING)]),
            IndexModel([("status", ASCENDING)]),
            IndexModel([("pipeline_stage", ASCENDING)]),
            IndexModel([("discovery_time", DESCENDING)]),
            IndexModel([("updated_at", DESCENDING)]),
            IndexModel([("status", ASCENDING), ("updated_at", DESCENDING)]),
        ])
        
        # Signals collection
        self.signals.create_indexes([
            IndexModel([("token_address", ASCENDING), ("signal_type", ASCENDING), ("timestamp", DESCENDING)]),
            IndexModel([("timestamp", DESCENDING)]),
            IndexModel([("signal_type", ASCENDING), ("timestamp", DESCENDING)]),
        ])
        
        # Snapshots collection
        self.snapshots.create_indexes([
            IndexModel([("token_address", ASCENDING), ("pipeline_stage", ASCENDING), ("timestamp", DESCENDING)]),
            IndexModel([("timestamp", DESCENDING)]),
        ])
        
        # Audit logs collection
        self.audit_logs.create_indexes([
            IndexModel([("timestamp", DESCENDING)]),
            IndexModel([("token_address", ASCENDING), ("timestamp", DESCENDING)]),
            IndexModel([("action", ASCENDING), ("timestamp", DESCENDING)]),
        ])
        
        # API metrics collection
        self.api_metrics.create_indexes([
            IndexModel([("api_name", ASCENDING), ("timestamp", DESCENDING)]),
            IndexModel([("api_name", ASCENDING), ("pipeline", ASCENDING), ("timestamp", DESCENDING)]),
        ])
        
        # Pipeline metrics collection
        self.pipeline_metrics.create_indexes([
            IndexModel([("pipeline_stage", ASCENDING), ("timestamp", DESCENDING)]),
        ])
        
        logger.info(f"Set up MongoDB indexes")
    
    def insert_token(self, token: Token) -> str:
        """
        Insert a token into the database.
        
        Args:
            token: Token to insert
            
        Returns:
            Token ID
        """
        try:
            # Convert to dict
            token_dict = token.dict()
            
            # Insert into database
            result = self.tokens.insert_one(token_dict)
            
            logger.info(f"Inserted token", token_address=token.address)
            
            return str(result.inserted_id)
        except errors.DuplicateKeyError:
            logger.warning(f"Token already exists", token_address=token.address)
            raise ValueError(f"Token with address {token.address} already exists")
        except Exception as e:
            logger.error(f"Error inserting token", token_address=token.address, error=str(e))
            raise
    
    def update_token(self, token_address: str, update_data: Dict[str, Any]) -> None:
        """
        Update a token in the database.
        
        Args:
            token_address: Token address
            update_data: Data to update
        """
        try:
            # Add updated timestamp
            update_data["updated_at"] = datetime.utcnow()
            
            # Update in database
            result = self.tokens.update_one(
                {"address": token_address},
                {"$set": update_data}
            )
            
            if result.matched_count == 0:
                logger.warning(f"Token not found", token_address=token_address)
                raise ValueError(f"Token with address {token_address} not found")
            
            logger.info(f"Updated token", token_address=token_address)
        except Exception as e:
            logger.error(f"Error updating token", token_address=token_address, error=str(e))
            raise
    
    def get_token(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get a token from the database.
        
        Args:
            token_address: Token address
            
        Returns:
            Token data or None if not found
        """
        try:
            # Get from database
            token = self.tokens.find_one({"address": token_address})
            
            if not token:
                logger.debug(f"Token not found", token_address=token_address)
                return None
            
            # Convert ObjectId to string
            token["_id"] = str(token["_id"])
            
            return token
        except Exception as e:
            logger.error(f"Error getting token", token_address=token_address, error=str(e))
            raise
    
    def get_tokens_by_status(self, status: str, limit: int = 100, 
                           skip: int = 0, sort_by: str = "updated_at", 
                           sort_order: int = DESCENDING) -> List[Dict[str, Any]]:
        """
        Get tokens by status.
        
        Args:
            status: Token status (discovered, confirmed, rejected, etc.)
            limit: Maximum number of tokens to return
            skip: Number of tokens to skip (for pagination)
            sort_by: Field to sort by
            sort_order: Sort order (ASCENDING or DESCENDING)
            
        Returns:
            List of tokens
        """
        try:
            # Query database
            cursor = self.tokens.find(
                {"status": status}
            ).sort(sort_by, sort_order).skip(skip).limit(limit)
            
            # Convert to list and fix ObjectId
            tokens = []
            for token in cursor:
                token["_id"] = str(token["_id"])
                tokens.append(token)
            
            return tokens
        except Exception as e:
            logger.error(f"Error getting tokens by status", status=status, error=str(e))
            raise
    
    def get_tokens_by_pipeline_stage(self, stage: str, limit: int = 100, 
                                   skip: int = 0, sort_by: str = "updated_at", 
                                   sort_order: int = DESCENDING) -> List[Dict[str, Any]]:
        """
        Get tokens by pipeline stage.
        
        Args:
            stage: Pipeline stage (discovery, initial_filtering, etc.)
            limit: Maximum number of tokens to return
            skip: Number of tokens to skip (for pagination)
            sort_by: Field to sort by
            sort_order: Sort order (ASCENDING or DESCENDING)
            
        Returns:
            List of tokens
        """
        try:
            # Query database
            cursor = self.tokens.find(
                {"pipeline_stage": stage}
            ).sort(sort_by, sort_order).skip(skip).limit(limit)
            
            # Convert to list and fix ObjectId
            tokens = []
            for token in cursor:
                token["_id"] = str(token["_id"])
                tokens.append(token)
            
            return tokens
        except Exception as e:
            logger.error(f"Error getting tokens by pipeline stage", stage=stage, error=str(e))
            raise
    
    def update_token_status(self, token_address: str, status: str, 
                          reason: Optional[str] = None) -> None:
        """
        Update a token's status.
        
        Args:
            token_address: Token address
            status: New status
            reason: Reason for status change (for rejection)
        """
        try:
            # Prepare update data
            update_data = {
                "status": status,
                "status_updated": datetime.utcnow(),
                "updated_at": datetime.utcnow()
            }
            
            # Add rejection reason if provided
            if reason and status == "rejected":
                update_data["rejection_reason"] = reason
            
            # Update in database
            result = self.tokens.update_one(
                {"address": token_address},
                {"$set": update_data}
            )
            
            if result.matched_count == 0:
                logger.warning(f"Token not found", token_address=token_address)
                raise ValueError(f"Token with address {token_address} not found")
            
            logger.info(f"Updated token status", token_address=token_address, status=status)
        except Exception as e:
            logger.error(f"Error updating token status", token_address=token_address, error=str(e))
            raise
    
    def update_token_pipeline_stage(self, token_address: str, stage: str) -> None:
        """
        Update a token's pipeline stage.
        
        Args:
            token_address: Token address
            stage: New pipeline stage
        """
        try:
            # Update in database
            result = self.tokens.update_one(
                {"address": token_address},
                {
                    "$set": {
                        "pipeline_stage": stage,
                        "updated_at": datetime.utcnow()
                    }
                }
            )
            
            if result.matched_count == 0:
                logger.warning(f"Token not found", token_address=token_address)
                raise ValueError(f"Token with address {token_address} not found")
            
            logger.info(f"Updated token pipeline stage", token_address=token_address, stage=stage)
        except Exception as e:
            logger.error(f"Error updating token pipeline stage", token_address=token_address, error=str(e))
            raise
    
    def insert_signal(self, signal: Signal) -> str:
        """
        Insert a signal into the database.
        
        Args:
            signal: Signal to insert
            
        Returns:
            Signal ID
        """
        try:
            # Convert to dict
            signal_dict = signal.dict()
            
            # Insert into database
            result = self.signals.insert_one(signal_dict)
            
            logger.info(f"Inserted signal", 
                      token_address=signal.token_address, 
                      signal_type=signal.signal_type)
            
            return str(result.inserted_id)
        except Exception as e:
            logger.error(f"Error inserting signal", 
                        token_address=signal.token_address, 
                        signal_type=signal.signal_type, 
                        error=str(e))
            raise
    
    def get_signals_for_token(self, token_address: str, limit: int = 100) -> List[Dict[str, Any]]:
        """
        Get signals for a token.
        
        Args:
            token_address: Token address
            limit: Maximum number of signals to return
            
        Returns:
            List of signals
        """
        try:
            # Query database
            cursor = self.signals.find(
                {"token_address": token_address}
            ).sort("timestamp", DESCENDING).limit(limit)
            
            # Convert to list and fix ObjectId
            signals = []
            for signal in cursor:
                signal["_id"] = str(signal["_id"])
                signals.append(signal)
            
            return signals
        except Exception as e:
            logger.error(f"Error getting signals for token", token_address=token_address, error=str(e))
            raise
    
    def get_latest_signal(self, token_address: str, signal_type: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Get the latest signal for a token.
        
        Args:
            token_address: Token address
            signal_type: Signal type filter (optional)
            
        Returns:
            Latest signal or None if not found
        """
        try:
            # Prepare query
            query = {"token_address": token_address}
            if signal_type:
                query["signal_type"] = signal_type
            
            # Query database
            signal = self.signals.find_one(
                query,
                sort=[("timestamp", DESCENDING)]
            )
            
            if not signal:
                return None
            
            # Fix ObjectId
            signal["_id"] = str(signal["_id"])
            
            return signal
        except Exception as e:
            logger.error(f"Error getting latest signal for token", 
                        token_address=token_address, 
                        signal_type=signal_type, 
                        error=str(e))
            raise
    
    def insert_token_snapshot(self, snapshot: TokenSnapshot) -> str:
        """
        Insert a token snapshot into the database.
        
        Args:
            snapshot: Snapshot to insert
            
        Returns:
            Snapshot ID
        """
        try:
            # Convert to dict
            snapshot_dict = snapshot.dict()
            
            # Insert into database
            result = self.snapshots.insert_one(snapshot_dict)
            
            logger.info(f"Inserted token snapshot", 
                      token_address=snapshot.token_address, 
                      pipeline_stage=snapshot.pipeline_stage)
            
            return str(result.inserted_id)
        except Exception as e:
            logger.error(f"Error inserting token snapshot", 
                        token_address=snapshot.token_address, 
                        pipeline_stage=snapshot.pipeline_stage, 
                        error=str(e))
            raise
    
    def get_token_snapshots(self, token_address: str, pipeline_stage: Optional[str] = None, 
                          limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get snapshots for a token.
        
        Args:
            token_address: Token address
            pipeline_stage: Pipeline stage filter (optional)
            limit: Maximum number of snapshots to return
            
        Returns:
            List of snapshots
        """
        try:
            # Prepare query
            query = {"token_address": token_address}
            if pipeline_stage:
                query["pipeline_stage"] = pipeline_stage
            
            # Query database
            cursor = self.snapshots.find(
                query
            ).sort("timestamp", DESCENDING).limit(limit)
            
            # Convert to list and fix ObjectId
            snapshots = []
            for snapshot in cursor:
                snapshot["_id"] = str(snapshot["_id"])
                snapshots.append(snapshot)
            
            return snapshots
        except Exception as e:
            logger.error(f"Error getting snapshots for token", 
                        token_address=token_address, 
                        pipeline_stage=pipeline_stage, 
                        error=str(e))
            raise
    
    def insert_audit_log(self, audit_log: AuditLog) -> str:
        """
        Insert an audit log into the database.
        
        Args:
            audit_log: Audit log to insert
            
        Returns:
            Audit log ID
        """
        try:
            # Convert to dict
            audit_log_dict = audit_log.dict()
            
            # Insert into database
            result = self.audit_logs.insert_one(audit_log_dict)
            
            logger.debug(f"Inserted audit log", 
                      token_address=audit_log.token_address, 
                      action=audit_log.action)
            
            return str(result.inserted_id)
        except Exception as e:
            logger.error(f"Error inserting audit log", 
                        token_address=audit_log.token_address, 
                        action=audit_log.action, 
                        error=str(e))
            raise
    
    def get_audit_logs(self, token_address: Optional[str] = None, 
                      action: Optional[str] = None, 
                      limit: int = 100, skip: int = 0) -> List[Dict[str, Any]]:
        """
        Get audit logs.
        
        Args:
            token_address: Token address filter (optional)
            action: Action filter (optional)
            limit: Maximum number of logs to return
            skip: Number of logs to skip (for pagination)
            
        Returns:
            List of audit logs
        """
        try:
            # Prepare query
            query = {}
            if token_address:
                query["token_address"] = token_address
            if action:
                query["action"] = action
            
            # Query database
            cursor = self.audit_logs.find(
                query
            ).sort("timestamp", DESCENDING).skip(skip).limit(limit)
            
            # Convert to list and fix ObjectId
            logs = []
            for log in cursor:
                log["_id"] = str(log["_id"])
                logs.append(log)
            
            return logs
        except Exception as e:
            logger.error(f"Error getting audit logs", 
                        token_address=token_address, 
                        action=action, 
                        error=str(e))
            raise
    
    def insert_api_metrics(self, metrics: APIMetrics) -> str:
        """
        Insert API metrics into the database.
        
        Args:
            metrics: API metrics to insert
            
        Returns:
            Metrics ID
        """
        try:
            # Convert to dict
            metrics_dict = metrics.dict()
            
            # Insert into database
            result = self.api_metrics.insert_one(metrics_dict)
            
            logger.debug(f"Inserted API metrics", 
                      api_name=metrics.api_name, 
                      pipeline=metrics.pipeline)
            
            return str(result.inserted_id)
        except Exception as e:
            logger.error(f"Error inserting API metrics", 
                        api_name=metrics.api_name, 
                        pipeline=metrics.pipeline, 
                        error=str(e))
            raise
    
    def get_api_metrics(self, api_name: Optional[str] = None, 
                      pipeline: Optional[str] = None, 
                      start_time: Optional[datetime] = None,
                      end_time: Optional[datetime] = None,
                      limit: int = 100) -> List[Dict[str, Any]]:
        """
        Get API metrics.
        
        Args:
            api_name: API name filter (optional)
            pipeline: Pipeline filter (optional)
            start_time: Start time filter (optional)
            end_time: End time filter (optional)
            limit: Maximum number of metrics to return
            
        Returns:
            List of API metrics
        """
        try:
            # Prepare query
            query = {}
            if api_name:
                query["api_name"] = api_name
            if pipeline:
                query["pipeline"] = pipeline
            
            # Add time range if provided
            if start_time or end_time:
                query["timestamp"] = {}
                if start_time:
                    query["timestamp"]["$gte"] = start_time
                if end_time:
                    query["timestamp"]["$lte"] = end_time
            
            # Query database
            cursor = self.api_metrics.find(
                query
            ).sort("timestamp", DESCENDING).limit(limit)
            
            # Convert to list and fix ObjectId
            metrics = []
            for metric in cursor:
                metric["_id"] = str(metric["_id"])
                metrics.append(metric)
            
            return metrics
        except Exception as e:
            logger.error(f"Error getting API metrics", 
                        api_name=api_name, 
                        pipeline=pipeline, 
                        error=str(e))
            raise
    
    def insert_pipeline_metrics(self, metrics: PipelineMetrics) -> str:
        """
        Insert pipeline metrics into the database.
        
        Args:
            metrics: Pipeline metrics to insert
            
        Returns:
            Metrics ID
        """
        try:
            # Convert to dict
            metrics_dict = metrics.dict()
            
            # Insert into database
            result = self.pipeline_metrics.insert_one(metrics_dict)
            
            logger.debug(f"Inserted pipeline metrics", 
                      pipeline_stage=metrics.pipeline_stage)
            
            return str(result.inserted_id)
        except Exception as e:
            logger.error(f"Error inserting pipeline metrics", 
                        pipeline_stage=metrics.pipeline_stage, 
                        error=str(e))
            raise
    
    def get_pipeline_metrics(self, pipeline_stage: Optional[str] = None, 
                           start_time: Optional[datetime] = None,
                           end_time: Optional[datetime] = None,
                           limit: int = 100) -> List[Dict[str, Any]]:
        """
        Get pipeline metrics.
        
        Args:
            pipeline_stage: Pipeline stage filter (optional)
            start_time: Start time filter (optional)
            end_time: End time filter (optional)
            limit: Maximum number of metrics to return
            
        Returns:
            List of pipeline metrics
        """
        try:
            # Prepare query
            query = {}
            if pipeline_stage:
                query["pipeline_stage"] = pipeline_stage
            
            # Add time range if provided
            if start_time or end_time:
                query["timestamp"] = {}
                if start_time:
                    query["timestamp"]["$gte"] = start_time
                if end_time:
                    query["timestamp"]["$lte"] = end_time
            
            # Query database
            cursor = self.pipeline_metrics.find(
                query
            ).sort("timestamp", DESCENDING).limit(limit)
            
            # Convert to list and fix ObjectId
            metrics = []
            for metric in cursor:
                metric["_id"] = str(metric["_id"])
                metrics.append(metric)
            
            return metrics
        except Exception as e:
            logger.error(f"Error getting pipeline metrics", 
                        pipeline_stage=pipeline_stage, 
                        error=str(e))
            raise

# Create a global MongoDB client
mongodb_client = MongoDBClient()