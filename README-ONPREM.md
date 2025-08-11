# On-Premise Monitoring Agent - VM Deployment Guide

This guide covers deploying the Real-Time Monitoring Agent on any Linux VM for on-premise use.

## 🏢 Overview

The monitoring agent is designed to run completely on-premise with minimal external dependencies. It can monitor multiple servers via SSH without requiring agent installation on monitored systems.

## 📋 Prerequisites

### System Requirements
- **OS**: Linux (Ubuntu 20.04+, CentOS 8+, RHEL 8+, Debian 11+)
- **CPU**: 2+ cores (4+ recommended for AI features)
- **RAM**: 4GB minimum (8GB+ recommended for AI features)
- **Storage**: 20GB+ available space
- **Network**: SSH access to monitored servers

### Software Requirements
- Python 3.9+
- SSH client
- curl, git
- Docker (optional, for Qdrant)

## 🚀 Quick Start

### 1. Automated Installation

```bash
# Clone or download the monitoring agent
git clone <repository-url>
cd MonitoringAgent

# Make scripts executable
chmod +x install.sh setup-onprem.sh

# Run automated installation
./install.sh
```

### 2. Manual Installation

```bash
# Install system dependencies
sudo apt-get update
sudo apt-get install -y python3 python3-pip python3-venv curl git openssh-client

# Create application directory
sudo mkdir -p /opt/monitoring-agent
sudo chown $USER:$USER /opt/monitoring-agent

# Copy application files
cp -r . /opt/monitoring-agent/
cd /opt/monitoring-agent

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install Python dependencies
pip install -e .

# Create necessary directories
mkdir -p data logs ssh-keys
```

## 🔧 Configuration

### 1. Basic Configuration

Copy the on-premise configuration template:

```bash
cp config.onprem.yaml config.yaml
nano config.yaml
```

### 2. Update Server Details

Edit `config.yaml` and update the log sources section:

```yaml
log_sources:
  - name: "web-server-logs"
    server: "web-server-01"
    log_path: "/var/log/nginx/access.log"
    ssh_config:
      hostname: "192.168.1.100"  # Your server IP
      username: "monitor"        # Your SSH user
      key_path: "/opt/monitoring-agent/ssh-keys/id_rsa"
```

### 3. SSH Key Setup

```bash
# Generate SSH key pair
ssh-keygen -t rsa -b 4096 -f /opt/monitoring-agent/ssh-keys/id_rsa -N ""

# Copy public key to monitored servers
ssh-copy-id -i /opt/monitoring-agent/ssh-keys/id_rsa.pub user@server
```

## 🤖 AI Services Setup (Optional)

### Ollama (Local LLM)

For AI-powered log analysis and pattern recognition:

```bash
# Install Ollama
curl -fsSL https://ollama.ai/install.sh | sh

# Start Ollama service
sudo systemctl enable ollama
sudo systemctl start ollama

# Download models
ollama pull llama2
ollama pull mistral
```

### Qdrant (Vector Database)

For AI memory and pattern learning:

#### Option 1: Docker (Recommended)
```bash
# Run Qdrant with Docker
docker run -d \
  --name qdrant \
  -p 6333:6333 \
  -p 6334:6334 \
  -v /opt/qdrant/storage:/qdrant/storage \
  qdrant/qdrant
```

#### Option 2: Manual Installation
```bash
# Download Qdrant binary
wget -O qdrant https://github.com/qdrant/qdrant/releases/download/v1.7.4/qdrant-x86_64-unknown-linux-gnu
chmod +x qdrant
sudo mv qdrant /usr/local/bin/

# Create systemd service
sudo tee /etc/systemd/system/qdrant.service > /dev/null <<EOF
[Unit]
Description=Qdrant Vector Database
After=network.target

[Service]
Type=simple
User=$USER
ExecStart=/usr/local/bin/qdrant
WorkingDirectory=/opt/qdrant
Restart=always

[Install]
WantedBy=multi-user.target
EOF

# Start Qdrant
sudo mkdir -p /opt/qdrant
sudo chown $USER:$USER /opt/qdrant
sudo systemctl daemon-reload
sudo systemctl enable qdrant
sudo systemctl start qdrant
```

## 🚀 Starting the Agent

### 1. Create Systemd Service

```bash
sudo tee /etc/systemd/system/monitoring-agent.service > /dev/null <<EOF
[Unit]
Description=Real-Time Monitoring Agent
After=network.target

[Service]
Type=simple
User=$USER
WorkingDirectory=/opt/monitoring-agent
Environment=PATH=/opt/monitoring-agent/venv/bin
ExecStart=/opt/monitoring-agent/venv/bin/python -m agent_platform.main
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF
```

### 2. Start the Service

```bash
sudo systemctl daemon-reload
sudo systemctl enable monitoring-agent
sudo systemctl start monitoring-agent
```

### 3. Check Status

```bash
sudo systemctl status monitoring-agent
sudo journalctl -u monitoring-agent -f
```

## 🔥 Firewall Configuration

Configure your firewall to allow necessary ports:

```bash
# UFW (Ubuntu)
sudo ufw allow 8000/tcp comment "Monitoring Agent Web UI"
sudo ufw allow 6333/tcp comment "Qdrant Vector Database"
sudo ufw allow 11434/tcp comment "Ollama LLM Service"

# Firewalld (CentOS/RHEL)
sudo firewall-cmd --permanent --add-port=8000/tcp
sudo firewall-cmd --permanent --add-port=6333/tcp
sudo firewall-cmd --permanent --add-port=11434/tcp
sudo firewall-cmd --reload
```

## 📊 Access Points

Once running, access the services at:

- **Monitoring Agent UI**: `http://your-vm-ip:8000`
- **API Documentation**: `http://your-vm-ip:8000/docs`
- **Qdrant Dashboard**: `http://your-vm-ip:6333/dashboard`
- **Ollama API**: `http://your-vm-ip:11434`

## 🔧 Service Management

### Monitoring Agent
```bash
sudo systemctl start monitoring-agent
sudo systemctl stop monitoring-agent
sudo systemctl restart monitoring-agent
sudo systemctl status monitoring-agent
```

### Ollama
```bash
sudo systemctl start ollama
sudo systemctl stop ollama
sudo systemctl restart ollama
```

### Qdrant (Manual Install)
```bash
sudo systemctl start qdrant
sudo systemctl stop qdrant
sudo systemctl restart qdrant
```

### Qdrant (Docker)
```bash
docker start qdrant
docker stop qdrant
docker restart qdrant
```

## 📋 Configuration Options

### Environment Variables

You can override configuration using environment variables:

```bash
export MONITORING_AGENT_LOG_LEVEL=DEBUG
export MONITORING_AGENT_UI_SERVER_PORT=8080
export MONITORING_AGENT_LLM_CONFIG_PROVIDER=ollama
export MONITORING_AGENT_LLM_CONFIG_MODEL=llama2
```

### Configuration File Structure

```yaml
# Core settings
agent_name: "onprem-monitoring-agent"
log_level: "INFO"
data_dir: "/opt/monitoring-agent/data"

# Log sources
log_sources:
  - name: "server-name"
    server: "server-hostname"
    log_path: "/path/to/log/file"
    ssh_config:
      hostname: "server-ip"
      username: "ssh-user"
      key_path: "/opt/monitoring-agent/ssh-keys/id_rsa"

# AI configuration
llm_config:
  provider: "ollama"  # or "openai"
  model: "llama2"
  
vector_store:
  provider: "qdrant"  # or "sqlite"
  host: "localhost"
  port: 6333

# UI server
ui_server:
  host: "0.0.0.0"
  port: 8000
```

## 🔍 Monitoring and Troubleshooting

### Log Files

- **Application logs**: `/opt/monitoring-agent/logs/`
- **System logs**: `sudo journalctl -u monitoring-agent -f`
- **SSH logs**: `/var/log/auth.log`

### Health Checks

```bash
# Check monitoring agent
curl http://localhost:8000/health

# Check Qdrant
curl http://localhost:6333/collections

# Check Ollama
curl http://localhost:11434/api/tags
```

### Common Issues

#### SSH Connection Issues
```bash
# Test SSH connection manually
ssh -i /opt/monitoring-agent/ssh-keys/id_rsa user@server

# Check SSH key permissions
chmod 600 /opt/monitoring-agent/ssh-keys/id_rsa
chmod 644 /opt/monitoring-agent/ssh-keys/id_rsa.pub
```

#### Port Conflicts
```bash
# Check what's using port 8000
sudo netstat -tlnp | grep :8000

# Change port in config.yaml
ui_server:
  port: 8080
```

#### Permission Issues
```bash
# Fix ownership
sudo chown -R $USER:$USER /opt/monitoring-agent

# Fix permissions
chmod 755 /opt/monitoring-agent
chmod 600 /opt/monitoring-agent/ssh-keys/id_rsa
```

## 🔒 Security Considerations

### SSH Security
- Use SSH keys instead of passwords
- Restrict SSH access to monitoring user only
- Use non-standard SSH ports if possible
- Regularly rotate SSH keys

### Network Security
- Configure firewall rules appropriately
- Use VPN for remote access if needed
- Restrict access to monitoring UI by IP if possible

### Application Security
- Change default secret keys in configuration
- Use HTTPS in production (configure reverse proxy)
- Regularly update dependencies
- Monitor audit logs

## 📈 Scaling Considerations

### Multiple VMs
- Deploy monitoring agent on dedicated VM
- Use load balancer for multiple agent instances
- Configure shared database for persistence

### High Availability
- Use database clustering for Qdrant
- Implement agent failover mechanisms
- Set up monitoring for the monitoring agent itself

### Performance Tuning
- Adjust `max_concurrent_connections` based on VM resources
- Tune `check_interval` for your monitoring needs
- Configure appropriate log rotation policies

## 🆘 Support

For issues and troubleshooting:

1. Check the logs: `sudo journalctl -u monitoring-agent -f`
2. Verify configuration: `python -m agent_platform.main --validate-config`
3. Test SSH connections manually
4. Check service status: `sudo systemctl status monitoring-agent`

## 📚 Additional Resources

- [Main README](README.md) - Complete project documentation
- [API Documentation](http://localhost:8000/docs) - Interactive API docs
- [Configuration Examples](config.example.yaml) - Sample configurations
- [Docker Deployment](Dockerfile) - Container deployment guide 