# SHEIN Verse Product Monitor Bot

## Overview
A multi-user Telegram bot that automatically monitors SHEIN Verse products for delivery availability. It scrapes new products using Playwright, checks delivery for configured pincodes, and sends instant Telegram notifications. Each user has fully isolated data storage.

## Project Structure
- `bot.py` - Main entry point with Telegram bot, commands, and multi-user support
- `user_database.py` - Per-user JSON storage for isolated data management
- `scraper.py` - Playwright automation for SHEIN scraping (headless mode)
- `database.py` - Legacy SQLite database module (kept for compatibility)
- `config.py` - Environment configuration (token, intervals)
- `data/` - Per-user JSON files (user_7194175926.json, user_1950577113.json)

## Authorized Users
- 7194175926
- 1950577113

Both users can independently configure their URLs and pincodes. Data is fully isolated per user.

## How to Run
1. Set environment variable: `TELEGRAM_BOT_TOKEN`
2. Run `python bot.py`
3. Each user configures via Telegram: `/seturl`, `/setpin`
4. Bot runs auto-checks every 5 minutes for all users

## Telegram Commands
| Command | Description |
|---------|-------------|
| `/start` | Welcome message |
| `/status` | View MEN/WOMEN stock counts |
| `/mystatus` | View your personal configuration |
| `/seturl <url>` | Set your SHEIN filtered URL |
| `/Seturl <url>` | Alias for /seturl |
| `/setpin <codes>` | Add pincodes |
| `/rmpin <codes>` | Remove pincodes |
| `/listpin` | List all pincodes |
| `/settoken` | Set SHEIN auth cookies for API access |
| `/check` | Manual check now |
| `/help` | Show help |

## Key Features
- **Multi-user support** with fully isolated data per user
- Automatic scheduled checks (configurable interval, default 5 min)
- Sequential processing with global lock prevents race conditions
- Only processes new/unseen products
- Persistent browser session (reuses cookies)
- Silent when no matches (no spam)
- Per-user JSON database files in `data/` directory
- Headless browser for server environment
- `/status` endpoint shows MEN and WOMEN category stock counts

## Per-User Data Storage
Each user gets their own JSON file:
- `data/user_7194175926.json`
- `data/user_1950577113.json`

Each file stores:
- userId
- monitorUrl
- pincodes
- authCookies
- lastKnownStock
- lastCheckedTimestamp
- seenProducts
- deliveries

## /status Endpoint URLs
The `/status` command fetches stock counts from:
- MEN: https://www.sheinindia.in/c/sverse-5939-37961?query=%3Arelevance%3Agenderfilter%3AMen
- WOMEN: https://www.sheinindia.in/c/sverse-5939-37961?query=%3Arelevance%3Agenderfilter%3AWomen

## Environment Variables
| Variable | Description |
|----------|-------------|
| TELEGRAM_BOT_TOKEN | Bot token from @BotFather |
| CHECK_INTERVAL_MINUTES | Check frequency (default: 5) |
| MAX_PRODUCTS | Max products per check (default: 30) |

## Technical Notes
- Uses system Chromium from Nix for compatibility
- Runs in headless mode (no display required)
- Browser data stored in ./browser_data/
- Global lock ensures only one check runs at a time
- Per-user callbacks route notifications to correct user
- Auto-check processes all users sequentially

## Recent Changes
- 2026-01-28: Implemented multi-user support with isolated JSON storage
- 2026-01-28: Added /status endpoint for MEN/WOMEN stock counts
- 2026-01-28: Added /mystatus command for personal configuration
- 2026-01-28: Per-user notification queues with closure-based callbacks
- 2026-01-28: Global lock for serialized check processing
- 2026-01-28: Each user can set their own URL via /seturl

## API Authentication
SHEIN India's API requires authentication cookies for delivery checking. To enable this:
1. Log into sheinindia.in in your browser
2. Open Developer Tools (F12) > Network tab
3. Click any request and copy the Cookie header value
4. Send it to the bot using /settoken command
Note: Cookies may expire and need to be refreshed periodically.
