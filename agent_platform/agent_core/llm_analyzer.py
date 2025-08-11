"""
LLM analyzer for AI-driven log analysis and action suggestions.
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime
import json
import uuid

from langchain.llms import Ollama
from langchain.chat_models import ChatOpenAI
from langchain.schema import HumanMessage, SystemMessage
from langchain.embeddings import HuggingFaceEmbeddings
from sentence_transformers import SentenceTransformer

from ..config import config
from ..models import LogEntry, Rule, Action, ActionType
from ..models.audit import AuditEntry, AuditType


class LLMAnalyzer:
    """AI-driven analyzer for log entries using LLMs."""
    
    def __init__(self, audit_callback: Optional[callable] = None):
        self.audit_callback = audit_callback
        self.logger = logging.getLogger("LLMAnalyzer")
        
        # Initialize LLM based on configuration
        self.llm = self._initialize_llm()
        
        # Initialize embeddings
        self.embeddings = self._initialize_embeddings()
        
        # Analysis statistics
        self.analysis_stats = {
            "total_analyses": 0,
            "successful_analyses": 0,
            "failed_analyses": 0,
            "average_analysis_time_ms": 0.0
        }
        
        # System prompts for different analysis types
        self.system_prompts = {
            "log_analysis": """You are an expert system administrator and log analyst. 
            Analyze the provided log entry and determine:
            1. The severity level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
            2. The root cause or issue
            3. Potential impact on the system
            4. Recommended actions to resolve or mitigate the issue
            
            Respond in JSON format with the following structure:
            {
                "severity": "ERROR",
                "root_cause": "Brief description of the root cause",
                "impact": "Description of potential impact",
                "recommended_actions": [
                    {
                        "action_type": "command|script|alert|webhook|email|slack",
                        "name": "Action name",
                        "description": "Action description",
                        "command": "Command to execute (if applicable)",
                        "parameters": {},
                        "priority": 1-10,
                        "approval_required": true/false
                    }
                ],
                "confidence": 0.0-1.0,
                "explanation": "Brief explanation of the analysis"
            }""",
            
            "pattern_recognition": """You are an expert at recognizing patterns in system logs.
            Analyze the provided log entries and identify:
            1. Recurring patterns or anomalies
            2. Potential system issues or trends
            3. Recommended monitoring rules
            
            Respond in JSON format with the following structure:
            {
                "patterns": [
                    {
                        "pattern_type": "error_spike|performance_degradation|security_issue|etc",
                        "description": "Pattern description",
                        "frequency": "how often this pattern occurs",
                        "severity": "LOW|MEDIUM|HIGH|CRITICAL",
                        "recommended_rule": {
                            "name": "Rule name",
                            "pattern": "regex or keyword pattern",
                            "actions": [...]
                        }
                    }
                ],
                "confidence": 0.0-1.0
            }""",
            
            "action_optimization": """You are an expert at optimizing system actions and remediation steps.
            Analyze the provided action and its context to suggest improvements:
            1. More efficient alternatives
            2. Additional safety checks
            3. Better error handling
            4. Performance optimizations
            
            Respond in JSON format with the following structure:
            {
                "current_action_analysis": {
                    "effectiveness": 0.0-1.0,
                    "risks": ["list of potential risks"],
                    "improvements": ["list of suggested improvements"]
                },
                "optimized_actions": [
                    {
                        "action_type": "command|script|alert|webhook|email|slack",
                        "name": "Optimized action name",
                        "description": "Action description",
                        "command": "Command to execute (if applicable)",
                        "parameters": {},
                        "improvements": ["list of improvements made"]
                    }
                ],
                "confidence": 0.0-1.0
            }"""
        }
        
    def _initialize_llm(self):
        """Initialize the LLM based on configuration."""
        try:
            llm_config = config.llm_config
            
            if llm_config.provider == "ollama":
                return Ollama(
                    model=llm_config.model,
                    temperature=llm_config.temperature,
                    timeout=llm_config.timeout
                )
            elif llm_config.provider == "openai":
                return ChatOpenAI(
                    model=llm_config.model,
                    temperature=llm_config.temperature,
                    max_tokens=llm_config.max_tokens,
                    api_key=llm_config.api_key,
                    base_url=llm_config.base_url
                )
            else:
                self.logger.warning(f"Unknown LLM provider: {llm_config.provider}, using Ollama as fallback")
                return Ollama(model="llama2")
                
        except Exception as e:
            self.logger.error(f"Failed to initialize LLM: {e}")
            # Return a mock LLM for fallback
            return self._create_mock_llm()
            
    def _create_mock_llm(self):
        """Create a mock LLM for fallback when real LLM is unavailable."""
        class MockLLM:
            async def ainvoke(self, messages, **kwargs):
                # Return a basic analysis response
                return {
                    "severity": "INFO",
                    "root_cause": "Unable to analyze - LLM unavailable",
                    "impact": "Limited analysis capability",
                    "recommended_actions": [],
                    "confidence": 0.1,
                    "explanation": "LLM service unavailable, using fallback analysis"
                }
        return MockLLM()
        
    def _initialize_embeddings(self):
        """Initialize the embeddings model."""
        try:
            embedding_model = config.vector_store.embedding_model
            return SentenceTransformer(embedding_model)
        except Exception as e:
            self.logger.error(f"Failed to initialize embeddings: {e}")
            return None
            
    async def analyze_log_entry(self, log_entry: LogEntry, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Analyze a log entry using AI."""
        start_time = datetime.now()
        analysis_id = str(uuid.uuid4())
        
        try:
            self.analysis_stats["total_analyses"] += 1
            
            # Prepare the analysis prompt
            prompt = self._create_log_analysis_prompt(log_entry, context)
            
            # Get LLM response
            if hasattr(self.llm, 'ainvoke'):
                response = await self.llm.ainvoke([prompt])
            else:
                response = await asyncio.to_thread(self.llm.invoke, [prompt])
                
            # Parse the response
            analysis_result = self._parse_llm_response(response)
            
            # Add metadata
            analysis_result.update({
                "analysis_id": analysis_id,
                "log_entry_id": log_entry.id,
                "timestamp": datetime.now().isoformat(),
                "model_used": config.llm_config.model,
                "context": context or {}
            })
            
            # Update log entry with AI analysis
            log_entry.set_ai_analysis(analysis_result)
            
            # Create audit entry
            end_time = datetime.now()
            duration_ms = (end_time - start_time).total_seconds() * 1000
            
            if self.audit_callback:
                audit_entry = AuditEntry.create_ai_analysis_audit({
                    "id": analysis_id,
                    "source_id": log_entry.id,
                    "source_type": "log_entry",
                    "content_type": "log_analysis",
                    "confidence": analysis_result.get("confidence", 0.0),
                    "model": config.llm_config.model,
                    "tokens_used": len(prompt.content) // 4,  # Rough estimate
                    "context": context or {}
                }, duration_ms)
                self.audit_callback(audit_entry)
                
            # Update statistics
            self.analysis_stats["successful_analyses"] += 1
            self._update_analysis_stats(duration_ms)
            
            return analysis_result
            
        except Exception as e:
            self.logger.error(f"Error analyzing log entry {log_entry.id}: {e}")
            self.analysis_stats["failed_analyses"] += 1
            
            # Create error result
            error_result = {
                "analysis_id": analysis_id,
                "log_entry_id": log_entry.id,
                "error": str(e),
                "severity": "UNKNOWN",
                "confidence": 0.0,
                "timestamp": datetime.now().isoformat()
            }
            
            # Create audit entry for error
            if self.audit_callback:
                audit_entry = AuditEntry.create_error_audit({
                    "id": str(uuid.uuid4()),
                    "source_id": log_entry.id,
                    "source_type": "log_entry",
                    "error_type": "ai_analysis_error",
                    "error_message": str(e),
                    "description": f"AI analysis failed for log entry {log_entry.id}",
                    "context": {"analysis_id": analysis_id}
                })
                self.audit_callback(audit_entry)
                
            return error_result
            
    def _create_log_analysis_prompt(self, log_entry: LogEntry, context: Optional[Dict[str, Any]] = None) -> SystemMessage:
        """Create a prompt for log analysis."""
        system_prompt = self.system_prompts["log_analysis"]
        
        # Build the user message
        user_content = f"""
        Log Entry Details:
        - Source: {log_entry.source}
        - Server: {log_entry.server}
        - Log Path: {log_entry.log_path}
        - Content: {log_entry.content}
        - Timestamp: {log_entry.timestamp}
        """
        
        if context:
            user_content += f"\nContext: {json.dumps(context, indent=2)}"
            
        return SystemMessage(content=system_prompt), HumanMessage(content=user_content)
        
    def _parse_llm_response(self, response) -> Dict[str, Any]:
        """Parse the LLM response into a structured format."""
        try:
            # Extract content from response
            if hasattr(response, 'content'):
                content = response.content
            elif hasattr(response, 'text'):
                content = response.text
            else:
                content = str(response)
                
            # Try to parse as JSON
            if isinstance(content, str):
                # Look for JSON in the response
                start_idx = content.find('{')
                end_idx = content.rfind('}') + 1
                
                if start_idx != -1 and end_idx != 0:
                    json_str = content[start_idx:end_idx]
                    return json.loads(json_str)
                else:
                    # Fallback: create structured response from text
                    return self._create_fallback_analysis(content)
            else:
                return content
                
        except json.JSONDecodeError as e:
            self.logger.warning(f"Failed to parse LLM response as JSON: {e}")
            return self._create_fallback_analysis(str(response))
            
    def _create_fallback_analysis(self, content: str) -> Dict[str, Any]:
        """Create a fallback analysis when JSON parsing fails."""
        # Simple keyword-based analysis
        content_lower = content.lower()
        
        severity = "INFO"
        if any(word in content_lower for word in ["error", "failed", "exception", "critical"]):
            severity = "ERROR"
        elif any(word in content_lower for word in ["warning", "warn"]):
            severity = "WARNING"
        elif any(word in content_lower for word in ["debug"]):
            severity = "DEBUG"
            
        return {
            "severity": severity,
            "root_cause": "Unable to determine root cause from LLM response",
            "impact": "Unknown impact",
            "recommended_actions": [],
            "confidence": 0.3,
            "explanation": f"Fallback analysis based on LLM response: {content[:200]}..."
        }
        
    async def recognize_patterns(self, log_entries: List[LogEntry]) -> Dict[str, Any]:
        """Recognize patterns in multiple log entries."""
        start_time = datetime.now()
        
        try:
            # Prepare pattern recognition prompt
            system_prompt = self.system_prompts["pattern_recognition"]
            
            # Create summary of log entries
            log_summary = []
            for entry in log_entries[:10]:  # Limit to first 10 entries for performance
                log_summary.append({
                    "content": entry.content,
                    "timestamp": entry.timestamp.isoformat(),
                    "severity": entry.log_level.value if entry.log_level else "UNKNOWN"
                })
                
            user_content = f"Analyze these log entries for patterns:\n{json.dumps(log_summary, indent=2)}"
            
            # Get LLM response
            if hasattr(self.llm, 'ainvoke'):
                response = await self.llm.ainvoke([SystemMessage(content=system_prompt), HumanMessage(content=user_content)])
            else:
                response = await asyncio.to_thread(self.llm.invoke, [SystemMessage(content=system_prompt), HumanMessage(content=user_content)])
                
            # Parse response
            pattern_result = self._parse_llm_response(response)
            
            # Add metadata
            pattern_result.update({
                "analysis_id": str(uuid.uuid4()),
                "log_entries_analyzed": len(log_entries),
                "timestamp": datetime.now().isoformat()
            })
            
            return pattern_result
            
        except Exception as e:
            self.logger.error(f"Error recognizing patterns: {e}")
            return {
                "patterns": [],
                "confidence": 0.0,
                "error": str(e)
            }
            
    async def optimize_action(self, action: Action, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Optimize an action using AI."""
        start_time = datetime.now()
        
        try:
            # Prepare action optimization prompt
            system_prompt = self.system_prompts["action_optimization"]
            
            # Create action description
            action_desc = {
                "name": action.name,
                "type": action.action_type.value,
                "command": action.command,
                "script_path": action.script_path,
                "parameters": action.parameters,
                "timeout": action.timeout,
                "priority": action.priority
            }
            
            user_content = f"Optimize this action:\n{json.dumps(action_desc, indent=2)}"
            if context:
                user_content += f"\nContext: {json.dumps(context, indent=2)}"
                
            # Get LLM response
            if hasattr(self.llm, 'ainvoke'):
                response = await self.llm.ainvoke([SystemMessage(content=system_prompt), HumanMessage(content=user_content)])
            else:
                response = await asyncio.to_thread(self.llm.invoke, [SystemMessage(content=system_prompt), HumanMessage(content=user_content)])
                
            # Parse response
            optimization_result = self._parse_llm_response(response)
            
            # Add metadata
            optimization_result.update({
                "analysis_id": str(uuid.uuid4()),
                "action_id": action.id,
                "timestamp": datetime.now().isoformat()
            })
            
            return optimization_result
            
        except Exception as e:
            self.logger.error(f"Error optimizing action {action.id}: {e}")
            return {
                "current_action_analysis": {"effectiveness": 0.5, "risks": [], "improvements": []},
                "optimized_actions": [],
                "confidence": 0.0,
                "error": str(e)
            }
            
    def generate_embedding(self, text: str) -> Optional[List[float]]:
        """Generate embedding for text."""
        try:
            if self.embeddings:
                return self.embeddings.encode(text).tolist()
            return None
        except Exception as e:
            self.logger.error(f"Error generating embedding: {e}")
            return None
            
    def _update_analysis_stats(self, duration_ms: float) -> None:
        """Update analysis statistics."""
        current_avg = self.analysis_stats["average_analysis_time_ms"]
        total_analyses = self.analysis_stats["total_analyses"]
        self.analysis_stats["average_analysis_time_ms"] = (
            (current_avg * (total_analyses - 1) + duration_ms) / total_analyses
        )
        
    def get_statistics(self) -> Dict[str, Any]:
        """Get analysis statistics."""
        return {
            "analysis_stats": self.analysis_stats.copy(),
            "llm_provider": config.llm_config.provider,
            "llm_model": config.llm_config.model,
            "embeddings_model": config.vector_store.embedding_model if self.embeddings else None
        }
        
    def clear_statistics(self) -> None:
        """Clear analysis statistics."""
        self.analysis_stats = {
            "total_analyses": 0,
            "successful_analyses": 0,
            "failed_analyses": 0,
            "average_analysis_time_ms": 0.0
        } 