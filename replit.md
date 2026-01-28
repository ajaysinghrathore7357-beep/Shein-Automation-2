# SHEIN Verse Product Monitor Bot

## Overview
A Telegram bot that automatically monitors SHEIN Verse products for delivery availability. It scrapes new products using Playwright, checks delivery for configured pincodes, and sends instant Telegram notifications.

## Project Structure
- `bot.py` - Main entry point with Telegram bot and APScheduler
- `scraper.py` - Playwright automation for SHEIN scraping
- `database.py` - SQLite database for tracking seen products and deliveries
- `config.py` - Configuration settings (env vars and defaults)
- `README.md` - Setup and usage documentation

## How to Run
1. Set environment variables: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `FILTERED_URL`, `PINCODES_TO_CHECK`
2. Run `python bot.py`
3. The bot runs in headless mode and checks automatically

## Key Features
- Automatic scheduled checks (configurable interval, default 5 min)
- Only processes new/unseen products
- Persistent browser session (reuses cookies)
- Silent when no matches (no spam)
- SQLite database for state persistence
- Headless browser for server environment

## Environment Variables
| Variable | Description |
|----------|-------------|
| TELEGRAM_BOT_TOKEN | Bot token from @BotFather |
| TELEGRAM_CHAT_ID | Your chat ID from @userinfobot (default: 7194175926) |
| FILTERED_URL | SHEIN Verse filtered URL |
| PINCODES_TO_CHECK | Comma-separated pincodes (default: 110001,400001,560001) |
| CHECK_INTERVAL_MINUTES | Check frequency (default: 5) |
| MAX_PRODUCTS | Max products per check (default: 30) |

## Technical Notes
- Uses system Chromium from Nix for compatibility
- Runs in headless mode (no display required)
- Browser data stored in ./browser_data/
- Database stored in ./shein_monitor.db

## Known Limitations
- Size selectors and pincode input fields may need customization for different SHEIN page layouts
- Website changes may require selector updates

## Recent Changes
- 2026-01-28: Added headless mode for server environment
- 2026-01-28: Updated size and pincode selectors for SHEIN India
- 2026-01-28: Fixed duplicate notification logic
- 2026-01-27: Initial implementation
