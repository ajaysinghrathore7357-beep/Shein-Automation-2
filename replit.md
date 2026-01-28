# SHEIN Verse Multi-User Stock Monitor Bot

## Overview
A Telegram bot that monitors SHEIN Verse products for multiple users with isolated data. Each user has their own JSON database file. The bot checks stock levels using the SHEIN API and sends notifications when stock changes.

## Multi-User Support
- **User IDs**: 7194175926, 1950577113
- Each user has a separate JSON database: `data/user_<ID>.json`
- User configurations are isolated (pincode, optionCode, monitorUrl)
- Stock history is tracked per user

## Project Structure
- `bot.py` - Main Telegram bot with multi-user support
- `stock_monitor.py` - Multi-user stock monitoring module with SHEIN API integration
- `scraper.py` - Playwright automation for SHEIN scraping (headless mode)
- `database.py` - SQLite database for pincodes, settings, and tracking
- `config.py` - Environment configuration (token, chat ID, intervals)
- `data/` - User JSON databases (user_7194175926.json, user_1950577113.json)

## How to Run
1. Set environment variables: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`
2. Run `python bot.py`
3. Each user configures via Telegram: `/setpin`, `/seturl`, `/setproduct`
4. Bot runs auto-checks every 5 minutes

## SHEIN URLs Monitored
- **Men's**: `https://www.sheinindia.in/c/sverse-5939-37961?query=%3Arelevance%3Agenderfilter%3AMen&gridColumns=2&...`
- **Women's**: `https://www.sheinindia.in/c/sverse-5939-37961?query=%3Arelevance%3Agenderfilter%3AWomen&gridColumns=2&...`

## SHEIN API
Uses POST `https://www.sheinindia.in/api/edd/checkProductServiceability` with:
- All original headers preserved (user-agent, x-tenant-id, cookies, etc.)
- Dynamic userId injection per user
- Facebook Pixel tracking calls included

## Telegram Commands
| Command | Description |
|---------|-------------|
| `/start` | Welcome message with user ID |
| `/status` | View Men's/Women's stock counts + user configuration |
| `/setpin <pincode>` | Set your delivery pincode |
| `/seturl <url>` | Set SHEIN URL to monitor (or use `men`/`women`) |
| `/setproduct <code>` | Set product optionCode to monitor |
| `/settoken` | Set SHEIN auth cookies for API access |
| `/check` | Manual stock check now |
| `/help` | Show help |

## Stock Update Notifications
When stock changes are detected:
```
[STOCK UPDATE]
User ID: <userId>
Old Stock: <number>
New Stock: <number>
Difference: +X or -X
Timestamp: <time>
```

## User JSON Database Structure
Each user's `data/user_<ID>.json` contains:
```json
{
  "userId": "7194175926",
  "pincode": "335704",
  "monitorUrl": "https://www.sheinindia.in/...",
  "optionCode": "443336453_pink",
  "lastKnownStock": 0,
  "lastCheckedTimestamp": "2026-01-28T17:38:09",
  "stockHistory": []
}
```

## Key Features
- Multi-user support with isolated databases
- Automatic scheduled checks (configurable interval, default 5 min)
- Per-user stock tracking and history
- Facebook Pixel tracking preserved
- SHEIN API integration with all original headers
- SQLite + JSON hybrid storage
- Security: Only authorized user IDs can use commands

## Facebook Pixel (Preserved)
The following Facebook Pixel calls are executed during each stock check:
- GET requests to `https://www.facebook.com/privacy_sandbox/pixel/register/trigger/`
- All original headers, cookies, and parameters preserved exactly

## Environment Variables
| Variable | Description |
|----------|-------------|
| TELEGRAM_BOT_TOKEN | Bot token from @BotFather |
| TELEGRAM_CHAT_ID | Default chat ID |
| CHECK_INTERVAL_MINUTES | Check frequency (default: 5) |
| MAX_PRODUCTS | Max products per check (default: 30) |

## Technical Notes
- Uses system Chromium from Nix for compatibility
- Runs in headless mode (no display required)
- Browser data stored in ./browser_data/
- SQLite database stored in ./shein_monitor.db
- User JSON databases in ./data/
- Auto-check runs independently for all users

## Recent Changes
- 2026-01-28: Added multi-user support with separate JSON databases
- 2026-01-28: Created stock_monitor.py for SHEIN API integration
- 2026-01-28: Added /status command showing Men's/Women's stock counts
- 2026-01-28: Added /seturl command for users to set monitor URL
- 2026-01-28: Added /setproduct command for product optionCode
- 2026-01-28: Preserved Facebook Pixel tracking calls
- 2026-01-28: Dynamic userId injection in API requests

## API Authentication
SHEIN India's API requires authentication cookies for delivery checking. To enable this:
1. Log into sheinindia.in in your browser
2. Open Developer Tools (F12) > Network tab
3. Click any request and copy the Cookie header value
4. Send it to the bot using /settoken command
Note: Cookies may expire and need to be refreshed periodically.
