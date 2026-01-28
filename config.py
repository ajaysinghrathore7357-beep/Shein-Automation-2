"""
Configuration settings for SHEIN Verse Product Monitor Bot.

Settings are now stored in the database for persistence.
These are fallback defaults only.
"""
import os

# Telegram Bot Configuration
# Get your bot token from @BotFather on Telegram
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")

# Your Telegram Chat ID - get it from @userinfobot on Telegram
# Only this chat ID can control the bot
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "7194175926")

# Scraping Configuration
MAX_PRODUCTS = int(os.environ.get("MAX_PRODUCTS", "30"))
CACHE_EXPIRY_MINUTES = int(os.environ.get("CACHE_EXPIRY_MINUTES", "10"))
CHECK_INTERVAL_MINUTES = int(os.environ.get("CHECK_INTERVAL_MINUTES", "5"))

# Human-like delays (in seconds)
DEFAULT_WAIT_MIN = 1.5
DEFAULT_WAIT_MAX = 3.0

# Browser profile directory for persistent login
BROWSER_PROFILE_DIR = "./browser_data"

# Database file path
DATABASE_PATH = "./shein_monitor.db"

# Default SHEIN Verse URL (Men's products with filters)
DEFAULT_SHEIN_URL = "ser_data"

# Database file path
DATABASE_PATH = "./shein_monitor.db"

# Default SHEIN Verse URL (Men's products with filters)
DEFAULT_SHEIN_URL = "https://www.sheinindia.in/c/sverse-5939-37961?query=%3Arelevance%3Agenderfilter%3AMen&gridColumns=2&segmentIds=22%2C15%2C7%2C18&customerType=New&includeUnratedProducts=false&customertype=New&so"
