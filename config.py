"""
Configuration settings for SHEIN Verse Product Monitor Bot.

Settings are now stored in the database for persistence.
These are fallback defaults only.
Supports .env file for Termux compatibility.
"""
import os
from pathlib import Path

# Load .env file if it exists (for Termux/local development)
try:
    from dotenv import load_dotenv
    env_path = Path('.') / '.env'
    if env_path.exists():
        load_dotenv(dotenv_path=env_path)
        print("[CONFIG] Loaded .env file")
except ImportError:
    pass  # python-dotenv not installed, use environment variables directly

# Telegram Bot Configuration
# Get your bot token from @BotFather on Telegram
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")

# Your Telegram Chat ID - get it from @userinfobot on Telegram
# Only this chat ID can control the bot
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "7194175926")

# Scraping Configuration
MAX_PRODUCTS = int(os.environ.get("MAX_PRODUCTS", "30"))
CACHE_EXPIRY_MINUTES = int(os.environ.get("CACHE_EXPIRY_MINUTES", "10"))
CHECK_INTERVAL_MINUTES = int(os.environ.get("CHECK_INTERVAL_MINUTES", "2"))

# Human-like delays (in seconds)
DEFAULT_WAIT_MIN = 1.5
DEFAULT_WAIT_MAX = 3.0

# Browser profile directory for persistent login
BROWSER_PROFILE_DIR = "./browser_data"

# Database file path
DATABASE_PATH = "./shein_monitor.db"
