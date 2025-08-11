"""
Log entry data model for representing log lines from remote servers.
"""

from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field
from enum import Enum


class LogLevel(str, Enum):
    """Log level enumeration."""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"
    UNKNOWN = "UNKNOWN"


class LogEntry(BaseModel):
    """Represents a single log entry from a monitored source."""
    
    # Core fields
    id: Optional[str] = None
    source: str = Field(..., description="Name of the log source")
    server: str = Field(..., description="Server hostname")
    log_path: str = Field(..., description="Path to the log file")
    content: str = Field(..., description="Processed log content")
    raw_content: str = Field(..., description="Raw log line")
    timestamp: datetime = Field(default_factory=datetime.now, description="When the log was received")
    
    # Parsed fields
    log_level: Optional[LogLevel] = None
    parsed_timestamp: Optional[datetime] = None
    component: Optional[str] = None
    message: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional parsed metadata")
    
    # Processing fields
    processed: bool = False
    rule_matches: list = Field(default_factory=list, description="List of matching rules")
    ai_analysis: Optional[Dict[str, Any]] = None
    priority: int = Field(default=0, description="Priority score (0-10)")
    
    # Audit fields
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
        
    def __post_init__(self):
        """Post-initialization processing."""
        if not self.id:
            self.id = f"{self.source}_{self.timestamp.isoformat()}"
            
    def update_metadata(self, key: str, value: Any) -> None:
        """Update metadata field."""
        self.metadata[key] = value
        self.updated_at = datetime.now()
        
    def add_rule_match(self, rule_match: Dict[str, Any]) -> None:
        """Add a rule match to this log entry."""
        self.rule_matches.append(rule_match)
        self.updated_at = datetime.now()
        
    def set_ai_analysis(self, analysis: Dict[str, Any]) -> None:
        """Set AI analysis results."""
        self.ai_analysis = analysis
        self.updated_at = datetime.now()
        
    def set_priority(self, priority: int) -> None:
        """Set priority score."""
        self.priority = max(0, min(10, priority))
        self.updated_at = datetime.now()
        
    def mark_processed(self) -> None:
        """Mark this log entry as processed."""
        self.processed = True
        self.updated_at = datetime.now()
        
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "id": self.id,
            "source": self.source,
            "server": self.server,
            "log_path": self.log_path,
            "content": self.content,
            "raw_content": self.raw_content,
            "timestamp": self.timestamp.isoformat(),
            "log_level": self.log_level.value if self.log_level else None,
            "parsed_timestamp": self.parsed_timestamp.isoformat() if self.parsed_timestamp else None,
            "component": self.component,
            "message": self.message,
            "metadata": self.metadata,
            "processed": self.processed,
            "rule_matches": self.rule_matches,
            "ai_analysis": self.ai_analysis,
            "priority": self.priority,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat()
        }
        
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LogEntry":
        """Create LogEntry from dictionary."""
        # Handle datetime fields
        for field in ["timestamp", "parsed_timestamp", "created_at", "updated_at"]:
            if field in data and data[field]:
                if isinstance(data[field], str):
                    data[field] = datetime.fromisoformat(data[field])
                    
        # Handle log level
        if "log_level" in data and data["log_level"]:
            data["log_level"] = LogLevel(data["log_level"])
            
        return cls(**data) 