"""
Action data model for representing executable actions and their results.
"""

from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field
from enum import Enum


class ActionStatus(str, Enum):
    """Action status enumeration."""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"


class ActionType(str, Enum):
    """Action type enumeration."""
    COMMAND = "command"
    SCRIPT = "script"
    ALERT = "alert"
    WEBHOOK = "webhook"
    EMAIL = "email"
    SLACK = "slack"
    CUSTOM = "custom"


class Action(BaseModel):
    """Represents an executable action triggered by a rule match."""
    
    # Core fields
    id: str = Field(..., description="Unique action identifier")
    rule_id: str = Field(..., description="ID of the triggering rule")
    log_entry_id: str = Field(..., description="ID of the triggering log entry")
    action_type: ActionType = Field(..., description="Type of action")
    
    # Action details
    name: str = Field(..., description="Action name")
    description: Optional[str] = None
    command: Optional[str] = None
    script_path: Optional[str] = None
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Action parameters")
    
    # Execution settings
    timeout: int = Field(default=30, description="Execution timeout in seconds")
    retry_count: int = Field(default=0, description="Number of retries")
    retry_delay: int = Field(default=5, description="Delay between retries in seconds")
    
    # Status and tracking
    status: ActionStatus = Field(default=ActionStatus.PENDING, description="Current status")
    created_at: datetime = Field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    # Approval workflow
    approval_required: bool = Field(default=False, description="Whether approval is required")
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    
    # Results
    result: Optional["ActionResult"] = None
    error_message: Optional[str] = None
    
    # Metadata
    tags: List[str] = Field(default_factory=list, description="Tags for categorization")
    priority: int = Field(default=5, description="Action priority (1-10)")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
        
    def start_execution(self) -> None:
        """Mark action as started."""
        self.status = ActionStatus.RUNNING
        self.started_at = datetime.now()
        
    def complete_execution(self, result: "ActionResult") -> None:
        """Mark action as completed with result."""
        self.status = ActionStatus.COMPLETED
        self.completed_at = datetime.now()
        self.result = result
        
    def fail_execution(self, error_message: str) -> None:
        """Mark action as failed."""
        self.status = ActionStatus.FAILED
        self.completed_at = datetime.now()
        self.error_message = error_message
        
    def timeout_execution(self) -> None:
        """Mark action as timed out."""
        self.status = ActionStatus.TIMEOUT
        self.completed_at = datetime.now()
        self.error_message = "Action timed out"
        
    def approve(self, approved_by: str) -> None:
        """Approve the action."""
        self.status = ActionStatus.APPROVED
        self.approved_by = approved_by
        self.approved_at = datetime.now()
        
    def reject(self, rejected_by: str, reason: str) -> None:
        """Reject the action."""
        self.status = ActionStatus.REJECTED
        self.approved_by = rejected_by
        self.approved_at = datetime.now()
        self.rejection_reason = reason
        
    def cancel(self) -> None:
        """Cancel the action."""
        self.status = ActionStatus.CANCELLED
        self.completed_at = datetime.now()
        
    def get_execution_time(self) -> Optional[float]:
        """Get execution time in seconds."""
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None
        
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "id": self.id,
            "rule_id": self.rule_id,
            "log_entry_id": self.log_entry_id,
            "action_type": self.action_type.value,
            "name": self.name,
            "description": self.description,
            "command": self.command,
            "script_path": self.script_path,
            "parameters": self.parameters,
            "timeout": self.timeout,
            "retry_count": self.retry_count,
            "retry_delay": self.retry_delay,
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "approval_required": self.approval_required,
            "approved_by": self.approved_by,
            "approved_at": self.approved_at.isoformat() if self.approved_at else None,
            "rejection_reason": self.rejection_reason,
            "result": self.result.to_dict() if self.result else None,
            "error_message": self.error_message,
            "tags": self.tags,
            "priority": self.priority
        }
        
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Action":
        """Create Action from dictionary."""
        # Handle datetime fields
        for field in ["created_at", "started_at", "completed_at", "approved_at"]:
            if field in data and data[field]:
                if isinstance(data[field], str):
                    data[field] = datetime.fromisoformat(data[field])
                    
        # Handle enums
        if "action_type" in data:
            data["action_type"] = ActionType(data["action_type"])
        if "status" in data:
            data["status"] = ActionStatus(data["status"])
            
        # Handle result
        if "result" in data and data["result"]:
            data["result"] = ActionResult.from_dict(data["result"])
            
        return cls(**data)


class ActionResult(BaseModel):
    """Represents the result of an executed action."""
    
    # Core result fields
    success: bool = Field(..., description="Whether the action was successful")
    exit_code: Optional[int] = None
    stdout: Optional[str] = None
    stderr: Optional[str] = None
    
    # Timing
    execution_time: float = Field(..., description="Execution time in seconds")
    
    # Additional data
    data: Dict[str, Any] = Field(default_factory=dict, description="Additional result data")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Result metadata")
    
    # Timestamps
    started_at: datetime = Field(default_factory=datetime.now)
    completed_at: datetime = Field(default_factory=datetime.now)
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
        
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "success": self.success,
            "exit_code": self.exit_code,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "execution_time": self.execution_time,
            "data": self.data,
            "metadata": self.metadata,
            "started_at": self.started_at.isoformat(),
            "completed_at": self.completed_at.isoformat()
        }
        
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ActionResult":
        """Create ActionResult from dictionary."""
        # Handle datetime fields
        for field in ["started_at", "completed_at"]:
            if field in data and data[field]:
                if isinstance(data[field], str):
                    data[field] = datetime.fromisoformat(data[field])
                    
        return cls(**data) 