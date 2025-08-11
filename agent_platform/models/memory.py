"""
Memory data model for storing and retrieving historical data for learning.
"""

from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field
from enum import Enum


class MemoryType(str, Enum):
    """Memory type enumeration."""
    LOG_ENTRY = "log_entry"
    RULE_MATCH = "rule_match"
    ACTION_RESULT = "action_result"
    INCIDENT = "incident"
    PATTERN = "pattern"
    FEEDBACK = "feedback"
    LEARNING = "learning"


class MemoryEntry(BaseModel):
    """Represents a memory entry for learning and pattern recognition."""
    
    # Core fields
    id: str = Field(..., description="Unique memory identifier")
    memory_type: MemoryType = Field(..., description="Type of memory entry")
    content: str = Field(..., description="Content to be embedded and stored")
    
    # Embedding and vector data
    embedding: Optional[List[float]] = None
    vector_id: Optional[str] = None
    
    # Source and context
    source_id: Optional[str] = None  # ID of the source object (log entry, rule, action, etc.)
    source_type: Optional[str] = None
    context: Dict[str, Any] = Field(default_factory=dict, description="Additional context")
    
    # Metadata
    tags: List[str] = Field(default_factory=list, description="Tags for categorization")
    priority: float = Field(default=0.5, description="Memory priority (0-1)")
    confidence: float = Field(default=1.0, description="Confidence in this memory (0-1)")
    
    # Learning and feedback
    feedback_score: Optional[float] = None  # -1 to 1, where 1 is positive feedback
    learning_weight: float = Field(default=1.0, description="Weight for learning algorithms")
    usage_count: int = Field(default=0, description="Number of times this memory was accessed")
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    last_accessed: Optional[datetime] = None
    
    # Expiration
    expires_at: Optional[datetime] = None
    ttl_days: Optional[int] = None  # Time to live in days
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
        
    def update_embedding(self, embedding: List[float]) -> None:
        """Update the embedding vector."""
        self.embedding = embedding
        self.updated_at = datetime.now()
        
    def set_vector_id(self, vector_id: str) -> None:
        """Set the vector store ID."""
        self.vector_id = vector_id
        self.updated_at = datetime.now()
        
    def add_context(self, key: str, value: Any) -> None:
        """Add context information."""
        self.context[key] = value
        self.updated_at = datetime.now()
        
    def add_tag(self, tag: str) -> None:
        """Add a tag."""
        if tag not in self.tags:
            self.tags.append(tag)
            self.updated_at = datetime.now()
            
    def remove_tag(self, tag: str) -> None:
        """Remove a tag."""
        if tag in self.tags:
            self.tags.remove(tag)
            self.updated_at = datetime.now()
            
    def update_priority(self, priority: float) -> None:
        """Update memory priority."""
        self.priority = max(0.0, min(1.0, priority))
        self.updated_at = datetime.now()
        
    def update_confidence(self, confidence: float) -> None:
        """Update memory confidence."""
        self.confidence = max(0.0, min(1.0, confidence))
        self.updated_at = datetime.now()
        
    def record_feedback(self, score: float) -> None:
        """Record feedback score."""
        self.feedback_score = max(-1.0, min(1.0, score))
        self.updated_at = datetime.now()
        
    def increment_usage(self) -> None:
        """Increment usage count and update last accessed."""
        self.usage_count += 1
        self.last_accessed = datetime.now()
        self.updated_at = datetime.now()
        
    def is_expired(self) -> bool:
        """Check if memory entry has expired."""
        if self.expires_at:
            return datetime.now() > self.expires_at
        return False
        
    def set_expiration(self, ttl_days: int) -> None:
        """Set expiration time based on TTL."""
        self.ttl_days = ttl_days
        self.expires_at = datetime.now() + datetime.timedelta(days=ttl_days)
        self.updated_at = datetime.now()
        
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "id": self.id,
            "memory_type": self.memory_type.value,
            "content": self.content,
            "embedding": self.embedding,
            "vector_id": self.vector_id,
            "source_id": self.source_id,
            "source_type": self.source_type,
            "context": self.context,
            "tags": self.tags,
            "priority": self.priority,
            "confidence": self.confidence,
            "feedback_score": self.feedback_score,
            "learning_weight": self.learning_weight,
            "usage_count": self.usage_count,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "last_accessed": self.last_accessed.isoformat() if self.last_accessed else None,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "ttl_days": self.ttl_days
        }
        
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MemoryEntry":
        """Create MemoryEntry from dictionary."""
        # Handle datetime fields
        for field in ["created_at", "updated_at", "last_accessed", "expires_at"]:
            if field in data and data[field]:
                if isinstance(data[field], str):
                    data[field] = datetime.fromisoformat(data[field])
                    
        # Handle enum
        if "memory_type" in data:
            data["memory_type"] = MemoryType(data["memory_type"])
            
        return cls(**data)
        
    @classmethod
    def create_log_memory(cls, log_entry: Dict[str, Any], embedding: Optional[List[float]] = None) -> "MemoryEntry":
        """Create a memory entry from a log entry."""
        return cls(
            id=f"log_{log_entry.get('id', 'unknown')}",
            memory_type=MemoryType.LOG_ENTRY,
            content=log_entry.get('content', ''),
            embedding=embedding,
            source_id=log_entry.get('id'),
            source_type="log_entry",
            context={
                "server": log_entry.get('server'),
                "log_path": log_entry.get('log_path'),
                "log_level": log_entry.get('log_level'),
                "timestamp": log_entry.get('timestamp')
            },
            tags=log_entry.get('tags', [])
        )
        
    @classmethod
    def create_rule_match_memory(cls, rule_match: Dict[str, Any], embedding: Optional[List[float]] = None) -> "MemoryEntry":
        """Create a memory entry from a rule match."""
        return cls(
            id=f"rule_match_{rule_match.get('rule_id', 'unknown')}_{rule_match.get('log_entry_id', 'unknown')}",
            memory_type=MemoryType.RULE_MATCH,
            content=f"Rule {rule_match.get('rule_id')} matched log entry {rule_match.get('log_entry_id')}",
            embedding=embedding,
            source_id=f"{rule_match.get('rule_id')}_{rule_match.get('log_entry_id')}",
            source_type="rule_match",
            context=rule_match.get('context', {}),
            confidence=rule_match.get('confidence', 1.0)
        )
        
    @classmethod
    def create_action_result_memory(cls, action: Dict[str, Any], result: Dict[str, Any], embedding: Optional[List[float]] = None) -> "MemoryEntry":
        """Create a memory entry from an action result."""
        success = result.get('success', False)
        return cls(
            id=f"action_{action.get('id', 'unknown')}",
            memory_type=MemoryType.ACTION_RESULT,
            content=f"Action {action.get('name')} {'succeeded' if success else 'failed'}",
            embedding=embedding,
            source_id=action.get('id'),
            source_type="action_result",
            context={
                "action_type": action.get('action_type'),
                "rule_id": action.get('rule_id'),
                "log_entry_id": action.get('log_entry_id'),
                "success": success,
                "execution_time": result.get('execution_time'),
                "exit_code": result.get('exit_code')
            },
            feedback_score=1.0 if success else -1.0,
            tags=action.get('tags', [])
        )
        
    @classmethod
    def create_incident_memory(cls, incident_data: Dict[str, Any], embedding: Optional[List[float]] = None) -> "MemoryEntry":
        """Create a memory entry from an incident."""
        return cls(
            id=f"incident_{incident_data.get('id', 'unknown')}",
            memory_type=MemoryType.INCIDENT,
            content=incident_data.get('description', ''),
            embedding=embedding,
            source_id=incident_data.get('id'),
            source_type="incident",
            context=incident_data.get('context', {}),
            priority=incident_data.get('priority', 0.5),
            tags=incident_data.get('tags', [])
        )
        
    @classmethod
    def create_pattern_memory(cls, pattern_data: Dict[str, Any], embedding: Optional[List[float]] = None) -> "MemoryEntry":
        """Create a memory entry from a learned pattern."""
        return cls(
            id=f"pattern_{pattern_data.get('id', 'unknown')}",
            memory_type=MemoryType.PATTERN,
            content=pattern_data.get('description', ''),
            embedding=embedding,
            source_id=pattern_data.get('id'),
            source_type="pattern",
            context=pattern_data.get('context', {}),
            confidence=pattern_data.get('confidence', 1.0),
            learning_weight=pattern_data.get('learning_weight', 1.0),
            tags=pattern_data.get('tags', [])
        )
        
    @classmethod
    def create_feedback_memory(cls, feedback_data: Dict[str, Any], embedding: Optional[List[float]] = None) -> "MemoryEntry":
        """Create a memory entry from user feedback."""
        return cls(
            id=f"feedback_{feedback_data.get('id', 'unknown')}",
            memory_type=MemoryType.FEEDBACK,
            content=feedback_data.get('comment', ''),
            embedding=embedding,
            source_id=feedback_data.get('source_id'),
            source_type="feedback",
            context=feedback_data.get('context', {}),
            feedback_score=feedback_data.get('score', 0.0),
            tags=feedback_data.get('tags', [])
        ) 