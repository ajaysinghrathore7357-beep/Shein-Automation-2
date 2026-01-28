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
3. Each user configures via Telegram: `/seturl`, `/setpin`, `/settoken`
4. Bot runs auto-checks every 5 minutes for all users

## Telegram Commands
| Command | Description |
|---------|-------------|
| `/start` | Welcome message |
| `/status` | View MEN/WOMEN stock counts (requires auth cookies) |
| `/mystatus` | View your personal configuration |
| `/seturl <url>` | Add a SHEIN filtered URL (supports multiple URLs) |
| `/seturl` | View all your configured URLs |
| `/rmurl` | Remove URLs with inline buttons |
| `/setpin <codes>` | Add pincodes |
| `/rmpin <codes>` | Remove pincodes |
| `/listpin` | List all pincodes |
| `/settoken <cookies>` | Set SHEIN auth cookies for API access |
| `/check` | Manual check now |
| `/help` | Show help |

## Key Features
- **Multi-user support** with fully isolated data per user
- **Multiple URLs per user** - monitor several filtered pages at once
- `/rmurl` with inline buttons for easy URL removal
- `/status` uses SHEIN API for accurate MEN/WOMEN stock counts
- Automatic scheduled checks (configurable interval, default 5 min)
- Sequential processing with global lock prevents race conditions
- Only processes new/unseen products
- Persistent browser session (reuses cookies)
- Silent when no matches (no spam)
- Per-user JSON database files in `data/` directory
- Headless browser for server environment

## Per-User Data Storage
Each user gets their own JSON file:
- `data/user_7194175926.json`
- `data/user_1950577113.json`

Each file stores:
- userId
- monitorUrls (list of URLs)
- pincodes
- authCookies
- lastKnownStock
- lastCheckedTimestamp
- seenProducts
- deliveries

## /status API Endpoint
The `/status` command fetches stock counts via SHEIN API:
- Uses user's auth cookies for authentication
- Returns accurate total counts for MEN and WOMEN categories
- Requires `/settoken` to be configured first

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
- All URLs for a user are processed in sequence during each check

## Recent Changes
- 2026-01-28: Added multiple URL support per user
- 2026-01-28: Added /rmurl command with inline buttons
- 2026-01-28: Updated /status to use SHEIN API for accurate counts
- 2026-01-28: Implemented multi-user support with isolated JSON storage
- 2026-01-28: Added /mystatus command for personal configuration
- 2026-01-28: Per-user notification queues with closure-based callbacks
- 2026-01-28: Global lock for serialized check processing

## API Authentication
SHEIN India's API requires authentication cookies for delivery checking and /status. To enable this:
1. Log into sheinindia.in in your browser
2. Open Developer Tools (F12) > Network tab
3. Click any request and copy the Cookie header value
4. Send it to the bot using /settoken command
Note: Cookies may expire and need to be refreshed periodically.
