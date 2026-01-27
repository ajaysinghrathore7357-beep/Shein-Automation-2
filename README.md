# SHEIN Verse Product Monitor Bot

A Telegram bot that automatically monitors SHEIN Verse products for availability and sends notifications when products are deliverable to your specified pincodes.

## Features

- 🔄 **Automatic Monitoring**: Runs on a configurable schedule (default: every 5 minutes)
- 🆕 **New Product Detection**: Only checks new/unseen products to avoid duplicate work
- 📍 **Multi-Pincode Support**: Check delivery for multiple pincodes simultaneously
- 📱 **Telegram Notifications**: Instant alerts when products are available
- 💾 **Persistent Sessions**: Maintains login session across restarts
- 🔇 **Silent When No Results**: Only sends messages when products are found

## Setup Instructions

### Step 1: Create a Telegram Bot

1. Open Telegram and search for **@BotFather**
2. Send `/newbot` and follow the prompts
3. Copy the **Bot Token** (looks like `123456789:ABCdefGHIjklMNOpqrsTUVwxyz`)

### Step 2: Get Your Chat ID

1. Open Telegram and search for **@userinfobot**
2. Start the bot with `/start`
3. Copy the **Id** number shown (this is your Chat ID)

### Step 3: Configure the Bot

Set the following environment variables in Replit:

| Variable | Description | Example |
|----------|-------------|---------|
| `TELEGRAM_BOT_TOKEN` | Your bot token from BotFather | `123456789:ABC...` |
| `TELEGRAM_CHAT_ID` | Your chat ID from userinfobot | `7194175926` |
| `FILTERED_URL` | Your SHEIN Verse filtered URL | See below |
| `PINCODES_TO_CHECK` | Comma-separated pincodes | `110001,400001,560001` |

### Step 4: Get Your SHEIN Filtered URL

1. Go to [SHEIN India](https://www.sheinindia.in/)
2. Navigate to SHEIN Verse collection
3. Apply your filters (size, gender, category, etc.)
4. Copy the full URL from your browser's address bar

Example URL:
```
https://www.sheinindia.in/c/sverse-5939-37961?query=%3Arelevance%3Agenderfilter%3AMen%3Averticalsizegroupformat%3AS%3Averticalsizegroupformat%3AM...
```

### Step 5: First Run & Login

1. Click **Run** in Replit
2. A browser window will open
3. **Log in to your SHEIN account** in the browser
4. Press **ENTER** in the console to continue
5. The bot will start monitoring automatically

## Configuration Options

| Variable | Default | Description |
|----------|---------|-------------|
| `MAX_PRODUCTS` | 30 | Maximum products to check per run |
| `CACHE_EXPIRY_MINUTES` | 10 | How long to cache delivery results |
| `CHECK_INTERVAL_MINUTES` | 5 | How often to run checks |

## How It Works

1. **Scheduled Checks**: The bot runs automatically every `CHECK_INTERVAL_MINUTES`
2. **Product Discovery**: Opens your filtered URL and collects product links
3. **New Product Filter**: Skips products already checked before
4. **Size Selection**: Selects the first available size for each product
5. **Delivery Check**: Checks delivery for each configured pincode
6. **Notifications**: Sends Telegram alert for each deliverable product

## Notification Format

When a product is available, you'll receive:

```
🚨 NEW SHEIN VERSE PRODUCT AVAILABLE

✅ PINCODE: 110001
🔗 https://www.sheinindia.in/p/product-id
```

## Important Notes

### Rate Limiting & Safety

- The bot uses **human-like delays** between actions
- Products are processed **one at a time** (no parallel requests)
- Session cookies are **persisted** to avoid repeated logins
- Default check interval is **5 minutes** - don't set it too low!

### Browser Session

- The bot runs in **visible mode** (non-headless)
- Login is required on **first run only**
- Session is saved in `./browser_data/`

### Database

- Uses **SQLite** database (`shein_monitor.db`)
- Tracks seen products to avoid rechecking
- Automatically cleans up entries older than 7 days

## Troubleshooting

### Bot not sending messages?
- Verify your `TELEGRAM_BOT_TOKEN` is correct
- Make sure you've started a chat with your bot
- Check that `TELEGRAM_CHAT_ID` is your personal ID, not the bot's ID

### Products not found?
- Make sure your `FILTERED_URL` is valid
- Check if SHEIN is blocking (try logging in again)
- Verify the page loads products in the visible browser

### Session expired?
- Delete the `./browser_data/` folder
- Restart the bot and log in again

## Files

- `bot.py` - Main Telegram bot with scheduler
- `scraper.py` - Playwright automation for SHEIN
- `database.py` - SQLite database operations
- `config.py` - Configuration settings
- `README.md` - This documentation

## License

This project is for personal use only. Use responsibly and respect SHEIN's terms of service.
