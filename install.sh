#!/bin/bash

# On-Premise Monitoring Agent Installation Script
# This script installs the monitoring agent on any Linux VM

set -e

echo "🏢 Installing Real-Time Monitoring Agent for On-Premise Deployment"
echo "================================================================"

# Detect OS and install system dependencies
if [ -f /etc/debian_version ]; then
    echo "📦 Detected Debian/Ubuntu system"
    sudo apt-get update
    sudo apt-get install -y python3 python3-pip python3-venv curl git openssh-client
elif [ -f /etc/redhat-release ]; then
    echo "📦 Detected RedHat/CentOS system"
    sudo yum update -y
    sudo yum install -y python3 python3-pip curl git openssh-client
elif [ -f /etc/arch-release ]; then
    echo "📦 Detected Arch Linux system"
    sudo pacman -Syu --noconfirm python python-pip curl git openssh
else
    echo "⚠️  Unknown Linux distribution. Please install Python 3.9+, pip, curl, git, and openssh-client manually."
fi

# Check Python version
python_version=$(python3 -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')
required_version="3.9"

if [ "$(printf '%s\n' "$required_version" "$python_version" | sort -V | head -n1)" != "$required_version" ]; then
    echo "❌ Error: Python 3.9 or higher is required. Found: $python_version"
    echo "Please upgrade Python and try again."
    exit 1
fi

echo "✅ Python version: $python_version"

# Create application directory
APP_DIR="/opt/monitoring-agent"
echo "📁 Creating application directory: $APP_DIR"
sudo mkdir -p $APP_DIR
sudo chown $USER:$USER $APP_DIR

# Clone or copy the application
if [ -d ".git" ]; then
    echo "📋 Copying current directory to $APP_DIR"
    cp -r . $APP_DIR/
else
    echo "📋 Please copy the monitoring agent files to $APP_DIR"
    echo "   Then run this script again from that directory."
    exit 1
fi

cd $APP_DIR

# Create virtual environment
echo "🐍 Creating Python virtual environment..."
python3 -m venv venv
source venv/bin/activate

# Install Python dependencies
echo "📦 Installing Python dependencies..."
pip install --upgrade pip
pip install -e .

# Create necessary directories
echo "📁 Creating data directories..."
mkdir -p data logs ssh-keys

# Create systemd service file
echo "🔧 Creating systemd service..."
sudo tee /etc/systemd/system/monitoring-agent.service > /dev/null <<EOF
[Unit]
Description=Real-Time Monitoring Agent
After=network.target

[Service]
Type=simple
User=$USER
WorkingDirectory=$APP_DIR
Environment=PATH=$APP_DIR/venv/bin
ExecStart=$APP_DIR/venv/bin/python -m agent_platform.main
Restart=always
RestartSec=10
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

# Create configuration file
if [ ! -f "config.yaml" ]; then
    echo "📝 Creating configuration file..."
    cp config.example.yaml config.yaml
    echo "⚠️  IMPORTANT: Please edit $APP_DIR/config.yaml with your settings:"
    echo "   - Configure SSH keys in $APP_DIR/ssh-keys/"
    echo "   - Set up log sources to monitor"
    echo "   - Configure server details"
fi

# Create SSH key directory and instructions
echo "🔑 Setting up SSH keys..."
mkdir -p ssh-keys
echo "📋 SSH Key Setup Instructions:"
echo "   1. Generate SSH key pair: ssh-keygen -t rsa -b 4096 -f ssh-keys/id_rsa"
echo "   2. Copy public key to monitored servers: ssh-copy-id -i ssh-keys/id_rsa.pub user@server"
echo "   3. Update config.yaml with correct server details and key paths"

# Create log rotation configuration
echo "📋 Setting up log rotation..."
sudo tee /etc/logrotate.d/monitoring-agent > /dev/null <<EOF
$APP_DIR/logs/*.log {
    daily
    missingok
    rotate 30
    compress
    delaycompress
    notifempty
    create 644 $USER $USER
    postrotate
        systemctl reload monitoring-agent
    endscript
}
EOF

# Create firewall rules (if ufw is available)
if command -v ufw &> /dev/null; then
    echo "🔥 Configuring firewall..."
    sudo ufw allow 8000/tcp comment "Monitoring Agent Web UI"
    sudo ufw allow 22/tcp comment "SSH"
fi

# Enable and start the service
echo "🚀 Enabling and starting monitoring agent service..."
sudo systemctl daemon-reload
sudo systemctl enable monitoring-agent
sudo systemctl start monitoring-agent

# Check service status
echo "📊 Checking service status..."
sleep 3
if sudo systemctl is-active --quiet monitoring-agent; then
    echo "✅ Monitoring agent is running successfully!"
    echo "📊 Web UI: http://$(hostname -I | awk '{print $1}'):8000"
    echo "📚 API Docs: http://$(hostname -I | awk '{print $1}'):8000/docs"
else
    echo "❌ Service failed to start. Check logs with: sudo journalctl -u monitoring-agent -f"
    exit 1
fi

echo ""
echo "🎉 Installation completed successfully!"
echo ""
echo "📋 Next steps:"
echo "   1. Edit configuration: sudo nano $APP_DIR/config.yaml"
echo "   2. Set up SSH keys: ssh-keygen -t rsa -b 4096 -f $APP_DIR/ssh-keys/id_rsa"
echo "   3. Copy SSH keys to monitored servers"
echo "   4. Restart service: sudo systemctl restart monitoring-agent"
echo ""
echo "🔧 Useful commands:"
echo "   - Start service: sudo systemctl start monitoring-agent"
echo "   - Stop service: sudo systemctl stop monitoring-agent"
echo "   - View logs: sudo journalctl -u monitoring-agent -f"
echo "   - Check status: sudo systemctl status monitoring-agent"
echo ""
echo "📊 Access the web interface at: http://$(hostname -I | awk '{print $1}'):8000" 