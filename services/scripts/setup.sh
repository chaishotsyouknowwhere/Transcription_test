#!/bin/bash

echo "Setting up Video Subtitle Generator Microservices..."

# Create necessary directories
mkdir -p shared_data/generated_srts
mkdir -p shared_data/temp

# Set permissions
chmod 755 shared_data/
chmod 755 shared_data/generated_srts/
chmod 755 shared_data/temp/

# Copy environment file if it doesn't exist
if [ ! -f .env ]; then
    cp .env.example .env
    echo "Created .env file. Please update it with your configuration."
fi

echo "Setup completed!"
echo ""
echo "Next steps:"
echo "1. Update .env file with your API keys and credentials"
echo "2. Run: docker-compose up -d"
echo "3. Check health: curl http://localhost:8000/health"

