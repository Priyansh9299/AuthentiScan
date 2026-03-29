#!/bin/bash

# AuthentiScan - Unified Startup Script for Frontend + Backend
# This script starts both the backend and frontend servers

set -e

echo "🚀 AuthentiScan - Starting Frontend + Backend"
echo "=================================================="
echo ""

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is not installed. Please install Python 3.10+."
    exit 1
fi

# Check if Node is installed
if ! command -v node &> /dev/null; then
    echo "❌ Node.js is not installed. Please install Node.js 16+."
    exit 1
fi

echo -e "${BLUE}Step 1: Setting up Backend${NC}"
echo "---"

# Navigate to backend directory
cd backend

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo -e "${YELLOW}Creating Python virtual environment...${NC}"
    python3 -m venv venv
fi

# Activate virtual environment
source venv/bin/activate

# Install dependencies
echo -e "${YELLOW}Installing Python dependencies...${NC}"
pip install -q -r requirements.txt

echo -e "${GREEN}✓ Backend setup complete${NC}"
echo ""

# Navigate back to root
cd ..

echo -e "${BLUE}Step 2: Setting up Frontend${NC}"
echo "---"

# Install frontend dependencies
if [ ! -d "node_modules" ]; then
    echo -e "${YELLOW}Installing Node dependencies...${NC}"
    npm install -q
fi

echo -e "${GREEN}✓ Frontend setup complete${NC}"
echo ""

echo -e "${GREEN}================================================${NC}"
echo -e "${GREEN}✓ All setup complete!${NC}"
echo -e "${GREEN}================================================${NC}"
echo ""

echo "🎯 Starting servers..."
echo ""
echo -e "${YELLOW}Important: This script runs both servers in the background.${NC}"
echo -e "${YELLOW}To stop them, use: pkill -f 'uvicorn\\|node'${NC}"
echo ""

# Start backend in background
echo -e "${BLUE}Starting Backend on port 8000...${NC}"
cd backend
source venv/bin/activate
uvicorn main:app --reload --host 0.0.0.0 --port 8000 > ../backend.log 2>&1 &
BACKEND_PID=$!
cd ..

# Wait a moment for backend to start
sleep 2

# Verify backend started
if ! kill -0 $BACKEND_PID 2>/dev/null; then
    echo -e "${YELLOW}❌ Backend failed to start. Check backend.log${NC}"
    cat backend.log
    exit 1
fi

echo -e "${GREEN}✓ Backend started (PID: $BACKEND_PID)${NC}"
echo ""

# Start frontend in background
echo -e "${BLUE}Starting Frontend on port 5173...${NC}"
npm run dev > frontend.log 2>&1 &
FRONTEND_PID=$!

# Wait a moment for frontend to start
sleep 3

# Verify frontend started
if ! kill -0 $FRONTEND_PID 2>/dev/null; then
    echo -e "${YELLOW}❌ Frontend failed to start. Check frontend.log${NC}"
    cat frontend.log
    kill $BACKEND_PID
    exit 1
fi

echo -e "${GREEN}✓ Frontend started (PID: $FRONTEND_PID)${NC}"
echo ""

# Wait for backend health check
echo -e "${YELLOW}Waiting for backend to initialize...${NC}"
for i in {1..30}; do
    if curl -s http://localhost:8000/health > /dev/null 2>&1; then
        echo -e "${GREEN}✓ Backend is ready!${NC}"
        break
    fi
    if [ $i -eq 30 ]; then
        echo -e "${YELLOW}⚠ Backend health check timeout${NC}"
    fi
    sleep 1
done

echo ""
echo -e "${GREEN}════════════════════════════════════════════${NC}"
echo -e "${GREEN}✓ AuthentiScan is ready!${NC}"
echo -e "${GREEN}════════════════════════════════════════════${NC}"
echo ""
echo -e "${BLUE}Frontend:${NC}  http://localhost:5173"
echo -e "${BLUE}Backend:${NC}   http://localhost:8000"
echo -e "${BLUE}API Docs:${NC}  http://localhost:8000/docs"
echo ""
echo "📝 Logs:"
echo "  Backend: tail -f backend.log"
echo "  Frontend: tail -f frontend.log"
echo ""
echo "🛑 To stop all servers:"
echo "  pkill -f 'uvicorn|npm'"
echo ""
echo "Open http://localhost:5173 in your browser to start!"
echo ""

# Keep script running
wait
