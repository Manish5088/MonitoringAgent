"""
Rule data model for defining monitoring rules and actions.
"""

from datetime import datetime
from typing import Optional, Dict, Any, List, Union
from pydantic import BaseModel, Field, validator
from enum import Enum
import re


class RuleType(str, Enum):
    """Rule type enumeration."""
    REGEX = "regex"
    KEYWORD = "keyword"
    METRIC = "metric"
    AI_GENERATED = "ai_generated"
    COMPOSITE = "composite"


class ActionType(str, Enum):
    """Action type enumeration."""
    COMMAND = "command"
    SCRIPT = "script"
    ALERT = "alert"
    WEBHOOK = "webhook"
    EMAIL = "email"
    SLACK = "slack"
    CUSTOM = "custom"


class RuleStatus(str, Enum):
    """Rule status enumeration."""
    ACTIVE = "active"
    INACTIVE = "inactive"
    DRAFT = "draft"
    TESTING = "testing"


class Rule(BaseModel):
    """Represents a monitoring rule that can match log entries and trigger actions."""
    
    # Core fields
    id: str = Field(..., description="Unique rule identifier")
    name: str = Field(..., description="Human-readable rule name")
    description: Optional[str] = None
    rule_type: RuleType = Field(..., description="Type of rule")
    status: RuleStatus = Field(default=RuleStatus.ACTIVE, description="Rule status")
    
    # Matching criteria
    pattern: Optional[str] = Field(None, description="Regex pattern or keyword to match")
    conditions: Dict[str, Any] = Field(default_factory=dict, description="Additional matching conditions")
    priority: int = Field(default=5, description="Rule priority (1-10)")
    
    # Actions
    actions: List[Dict[str, Any]] = Field(default_factory=list, description="Actions to execute when rule matches")
    approval_required: bool = Field(default=False, description="Whether human approval is required")
    
    # AI and learning
    ai_prompt: Optional[str] = None
    learning_enabled: bool = Field(default=True, description="Whether rule can learn from outcomes")
    confidence_threshold: float = Field(default=0.8, description="Minimum confidence for AI-generated rules")
    
    # Scope and filtering
    sources: List[str] = Field(default_factory=list, description="Log sources this rule applies to")
    servers: List[str] = Field(default_factory=list, description="Servers this rule applies to")
    log_paths: List[str] = Field(default_factory=list, description="Log paths this rule applies to")
    
    # Rate limiting
    rate_limit: Optional[int] = Field(None, description="Maximum matches per minute")
    cooldown_period: int = Field(default=300, description="Cooldown period in seconds")
    
    # Metadata
    tags: List[str] = Field(default_factory=list, description="Tags for categorization")
    created_by: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    version: int = Field(default=1, description="Rule version")
    
    # Statistics
    match_count: int = Field(default=0, description="Number of times rule has matched")
    last_matched: Optional[datetime] = None
    success_rate: float = Field(default=0.0, description="Success rate of actions")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
        
    @validator('pattern')
    def validate_pattern(cls, v, values):
        """Validate regex pattern if rule type is regex."""
        if values.get('rule_type') == RuleType.REGEX and v:
            try:
                re.compile(v)
            except re.error as e:
                raise ValueError(f"Invalid regex pattern: {e}")
        return v
        
    @validator('priority')
    def validate_priority(cls, v):
        """Validate priority is between 1 and 10."""
        if not 1 <= v <= 10:
            raise ValueError("Priority must be between 1 and 10")
        return v
        
    @validator('confidence_threshold')
    def validate_confidence(cls, v):
        """Validate confidence threshold is between 0 and 1."""
        if not 0.0 <= v <= 1.0:
            raise ValueError("Confidence threshold must be between 0.0 and 1.0")
        return v
        
    def matches(self, log_entry: Dict[str, Any]) -> bool:
        """Check if this rule matches a log entry."""
        # Check source filtering
        if self.sources and log_entry.get('source') not in self.sources:
            return False
            
        # Check server filtering
        if self.servers and log_entry.get('server') not in self.servers:
            return False
            
        # Check log path filtering
        if self.log_paths and log_entry.get('log_path') not in self.log_paths:
            return False
            
        # Check rate limiting
        if self.rate_limit and self.match_count >= self.rate_limit:
            return False
            
        # Check cooldown
        if self.last_matched:
            time_since_last = (datetime.now() - self.last_matched).total_seconds()
            if time_since_last < self.cooldown_period:
                return False
                
        # Apply pattern matching
        content = log_entry.get('content', '')
        
        if self.rule_type == RuleType.REGEX and self.pattern:
            return bool(re.search(self.pattern, content, re.IGNORECASE))
            
        elif self.rule_type == RuleType.KEYWORD and self.pattern:
            return self.pattern.lower() in content.lower()
            
        elif self.rule_type == RuleType.METRIC:
            return self._check_metric_conditions(log_entry)
            
        elif self.rule_type == RuleType.AI_GENERATED:
            # AI-generated rules are evaluated by the AI system
            return True
            
        return False
        
    def _check_metric_conditions(self, log_entry: Dict[str, Any]) -> bool:
        """Check metric-based conditions."""
        if not self.conditions:
            return False
            
        for metric, condition in self.conditions.items():
            if metric not in log_entry.get('metadata', {}):
                return False
                
            value = log_entry['metadata'][metric]
            operator = condition.get('operator', '==')
            threshold = condition.get('threshold')
            
            if not self._evaluate_condition(value, operator, threshold):
                return False
                
        return True
        
    def _evaluate_condition(self, value: Any, operator: str, threshold: Any) -> bool:
        """Evaluate a single condition."""
        try:
            if operator == '==':
                return value == threshold
            elif operator == '!=':
                return value != threshold
            elif operator == '>':
                return float(value) > float(threshold)
            elif operator == '>=':
                return float(value) >= float(threshold)
            elif operator == '<':
                return float(value) < float(threshold)
            elif operator == '<=':
                return float(value) <= float(threshold)
            elif operator == 'in':
                return value in threshold
            elif operator == 'not_in':
                return value not in threshold
            elif operator == 'contains':
                return threshold in str(value)
            elif operator == 'regex':
                return bool(re.search(threshold, str(value)))
            else:
                return False
        except (ValueError, TypeError):
            return False
            
    def record_match(self) -> None:
        """Record that this rule has matched."""
        self.match_count += 1
        self.last_matched = datetime.now()
        self.updated_at = datetime.now()
        
    def update_success_rate(self, success: bool) -> None:
        """Update success rate based on action outcome."""
        if self.match_count > 0:
            current_successes = self.success_rate * (self.match_count - 1)
            if success:
                current_successes += 1
            self.success_rate = current_successes / self.match_count
            self.updated_at = datetime.now()
            
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "rule_type": self.rule_type.value,
            "status": self.status.value,
            "pattern": self.pattern,
            "conditions": self.conditions,
            "priority": self.priority,
            "actions": self.actions,
            "approval_required": self.approval_required,
            "ai_prompt": self.ai_prompt,
            "learning_enabled": self.learning_enabled,
            "confidence_threshold": self.confidence_threshold,
            "sources": self.sources,
            "servers": self.servers,
            "log_paths": self.log_paths,
            "rate_limit": self.rate_limit,
            "cooldown_period": self.cooldown_period,
            "tags": self.tags,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "version": self.version,
            "match_count": self.match_count,
            "last_matched": self.last_matched.isoformat() if self.last_matched else None,
            "success_rate": self.success_rate
        }
        
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Rule":
        """Create Rule from dictionary."""
        # Handle datetime fields
        for field in ["created_at", "updated_at", "last_matched"]:
            if field in data and data[field]:
                if isinstance(data[field], str):
                    data[field] = datetime.fromisoformat(data[field])
                    
        # Handle enums
        if "rule_type" in data:
            data["rule_type"] = RuleType(data["rule_type"])
        if "status" in data:
            data["status"] = RuleStatus(data["status"])
            
        return cls(**data)


class RuleMatch(BaseModel):
    """Represents a match between a rule and a log entry."""
    
    rule_id: str
    log_entry_id: str
    matched_at: datetime = Field(default_factory=datetime.now)
    confidence: float = Field(default=1.0, description="Match confidence (0-1)")
    context: Dict[str, Any] = Field(default_factory=dict, description="Additional context")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class RuleAction(BaseModel):
    """Represents an action to be executed when a rule matches."""
    
    action_type: ActionType
    name: str
    description: Optional[str] = None
    command: Optional[str] = None
    script_path: Optional[str] = None
    parameters: Dict[str, Any] = Field(default_factory=dict)
    timeout: int = Field(default=30, description="Action timeout in seconds")
    retry_count: int = Field(default=0, description="Number of retries")
    retry_delay: int = Field(default=5, description="Delay between retries in seconds")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        } 