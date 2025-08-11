#!/bin/bash

# On-Premise Monitoring Agent Setup Script
# Sets up optional services (Ollama, Qdrant) for full AI capabilities

set -e

echo "🏢 Setting up On-Premise Monitoring Agent with AI Services"
echo "=========================================================="

# Function to check if command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Function to check if Docker is available
check_docker() {
    if command_exists docker; then
        echo "✅ Docker is available"
        return 0
    else
        echo "❌ Docker is not available"
        return 1
    fi
}

# Function to install Ollama
install_ollama() {
    echo "🤖 Installing Ollama for local LLM capabilities..."
    
    if command_exists ollama; then
        echo "✅ Ollama is already installed"
        return 0
    fi
    
    # Download and install Ollama
    curl -fsSL https://ollama.ai/install.sh | sh
    
    # Start Ollama service
    sudo systemctl enable ollama
    sudo systemctl start ollama
    
    echo "✅ Ollama installed and started"
    echo "📋 To download a model, run: ollama pull llama2"
}

# Function to install Qdrant with Docker
install_qdrant_docker() {
    echo "🔍 Installing Qdrant vector database with Docker..."
    
    if ! check_docker; then
        echo "❌ Docker is required for Qdrant installation"
        echo "   Please install Docker first: https://docs.docker.com/get-docker/"
        return 1
    fi
    
    # Create Qdrant data directory
    sudo mkdir -p /opt/qdrant/storage
    sudo chown $USER:$USER /opt/qdrant/storage
    
    # Run Qdrant container
    docker run -d \
        --name qdrant \
        -p 6333:6333 \
        -p 6334:6334 \
        -v /opt/qdrant/storage:/qdrant/storage \
        qdrant/qdrant
    
    echo "✅ Qdrant started on port 6333"
    echo "📊 Qdrant UI available at: http://localhost:6333/dashboard"
}

# Function to install Qdrant manually
install_qdrant_manual() {
    echo "🔍 Installing Qdrant vector database manually..."
    
    # Download Qdrant binary
    QDRANT_VERSION="v1.7.4"
    ARCH=$(uname -m)
    
    if [ "$ARCH" = "x86_64" ]; then
        ARCH="x86_64"
    elif [ "$ARCH" = "aarch64" ]; then
        ARCH="aarch64"
    else
        echo "❌ Unsupported architecture: $ARCH"
        return 1
    fi
    
    # Download and install Qdrant
    wget -O qdrant https://github.com/qdrant/qdrant/releases/download/${QDRANT_VERSION}/qdrant-${ARCH}-unknown-linux-gnu
    chmod +x qdrant
    sudo mv qdrant /usr/local/bin/
    
    # Create systemd service for Qdrant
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
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF
    
    # Create Qdrant directory
    sudo mkdir -p /opt/qdrant
    sudo chown $USER:$USER /opt/qdrant
    
    # Start Qdrant service
    sudo systemctl daemon-reload
    sudo systemctl enable qdrant
    sudo systemctl start qdrant
    
    echo "✅ Qdrant installed and started on port 6333"
}

# Function to setup firewall
setup_firewall() {
    echo "🔥 Setting up firewall rules..."
    
    if command_exists ufw; then
        sudo ufw allow 8000/tcp comment "Monitoring Agent Web UI"
        sudo ufw allow 6333/tcp comment "Qdrant Vector Database"
        sudo ufw allow 11434/tcp comment "Ollama LLM Service"
        echo "✅ UFW firewall rules configured"
    elif command_exists firewall-cmd; then
        sudo firewall-cmd --permanent --add-port=8000/tcp
        sudo firewall-cmd --permanent --add-port=6333/tcp
        sudo firewall-cmd --permanent --add-port=11434/tcp
        sudo firewall-cmd --reload
        echo "✅ Firewalld rules configured"
    else
        echo "⚠️  No supported firewall found. Please configure manually:"
        echo "   - Port 8000: Monitoring Agent Web UI"
        echo "   - Port 6333: Qdrant Vector Database"
        echo "   - Port 11434: Ollama LLM Service"
    fi
}

# Function to create monitoring user
create_monitoring_user() {
    echo "👤 Creating monitoring user..."
    
    if id "monitoring" &>/dev/null; then
        echo "✅ Monitoring user already exists"
    else
        sudo useradd -m -s /bin/bash monitoring
        sudo usermod -aG sudo monitoring
        echo "✅ Monitoring user created"
    fi
}

# Function to setup SSH keys
setup_ssh_keys() {
    echo "🔑 Setting up SSH keys..."
    
    SSH_KEY_DIR="/opt/monitoring-agent/ssh-keys"
    sudo mkdir -p $SSH_KEY_DIR
    sudo chown $USER:$USER $SSH_KEY_DIR
    
    if [ ! -f "$SSH_KEY_DIR/id_rsa" ]; then
        echo "📋 Generating SSH key pair..."
        ssh-keygen -t rsa -b 4096 -f $SSH_KEY_DIR/id_rsa -N ""
        echo "✅ SSH key pair generated"
        echo "📋 Public key: $SSH_KEY_DIR/id_rsa.pub"
        echo "   Copy this to your monitored servers:"
        echo "   ssh-copy-id -i $SSH_KEY_DIR/id_rsa.pub user@server"
    else
        echo "✅ SSH keys already exist"
    fi
}

# Function to download LLM models
download_llm_models() {
    echo "📥 Downloading LLM models..."
    
    if command_exists ollama; then
        echo "🤖 Downloading Llama2 model (this may take a while)..."
        ollama pull llama2
        
        echo "🤖 Downloading Mistral model (optional)..."
        ollama pull mistral
        
        echo "✅ LLM models downloaded"
    else
        echo "⚠️  Ollama not installed. Models will be downloaded when needed."
    fi
}

# Function to test services
test_services() {
    echo "🧪 Testing services..."
    
    # Test Ollama
    if command_exists ollama; then
        if curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
            echo "✅ Ollama is running"
        else
            echo "❌ Ollama is not responding"
        fi
    fi
    
    # Test Qdrant
    if curl -s http://localhost:6333/collections > /dev/null 2>&1; then
        echo "✅ Qdrant is running"
    else
        echo "❌ Qdrant is not responding"
    fi
    
    # Test Monitoring Agent
    if curl -s http://localhost:8000/health > /dev/null 2>&1; then
        echo "✅ Monitoring Agent is running"
    else
        echo "❌ Monitoring Agent is not responding"
    fi
}

# Main setup process
echo "🚀 Starting on-premise setup..."

# Create monitoring user
create_monitoring_user

# Setup SSH keys
setup_ssh_keys

# Install Ollama
read -p "🤖 Install Ollama for local LLM capabilities? (y/n): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    install_ollama
fi

# Install Qdrant
echo "🔍 Choose Qdrant installation method:"
echo "1. Docker (recommended)"
echo "2. Manual installation"
echo "3. Skip Qdrant installation"
read -p "Enter choice (1-3): " qdrant_choice

case $qdrant_choice in
    1)
        install_qdrant_docker
        ;;
    2)
        install_qdrant_manual
        ;;
    3)
        echo "⏭️  Skipping Qdrant installation"
        ;;
    *)
        echo "❌ Invalid choice"
        ;;
esac

# Setup firewall
setup_firewall

# Download LLM models
if command_exists ollama; then
    read -p "📥 Download LLM models now? (y/n): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        download_llm_models
    fi
fi

# Copy on-premise configuration
echo "📝 Setting up configuration..."
if [ -f "config.onprem.yaml" ]; then
    sudo cp config.onprem.yaml /opt/monitoring-agent/config.yaml
    echo "✅ On-premise configuration copied"
else
    echo "⚠️  config.onprem.yaml not found. Using default configuration."
fi

# Test services
echo ""
echo "🧪 Testing all services..."
test_services

echo ""
echo "🎉 On-premise setup completed!"
echo ""
echo "📋 Next steps:"
echo "   1. Edit configuration: sudo nano /opt/monitoring-agent/config.yaml"
echo "   2. Update server IPs and SSH user details"
echo "   3. Copy SSH public key to monitored servers"
echo "   4. Restart monitoring agent: sudo systemctl restart monitoring-agent"
echo ""
echo "🔧 Service management:"
echo "   - Monitoring Agent: sudo systemctl {start|stop|restart|status} monitoring-agent"
echo "   - Ollama: sudo systemctl {start|stop|restart|status} ollama"
echo "   - Qdrant: sudo systemctl {start|stop|restart|status} qdrant (if manual install)"
echo "   - Qdrant: docker {start|stop|restart} qdrant (if Docker install)"
echo ""
echo "📊 Access points:"
echo "   - Monitoring Agent UI: http://$(hostname -I | awk '{print $1}'):8000"
echo "   - Qdrant Dashboard: http://$(hostname -I | awk '{print $1}'):6333/dashboard"
echo "   - Ollama API: http://$(hostname -I | awk '{print $1}'):11434" 