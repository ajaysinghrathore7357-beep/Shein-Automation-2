# SHEIN Verse Product Monitor Bot

## Overview
A Telegram bot that automatically monitors SHEIN Verse products for delivery availability. It scrapes new products using Playwright, checks delivery for configured pincodes, and sends instant Telegram notifications.

## Project Structure
- `bot.py` - Main entry point with Telegram bot, commands, and APScheduler
- `scraper.py` - Playwright automation for SHEIN scraping (headless mode)
- `database.py` - SQLite database for pincodes, settings, and tracking
- `config.py` - Environment configuration (token, chat ID, intervals)
- `README.md` - User documentation

## How to Run
1. Set environment variables: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`
2. Run `python bot.py`
3. Configure via Telegram: `/setpin`, `/settoken`
4. Bot runs auto-checks every 5 minutes

## Default URL (Hardcoded)
The bot monitors this fixed SHEIN Verse URL with Men's filters:
`https://www.sheinindia.in/c/sverse-5939-37961?query=%3Arelevance%3Agenderfilter%3AMen&gridColumns=2&segmentIds=22%2C15%2C7%2C18&customerType=New&includeUnratedProducts=false&customertype=New`

## Notifications
- Bot sends COUNT-BASED notifications only (not individual product details)
- Format: "NEW STOCK ALERT! Total: X new items available" with breakdown by pincode

## Telegram Commands
| Command | Description |
|---------|-------------|
| `/start` | Welcome message |
| `/status` | View configuration and stats |
| `/setpin <codes>` | Add pincodes |
| `/rmpin <codes>` | Remove pincodes |
| `/listpin` | List all pincodes |
| `/settoken` | Set SHEIN auth cookies for API access |
| `/check` | Manual check now |
| `/help` | Show help |

## Key Features
- Automatic scheduled checks (configurable interval, default 5 min)
- Only processes new/unseen products
- Persistent browser session (reuses cookies)
- Silent when no matches (no spam)
- SQLite database for state and configuration persistence
- Headless browser for server environment
- Database-backed pincode and URL management
- Security: Only authorized chat ID can use commands

## Database Tables
- `deliveries` - Tracks deliverable product/pincode combinations
- `seen_products` - Tracks processed products to avoid duplicates
- `pincodes` - User-configured pincodes for delivery checks
- `settings` - Key-value storage for URL, last check time, etc.

## Environment Variables
| Variable | Description |
|----------|-------------|
| TELEGRAM_BOT_TOKEN | Bot token from @BotFather |
| TELEGRAM_CHAT_ID | Your chat ID (only this user can control bot) |
| CHECK_INTERVAL_MINUTES | Check frequency (default: 5) |
| MAX_PRODUCTS | Max products per check (default: 30) |

## Technical Notes
- Uses system Chromium from Nix for compatibility
- Runs in headless mode (no display required)
- Browser data stored in ./browser_data/
- Database stored in ./shein_monitor.db
- Pincodes and URL read from database on each check
- Auto-check runs independently without commands

## Recent Changes
- 2026-01-28: Added /settoken command for SHEIN API authentication
- 2026-01-28: Implemented API-based delivery checking (faster and more reliable)
- 2026-01-28: Added database-backed pincode management (/setpin, /rmpin, /listpin)
- 2026-01-28: Added database-backed URL management (/seturl)
- 2026-01-28: Added /status command with last/next check times
- 2026-01-28: Added security check (only authorized chat ID)
- 2026-01-28: Scraper now reads pincodes/URL from database dynamically
- 2026-01-28: Auto-check runs on schedule without requiring commands

## API Authentication
SHEIN India's API requires authentication cookies for delivery checking. To enable this:
1. Log into sheinindia.in in your browser
2. Open Developer Tools (F12) > Network tab
3. Click any request and copy the Cookie header value
4. Send it to the bot using /settoken command
Note: Cookies may expire and need to be refreshed periodically.
