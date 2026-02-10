#!/bin/bash

# Gaussian Channel Trader - Startup Script
# This script starts both backend and frontend

set -e

echo "=================================================="
echo "   Gaussian Channel Trader - Starting Up"
echo "=================================================="

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if Python is available
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}Python 3 is not installed. Please install Python 3.10+${NC}"
    exit 1
fi

# Check if Node is available
if ! command -v node &> /dev/null; then
    echo -e "${RED}Node.js is not installed. Please install Node 18+${NC}"
    exit 1
fi

# Setup backend
echo -e "\n${YELLOW}Setting up backend...${NC}"
cd backend

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "Creating Python virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
source venv/bin/activate

# Install dependencies
echo "Installing Python dependencies..."
pip install -r requirements.txt -q

# Start backend in background
echo -e "${GREEN}Starting backend server on http://localhost:8000${NC}"
python main.py &
BACKEND_PID=$!

# Wait for backend to start
sleep 3

# Setup frontend
echo -e "\n${YELLOW}Setting up frontend...${NC}"
cd ../frontend

# Install dependencies if node_modules doesn't exist
if [ ! -d "node_modules" ]; then
    echo "Installing Node dependencies..."
    npm install
fi

# Start frontend
echo -e "${GREEN}Starting frontend on http://localhost:3000${NC}"
npm run dev &
FRONTEND_PID=$!

echo -e "\n${GREEN}=================================================="
echo "   Both services are starting!"
echo "   Backend:  http://localhost:8000"
echo "   Frontend: http://localhost:3000"
echo "   API Docs: http://localhost:8000/docs"
echo "==================================================${NC}"
echo -e "\nPress Ctrl+C to stop both services\n"

# Handle shutdown
cleanup() {
    echo -e "\n${YELLOW}Shutting down services...${NC}"
    kill $BACKEND_PID 2>/dev/null
    kill $FRONTEND_PID 2>/dev/null
    echo -e "${GREEN}Services stopped.${NC}"
    exit 0
}

trap cleanup SIGINT SIGTERM

# Wait for processes
wait
