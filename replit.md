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
3. On first run, log in to SHEIN in the browser window, then press ENTER

## Key Features
- Automatic scheduled checks (configurable interval)
- Only processes new/unseen products
- Persistent browser session (reuses login)
- Silent when no matches (no spam)
- SQLite database for state persistence

## Environment Variables
| Variable | Description |
|----------|-------------|
| TELEGRAM_BOT_TOKEN | Bot token from @BotFather |
| TELEGRAM_CHAT_ID | Your chat ID from @userinfobot |
| FILTERED_URL | SHEIN Verse filtered URL |
| PINCODES_TO_CHECK | Comma-separated pincodes |
| CHECK_INTERVAL_MINUTES | Check frequency (default: 5) |
| MAX_PRODUCTS | Max products per check (default: 30) |

## Recent Changes
- 2026-01-27: Initial implementation with all core features
