"""
FastAPI backend for the monitoring agent UI.
"""

from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Dict, List, Optional, Any
import logging

from ..models import Rule, Action, LogEntry, ActionStatus
from ..models.audit import AuditEntry


class ActionApprovalRequest(BaseModel):
    """Request model for action approval."""
    approved_by: str
    reason: Optional[str] = None


class ActionRejectionRequest(BaseModel):
    """Request model for action rejection."""
    rejected_by: str
    reason: str


class RuleCreateRequest(BaseModel):
    """Request model for creating a rule."""
    name: str
    description: Optional[str] = None
    rule_type: str
    pattern: Optional[str] = None
    conditions: Dict[str, Any] = {}
    actions: List[Dict[str, Any]]
    approval_required: bool = False
    priority: int = 5
    tags: List[str] = []


class RuleUpdateRequest(BaseModel):
    """Request model for updating a rule."""
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    pattern: Optional[str] = None
    conditions: Optional[Dict[str, Any]] = None
    actions: Optional[List[Dict[str, Any]]] = None
    approval_required: Optional[bool] = None
    priority: Optional[int] = None
    tags: Optional[List[str]] = None


def create_app(agent_instance) -> FastAPI:
    """Create the FastAPI application."""
    app = FastAPI(
        title="Monitoring Agent API",
        description="API for the Real-Time Monitoring Production-Ready Agent",
        version="1.0.0"
    )
    
    # Add CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Configure appropriately for production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Dependency to get agent instance
    def get_agent():
        return agent_instance
    
    # Health check endpoint
    @app.get("/health")
    async def health_check():
        """Health check endpoint."""
        return {"status": "healthy", "timestamp": "2024-01-01T00:00:00Z"}
    
    # Status endpoint
    @app.get("/status")
    async def get_status(agent = Depends(get_agent)):
        """Get agent status."""
        return agent.get_status()
    
    # Rules endpoints
    @app.get("/rules")
    async def get_rules(agent = Depends(get_agent)):
        """Get all rules."""
        rules = agent.rule_engine.get_all_rules()
        return [rule.to_dict() for rule in rules]
    
    @app.get("/rules/{rule_id}")
    async def get_rule(rule_id: str, agent = Depends(get_agent)):
        """Get a specific rule."""
        rule = agent.rule_engine.get_rule(rule_id)
        if not rule:
            raise HTTPException(status_code=404, detail="Rule not found")
        return rule.to_dict()
    
    @app.post("/rules")
    async def create_rule(request: RuleCreateRequest, agent = Depends(get_agent)):
        """Create a new rule."""
        try:
            from ..models import Rule, RuleType, RuleStatus
            
            rule = Rule(
                id=f"rule_{len(agent.rule_engine.get_all_rules()) + 1}",
                name=request.name,
                description=request.description,
                rule_type=RuleType(request.rule_type),
                status=RuleStatus.ACTIVE,
                pattern=request.pattern,
                conditions=request.conditions,
                actions=request.actions,
                approval_required=request.approval_required,
                priority=request.priority,
                tags=request.tags
            )
            
            # Validate rule
            errors = agent.rule_engine.validate_rule(rule)
            if errors:
                raise HTTPException(status_code=400, detail={"errors": errors})
            
            agent.rule_engine.add_rule(rule)
            return rule.to_dict()
            
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))
    
    @app.put("/rules/{rule_id}")
    async def update_rule(rule_id: str, request: RuleUpdateRequest, agent = Depends(get_agent)):
        """Update a rule."""
        rule = agent.rule_engine.get_rule(rule_id)
        if not rule:
            raise HTTPException(status_code=404, detail="Rule not found")
        
        try:
            # Update fields
            if request.name is not None:
                rule.name = request.name
            if request.description is not None:
                rule.description = request.description
            if request.status is not None:
                from ..models import RuleStatus
                rule.status = RuleStatus(request.status)
            if request.pattern is not None:
                rule.pattern = request.pattern
            if request.conditions is not None:
                rule.conditions = request.conditions
            if request.actions is not None:
                rule.actions = request.actions
            if request.approval_required is not None:
                rule.approval_required = request.approval_required
            if request.priority is not None:
                rule.priority = request.priority
            if request.tags is not None:
                rule.tags = request.tags
            
            # Validate updated rule
            errors = agent.rule_engine.validate_rule(rule)
            if errors:
                raise HTTPException(status_code=400, detail={"errors": errors})
            
            agent.rule_engine.update_rule(rule)
            return rule.to_dict()
            
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))
    
    @app.delete("/rules/{rule_id}")
    async def delete_rule(rule_id: str, agent = Depends(get_agent)):
        """Delete a rule."""
        rule = agent.rule_engine.get_rule(rule_id)
        if not rule:
            raise HTTPException(status_code=404, detail="Rule not found")
        
        agent.rule_engine.remove_rule(rule_id)
        return {"message": "Rule deleted successfully"}
    
    @app.post("/rules/{rule_id}/test")
    async def test_rule(rule_id: str, test_data: Dict[str, Any], agent = Depends(get_agent)):
        """Test a rule against sample data."""
        rule = agent.rule_engine.get_rule(rule_id)
        if not rule:
            raise HTTPException(status_code=404, detail="Rule not found")
        
        try:
            result = await agent.rule_engine.test_rule(rule, test_data)
            return {
                "rule_id": rule_id,
                "matched": result.matched,
                "confidence": result.confidence,
                "execution_time_ms": result.execution_time_ms,
                "context": result.context
            }
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))
    
    # Actions endpoints
    @app.get("/actions")
    async def get_actions(
        status: Optional[str] = None,
        agent = Depends(get_agent)
    ):
        """Get actions with optional status filter."""
        if status == "pending":
            actions = agent.get_pending_actions()
        elif status == "completed":
            actions = agent.completed_actions
        else:
            # Return all actions
            actions = {**agent.get_pending_actions(), **agent.completed_actions}
        
        return [action.to_dict() for action in actions.values()]
    
    @app.get("/actions/{action_id}")
    async def get_action(action_id: str, agent = Depends(get_agent)):
        """Get a specific action."""
        # Check pending actions first
        if action_id in agent.pending_actions:
            return agent.pending_actions[action_id].to_dict()
        
        # Check completed actions
        if action_id in agent.completed_actions:
            return agent.completed_actions[action_id].to_dict()
        
        raise HTTPException(status_code=404, detail="Action not found")
    
    @app.post("/actions/{action_id}/approve")
    async def approve_action(
        action_id: str,
        request: ActionApprovalRequest,
        background_tasks: BackgroundTasks,
        agent = Depends(get_agent)
    ):
        """Approve a pending action."""
        success = await agent.approve_action(action_id, request.approved_by, request.reason)
        if not success:
            raise HTTPException(status_code=404, detail="Action not found or already processed")
        
        return {"message": "Action approved successfully"}
    
    @app.post("/actions/{action_id}/reject")
    async def reject_action(
        action_id: str,
        request: ActionRejectionRequest,
        agent = Depends(get_agent)
    ):
        """Reject a pending action."""
        success = await agent.reject_action(action_id, request.rejected_by, request.reason)
        if not success:
            raise HTTPException(status_code=404, detail="Action not found or already processed")
        
        return {"message": "Action rejected successfully"}
    
    # Statistics endpoints
    @app.get("/statistics")
    async def get_statistics(agent = Depends(get_agent)):
        """Get comprehensive statistics."""
        return {
            "agent": agent.get_status(),
            "rule_engine": agent.rule_engine.get_statistics() if agent.rule_engine else {},
            "action_executor": agent.action_executor.get_statistics() if agent.action_executor else {},
            "llm_analyzer": agent.llm_analyzer.get_statistics() if agent.llm_analyzer else {},
            "ingestor_manager": agent.ingestor_manager.get_status() if agent.ingestor_manager else {}
        }
    
    @app.post("/statistics/clear")
    async def clear_statistics(agent = Depends(get_agent)):
        """Clear all statistics."""
        if agent.rule_engine:
            agent.rule_engine.clear_statistics()
        if agent.action_executor:
            agent.action_executor.clear_statistics()
        if agent.llm_analyzer:
            agent.llm_analyzer.clear_statistics()
        
        return {"message": "Statistics cleared successfully"}
    
    # Configuration endpoints
    @app.get("/config")
    async def get_config():
        """Get current configuration."""
        from ..config import config
        return config.model_dump()
    
    @app.post("/config/reload")
    async def reload_config(agent = Depends(get_agent)):
        """Reload configuration."""
        try:
            await agent._load_configuration()
            return {"message": "Configuration reloaded successfully"}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
    
    # Log sources endpoints
    @app.get("/log-sources")
    async def get_log_sources():
        """Get configured log sources."""
        from ..config import config
        return [source.model_dump() for source in config.log_sources]
    
    @app.post("/log-sources")
    async def add_log_source(source_config: Dict[str, Any], agent = Depends(get_agent)):
        """Add a new log source."""
        try:
            from ..config import LogSource
            from ..models import LogEntry
            
            # Create log source from config
            log_source = LogSource(**source_config)
            
            # Add to configuration
            from ..config import config
            config.log_sources.append(log_source)
            
            # Start monitoring if agent is running
            if agent.running:
                await agent.ingestor_manager.add_log_source(
                    log_source,
                    callback=agent._log_entry_callback
                )
            
            return log_source.model_dump()
            
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))
    
    # AI analysis endpoints
    @app.post("/analyze")
    async def analyze_log_entry(
        log_content: str,
        context: Optional[Dict[str, Any]] = None,
        agent = Depends(get_agent)
    ):
        """Analyze a log entry using AI."""
        try:
            from ..models import LogEntry
            
            # Create a temporary log entry for analysis
            log_entry = LogEntry(
                source="api_request",
                server="localhost",
                log_path="/api/analyze",
                content=log_content,
                raw_content=log_content
            )
            
            # Perform AI analysis
            analysis_result = await agent.llm_analyzer.analyze_log_entry(log_entry, context)
            return analysis_result
            
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
    
    @app.post("/patterns")
    async def analyze_patterns(
        log_entries: List[Dict[str, Any]],
        agent = Depends(get_agent)
    ):
        """Analyze patterns in multiple log entries."""
        try:
            from ..models import LogEntry
            
            # Convert to LogEntry objects
            entries = []
            for entry_data in log_entries:
                entry = LogEntry(
                    source=entry_data.get("source", "unknown"),
                    server=entry_data.get("server", "unknown"),
                    log_path=entry_data.get("log_path", "/unknown"),
                    content=entry_data.get("content", ""),
                    raw_content=entry_data.get("raw_content", "")
                )
                entries.append(entry)
            
            # Perform pattern analysis
            pattern_result = await agent.llm_analyzer.recognize_patterns(entries)
            return pattern_result
            
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
    
    # System management endpoints
    @app.post("/restart")
    async def restart_agent(agent = Depends(get_agent)):
        """Restart the monitoring agent."""
        try:
            await agent.stop()
            await agent.start()
            return {"message": "Agent restarted successfully"}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
    
    @app.post("/shutdown")
    async def shutdown_agent(agent = Depends(get_agent)):
        """Shutdown the monitoring agent."""
        try:
            await agent.stop()
            return {"message": "Agent shutdown successfully"}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
    
    return app 