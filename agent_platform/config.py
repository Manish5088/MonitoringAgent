"""
Configuration management for the monitoring agent.
"""

from typing import Dict, List, Optional
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings
import os


class SSHConfig(BaseModel):
    """SSH connection configuration for remote servers."""
    hostname: str
    port: int = 22
    username: str
    key_path: Optional[str] = None
    password: Optional[str] = None
    timeout: int = 30
    retry_attempts: int = 3
    retry_delay: int = 5


class LogSource(BaseModel):
    """Configuration for a log source to monitor."""
    name: str
    server: str
    log_path: str
    ssh_config: SSHConfig
    enabled: bool = True
    tail_options: str = "-F"
    buffer_size: int = 1024


class LLMConfig(BaseModel):
    """LLM configuration for AI analysis."""
    provider: str = "ollama"  # ollama, openai, local
    model: str = "llama2"
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    temperature: float = 0.1
    max_tokens: int = 1000
    timeout: int = 30


class VectorStoreConfig(BaseModel):
    """Vector store configuration for memory and embeddings."""
    provider: str = "qdrant"
    host: str = "localhost"
    port: int = 6333
    collection_name: str = "monitoring_memory"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    dimension: int = 384


class DatabaseConfig(BaseModel):
    """Database configuration."""
    url: str = "sqlite:///./monitoring_agent.db"
    echo: bool = False
    pool_size: int = 10
    max_overflow: int = 20


class UIServerConfig(BaseModel):
    """UI server configuration."""
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = False
    cors_origins: List[str] = ["*"]
    secret_key: str = "your-secret-key-change-in-production"


class MonitoringConfig(BaseSettings):
    """Main configuration for the monitoring agent."""
    
    # Core settings
    agent_name: str = "monitoring-agent"
    log_level: str = "INFO"
    data_dir: str = "./data"
    
    # SSH and log sources
    log_sources: List[LogSource] = Field(default_factory=list)
    
    # AI and LLM
    llm_config: LLMConfig = Field(default_factory=LLMConfig)
    
    # Storage
    vector_store: VectorStoreConfig = Field(default_factory=VectorStoreConfig)
    database: DatabaseConfig = Field(default_factory=DatabaseConfig)
    
    # UI and API
    ui_server: UIServerConfig = Field(default_factory=UIServerConfig)
    
    # Monitoring settings
    check_interval: int = 5  # seconds
    max_concurrent_connections: int = 10
    alert_threshold: int = 100  # max alerts per minute
    
    # Security
    require_approval: bool = True
    max_auto_actions: int = 5  # max auto-executed actions per hour
    audit_log_retention_days: int = 90
    
    # Learning and adaptation
    enable_learning: bool = True
    memory_size: int = 10000  # max memory entries
    similarity_threshold: float = 0.8
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


# Global configuration instance
config = MonitoringConfig()


def load_config_from_file(config_path: str) -> MonitoringConfig:
    """Load configuration from a YAML file."""
    import yaml
    
    if os.path.exists(config_path):
        with open(config_path, 'r') as f:
            config_data = yaml.safe_load(f)
        
        # Update the global config
        for key, value in config_data.items():
            if hasattr(config, key):
                setattr(config, key, value)
    
    return config


def save_config_to_file(config_path: str) -> None:
    """Save current configuration to a YAML file."""
    import yaml
    
    config_data = config.model_dump()
    
    with open(config_path, 'w') as f:
        yaml.dump(config_data, f, default_flow_style=False, indent=2) 