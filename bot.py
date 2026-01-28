"""
SHEIN Verse Product Monitor - Telegram Bot

Interactive bot with commands to configure and control monitoring.
Auto-check runs on a schedule without requiring commands.
Configuration is stored in SQLite for persistence across restarts.
"""
import asyncio
import queue
import threading
from datetime import datetime, timedelta
from telegram import Update, Bot
from telegram.ext import Application, CommandHandler, ContextTypes
from telegram.error import TelegramError
import config
import database
import scraper


# Global state
check_in_progress = False
next_check_time = None
new_product_queue = queue.Queue()  # Thread-safe queue for instant notifications


def is_authorized(update: Update) -> bool:
    """Check if the user is authorized to use this bot."""
    chat_id = str(update.effective_chat.id)
    authorized_id = str(config.TELEGRAM_CHAT_ID)
    return chat_id == authorized_id


# ============================================================
# COMMAND HANDLERS
# ============================================================

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command - Welcome message and setup instructions."""
    if not is_authorized(update):
        return
    
    welcome_message = (
        "SHEIN Verse Product Monitor\n\n"
        "I automatically check SHEIN Verse products and notify you when they're available for delivery to your pincode.\n\n"
        "COMMANDS:\n"
        "/status - View current configuration\n"
        "/seturl <url> - Set SHEIN filtered URL\n"
        "/setpin <codes> - Add pincodes\n"
        "/rmpin <codes> - Remove pincodes\n"
        "/listpin - List all pincodes\n"
        "/settoken - Set SHEIN auth token (for API access)\n"
        "/check - Run a check now\n"
        "/help - Show help\n\n"
        f"Auto-check runs every {config.CHECK_INTERVAL_MINUTES} minutes."
    )
    
    await update.message.reply_text(welcome_message)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /help command."""
    if not is_authorized(update):
        return
    
    help_text = (
        "SHEIN Monitor Bot Help\n\n"
        "SETUP:\n"
        "/seturl <url> - Set your SHEIN filtered URL\n"
        "  Example: /seturl https://www.sheinindia.in/c/sverse...\n\n"
        "/setpin <codes> - Add pincodes (space-separated)\n"
        "  Example: /setpin 335704 110001\n\n"
        "/rmpin <codes> - Remove pincodes\n"
        "  Example: /rmpin 110001\n\n"
        "/listpin - List all configured pincodes\n\n"
        "/settoken - Set SHEIN auth cookies (for API delivery checking)\n\n"
        "MONITORING:\n"
        "/status - View current configuration\n"
        "/check - Run a manual check now\n\n"
        "HOW TO GET YOUR SHEIN URL:\n"
        "1. Go to sheinindia.in\n"
        "2. Browse to SHEIN Verse\n"
        "3. Apply your filters (size, gender, etc.)\n"
        "4. Copy the full URL from browser\n"
        "5. Use /seturl to save it\n\n"
        "FOR DELIVERY CHECKING:\n"
        "Use /settoken to provide your SHEIN session cookies.\n"
        "This enables accurate API-based delivery checking."
    )
    await update.message.reply_text(help_text)


async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /status command - Show current configuration."""
    if not is_authorized(update):
        return
    
    # Get data from database
    filtered_url = database.get_filtered_url()
    pincodes = database.get_pincodes()
    last_check = database.get_last_check_time()
    stats = database.get_stats()
    
    # Format URL display
    if filtered_url:
        url_display = filtered_url[:60] + "..." if len(filtered_url) > 60 else filtered_url
    else:
        url_display = "Not configured"
    
    # Format pincodes
    pincodes_str = ', '.join(pincodes) if pincodes else "None configured"
    
    # Format last check time
    last_check_str = last_check if last_check else "Never"
    
    # Format next check time
    global next_check_time
    if next_check_time:
        next_check_str = next_check_time.strftime('%Y-%m-%d %H:%M:%S')
    else:
        next_check_str = f"Every {config.CHECK_INTERVAL_MINUTES} minutes"
    
    status_text = (
        "Current Configuration\n\n"
        f"Check Interval: {config.CHECK_INTERVAL_MINUTES} minutes\n"
        f"Pincodes ({len(pincodes)}): {pincodes_str}\n"
        f"URL: {url_display}\n\n"
        "Statistics:\n"
        f"  Products seen: {stats['seen_products']}\n"
        f"  Deliveries found: {stats['total_deliveries']}\n"
        f"  Pending notifications: {stats['pending_notifications']}\n\n"
        f"Last check: {last_check_str}\n"
        f"Next check: {next_check_str}"
    )
    
    await update.message.reply_text(status_text)


async def seturl_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /seturl command - Set SHEIN filtered URL."""
    if not is_authorized(update):
        return
    
    if not context.args:
        await update.message.reply_text(
            "Please provide a URL.\n\n"
            "Usage: /seturl <your-shein-url>\n\n"
            "Example:\n"
            "/seturl https://www.sheinindia.in/c/sverse-5939-37961?query=..."
        )
        return
    
    url = ' '.join(context.args)
    
    # Validate URL
    if not url.startswith('https://'):
        await update.message.reply_text("URL must start with https://")
        return
    
    if 'shein' not in url.lower():
        await update.message.reply_text("This doesn't look like a SHEIN URL.")
        return
    
    # Save to database
    if database.set_filtered_url(url):
        url_display = url[:80] + "..." if len(url) > 80 else url
        await update.message.reply_text(
            f"URL Updated!\n\n"
            f"Saved: {url_display}\n\n"
            "Use /check to test it."
        )
    else:
        await update.message.reply_text("Failed to save URL. Please try again.")


async def setpin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /setpin command - Add pincodes."""
    if not is_authorized(update):
        return
    
    if not context.args:
        await update.message.reply_text(
            "Please provide pincodes.\n\n"
            "Usage: /setpin <pincode1> <pincode2> ...\n\n"
            "Examples:\n"
            "/setpin 335704\n"
            "/setpin 335704 110001 400001"
        )
        return
    
    # Parse and validate pincodes
    valid_pincodes = []
    invalid_pincodes = []
    
    for arg in context.args:
        # Handle comma-separated as well
        for p in arg.replace(',', ' ').split():
            p = p.strip()
            if p.isdigit() and 5 <= len(p) <= 6:
                valid_pincodes.append(p)
            elif p:
                invalid_pincodes.append(p)
    
    if invalid_pincodes:
        await update.message.reply_text(
            f"Invalid pincodes (must be 5-6 digits): {', '.join(invalid_pincodes)}"
        )
        if not valid_pincodes:
            return
    
    # Add to database
    added = database.add_pincodes(valid_pincodes)
    
    if added:
        current_pincodes = database.get_pincodes()
        await update.message.reply_text(
            f"Added: {', '.join(added)}\n\n"
            f"Current pincodes ({len(current_pincodes)}): {', '.join(current_pincodes)}"
        )
    else:
        await update.message.reply_text(
            "Pincodes already exist or nothing to add."
        )


async def rmpin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /rmpin command - Remove pincodes."""
    if not is_authorized(update):
        return
    
    if not context.args:
        await update.message.reply_text(
            "Please provide pincodes to remove.\n\n"
            "Usage: /rmpin <pincode1> <pincode2> ...\n\n"
            "Example: /rmpin 110001 400001"
        )
        return
    
    # Parse pincodes
    pincodes_to_remove = []
    for arg in context.args:
        for p in arg.replace(',', ' ').split():
            p = p.strip()
            if p:
                pincodes_to_remove.append(p)
    
    # Remove from database
    removed = database.remove_pincodes(pincodes_to_remove)
    
    if removed:
        current_pincodes = database.get_pincodes()
        if current_pincodes:
            await update.message.reply_text(
                f"Removed: {', '.join(removed)}\n\n"
                f"Remaining pincodes ({len(current_pincodes)}): {', '.join(current_pincodes)}"
            )
        else:
            await update.message.reply_text(
                f"Removed: {', '.join(removed)}\n\n"
                "No pincodes configured."
            )
    else:
        await update.message.reply_text("No matching pincodes found to remove.")


async def listpin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /listpin command - List all pincodes."""
    if not is_authorized(update):
        return
    
    pincodes = database.get_pincodes()
    
    if pincodes:
        await update.message.reply_text(
            f"Configured Pincodes ({len(pincodes)}):\n\n"
            + '\n'.join(pincodes)
        )
    else:
        await update.message.reply_text("No pincodes configured.")


async def settoken_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /settoken command - Set SHEIN auth cookies for API access."""
    if not is_authorized(update):
        return
    
    if not context.args:
        # Check current status
        current_token = database.get_auth_cookies()
        status = "Set" if current_token else "Not set"
        
        await update.message.reply_text(
            f"SHEIN Auth Cookies: {status}\n\n"
            "To set your auth cookies:\n\n"
            "1. Open SHEIN India in your browser (logged in)\n"
            "2. Open Developer Tools (F12)\n"
            "3. Go to Network tab\n"
            "4. Click on any request to sheinindia.in\n"
            "5. Find 'Cookie' in Request Headers\n"
            "6. Copy the ENTIRE cookie value\n"
            "7. Send: /settoken <cookie_value>\n\n"
            "This enables API-based delivery checking."
        )
        return
    
    # Join all args (cookies can have spaces)
    cookies = ' '.join(context.args)
    
    # Basic validation - should contain some expected cookie names
    if 'deviceId' not in cookies and 'V=' not in cookies:
        await update.message.reply_text(
            "This doesn't look like valid SHEIN cookies.\n"
            "Please copy the entire Cookie header value from your browser."
        )
        return
    
    if database.set_auth_cookies(cookies):
        await update.message.reply_text(
            "Auth cookies saved!\n\n"
            "API-based delivery checking is now enabled.\n"
            "Use /check to test it."
        )
    else:
        await update.message.reply_text("Failed to save cookies. Please try again.")


async def check_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /check command - Run a manual check."""
    if not is_authorized(update):
        return
    
    global check_in_progress
    
    if check_in_progress:
        await update.message.reply_text("A check is already in progress. Please wait...")
        return
    
    # Validate configuration
    filtered_url = database.get_filtered_url()
    pincodes = database.get_pincodes()
    
    if not filtered_url:
        await update.message.reply_text(
            "No URL configured!\n\n"
            "Use /seturl to set your SHEIN filtered URL first."
        )
        return
    
    url_display = filtered_url[:50] + "..." if len(filtered_url) > 50 else filtered_url
    pincodes_str = ', '.join(pincodes) if pincodes else "None"
    
    await update.message.reply_text(
        "Starting check...\n\n"
        f"URL: {url_display}\n"
        f"Pincodes: {pincodes_str}\n\n"
        "This may take a few minutes..."
    )
    
    await run_check(update.effective_chat.id, context)


# ============================================================
# AUTO-CHECK AND SCHEDULING
# ============================================================

async def auto_check_job(context: ContextTypes.DEFAULT_TYPE):
    """Job callback for automatic scheduled checks."""
    global next_check_time
    
    # Calculate next check time
    next_check_time = datetime.now() + timedelta(minutes=config.CHECK_INTERVAL_MINUTES)
    
    # Run the check
    chat_id = int(config.TELEGRAM_CHAT_ID)
    await run_check(chat_id, context, silent_if_empty=True)


def new_product_callback(product_url: str):
    """
    Callback called by scraper when a new product is found.
    Adds to queue for instant notification.
    """
    global new_product_queue
    new_product_queue.put(product_url)


async def process_notification_queue(bot, chat_id: int, stop_event: threading.Event):
    """Process the notification queue and send instant messages."""
    global new_product_queue
    
    while not stop_event.is_set():
        try:
            # Non-blocking check with timeout
            product_url = new_product_queue.get(timeout=0.5)
            
            # Send instant notification
            message = (
                "NEW PRODUCT FOUND!\n\n"
                f"LINK: {product_url}\n\n"
                "Checking delivery availability..."
            )
            await bot.send_message(chat_id=chat_id, text=message)
            print(f"[BOT] Sent instant notification for new product")
            
        except queue.Empty:
            continue
        except Exception as e:
            print(f"[BOT] Error sending instant notification: {e}")


async def run_check(chat_id: int, context: ContextTypes.DEFAULT_TYPE, silent_if_empty: bool = False):
    """
    Run a product check and send results.
    
    Args:
        chat_id: Telegram chat ID to send notifications to
        context: Telegram context
        silent_if_empty: If True, don't send message if no new products found
    """
    global check_in_progress, new_product_queue
    
    if check_in_progress:
        return
    
    check_in_progress = True
    bot = context.bot if context else Bot(token=config.TELEGRAM_BOT_TOKEN)
    
    # Clear queue before starting
    while not new_product_queue.empty():
        try:
            new_product_queue.get_nowait()
        except queue.Empty:
            break
    
    # Set up callback for instant notifications (will be applied inside executor)
    scraper.set_new_product_callback(new_product_callback)
    
    # Start notification processor task
    stop_event = threading.Event()
    notification_task = asyncio.create_task(process_notification_queue(bot, chat_id, stop_event))
    
    try:
        print(f"\n{'='*50}")
        print(f"[BOT] Check started at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"{'='*50}")
        
        # Run the scraper in a separate thread to avoid blocking
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, scraper.run_check_new)
        
        # Stop the notification processor
        stop_event.set()
        await asyncio.sleep(0.5)  # Give it time to process remaining items
        notification_task.cancel()
        
        # Get new deliverable products (with confirmed pincode delivery)
        deliverables = database.get_new_deliverables()
        
        if deliverables:
            print(f"[BOT] Found {len(deliverables)} deliverable products")
            
            # Send delivery confirmation notifications
            for product_url, pincode in deliverables:
                message = (
                    "DELIVERY AVAILABLE!\n\n"
                    f"PINCODE: {pincode}\n"
                    f"LINK: {product_url}"
                )
                await bot.send_message(chat_id=chat_id, text=message)
                await asyncio.sleep(0.5)
        else:
            print("[BOT] No deliverable products found")
            if not silent_if_empty:
                stats = database.get_stats()
                await bot.send_message(
                    chat_id=chat_id, 
                    text=(
                        "Check Complete\n\n"
                        f"Products seen: {stats['seen_products']}\n"
                        f"Deliveries found: {stats['total_deliveries']}\n"
                        "No new matches this time."
                    )
                )
        
        # Periodic cleanup
        database.cleanup_old_entries(days=7)
        
        # Print stats
        stats = database.get_stats()
        print(f"[BOT] Stats: {stats}")
        
    except Exception as e:
        print(f"[BOT] Error during check: {e}")
        if not silent_if_empty:
            try:
                await bot.send_message(chat_id=chat_id, text=f"Error during check: {str(e)[:100]}")
            except Exception:
                pass
    finally:
        stop_event.set()
        try:
            notification_task.cancel()
        except Exception:
            pass
        check_in_progress = False


async def post_init(application: Application):
    """Called after the application is initialized."""
    global next_check_time
    
    # Schedule automatic checks using job_queue
    job_queue = application.job_queue
    
    # Run first check after 30 seconds, then every CHECK_INTERVAL_MINUTES
    next_check_time = datetime.now() + timedelta(seconds=30)
    
    job_queue.run_repeating(
        auto_check_job,
        interval=config.CHECK_INTERVAL_MINUTES * 60,
        first=30,  # First check after 30 seconds
        name='auto_check'
    )
    
    print(f"[BOT] Auto-check scheduled every {config.CHECK_INTERVAL_MINUTES} minutes")
    print(f"[BOT] First check in 30 seconds")


def main():
    """Main entry point."""
    print("\n" + "="*60)
    print("   SHEIN VERSE PRODUCT MONITOR")
    print("="*60)
    print(f"  Check Interval: {config.CHECK_INTERVAL_MINUTES} minutes")
    print(f"  Authorized Chat ID: {config.TELEGRAM_CHAT_ID}")
    print("="*60 + "\n")
    
    # Initialize database
    database.init_db()
    
    # Show current configuration
    pincodes = database.get_pincodes()
    filtered_url = database.get_filtered_url()
    print(f"[DB] Pincodes configured: {len(pincodes)}")
    print(f"[DB] URL configured: {'Yes' if filtered_url else 'No'}")
    
    # Build application
    app = Application.builder().token(config.TELEGRAM_BOT_TOKEN).post_init(post_init).build()
    
    # Add command handlers
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("status", status_command))
    app.add_handler(CommandHandler("seturl", seturl_command))
    app.add_handler(CommandHandler("setpin", setpin_command))
    app.add_handler(CommandHandler("rmpin", rmpin_command))
    app.add_handler(CommandHandler("listpin", listpin_command))
    app.add_handler(CommandHandler("settoken", settoken_command))
    app.add_handler(CommandHandler("check", check_command))
    
    print("[BOT] Bot started! Waiting for commands...")
    print("[BOT] Send /start to your bot on Telegram")
    print("[BOT] Auto-check will run automatically on schedule")
    
    # Run the bot
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
