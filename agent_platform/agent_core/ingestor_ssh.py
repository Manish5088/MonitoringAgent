"""
SSH-based log ingestor for agent-less log monitoring.
"""

import asyncio
import logging
from typing import AsyncGenerator, Dict, Optional, Callable
from datetime import datetime
import asyncssh
from dataclasses import dataclass

from ..config import LogSource, SSHConfig
from ..models.log_entry import LogEntry


@dataclass
class ConnectionState:
    """State of an SSH connection."""
    connected: bool = False
    last_heartbeat: Optional[datetime] = None
    error_count: int = 0
    reconnect_attempts: int = 0


class SSHLogIngestor:
    """SSH-based log ingestor for real-time log monitoring."""
    
    def __init__(self, log_source: LogSource, callback: Callable[[LogEntry], None]):
        self.log_source = log_source
        self.callback = callback
        self.connection_state = ConnectionState()
        self.connection: Optional[asyncssh.SSHClientConnection] = None
        self.logger = logging.getLogger(f"SSHIngestor.{log_source.name}")
        self.running = False
        self._task: Optional[asyncio.Task] = None
        
    async def start(self) -> None:
        """Start the log ingestion process."""
        self.running = True
        self._task = asyncio.create_task(self._ingest_loop())
        self.logger.info(f"Started SSH log ingestion for {self.log_source.name}")
        
    async def stop(self) -> None:
        """Stop the log ingestion process."""
        self.running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        await self._disconnect()
        self.logger.info(f"Stopped SSH log ingestion for {self.log_source.name}")
        
    async def _ingest_loop(self) -> None:
        """Main ingestion loop with reconnection logic."""
        while self.running:
            try:
                if not self.connection_state.connected:
                    await self._connect()
                    
                if self.connection_state.connected:
                    await self._tail_log()
                    
            except Exception as e:
                self.logger.error(f"Error in ingestion loop: {e}")
                self.connection_state.connected = False
                self.connection_state.error_count += 1
                
                # Exponential backoff for reconnection
                delay = min(30, 2 ** self.connection_state.reconnect_attempts)
                self.logger.info(f"Reconnecting in {delay} seconds...")
                await asyncio.sleep(delay)
                self.connection_state.reconnect_attempts += 1
                
    async def _connect(self) -> None:
        """Establish SSH connection to the remote server."""
        try:
            ssh_config = self.log_source.ssh_config
            
            # Prepare connection parameters
            conn_kwargs = {
                'host': ssh_config.hostname,
                'port': ssh_config.port,
                'username': ssh_config.username,
                'connect_timeout': ssh_config.timeout,
            }
            
            # Add authentication method
            if ssh_config.key_path:
                conn_kwargs['client_keys'] = [ssh_config.key_path]
            elif ssh_config.password:
                conn_kwargs['password'] = ssh_config.password
            else:
                raise ValueError("Either key_path or password must be provided")
                
            self.connection = await asyncssh.connect(**conn_kwargs)
            self.connection_state.connected = True
            self.connection_state.last_heartbeat = datetime.now()
            self.connection_state.error_count = 0
            self.connection_state.reconnect_attempts = 0
            
            self.logger.info(f"Connected to {ssh_config.hostname}:{ssh_config.port}")
            
        except Exception as e:
            self.logger.error(f"Failed to connect to {self.log_source.ssh_config.hostname}: {e}")
            self.connection_state.connected = False
            raise
            
    async def _disconnect(self) -> None:
        """Close SSH connection."""
        if self.connection:
            self.connection.close()
            await self.connection.wait_closed()
            self.connection = None
        self.connection_state.connected = False
        
    async def _tail_log(self) -> None:
        """Tail the log file and process new lines."""
        if not self.connection:
            raise RuntimeError("No SSH connection established")
            
        try:
            # Execute tail command
            tail_cmd = f"tail {self.log_source.tail_options} {self.log_source.log_path}"
            
            async with self.connection.create_session() as session:
                async with session.create_process(tail_cmd) as process:
                    self.logger.info(f"Started tailing {self.log_source.log_path}")
                    
                    async for line in process.stdout:
                        if not self.running:
                            break
                            
                        # Process the log line
                        await self._process_log_line(line.strip())
                        
                        # Update heartbeat
                        self.connection_state.last_heartbeat = datetime.now()
                        
        except Exception as e:
            self.logger.error(f"Error tailing log: {e}")
            self.connection_state.connected = False
            raise
            
    async def _process_log_line(self, line: str) -> None:
        """Process a single log line."""
        if not line:
            return
            
        try:
            # Create log entry
            log_entry = LogEntry(
                source=self.log_source.name,
                server=self.log_source.server,
                log_path=self.log_source.log_path,
                content=line,
                timestamp=datetime.now(),
                raw_content=line
            )
            
            # Call the callback function
            self.callback(log_entry)
            
        except Exception as e:
            self.logger.error(f"Error processing log line: {e}")
            
    async def get_connection_status(self) -> Dict:
        """Get current connection status."""
        return {
            "connected": self.connection_state.connected,
            "last_heartbeat": self.connection_state.last_heartbeat,
            "error_count": self.connection_state.error_count,
            "reconnect_attempts": self.connection_state.reconnect_attempts,
            "running": self.running
        }


class SSHLogIngestorManager:
    """Manager for multiple SSH log ingestors."""
    
    def __init__(self):
        self.ingestors: Dict[str, SSHLogIngestor] = {}
        self.logger = logging.getLogger("SSHIngestorManager")
        
    async def add_log_source(self, log_source: LogSource, callback: Callable[[LogEntry], None]) -> None:
        """Add a new log source for monitoring."""
        if log_source.name in self.ingestors:
            self.logger.warning(f"Log source {log_source.name} already exists")
            return
            
        ingestor = SSHLogIngestor(log_source, callback)
        self.ingestors[log_source.name] = ingestor
        await ingestor.start()
        
    async def remove_log_source(self, name: str) -> None:
        """Remove a log source from monitoring."""
        if name in self.ingestors:
            await self.ingestors[name].stop()
            del self.ingestors[name]
            
    async def stop_all(self) -> None:
        """Stop all log ingestors."""
        for ingestor in self.ingestors.values():
            await ingestor.stop()
        self.ingestors.clear()
        
    def get_status(self) -> Dict[str, Dict]:
        """Get status of all ingestors."""
        status = {}
        for name, ingestor in self.ingestors.items():
            status[name] = asyncio.run(ingestor.get_connection_status())
        return status 