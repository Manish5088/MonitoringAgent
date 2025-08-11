#!/bin/bash

# Real-Time Monitoring Agent Startup Script

set -e

echo "🚀 Starting Real-Time Monitoring Agent..."

# Check if Python 3.9+ is available
python_version=$(python3 -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')
required_version="3.9"

if [ "$(printf '%s\n' "$required_version" "$python_version" | sort -V | head -n1)" != "$required_version" ]; then
    echo "❌ Error: Python 3.9 or higher is required. Found: $python_version"
    exit 1
fi

echo "✅ Python version: $python_version"

# Check if config file exists
if [ ! -f "config.yaml" ]; then
    echo "📝 Creating configuration file from template..."
    cp config.example.yaml config.yaml
    echo "⚠️  Please edit config.yaml with your settings before starting the agent"
    echo "   - Configure SSH keys and server details"
    echo "   - Set up log sources to monitor"
    echo "   - Configure LLM settings (Ollama/OpenAI)"
    exit 1
fi

# Install dependencies if not already installed
echo "📦 Installing dependencies..."
pip install -e .

# Create data directory
mkdir -p data

# Check if required services are available
echo "🔍 Checking required services..."

# Check if Ollama is running (if using Ollama)
if grep -q "provider: ollama" config.yaml; then
    if ! curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
        echo "⚠️  Warning: Ollama is not running. Install and start Ollama for AI features."
        echo "   Visit: https://ollama.ai/"
    else
        echo "✅ Ollama is running"
    fi
fi

# Check if Qdrant is running (if using Qdrant)
if grep -q "provider: qdrant" config.yaml; then
    if ! curl -s http://localhost:6333/collections > /dev/null 2>&1; then
        echo "⚠️  Warning: Qdrant is not running. Install and start Qdrant for vector storage."
        echo "   Docker: docker run -p 6333:6333 qdrant/qdrant"
    else
        echo "✅ Qdrant is running"
    fi
fi

# Start the monitoring agent
echo "🎯 Starting monitoring agent..."
echo "📊 UI will be available at: http://localhost:8000"
echo "📚 API documentation at: http://localhost:8000/docs"
echo ""
echo "Press Ctrl+C to stop the agent"
echo ""

python -m agent_platform.main 