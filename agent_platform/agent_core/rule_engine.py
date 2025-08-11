"""
Rule engine for evaluating log entries against defined rules and triggering actions.
"""

import asyncio
import logging
from typing import Dict, List, Optional, Callable, Any
from datetime import datetime
import uuid
from dataclasses import dataclass

from ..models import Rule, RuleMatch, LogEntry, Action, ActionStatus, ActionType
from ..models.audit import AuditEntry, AuditType, AuditLevel


@dataclass
class RuleEvaluationResult:
    """Result of rule evaluation."""
    rule: Rule
    matched: bool
    confidence: float
    context: Dict[str, Any]
    execution_time_ms: float


class RuleEngine:
    """Engine for evaluating rules against log entries."""
    
    def __init__(self, action_callback: Callable[[Action], None], audit_callback: Callable[[AuditEntry], None]):
        self.rules: Dict[str, Rule] = {}
        self.action_callback = action_callback
        self.audit_callback = audit_callback
        self.logger = logging.getLogger("RuleEngine")
        self.evaluation_stats = {
            "total_evaluations": 0,
            "total_matches": 0,
            "average_evaluation_time_ms": 0.0
        }
        
    def add_rule(self, rule: Rule) -> None:
        """Add a rule to the engine."""
        self.rules[rule.id] = rule
        self.logger.info(f"Added rule: {rule.name} (ID: {rule.id})")
        
    def remove_rule(self, rule_id: str) -> None:
        """Remove a rule from the engine."""
        if rule_id in self.rules:
            rule = self.rules.pop(rule_id)
            self.logger.info(f"Removed rule: {rule.name} (ID: {rule_id})")
            
    def update_rule(self, rule: Rule) -> None:
        """Update an existing rule."""
        if rule.id in self.rules:
            self.rules[rule.id] = rule
            self.logger.info(f"Updated rule: {rule.name} (ID: {rule.id})")
        else:
            self.add_rule(rule)
            
    def get_rule(self, rule_id: str) -> Optional[Rule]:
        """Get a rule by ID."""
        return self.rules.get(rule_id)
        
    def get_all_rules(self) -> List[Rule]:
        """Get all rules."""
        return list(self.rules.values())
        
    def get_active_rules(self) -> List[Rule]:
        """Get all active rules."""
        return [rule for rule in self.rules.values() if rule.status.value == "active"]
        
    async def evaluate_log_entry(self, log_entry: LogEntry) -> List[RuleEvaluationResult]:
        """Evaluate a log entry against all rules."""
        start_time = datetime.now()
        results = []
        
        # Convert log entry to dict for rule matching
        log_dict = log_entry.to_dict()
        
        # Evaluate against each active rule
        for rule in self.get_active_rules():
            try:
                rule_start_time = datetime.now()
                
                # Check if rule matches
                matched = rule.matches(log_dict)
                confidence = 1.0  # Default confidence for traditional rules
                
                # For AI-generated rules, confidence might be different
                if rule.rule_type.value == "ai_generated":
                    confidence = rule.confidence_threshold
                    
                rule_end_time = datetime.now()
                execution_time_ms = (rule_end_time - rule_start_time).total_seconds() * 1000
                
                result = RuleEvaluationResult(
                    rule=rule,
                    matched=matched,
                    confidence=confidence,
                    context={"log_entry_id": log_entry.id},
                    execution_time_ms=execution_time_ms
                )
                
                results.append(result)
                
                # If rule matched, record the match and create actions
                if matched:
                    await self._handle_rule_match(rule, log_entry, confidence, execution_time_ms)
                    
            except Exception as e:
                self.logger.error(f"Error evaluating rule {rule.id}: {e}")
                # Create audit entry for the error
                audit_entry = AuditEntry.create_error_audit({
                    "id": str(uuid.uuid4()),
                    "source_id": rule.id,
                    "source_type": "rule",
                    "error_type": "rule_evaluation_error",
                    "error_message": str(e),
                    "description": f"Error evaluating rule {rule.name}",
                    "context": {"log_entry_id": log_entry.id}
                })
                self.audit_callback(audit_entry)
                
        # Update statistics
        end_time = datetime.now()
        total_time_ms = (end_time - start_time).total_seconds() * 1000
        self.evaluation_stats["total_evaluations"] += 1
        self.evaluation_stats["total_matches"] += len([r for r in results if r.matched])
        
        # Update average evaluation time
        current_avg = self.evaluation_stats["average_evaluation_time_ms"]
        total_evals = self.evaluation_stats["total_evaluations"]
        self.evaluation_stats["average_evaluation_time_ms"] = (
            (current_avg * (total_evals - 1) + total_time_ms) / total_evals
        )
        
        return results
        
    async def _handle_rule_match(self, rule: Rule, log_entry: LogEntry, confidence: float, execution_time_ms: float) -> None:
        """Handle a rule match by creating actions and audit entries."""
        try:
            # Record the match in the rule
            rule.record_match()
            
            # Create rule match audit entry
            audit_entry = AuditEntry.create_rule_match_audit(
                rule.to_dict(), 
                log_entry.to_dict(), 
                confidence
            )
            audit_entry.set_duration(execution_time_ms)
            self.audit_callback(audit_entry)
            
            # Create actions for this rule match
            await self._create_actions_for_rule(rule, log_entry, confidence)
            
        except Exception as e:
            self.logger.error(f"Error handling rule match for rule {rule.id}: {e}")
            
    async def _create_actions_for_rule(self, rule: Rule, log_entry: LogEntry, confidence: float) -> None:
        """Create actions for a rule match."""
        try:
            for action_config in rule.actions:
                action = self._create_action_from_config(action_config, rule, log_entry)
                
                # Check if approval is required
                if rule.approval_required or action_config.get("approval_required", False):
                    action.status = ActionStatus.PENDING
                    action.approval_required = True
                else:
                    # Auto-approve if confidence is high enough
                    if confidence >= rule.confidence_threshold:
                        action.status = ActionStatus.APPROVED
                        action.approved_by = "system"
                        action.approved_at = datetime.now()
                    else:
                        action.status = ActionStatus.PENDING
                        action.approval_required = True
                        
                # Call the action callback
                self.action_callback(action)
                
        except Exception as e:
            self.logger.error(f"Error creating actions for rule {rule.id}: {e}")
            
    def _create_action_from_config(self, action_config: Dict[str, Any], rule: Rule, log_entry: LogEntry) -> Action:
        """Create an Action object from action configuration."""
        action_id = str(uuid.uuid4())
        
        # Determine action type
        action_type_str = action_config.get("type", "command")
        try:
            action_type = ActionType(action_type_str)
        except ValueError:
            action_type = ActionType.CUSTOM
            
        # Create the action
        action = Action(
            id=action_id,
            rule_id=rule.id,
            log_entry_id=log_entry.id,
            action_type=action_type,
            name=action_config.get("name", f"Action for {rule.name}"),
            description=action_config.get("description"),
            command=action_config.get("command"),
            script_path=action_config.get("script_path"),
            parameters=action_config.get("parameters", {}),
            timeout=action_config.get("timeout", 30),
            retry_count=action_config.get("retry_count", 0),
            retry_delay=action_config.get("retry_delay", 5),
            approval_required=action_config.get("approval_required", rule.approval_required),
            tags=action_config.get("tags", []) + rule.tags,
            priority=action_config.get("priority", rule.priority)
        )
        
        return action
        
    def get_statistics(self) -> Dict[str, Any]:
        """Get rule engine statistics."""
        return {
            "total_rules": len(self.rules),
            "active_rules": len(self.get_active_rules()),
            "evaluation_stats": self.evaluation_stats.copy(),
            "rule_stats": {
                rule.id: {
                    "name": rule.name,
                    "match_count": rule.match_count,
                    "success_rate": rule.success_rate,
                    "last_matched": rule.last_matched.isoformat() if rule.last_matched else None
                }
                for rule in self.rules.values()
            }
        }
        
    def clear_statistics(self) -> None:
        """Clear evaluation statistics."""
        self.evaluation_stats = {
            "total_evaluations": 0,
            "total_matches": 0,
            "average_evaluation_time_ms": 0.0
        }
        
    async def test_rule(self, rule: Rule, test_log_entry: Dict[str, Any]) -> RuleEvaluationResult:
        """Test a rule against a test log entry."""
        start_time = datetime.now()
        
        try:
            matched = rule.matches(test_log_entry)
            confidence = 1.0 if matched else 0.0
            
            end_time = datetime.now()
            execution_time_ms = (end_time - start_time).total_seconds() * 1000
            
            return RuleEvaluationResult(
                rule=rule,
                matched=matched,
                confidence=confidence,
                context={"test_mode": True},
                execution_time_ms=execution_time_ms
            )
            
        except Exception as e:
            self.logger.error(f"Error testing rule {rule.id}: {e}")
            raise
            
    def validate_rule(self, rule: Rule) -> List[str]:
        """Validate a rule and return any validation errors."""
        errors = []
        
        # Check required fields
        if not rule.name:
            errors.append("Rule name is required")
            
        if not rule.id:
            errors.append("Rule ID is required")
            
        # Validate pattern for regex rules
        if rule.rule_type.value == "regex" and rule.pattern:
            try:
                import re
                re.compile(rule.pattern)
            except re.error as e:
                errors.append(f"Invalid regex pattern: {e}")
                
        # Validate priority
        if not 1 <= rule.priority <= 10:
            errors.append("Priority must be between 1 and 10")
            
        # Validate confidence threshold
        if not 0.0 <= rule.confidence_threshold <= 1.0:
            errors.append("Confidence threshold must be between 0.0 and 1.0")
            
        # Validate actions
        if not rule.actions:
            errors.append("At least one action must be defined")
        else:
            for i, action in enumerate(rule.actions):
                if not action.get("name"):
                    errors.append(f"Action {i+1} must have a name")
                if not action.get("type"):
                    errors.append(f"Action {i+1} must have a type")
                    
        return errors 