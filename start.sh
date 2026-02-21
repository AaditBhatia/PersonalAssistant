#!/bin/bash
# ─────────────────────────────────────────────────────────────────────────────
# Voice Assistant — macOS Launch Script
# Starts both services and opens the app in your browser
# ─────────────────────────────────────────────────────────────────────────────

# Terminal colors
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; BLUE='\033[0;34m'; NC='\033[0m'

echo -e "${BLUE}╔═══════════════════════════════════╗${NC}"
echo -e "${BLUE}║      🎙  Voice Assistant           ║${NC}"
echo -e "${BLUE}╚═══════════════════════════════════╝${NC}\n"

# Check API keys
if [ -z "$OPENAI_API_KEY" ]; then
  echo -e "${RED}❌ OPENAI_API_KEY not set.${NC}"
  echo "   Add it to your ~/.zshrc: export OPENAI_API_KEY='sk-...'"
  exit 1
fi

if [ -z "$ANTHROPIC_API_KEY" ]; then
  echo -e "${RED}❌ ANTHROPIC_API_KEY not set.${NC}"
  echo "   Add it to your ~/.zshrc: export ANTHROPIC_API_KEY='sk-ant-...'"
  exit 1
fi

echo -e "${GREEN}✅ API keys found${NC}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# ── Install dependencies (first run) ─────────────────────────────────────────

if [ ! -d "$SCRIPT_DIR/backend/.venv" ]; then
  echo -e "\n${YELLOW}📦 Installing Python dependencies...${NC}"
  cd "$SCRIPT_DIR/backend"
  python3 -m venv .venv
  source .venv/bin/activate
  pip install -q -r ../requirements.txt
  echo -e "${GREEN}✅ Python deps installed${NC}"
fi

if [ ! -d "$SCRIPT_DIR/whatsapp-service/node_modules" ]; then
  echo -e "\n${YELLOW}📦 Installing Node.js dependencies...${NC}"
  cd "$SCRIPT_DIR/whatsapp-service"
  npm install --silent
  echo -e "${GREEN}✅ Node deps installed${NC}"
fi

# ── Kill any leftover processes on our ports ──────────────────────────────────

for PORT in 8000 3001; do
  PIDS=$(lsof -ti:$PORT 2>/dev/null)
  if [ -n "$PIDS" ]; then
    echo -e "${YELLOW}⚠️  Port $PORT in use — killing old process...${NC}"
    echo "$PIDS" | xargs kill -9 2>/dev/null || true
    sleep 0.5
  fi
done

# Clear stale Puppeteer Chrome lock files so WhatsApp always gets a fresh start
WA_SESSION="$SCRIPT_DIR/whatsapp-service/.wwebjs_auth/session"
if [ -f "$WA_SESSION/SingletonLock" ] || [ -f "$WA_SESSION/SingletonSocket" ]; then
  echo -e "${YELLOW}🔒 Clearing stale Chrome lock files...${NC}"
  rm -f "$WA_SESSION/SingletonLock" "$WA_SESSION/SingletonSocket"
fi

# ── Start WhatsApp service ────────────────────────────────────────────────────

echo -e "\n${YELLOW}🚀 Starting WhatsApp service (port 3001)...${NC}"
cd "$SCRIPT_DIR/whatsapp-service"
node index.js &
WA_PID=$!
echo -e "   PID: $WA_PID"

# ── Start Python backend ──────────────────────────────────────────────────────

echo -e "\n${YELLOW}🚀 Starting Python backend (port 8000)...${NC}"
cd "$SCRIPT_DIR/backend"
source .venv/bin/activate
uvicorn main:app --host 0.0.0.0 --port 8000 --reload &
PY_PID=$!
echo -e "   PID: $PY_PID"

# ── Wait and open browser ─────────────────────────────────────────────────────

echo -e "\n⏳ Waiting for services to start..."
sleep 3

echo -e "\n${GREEN}✅ Voice Assistant is running!${NC}"
echo -e "   Frontend: ${BLUE}http://localhost:8000${NC}"
echo -e "   Backend API: ${BLUE}http://localhost:8000/docs${NC}"
echo -e "   WhatsApp: ${BLUE}http://localhost:3001/status${NC}"
echo ""
echo -e "${YELLOW}📱 First run: Check the WhatsApp service terminal for a QR code to scan.${NC}"
echo ""

# Open in browser
open "http://localhost:8000"

# ── Cleanup on exit ───────────────────────────────────────────────────────────

cleanup() {
  echo -e "\n${YELLOW}Shutting down...${NC}"
  kill $WA_PID 2>/dev/null || true
  kill $PY_PID 2>/dev/null || true
  echo -e "${GREEN}Done.${NC}"
}
trap cleanup EXIT INT TERM

# Keep script alive
wait
