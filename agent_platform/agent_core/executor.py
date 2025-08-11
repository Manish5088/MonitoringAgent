"""
Action executor for handling the execution of approved actions.
"""

import asyncio
import logging
import subprocess
import os
import json
import time
from typing import Dict, Any, Optional, Callable
from datetime import datetime
import uuid
import aiofiles
import aiohttp

from ..models import Action, ActionResult, ActionStatus, ActionType
from ..models.audit import AuditEntry, AuditType, AuditLevel


class ActionExecutor:
    """Executor for handling action execution with retry logic and error handling."""
    
    def __init__(self, audit_callback: Callable[[AuditEntry], None]):
        self.audit_callback = audit_callback
        self.logger = logging.getLogger("ActionExecutor")
        self.running_actions: Dict[str, asyncio.Task] = {}
        self.execution_stats = {
            "total_executions": 0,
            "successful_executions": 0,
            "failed_executions": 0,
            "average_execution_time_ms": 0.0
        }
        
    async def execute_action(self, action: Action) -> ActionResult:
        """Execute an action and return the result."""
        if action.status != ActionStatus.APPROVED:
            raise ValueError(f"Action {action.id} is not approved for execution")
            
        start_time = datetime.now()
        self.execution_stats["total_executions"] += 1
        
        try:
            # Mark action as running
            action.start_execution()
            
            # Execute based on action type
            if action.action_type == ActionType.COMMAND:
                result = await self._execute_command(action)
            elif action.action_type == ActionType.SCRIPT:
                result = await self._execute_script(action)
            elif action.action_type == ActionType.WEBHOOK:
                result = await self._execute_webhook(action)
            elif action.action_type == ActionType.ALERT:
                result = await self._execute_alert(action)
            elif action.action_type == ActionType.EMAIL:
                result = await self._execute_email(action)
            elif action.action_type == ActionType.SLACK:
                result = await self._execute_slack(action)
            else:
                result = await self._execute_custom(action)
                
            # Update action with result
            if result.success:
                action.complete_execution(result)
                self.execution_stats["successful_executions"] += 1
            else:
                action.fail_execution(result.stderr or "Action failed")
                self.execution_stats["failed_executions"] += 1
                
            # Create audit entry
            end_time = datetime.now()
            duration_ms = (end_time - start_time).total_seconds() * 1000
            audit_entry = AuditEntry.create_action_execution_audit(
                action.to_dict(), 
                result.to_dict(), 
                duration_ms
            )
            self.audit_callback(audit_entry)
            
            # Update statistics
            self._update_execution_stats(duration_ms)
            
            return result
            
        except Exception as e:
            self.logger.error(f"Error executing action {action.id}: {e}")
            self.execution_stats["failed_executions"] += 1
            
            # Create error result
            error_result = ActionResult(
                success=False,
                execution_time=(datetime.now() - start_time).total_seconds(),
                stderr=str(e)
            )
            
            action.fail_execution(str(e))
            
            # Create audit entry for error
            duration_ms = (datetime.now() - start_time).total_seconds() * 1000
            audit_entry = AuditEntry.create_error_audit({
                "id": str(uuid.uuid4()),
                "source_id": action.id,
                "source_type": "action",
                "error_type": "action_execution_error",
                "error_message": str(e),
                "description": f"Error executing action {action.name}",
                "context": {"action_type": action.action_type.value}
            })
            audit_entry.set_duration(duration_ms)
            self.audit_callback(audit_entry)
            
            return error_result
            
    async def _execute_command(self, action: Action) -> ActionResult:
        """Execute a shell command."""
        start_time = datetime.now()
        
        try:
            # Prepare command with parameters
            command = action.command
            if action.parameters:
                # Replace placeholders in command
                for key, value in action.parameters.items():
                    placeholder = f"${{{key}}}"
                    command = command.replace(placeholder, str(value))
                    
            # Execute command
            process = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=action.timeout
            )
            
            execution_time = (datetime.now() - start_time).total_seconds()
            success = process.returncode == 0
            
            return ActionResult(
                success=success,
                exit_code=process.returncode,
                stdout=stdout.decode('utf-8') if stdout else None,
                stderr=stderr.decode('utf-8') if stderr else None,
                execution_time=execution_time,
                data={"command": command}
            )
            
        except asyncio.TimeoutError:
            execution_time = (datetime.now() - start_time).total_seconds()
            return ActionResult(
                success=False,
                execution_time=execution_time,
                stderr=f"Command timed out after {action.timeout} seconds"
            )
            
    async def _execute_script(self, action: Action) -> ActionResult:
        """Execute a script file."""
        start_time = datetime.now()
        
        try:
            script_path = action.script_path
            if not os.path.exists(script_path):
                raise FileNotFoundError(f"Script not found: {script_path}")
                
            # Make script executable
            os.chmod(script_path, 0o755)
            
            # Prepare arguments
            args = [script_path]
            if action.parameters:
                for key, value in action.parameters.items():
                    args.extend([f"--{key}", str(value)])
                    
            # Execute script
            process = await asyncio.create_subprocess_exec(
                *args,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=action.timeout
            )
            
            execution_time = (datetime.now() - start_time).total_seconds()
            success = process.returncode == 0
            
            return ActionResult(
                success=success,
                exit_code=process.returncode,
                stdout=stdout.decode('utf-8') if stdout else None,
                stderr=stderr.decode('utf-8') if stderr else None,
                execution_time=execution_time,
                data={"script_path": script_path, "args": args}
            )
            
        except asyncio.TimeoutError:
            execution_time = (datetime.now() - start_time).total_seconds()
            return ActionResult(
                success=False,
                execution_time=execution_time,
                stderr=f"Script timed out after {action.timeout} seconds"
            )
            
    async def _execute_webhook(self, action: Action) -> ActionResult:
        """Execute a webhook call."""
        start_time = datetime.now()
        
        try:
            url = action.parameters.get("url")
            if not url:
                raise ValueError("Webhook URL is required")
                
            method = action.parameters.get("method", "POST")
            headers = action.parameters.get("headers", {})
            data = action.parameters.get("data", {})
            
            timeout = aiohttp.ClientTimeout(total=action.timeout)
            
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.request(
                    method=method,
                    url=url,
                    headers=headers,
                    json=data if method in ["POST", "PUT", "PATCH"] else None,
                    params=data if method == "GET" else None
                ) as response:
                    
                    response_text = await response.text()
                    execution_time = (datetime.now() - start_time).total_seconds()
                    success = 200 <= response.status < 300
                    
                    return ActionResult(
                        success=success,
                        exit_code=response.status,
                        stdout=response_text if success else None,
                        stderr=response_text if not success else None,
                        execution_time=execution_time,
                        data={
                            "url": url,
                            "method": method,
                            "status_code": response.status,
                            "headers": dict(response.headers)
                        }
                    )
                    
        except Exception as e:
            execution_time = (datetime.now() - start_time).total_seconds()
            return ActionResult(
                success=False,
                execution_time=execution_time,
                stderr=f"Webhook execution failed: {str(e)}"
            )
            
    async def _execute_alert(self, action: Action) -> ActionResult:
        """Execute an alert action."""
        start_time = datetime.now()
        
        try:
            # This is a placeholder for alert execution
            # In a real implementation, this would integrate with alerting systems
            alert_message = action.parameters.get("message", action.description or "Alert triggered")
            alert_level = action.parameters.get("level", "warning")
            
            # Simulate alert processing
            await asyncio.sleep(0.1)
            
            execution_time = (datetime.now() - start_time).total_seconds()
            
            return ActionResult(
                success=True,
                execution_time=execution_time,
                stdout=f"Alert sent: {alert_message} (Level: {alert_level})",
                data={
                    "alert_message": alert_message,
                    "alert_level": alert_level,
                    "timestamp": datetime.now().isoformat()
                }
            )
            
        except Exception as e:
            execution_time = (datetime.now() - start_time).total_seconds()
            return ActionResult(
                success=False,
                execution_time=execution_time,
                stderr=f"Alert execution failed: {str(e)}"
            )
            
    async def _execute_email(self, action: Action) -> ActionResult:
        """Execute an email action."""
        start_time = datetime.now()
        
        try:
            # This is a placeholder for email execution
            # In a real implementation, this would integrate with email services
            to_email = action.parameters.get("to")
            subject = action.parameters.get("subject", "Monitoring Alert")
            body = action.parameters.get("body", action.description or "Email alert")
            
            if not to_email:
                raise ValueError("Email recipient is required")
                
            # Simulate email sending
            await asyncio.sleep(0.2)
            
            execution_time = (datetime.now() - start_time).total_seconds()
            
            return ActionResult(
                success=True,
                execution_time=execution_time,
                stdout=f"Email sent to {to_email}: {subject}",
                data={
                    "to": to_email,
                    "subject": subject,
                    "body": body,
                    "timestamp": datetime.now().isoformat()
                }
            )
            
        except Exception as e:
            execution_time = (datetime.now() - start_time).total_seconds()
            return ActionResult(
                success=False,
                execution_time=execution_time,
                stderr=f"Email execution failed: {str(e)}"
            )
            
    async def _execute_slack(self, action: Action) -> ActionResult:
        """Execute a Slack notification action."""
        start_time = datetime.now()
        
        try:
            # This is a placeholder for Slack execution
            # In a real implementation, this would integrate with Slack API
            channel = action.parameters.get("channel", "#general")
            message = action.parameters.get("message", action.description or "Slack notification")
            
            # Simulate Slack API call
            await asyncio.sleep(0.1)
            
            execution_time = (datetime.now() - start_time).total_seconds()
            
            return ActionResult(
                success=True,
                execution_time=execution_time,
                stdout=f"Slack message sent to {channel}: {message}",
                data={
                    "channel": channel,
                    "message": message,
                    "timestamp": datetime.now().isoformat()
                }
            )
            
        except Exception as e:
            execution_time = (datetime.now() - start_time).total_seconds()
            return ActionResult(
                success=False,
                execution_time=execution_time,
                stderr=f"Slack execution failed: {str(e)}"
            )
            
    async def _execute_custom(self, action: Action) -> ActionResult:
        """Execute a custom action."""
        start_time = datetime.now()
        
        try:
            # This is a placeholder for custom action execution
            # In a real implementation, this would call custom handlers
            custom_type = action.parameters.get("custom_type", "unknown")
            
            # Simulate custom action processing
            await asyncio.sleep(0.1)
            
            execution_time = (datetime.now() - start_time).total_seconds()
            
            return ActionResult(
                success=True,
                execution_time=execution_time,
                stdout=f"Custom action executed: {custom_type}",
                data={
                    "custom_type": custom_type,
                    "parameters": action.parameters,
                    "timestamp": datetime.now().isoformat()
                }
            )
            
        except Exception as e:
            execution_time = (datetime.now() - start_time).total_seconds()
            return ActionResult(
                success=False,
                execution_time=execution_time,
                stderr=f"Custom action execution failed: {str(e)}"
            )
            
    def _update_execution_stats(self, duration_ms: float) -> None:
        """Update execution statistics."""
        current_avg = self.execution_stats["average_execution_time_ms"]
        total_execs = self.execution_stats["total_executions"]
        self.execution_stats["average_execution_time_ms"] = (
            (current_avg * (total_execs - 1) + duration_ms) / total_execs
        )
        
    def get_statistics(self) -> Dict[str, Any]:
        """Get execution statistics."""
        return {
            "execution_stats": self.execution_stats.copy(),
            "running_actions": len(self.running_actions)
        }
        
    def clear_statistics(self) -> None:
        """Clear execution statistics."""
        self.execution_stats = {
            "total_executions": 0,
            "successful_executions": 0,
            "failed_executions": 0,
            "average_execution_time_ms": 0.0
        } 