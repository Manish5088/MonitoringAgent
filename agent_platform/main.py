"""
Main entry point for the monitoring agent application.
"""

import asyncio
import logging
import signal
import sys
from typing import Dict, Any, Optional
from datetime import datetime
import os

from .config import config, load_config_from_file
from .agent_core.ingestor_ssh import SSHLogIngestorManager
from .agent_core.rule_engine import RuleEngine
from .agent_core.executor import ActionExecutor
from .agent_core.llm_analyzer import LLMAnalyzer
from .models import LogEntry, Action, ActionStatus
from .models.audit import AuditEntry
from .ui_backend.api import create_app


class MonitoringAgent:
    """Main monitoring agent that orchestrates all components."""
    
    def __init__(self):
        self.logger = logging.getLogger("MonitoringAgent")
        self.running = False
        
        # Initialize components
        self.ingestor_manager = SSHLogIngestorManager()
        self.rule_engine = None
        self.action_executor = None
        self.llm_analyzer = None
        
        # Storage for pending actions
        self.pending_actions: Dict[str, Action] = {}
        self.completed_actions: Dict[str, Action] = {}
        
        # Statistics
        self.stats = {
            "start_time": None,
            "log_entries_processed": 0,
            "rules_evaluated": 0,
            "actions_created": 0,
            "actions_executed": 0
        }
        
    async def start(self) -> None:
        """Start the monitoring agent."""
        try:
            self.logger.info("Starting Monitoring Agent...")
            self.running = True
            self.stats["start_time"] = datetime.now()
            
            # Initialize components with callbacks
            self._initialize_components()
            
            # Load configuration
            await self._load_configuration()
            
            # Start log ingestion
            await self._start_log_ingestion()
            
            # Start UI server
            await self._start_ui_server()
            
            self.logger.info("Monitoring Agent started successfully")
            
            # Keep running until shutdown signal
            await self._run_forever()
            
        except Exception as e:
            self.logger.error(f"Error starting monitoring agent: {e}")
            raise
            
    async def stop(self) -> None:
        """Stop the monitoring agent."""
        self.logger.info("Stopping Monitoring Agent...")
        self.running = False
        
        # Stop log ingestion
        await self.ingestor_manager.stop_all()
        
        # Stop UI server
        if hasattr(self, 'ui_server'):
            await self.ui_server.stop()
            
        self.logger.info("Monitoring Agent stopped")
        
    def _initialize_components(self) -> None:
        """Initialize all agent components."""
        # Initialize action executor
        self.action_executor = ActionExecutor(audit_callback=self._audit_callback)
        
        # Initialize rule engine
        self.rule_engine = RuleEngine(
            action_callback=self._action_callback,
            audit_callback=self._audit_callback
        )
        
        # Initialize LLM analyzer
        self.llm_analyzer = LLMAnalyzer(audit_callback=self._audit_callback)
        
    async def _load_configuration(self) -> None:
        """Load configuration and initialize rules."""
        try:
            # Load config from file if exists
            config_path = os.getenv("CONFIG_PATH", "config.yaml")
            if os.path.exists(config_path):
                load_config_from_file(config_path)
                
            # Load default rules
            await self._load_default_rules()
            
            self.logger.info(f"Configuration loaded: {len(config.log_sources)} log sources")
            
        except Exception as e:
            self.logger.error(f"Error loading configuration: {e}")
            
    async def _load_default_rules(self) -> None:
        """Load default monitoring rules."""
        from .models import Rule, RuleType, RuleStatus
        
        # Example rule for disk usage
        disk_rule = Rule(
            id="disk_cleanup",
            name="Disk Usage Cleanup",
            description="Clean /tmp when disk usage is high",
            rule_type=RuleType.METRIC,
            status=RuleStatus.ACTIVE,
            conditions={
                "disk_usage": {
                    "operator": ">",
                    "threshold": 80
                }
            },
            actions=[
                {
                    "type": "command",
                    "name": "Clean /tmp directory",
                    "description": "Remove old files from /tmp",
                    "command": "find /tmp -type f -mtime +7 -delete",
                    "parameters": {},
                    "timeout": 30,
                    "approval_required": True
                }
            ],
            approval_required=True,
            priority=7,
            tags=["disk", "cleanup", "maintenance"]
        )
        
        # Example rule for error logs
        error_rule = Rule(
            id="error_alert",
            name="Error Log Alert",
            description="Alert on error log entries",
            rule_type=RuleType.KEYWORD,
            status=RuleStatus.ACTIVE,
            pattern="ERROR",
            actions=[
                {
                    "type": "alert",
                    "name": "Error Alert",
                    "description": "Send alert for error log entry",
                    "parameters": {
                        "level": "warning",
                        "message": "Error detected in logs"
                    },
                    "approval_required": False
                }
            ],
            approval_required=False,
            priority=8,
            tags=["error", "alert", "monitoring"]
        )
        
        # Add rules to engine
        self.rule_engine.add_rule(disk_rule)
        self.rule_engine.add_rule(error_rule)
        
        self.logger.info("Default rules loaded")
        
    async def _start_log_ingestion(self) -> None:
        """Start log ingestion for configured sources."""
        try:
            for log_source in config.log_sources:
                if log_source.enabled:
                    await self.ingestor_manager.add_log_source(
                        log_source, 
                        callback=self._log_entry_callback
                    )
                    
            self.logger.info(f"Started log ingestion for {len(config.log_sources)} sources")
            
        except Exception as e:
            self.logger.error(f"Error starting log ingestion: {e}")
            
    async def _start_ui_server(self) -> None:
        """Start the UI server."""
        try:
            app = create_app(self)
            import uvicorn
            
            config_server = config.ui_server
            self.ui_server = uvicorn.Server(
                config=uvicorn.Config(
                    app=app,
                    host=config_server.host,
                    port=config_server.port,
                    log_level=config.log_level.lower()
                )
            )
            
            # Start UI server in background
            asyncio.create_task(self.ui_server.serve())
            
            self.logger.info(f"UI server started on {config_server.host}:{config_server.port}")
            
        except Exception as e:
            self.logger.error(f"Error starting UI server: {e}")
            
    async def _run_forever(self) -> None:
        """Run the agent until shutdown signal."""
        try:
            while self.running:
                await asyncio.sleep(1)
                
                # Periodic tasks
                if self.stats["start_time"]:
                    uptime = (datetime.now() - self.stats["start_time"]).total_seconds()
                    if int(uptime) % 60 == 0:  # Every minute
                        await self._periodic_tasks()
                        
        except asyncio.CancelledError:
            self.logger.info("Received shutdown signal")
        except Exception as e:
            self.logger.error(f"Error in main loop: {e}")
            
    async def _periodic_tasks(self) -> None:
        """Execute periodic maintenance tasks."""
        try:
            # Clean up old completed actions
            await self._cleanup_old_actions()
            
            # Update statistics
            await self._update_statistics()
            
        except Exception as e:
            self.logger.error(f"Error in periodic tasks: {e}")
            
    async def _log_entry_callback(self, log_entry: LogEntry) -> None:
        """Callback for new log entries."""
        try:
            self.stats["log_entries_processed"] += 1
            
            # Process log entry
            await self._process_log_entry(log_entry)
            
        except Exception as e:
            self.logger.error(f"Error processing log entry: {e}")
            
    async def _process_log_entry(self, log_entry: LogEntry) -> None:
        """Process a log entry through the pipeline."""
        try:
            # AI analysis (if enabled)
            if config.enable_learning:
                analysis_result = await self.llm_analyzer.analyze_log_entry(log_entry)
                if analysis_result.get("confidence", 0) > 0.7:
                    # Use AI suggestions to create dynamic rules
                    await self._create_ai_rules(analysis_result, log_entry)
                    
            # Rule evaluation
            evaluation_results = await self.rule_engine.evaluate_log_entry(log_entry)
            self.stats["rules_evaluated"] += len(evaluation_results)
            
            # Mark as processed
            log_entry.mark_processed()
            
        except Exception as e:
            self.logger.error(f"Error processing log entry {log_entry.id}: {e}")
            
    async def _create_ai_rules(self, analysis_result: Dict[str, Any], log_entry: LogEntry) -> None:
        """Create AI-generated rules based on analysis."""
        try:
            from .models import Rule, RuleType, RuleStatus
            
            recommended_actions = analysis_result.get("recommended_actions", [])
            
            for i, action_suggestion in enumerate(recommended_actions):
                # Create a rule for this AI suggestion
                rule_id = f"ai_rule_{log_entry.id}_{i}"
                
                rule = Rule(
                    id=rule_id,
                    name=f"AI Generated Rule - {action_suggestion.get('name', 'Unknown')}",
                    description=f"AI-generated rule based on analysis of {log_entry.source}",
                    rule_type=RuleType.AI_GENERATED,
                    status=RuleStatus.TESTING,  # Start in testing mode
                    actions=[action_suggestion],
                    approval_required=True,
                    ai_prompt=analysis_result.get("explanation", ""),
                    confidence_threshold=analysis_result.get("confidence", 0.8),
                    priority=action_suggestion.get("priority", 5),
                    tags=["ai_generated", log_entry.source]
                )
                
                # Add to rule engine
                self.rule_engine.add_rule(rule)
                
        except Exception as e:
            self.logger.error(f"Error creating AI rules: {e}")
            
    async def _action_callback(self, action: Action) -> None:
        """Callback for new actions created by rules."""
        try:
            self.stats["actions_created"] += 1
            
            if action.status == ActionStatus.APPROVED:
                # Execute immediately
                await self._execute_action(action)
            else:
                # Store for approval
                self.pending_actions[action.id] = action
                
        except Exception as e:
            self.logger.error(f"Error handling action {action.id}: {e}")
            
    async def _execute_action(self, action: Action) -> None:
        """Execute an approved action."""
        try:
            result = await self.action_executor.execute_action(action)
            
            # Store completed action
            self.completed_actions[action.id] = action
            
            # Update rule success rate
            if action.rule_id:
                rule = self.rule_engine.get_rule(action.rule_id)
                if rule:
                    rule.update_success_rate(result.success)
                    
            self.stats["actions_executed"] += 1
            
        except Exception as e:
            self.logger.error(f"Error executing action {action.id}: {e}")
            
    def _audit_callback(self, audit_entry: AuditEntry) -> None:
        """Callback for audit entries."""
        try:
            # In a real implementation, this would store audit entries
            # For now, just log them
            self.logger.debug(f"Audit: {audit_entry.event} - {audit_entry.description}")
            
        except Exception as e:
            self.logger.error(f"Error handling audit entry: {e}")
            
    async def _cleanup_old_actions(self) -> None:
        """Clean up old completed actions."""
        try:
            cutoff_time = datetime.now() - datetime.timedelta(days=config.audit_log_retention_days)
            
            # Remove old completed actions
            old_actions = [
                action_id for action_id, action in self.completed_actions.items()
                if action.completed_at and action.completed_at < cutoff_time
            ]
            
            for action_id in old_actions:
                del self.completed_actions[action_id]
                
            if old_actions:
                self.logger.info(f"Cleaned up {len(old_actions)} old actions")
                
        except Exception as e:
            self.logger.error(f"Error cleaning up old actions: {e}")
            
    async def _update_statistics(self) -> None:
        """Update and log statistics."""
        try:
            uptime = (datetime.now() - self.stats["start_time"]).total_seconds() if self.stats["start_time"] else 0
            
            self.logger.info(f"Agent Statistics - Uptime: {uptime:.0f}s, "
                           f"Logs: {self.stats['log_entries_processed']}, "
                           f"Rules: {self.stats['rules_evaluated']}, "
                           f"Actions: {self.stats['actions_created']}/{self.stats['actions_executed']}")
                           
        except Exception as e:
            self.logger.error(f"Error updating statistics: {e}")
            
    def get_status(self) -> Dict[str, Any]:
        """Get current agent status."""
        return {
            "running": self.running,
            "uptime": (datetime.now() - self.stats["start_time"]).total_seconds() if self.stats["start_time"] else 0,
            "statistics": self.stats.copy(),
            "pending_actions": len(self.pending_actions),
            "completed_actions": len(self.completed_actions),
            "log_sources": len(config.log_sources),
            "active_rules": len(self.rule_engine.get_active_rules()) if self.rule_engine else 0
        }
        
    def get_pending_actions(self) -> Dict[str, Action]:
        """Get pending actions requiring approval."""
        return self.pending_actions.copy()
        
    async def approve_action(self, action_id: str, approved_by: str, reason: Optional[str] = None) -> bool:
        """Approve a pending action."""
        try:
            if action_id not in self.pending_actions:
                return False
                
            action = self.pending_actions.pop(action_id)
            action.approve(approved_by)
            
            # Execute the action
            await self._execute_action(action)
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error approving action {action_id}: {e}")
            return False
            
    async def reject_action(self, action_id: str, rejected_by: str, reason: str) -> bool:
        """Reject a pending action."""
        try:
            if action_id not in self.pending_actions:
                return False
                
            action = self.pending_actions.pop(action_id)
            action.reject(rejected_by, reason)
            
            # Store as completed (rejected)
            self.completed_actions[action_id] = action
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error rejecting action {action_id}: {e}")
            return False


# Global agent instance
agent = None


async def main():
    """Main entry point."""
    global agent
    
    # Setup logging
    logging.basicConfig(
        level=getattr(logging, config.log_level.upper()),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    logger = logging.getLogger("main")
    logger.info("Starting Monitoring Agent Application")
    
    # Create and start agent
    agent = MonitoringAgent()
    
    # Setup signal handlers
    def signal_handler(signum, frame):
        logger.info(f"Received signal {signum}, shutting down...")
        asyncio.create_task(agent.stop())
        
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    try:
        await agent.start()
    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt")
    except Exception as e:
        logger.error(f"Application error: {e}")
        sys.exit(1)
    finally:
        if agent:
            await agent.stop()


if __name__ == "__main__":
    asyncio.run(main()) 