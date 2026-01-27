"""
Configuration settings for SHEIN Verse Product Monitor Bot.

IMPORTANT: Update these values with your own settings before running.
"""
import os

# Telegram Bot Configuration
# Get your bot token from @BotFather on Telegram
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")

# Your Telegram Chat ID - get it from @userinfobot on Telegram
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "7194175926")

# SHEIN Verse Filtered URL
# Go to SHEIN, apply your filters, copy the resulting URL
FILTERED_URL = os.environ.get("FILTERED_URL", 
    "https://www.sheinindia.in/c/sverse-5939-37961?query=%3Arelevance%3Agenderfilter%3AMen%3Averticalsizegroupformat%3AS%3Averticalsizegroupformat%3AM%3Averticalsizegroupformat%3AL%3Averticalsizegroupformat%3AXL%3Averticalsizegroupformat%3A28%3Averticalsizegroupformat%3A30%3Averticalsizegroupformat%3A32&gridColumns=2&segmentIds=22%2C15%2C7%2C18&customerType=New&includeUnratedProducts=false&sort=relevance"
)

# Pincodes to check for delivery availability
# Can be set via environment variable as comma-separated values
_pincodes_env = os.environ.get("PINCODES_TO_CHECK", "110001,400001,560001")
PINCODES_TO_CHECK = [p.strip() for p in _pincodes_env.split(",") if p.strip()]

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
