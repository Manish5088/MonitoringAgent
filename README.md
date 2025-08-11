# Real-Time Monitoring Production-Ready Agent

A comprehensive, production-ready monitoring agent that provides real-time log monitoring, AI-driven analysis, and automated remediation with human-in-the-loop approval workflows.

## 🚀 Features

- **Agent-less Monitoring**: Secure SSH-based log ingestion without installing agents on monitored servers
- **Real-time Processing**: Near real-time log analysis and rule evaluation
- **AI-Powered Analysis**: LLM-driven log analysis and pattern recognition
- **Dynamic Rule Engine**: Configurable rules with regex, keyword, and metric-based matching
- **Action Automation**: Execute commands, scripts, alerts, webhooks, and custom actions
- **Human-in-the-Loop**: Approval workflows for critical actions
- **Learning & Adaptation**: AI agents that learn from historical data and improve over time
- **Vector Memory**: Embedding-based memory for similarity search and pattern recognition
- **Comprehensive Auditing**: Full audit trail of all system activities
- **Modern Web UI**: Real-time dashboard for monitoring and management
- **RESTful API**: Complete API for integration and automation

## 🏗️ Architecture

```
┌────────────────────────────────────────────┐
│           Agentic AI Control Layer         │
│  - Context Tracker                         │
│  - Memory Store (Logs + Outcomes + Rules)  │
│  - Goal Optimizer                          │
└────────────────────────────────────────────┘
         ▲                ▲               
         │                │
         │                ▼
┌──────────────┐     ┌────────────────────────┐
│  LLM Module  │     │ Observation Handler    │
│  - Log Class │     │ - Real-time Log Parser │
│  - Planner   │     │ - Event Correlator     │
└──────────────┘     └────────────────────────┘
         │                          │
         ▼                          ▼
┌───────────────────┐     ┌────────────────────────┐
│ Action Recommender│     │ Human Feedback Tracker │
└───────────────────┘     └────────────────────────┘
```

## 📋 Prerequisites

- Python 3.9+
- SSH access to monitored servers
- Optional: Ollama for local LLM support
- Optional: Qdrant for vector storage

## 🛠️ Installation

1. **Clone the repository**:
   ```bash
   git clone <repository-url>
   cd MonitoringAgent
   ```

2. **Install dependencies**:
   ```bash
   pip install -e .
   ```

3. **Configure the agent**:
   ```bash
   cp config.example.yaml config.yaml
   # Edit config.yaml with your settings
   ```

4. **Start the agent**:
   ```bash
   python -m agent_platform.main
   ```

## ⚙️ Configuration

The agent is configured via `config.yaml` or environment variables. Key configuration sections:

### Log Sources
```yaml
log_sources:
  - name: "web-server-logs"
    server: "web-server-01"
    log_path: "/var/log/nginx/access.log"
    ssh_config:
      hostname: "192.168.1.100"
      username: "monitor"
      key_path: "/path/to/ssh/key"
```

### LLM Configuration
```yaml
llm_config:
  provider: "ollama"  # or "openai"
  model: "llama2"
  temperature: 0.1
  max_tokens: 1000
```

### Vector Store
```yaml
vector_store:
  provider: "qdrant"
  host: "localhost"
  port: 6333
  collection_name: "monitoring_memory"
```

## 🎯 Usage Examples

### Basic Rule Configuration

```yaml
# Example rule for disk cleanup
id: "disk_cleanup"
name: "Disk Usage Cleanup"
rule_type: "metric"
conditions:
  disk_usage:
    operator: ">"
    threshold: 80
actions:
  - type: "command"
    name: "Clean /tmp directory"
    command: "find /tmp -type f -mtime +7 -delete"
    approval_required: true
```

### AI-Generated Rules

The agent can automatically generate rules based on AI analysis:

```python
# The agent will analyze logs and suggest rules like:
{
    "id": "ai_rule_error_spike",
    "name": "Error Spike Detection",
    "rule_type": "ai_generated",
    "pattern": "ERROR.*connection.*timeout",
    "actions": [
        {
            "type": "alert",
            "name": "Connection Timeout Alert",
            "parameters": {"level": "warning"}
        }
    ]
}
```

## 🔌 API Endpoints

The agent provides a comprehensive REST API:

### Rules Management
- `GET /rules` - List all rules
- `POST /rules` - Create a new rule
- `PUT /rules/{rule_id}` - Update a rule
- `DELETE /rules/{rule_id}` - Delete a rule
- `POST /rules/{rule_id}/test` - Test a rule

### Actions Management
- `GET /actions` - List actions
- `GET /actions/{action_id}` - Get action details
- `POST /actions/{action_id}/approve` - Approve action
- `POST /actions/{action_id}/reject` - Reject action

### AI Analysis
- `POST /analyze` - Analyze a log entry
- `POST /patterns` - Analyze patterns in multiple logs

### System Management
- `GET /status` - Get agent status
- `GET /statistics` - Get comprehensive statistics
- `POST /restart` - Restart the agent

## 🧠 AI Capabilities

### Log Analysis
The agent uses LLMs to:
- Determine log severity levels
- Identify root causes
- Assess potential impact
- Recommend remediation actions

### Pattern Recognition
- Detect recurring patterns in logs
- Identify anomalies and trends
- Suggest new monitoring rules
- Learn from historical incidents

### Action Optimization
- Analyze action effectiveness
- Suggest improvements
- Identify potential risks
- Optimize execution parameters

## 🔒 Security Features

- **SSH Key Authentication**: Secure access to monitored servers
- **Action Approval Workflows**: Human oversight for critical actions
- **Audit Logging**: Complete audit trail of all activities
- **Rate Limiting**: Prevent excessive rule matches
- **Input Validation**: Validate all configurations and inputs

## 📊 Monitoring & Observability

### Metrics
- Log entries processed per second
- Rule evaluation performance
- Action execution success rates
- AI analysis accuracy

### Logging
- Structured logging with different levels
- Audit trail for compliance
- Performance metrics
- Error tracking and debugging

### Health Checks
- Component health monitoring
- Connection status to monitored servers
- LLM service availability
- Vector store connectivity

## 🚀 Deployment

### Docker Deployment
```dockerfile
FROM python:3.9-slim

WORKDIR /app
COPY . .

RUN pip install -e .

EXPOSE 8000
CMD ["python", "-m", "agent_platform.main"]
```

### Kubernetes Deployment
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: monitoring-agent
spec:
  replicas: 1
  selector:
    matchLabels:
      app: monitoring-agent
  template:
    metadata:
      labels:
        app: monitoring-agent
    spec:
      containers:
      - name: monitoring-agent
        image: monitoring-agent:latest
        ports:
        - containerPort: 8000
        env:
        - name: CONFIG_PATH
          value: "/app/config.yaml"
```

## 🔧 Development

### Project Structure
```
agent_platform/
├── agent_core/           # Core monitoring components
│   ├── ingestor_ssh.py   # SSH log ingestion
│   ├── rule_engine.py    # Rule evaluation engine
│   ├── executor.py       # Action execution
│   └── llm_analyzer.py   # AI analysis
├── models/               # Data models
├── ui_backend/           # FastAPI backend
├── config.py            # Configuration management
└── main.py              # Application entry point
```

### Running Tests
```bash
pytest tests/
```

### Code Quality
```bash
black agent_platform/
isort agent_platform/
flake8 agent_platform/
mypy agent_platform/
```

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🆘 Support

For support and questions:
- Create an issue in the repository
- Check the documentation
- Review the configuration examples

## 🔮 Roadmap

- [ ] WebSocket support for real-time updates
- [ ] Advanced pattern recognition algorithms
- [ ] Integration with popular monitoring tools
- [ ] Machine learning model training
- [ ] Multi-tenant support
- [ ] Advanced visualization dashboards
- [ ] Mobile application
- [ ] Plugin system for custom actions 