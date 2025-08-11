"""
Audit data model for tracking all system activities and decisions.
"""

from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field
from enum import Enum


class AuditType(str, Enum):
    """Audit type enumeration."""
    LOG_INGESTION = "log_ingestion"
    RULE_MATCH = "rule_match"
    ACTION_EXECUTION = "action_execution"
    ACTION_APPROVAL = "action_approval"
    ACTION_REJECTION = "action_rejection"
    RULE_CREATION = "rule_creation"
    RULE_MODIFICATION = "rule_modification"
    RULE_DELETION = "rule_deletion"
    MEMORY_ACCESS = "memory_access"
    MEMORY_CREATION = "memory_creation"
    AI_ANALYSIS = "ai_analysis"
    SYSTEM_CONFIGURATION = "system_configuration"
    USER_ACTION = "user_action"
    ERROR = "error"
    SECURITY = "security"


class AuditLevel(str, Enum):
    """Audit level enumeration."""
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class AuditEntry(BaseModel):
    """Represents an audit entry for tracking system activities."""
    
    # Core fields
    id: str = Field(..., description="Unique audit entry identifier")
    audit_type: AuditType = Field(..., description="Type of audit event")
    level: AuditLevel = Field(default=AuditLevel.INFO, description="Audit level")
    
    # Event details
    event: str = Field(..., description="Event description")
    description: Optional[str] = None
    details: Dict[str, Any] = Field(default_factory=dict, description="Additional event details")
    
    # Source and context
    source_id: Optional[str] = None  # ID of the source object
    source_type: Optional[str] = None
    user_id: Optional[str] = None  # User who triggered the event
    session_id: Optional[str] = None
    
    # Related objects
    related_ids: List[str] = Field(default_factory=list, description="IDs of related objects")
    context: Dict[str, Any] = Field(default_factory=dict, description="Additional context")
    
    # Timestamps
    timestamp: datetime = Field(default_factory=datetime.now, description="When the event occurred")
    created_at: datetime = Field(default_factory=datetime.now)
    
    # Performance and metrics
    duration_ms: Optional[float] = None  # Duration of the operation in milliseconds
    resource_usage: Dict[str, Any] = Field(default_factory=dict, description="Resource usage metrics")
    
    # Security and compliance
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    request_id: Optional[str] = None
    
    # Retention and archival
    retention_days: int = Field(default=90, description="Retention period in days")
    archived: bool = Field(default=False, description="Whether this entry has been archived")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
        
    def add_detail(self, key: str, value: Any) -> None:
        """Add a detail to the audit entry."""
        self.details[key] = value
        
    def add_related_id(self, related_id: str) -> None:
        """Add a related object ID."""
        if related_id not in self.related_ids:
            self.related_ids.append(related_id)
            
    def add_context(self, key: str, value: Any) -> None:
        """Add context information."""
        self.context[key] = value
        
    def set_duration(self, duration_ms: float) -> None:
        """Set the duration of the operation."""
        self.duration_ms = duration_ms
        
    def set_resource_usage(self, cpu: Optional[float] = None, memory: Optional[float] = None, 
                          disk: Optional[float] = None, network: Optional[float] = None) -> None:
        """Set resource usage metrics."""
        if cpu is not None:
            self.resource_usage["cpu_percent"] = cpu
        if memory is not None:
            self.resource_usage["memory_mb"] = memory
        if disk is not None:
            self.resource_usage["disk_mb"] = disk
        if network is not None:
            self.resource_usage["network_mb"] = network
            
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "id": self.id,
            "audit_type": self.audit_type.value,
            "level": self.level.value,
            "event": self.event,
            "description": self.description,
            "details": self.details,
            "source_id": self.source_id,
            "source_type": self.source_type,
            "user_id": self.user_id,
            "session_id": self.session_id,
            "related_ids": self.related_ids,
            "context": self.context,
            "timestamp": self.timestamp.isoformat(),
            "created_at": self.created_at.isoformat(),
            "duration_ms": self.duration_ms,
            "resource_usage": self.resource_usage,
            "ip_address": self.ip_address,
            "user_agent": self.user_agent,
            "request_id": self.request_id,
            "retention_days": self.retention_days,
            "archived": self.archived
        }
        
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AuditEntry":
        """Create AuditEntry from dictionary."""
        # Handle datetime fields
        for field in ["timestamp", "created_at"]:
            if field in data and data[field]:
                if isinstance(data[field], str):
                    data[field] = datetime.fromisoformat(data[field])
                    
        # Handle enums
        if "audit_type" in data:
            data["audit_type"] = AuditType(data["audit_type"])
        if "level" in data:
            data["level"] = AuditLevel(data["level"])
            
        return cls(**data)
        
    @classmethod
    def create_log_ingestion_audit(cls, log_entry: Dict[str, Any], success: bool = True, 
                                  error_message: Optional[str] = None) -> "AuditEntry":
        """Create an audit entry for log ingestion."""
        return cls(
            id=f"audit_log_ingest_{log_entry.get('id', 'unknown')}",
            audit_type=AuditType.LOG_INGESTION,
            level=AuditLevel.ERROR if not success else AuditLevel.INFO,
            event="Log entry ingested",
            description=f"Log entry from {log_entry.get('source')} on {log_entry.get('server')}",
            source_id=log_entry.get('id'),
            source_type="log_entry",
            details={
                "success": success,
                "source": log_entry.get('source'),
                "server": log_entry.get('server'),
                "log_path": log_entry.get('log_path'),
                "content_length": len(log_entry.get('content', '')),
                "error_message": error_message
            },
            context={
                "log_level": log_entry.get('log_level'),
                "timestamp": log_entry.get('timestamp')
            }
        )
        
    @classmethod
    def create_rule_match_audit(cls, rule: Dict[str, Any], log_entry: Dict[str, Any], 
                               confidence: float = 1.0) -> "AuditEntry":
        """Create an audit entry for a rule match."""
        return cls(
            id=f"audit_rule_match_{rule.get('id', 'unknown')}_{log_entry.get('id', 'unknown')}",
            audit_type=AuditType.RULE_MATCH,
            level=AuditLevel.INFO,
            event="Rule matched log entry",
            description=f"Rule '{rule.get('name')}' matched log entry from {log_entry.get('source')}",
            source_id=rule.get('id'),
            source_type="rule",
            related_ids=[log_entry.get('id')],
            details={
                "rule_id": rule.get('id'),
                "rule_name": rule.get('name'),
                "rule_type": rule.get('rule_type'),
                "log_entry_id": log_entry.get('id'),
                "confidence": confidence,
                "approval_required": rule.get('approval_required', False)
            },
            context={
                "server": log_entry.get('server'),
                "log_path": log_entry.get('log_path'),
                "rule_priority": rule.get('priority')
            }
        )
        
    @classmethod
    def create_action_execution_audit(cls, action: Dict[str, Any], result: Dict[str, Any], 
                                    duration_ms: float) -> "AuditEntry":
        """Create an audit entry for action execution."""
        success = result.get('success', False)
        return cls(
            id=f"audit_action_exec_{action.get('id', 'unknown')}",
            audit_type=AuditType.ACTION_EXECUTION,
            level=AuditLevel.ERROR if not success else AuditLevel.INFO,
            event="Action executed",
            description=f"Action '{action.get('name')}' {'succeeded' if success else 'failed'}",
            source_id=action.get('id'),
            source_type="action",
            related_ids=[action.get('rule_id'), action.get('log_entry_id')],
            details={
                "action_id": action.get('id'),
                "action_name": action.get('name'),
                "action_type": action.get('action_type'),
                "rule_id": action.get('rule_id'),
                "log_entry_id": action.get('log_entry_id'),
                "success": success,
                "exit_code": result.get('exit_code'),
                "execution_time": result.get('execution_time'),
                "error_message": result.get('stderr') if not success else None
            },
            duration_ms=duration_ms,
            context={
                "approved_by": action.get('approved_by'),
                "approval_required": action.get('approval_required')
            }
        )
        
    @classmethod
    def create_action_approval_audit(cls, action: Dict[str, Any], approved_by: str, 
                                   reason: Optional[str] = None) -> "AuditEntry":
        """Create an audit entry for action approval."""
        return cls(
            id=f"audit_action_approval_{action.get('id', 'unknown')}",
            audit_type=AuditType.ACTION_APPROVAL,
            level=AuditLevel.INFO,
            event="Action approved",
            description=f"Action '{action.get('name')}' approved by {approved_by}",
            source_id=action.get('id'),
            source_type="action",
            user_id=approved_by,
            details={
                "action_id": action.get('id'),
                "action_name": action.get('name'),
                "action_type": action.get('action_type'),
                "approved_by": approved_by,
                "reason": reason
            },
            context={
                "rule_id": action.get('rule_id'),
                "log_entry_id": action.get('log_entry_id')
            }
        )
        
    @classmethod
    def create_action_rejection_audit(cls, action: Dict[str, Any], rejected_by: str, 
                                    reason: str) -> "AuditEntry":
        """Create an audit entry for action rejection."""
        return cls(
            id=f"audit_action_rejection_{action.get('id', 'unknown')}",
            audit_type=AuditType.ACTION_REJECTION,
            level=AuditLevel.WARNING,
            event="Action rejected",
            description=f"Action '{action.get('name')}' rejected by {rejected_by}",
            source_id=action.get('id'),
            source_type="action",
            user_id=rejected_by,
            details={
                "action_id": action.get('id'),
                "action_name": action.get('name'),
                "action_type": action.get('action_type'),
                "rejected_by": rejected_by,
                "reason": reason
            },
            context={
                "rule_id": action.get('rule_id'),
                "log_entry_id": action.get('log_entry_id')
            }
        )
        
    @classmethod
    def create_ai_analysis_audit(cls, analysis_data: Dict[str, Any], duration_ms: float) -> "AuditEntry":
        """Create an audit entry for AI analysis."""
        return cls(
            id=f"audit_ai_analysis_{analysis_data.get('id', 'unknown')}",
            audit_type=AuditType.AI_ANALYSIS,
            level=AuditLevel.INFO,
            event="AI analysis completed",
            description=f"AI analysis of {analysis_data.get('content_type', 'unknown')}",
            source_id=analysis_data.get('source_id'),
            source_type=analysis_data.get('source_type'),
            details={
                "analysis_id": analysis_data.get('id'),
                "content_type": analysis_data.get('content_type'),
                "confidence": analysis_data.get('confidence'),
                "model_used": analysis_data.get('model'),
                "tokens_used": analysis_data.get('tokens_used')
            },
            duration_ms=duration_ms,
            context=analysis_data.get('context', {})
        )
        
    @classmethod
    def create_error_audit(cls, error_data: Dict[str, Any]) -> "AuditEntry":
        """Create an audit entry for an error."""
        return cls(
            id=f"audit_error_{error_data.get('id', 'unknown')}",
            audit_type=AuditType.ERROR,
            level=AuditLevel.ERROR,
            event="System error occurred",
            description=error_data.get('description', 'Unknown error'),
            source_id=error_data.get('source_id'),
            source_type=error_data.get('source_type'),
            details={
                "error_id": error_data.get('id'),
                "error_type": error_data.get('error_type'),
                "error_message": error_data.get('error_message'),
                "stack_trace": error_data.get('stack_trace'),
                "recovered": error_data.get('recovered', False)
            },
            context=error_data.get('context', {})
        )
        
    @classmethod
    def create_security_audit(cls, security_data: Dict[str, Any]) -> "AuditEntry":
        """Create an audit entry for security events."""
        return cls(
            id=f"audit_security_{security_data.get('id', 'unknown')}",
            audit_type=AuditType.SECURITY,
            level=AuditLevel.CRITICAL if security_data.get('critical', False) else AuditLevel.WARNING,
            event="Security event detected",
            description=security_data.get('description', 'Security event'),
            source_id=security_data.get('source_id'),
            source_type=security_data.get('source_type'),
            user_id=security_data.get('user_id'),
            ip_address=security_data.get('ip_address'),
            details={
                "security_id": security_data.get('id'),
                "event_type": security_data.get('event_type'),
                "severity": security_data.get('severity'),
                "threat_level": security_data.get('threat_level'),
                "blocked": security_data.get('blocked', False)
            },
            context=security_data.get('context', {})
        ) 