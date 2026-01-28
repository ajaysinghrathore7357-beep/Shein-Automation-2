"""
SHEIN Verse Product Monitor - Telegram Bot

Interactive bot with commands to configure and control monitoring.
Auto-check runs on a schedule without requiring commands.
Configuration is stored per-user in separate JSON databases.
Supports multiple users with isolated data.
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
import stock_monitor


AUTHORIZED_USER_IDS = ["7194175926", "1950577113"]

check_in_progress = False
next_check_time = None
new_product_queue = queue.Queue()


def is_authorized(update: Update) -> bool:
    """Check if the user is authorized to use this bot."""
    chat_id = str(update.effective_chat.id)
    return chat_id in AUTHORIZED_USER_IDS


def get_user_id(update: Update) -> str:
    """Get the user ID from the update."""
    return str(update.effective_chat.id)


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command - Welcome message and setup instructions."""
    if not is_authorized(update):
        await update.message.reply_text("You are not authorized to use this bot.")
        return
    
    user_id = get_user_id(update)
    
    welcome_message = (
        "SHEIN Verse Multi-User Stock Monitor\n\n"
        f"Your User ID: {user_id}\n\n"
        "I automatically monitor SHEIN Verse products and notify you about stock changes.\n\n"
        "COMMANDS:\n"
        "/status - View stock counts & your configuration\n"
        "/seturl <url> - Set SHEIN URL to monitor\n"
        "/setpin <pincode> - Set your delivery pincode\n"
        "/setproduct <code> - Set product optionCode to monitor\n"
        "/check - Run a stock check now\n"
        "/help - Show help\n\n"
        f"Auto-check runs every {config.CHECK_INTERVAL_MINUTES} minutes."
    )
    
    await update.message.reply_text(welcome_message)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /help command."""
    if not is_authorized(update):
        return
    
    help_text = (
        "SHEIN Stock Monitor Help\n\n"
        "SETUP:\n"
        "/setpin <pincode> - Set your delivery pincode\n"
        "  Example: /setpin 335704\n\n"
        "/seturl <url> - Set SHEIN Verse URL to monitor\n"
        "  Example: /seturl https://www.sheinindia.in/c/sverse-...\n\n"
        "/setproduct <code> - Set product optionCode\n"
        "  Example: /setproduct 443336453_pink\n\n"
        "MONITORING:\n"
        "/status - View current stock & your configuration\n"
        "/check - Run a manual stock check now\n\n"
        "MULTI-USER:\n"
        "Each user has separate settings stored in their own database.\n"
        "Your data is isolated from other users."
    )
    await update.message.reply_text(help_text)


async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /status command - Show SHEIN Verse stock counts and user configuration."""
    if not is_authorized(update):
        return
    
    user_id = get_user_id(update)
    
    await update.message.reply_text("Fetching stock information... Please wait.")
    
    stock_monitor.ensure_data_dir()
    
    men_count = stock_monitor.fetch_verse_product_count(stock_monitor.SHEIN_MEN_URL)
    women_count = stock_monitor.fetch_verse_product_count(stock_monitor.SHEIN_WOMEN_URL)
    
    user_data = stock_monitor.load_user_db(user_id)
    
    global next_check_time
    if next_check_time:
        next_check_str = next_check_time.strftime('%Y-%m-%d %H:%M:%S')
    else:
        next_check_str = f"Every {config.CHECK_INTERVAL_MINUTES} minutes"
    
    status_text = (
        "SHEIN VERSE STOCK STATUS\n"
        "=" * 30 + "\n\n"
        "AVAILABLE PRODUCTS:\n"
        f"  Men's: {men_count} items\n"
        f"  Women's: {women_count} items\n"
        f"  Total: {men_count + women_count} items\n\n"
        "YOUR CONFIGURATION:\n"
        f"  User ID: {user_id}\n"
        f"  Pincode: {user_data.get('pincode', 'Not set')}\n"
        f"  Option Code: {user_data.get('optionCode', 'Not set')}\n"
        f"  Last Known Stock: {user_data.get('lastKnownStock', 0)}\n"
        f"  Last Checked: {user_data.get('lastCheckedTimestamp', 'Never')}\n\n"
        f"Next auto-check: {next_check_str}"
    )
    
    await update.message.reply_text(status_text)


async def setpin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /setpin command - Set user's pincode."""
    if not is_authorized(update):
        return
    
    user_id = get_user_id(update)
    
    if not context.args:
        await update.message.reply_text(
            "Please provide your pincode.\n\n"
            "Usage: /setpin <pincode>\n\n"
            "Example: /setpin 335704"
        )
        return
    
    pincode = context.args[0].strip()
    
    if not pincode.isdigit() or len(pincode) != 6:
        await update.message.reply_text(
            "Invalid pincode. Please provide a 6-digit Indian pincode.\n"
            "Example: /setpin 335704"
        )
        return
    
    stock_monitor.ensure_data_dir()
    
    if stock_monitor.set_user_pincode(user_id, pincode):
        database.add_pincodes([pincode])
        
        await update.message.reply_text(
            f"Pincode set successfully!\n\n"
            f"Your pincode: {pincode}\n\n"
            "Use /status to see your current configuration."
        )
    else:
        await update.message.reply_text("Failed to save pincode. Please try again.")


async def seturl_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /seturl command - Set user's monitor URL."""
    if not is_authorized(update):
        return
    
    user_id = get_user_id(update)
    
    if not context.args:
        await update.message.reply_text(
            "Please provide the SHEIN URL to monitor.\n\n"
            "Usage: /seturl <shein_url>\n\n"
            "Examples:\n"
            "/seturl https://www.sheinindia.in/c/sverse-5939-37961?query=...\n\n"
            "Quick options:\n"
            "/seturl men - Monitor Men's products\n"
            "/seturl women - Monitor Women's products"
        )
        return
    
    url = ' '.join(context.args).strip()
    
    if url.lower() == 'men':
        url = stock_monitor.SHEIN_MEN_URL
    elif url.lower() == 'women':
        url = stock_monitor.SHEIN_WOMEN_URL
    
    if not url.startswith('https://www.sheinindia.in'):
        await update.message.reply_text(
            "Invalid URL. Please provide a valid SHEIN India URL.\n"
            "It should start with: https://www.sheinindia.in"
        )
        return
    
    stock_monitor.ensure_data_dir()
    
    if stock_monitor.set_user_monitor_url(user_id, url):
        await update.message.reply_text(
            f"Monitor URL set successfully!\n\n"
            f"URL: {url[:60]}...\n\n"
            "Use /status to see your current configuration."
        )
    else:
        await update.message.reply_text("Failed to save URL. Please try again.")


async def setproduct_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /setproduct command - Set user's product optionCode."""
    if not is_authorized(update):
        return
    
    user_id = get_user_id(update)
    
    if not context.args:
        await update.message.reply_text(
            "Please provide the product optionCode to monitor.\n\n"
            "Usage: /setproduct <optionCode>\n\n"
            "Example: /setproduct 443336453_pink\n\n"
            "The optionCode is the product ID with size/color suffix.\n"
            "You can find it in the product URL or API."
        )
        return
    
    option_code = context.args[0].strip()
    
    stock_monitor.ensure_data_dir()
    
    if stock_monitor.set_user_option_code(user_id, option_code):
        await update.message.reply_text(
            f"Product optionCode set successfully!\n\n"
            f"optionCode: {option_code}\n\n"
            "Use /check to check stock for this product."
        )
    else:
        await update.message.reply_text("Failed to save optionCode. Please try again.")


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
    
    pincodes_to_remove = []
    for arg in context.args:
        for p in arg.replace(',', ' ').split():
            p = p.strip()
            if p:
                pincodes_to_remove.append(p)
    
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
    
    cookies = ' '.join(context.args)
    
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
    """Handle /check command - Run a manual stock check for the user."""
    if not is_authorized(update):
        return
    
    global check_in_progress
    
    user_id = get_user_id(update)
    
    if check_in_progress:
        await update.message.reply_text("A check is already in progress. Please wait...")
        return
    
    check_in_progress = True
    
    await update.message.reply_text(
        f"Starting stock check for user {user_id}...\n\n"
        "This may take a few seconds..."
    )
    
    try:
        stock_monitor.ensure_data_dir()
        stock_monitor.fire_facebook_pixel()
        
        result = stock_monitor.check_stock_for_user(user_id)
        
        user_data = stock_monitor.load_user_db(user_id)
        
        if result:
            diff = result['difference']
            diff_str = f"+{diff}" if diff > 0 else str(diff)
            
            message = (
                "STOCK UPDATE DETECTED!\n"
                "=" * 30 + "\n\n"
                f"User ID: {user_id}\n"
                f"Old Stock: {result['oldStock']}\n"
                f"New Stock: {result['newStock']}\n"
                f"Difference: {diff_str}\n"
                f"Timestamp: {result['timestamp']}\n\n"
                + ("NEW STOCK ARRIVED!" if diff > 0 else "Stock decreased")
            )
        else:
            message = (
                "Stock Check Complete\n"
                "=" * 30 + "\n\n"
                f"User ID: {user_id}\n"
                f"Current Stock: {user_data.get('lastKnownStock', 0)}\n"
                f"Pincode: {user_data.get('pincode', 'Not set')}\n"
                f"Option Code: {user_data.get('optionCode', 'Not set')}\n\n"
                "No stock change detected."
            )
        
        await update.message.reply_text(message)
        
    except Exception as e:
        await update.message.reply_text(f"Error during check: {str(e)[:100]}")
        print(f"[BOT] Error during check: {e}")
    finally:
        check_in_progress = False


async def auto_check_job(context: ContextTypes.DEFAULT_TYPE):
    """Job callback for automatic scheduled checks for all users."""
    global next_check_time, check_in_progress
    
    if check_in_progress:
        return
    
    check_in_progress = True
    next_check_time = datetime.now() + timedelta(minutes=config.CHECK_INTERVAL_MINUTES)
    
    print(f"\n{'='*50}")
    print(f"[AUTO] Running scheduled check at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*50}")
    
    try:
        stock_monitor.ensure_data_dir()
        
        for user_id in AUTHORIZED_USER_IDS:
            try:
                print(f"[AUTO] Checking stock for user {user_id}")
                
                stock_monitor.fire_facebook_pixel()
                
                result = stock_monitor.check_stock_for_user(user_id)
                
                if result:
                    diff = result['difference']
                    diff_str = f"+{diff}" if diff > 0 else str(diff)
                    
                    message = (
                        "STOCK UPDATE!\n"
                        "=" * 30 + "\n\n"
                        f"Old Stock: {result['oldStock']}\n"
                        f"New Stock: {result['newStock']}\n"
                        f"Difference: {diff_str}\n"
                        f"Timestamp: {result['timestamp']}\n\n"
                        + ("NEW STOCK ARRIVED!" if diff > 0 else "Stock decreased")
                    )
                    
                    try:
                        await context.bot.send_message(
                            chat_id=int(user_id),
                            text=message
                        )
                        print(f"[AUTO] Sent stock update to user {user_id}")
                    except Exception as e:
                        print(f"[AUTO] Error sending to user {user_id}: {e}")
                
                await asyncio.sleep(2)
                
            except Exception as e:
                print(f"[AUTO] Error checking user {user_id}: {e}")
        
    except Exception as e:
        print(f"[AUTO] Error in auto-check: {e}")
    finally:
        check_in_progress = False
    
    print(f"[AUTO] Check cycle complete")


def new_product_callback(product_url: str):
    """Callback called by scraper when a new product is found."""
    global new_product_queue
    new_product_queue.put(product_url)


async def process_notification_queue(bot, chat_id: int, stop_event: threading.Event):
    """Process the notification queue and send instant messages."""
    global new_product_queue
    
    while not stop_event.is_set():
        try:
            product_url = new_product_queue.get(timeout=0.5)
            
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
    """Run a product check and send results."""
    global check_in_progress, new_product_queue
    
    if check_in_progress:
        return
    
    check_in_progress = True
    bot = context.bot if context else Bot(token=config.TELEGRAM_BOT_TOKEN)
    
    while not new_product_queue.empty():
        try:
            new_product_queue.get_nowait()
        except queue.Empty:
            break
    
    scraper.set_new_product_callback(new_product_callback)
    
    stop_event = threading.Event()
    notification_task = asyncio.create_task(process_notification_queue(bot, chat_id, stop_event))
    
    try:
        print(f"\n{'='*50}")
        print(f"[BOT] Check started at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"{'='*50}")
        
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, scraper.run_check_new)
        
        stop_event.set()
        await asyncio.sleep(0.5)
        notification_task.cancel()
        
        deliverables = database.get_new_deliverables()
        
        if deliverables:
            print(f"[BOT] Found {len(deliverables)} deliverable products")
            
            pincode_counts = {}
            for product_url, pincode in deliverables:
                pincode_counts[pincode] = pincode_counts.get(pincode, 0) + 1
            
            total_count = len(deliverables)
            pincode_breakdown = '\n'.join([f"  {pin}: {count} items" for pin, count in pincode_counts.items()])
            
            message = (
                f"NEW STOCK ALERT!\n\n"
                f"Total: {total_count} new items available\n\n"
                f"By Pincode:\n{pincode_breakdown}\n\n"
                f"Check SHEIN Verse for details!"
            )
            await bot.send_message(chat_id=chat_id, text=message)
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
        
        database.cleanup_old_entries(days=7)
        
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
    
    stock_monitor.ensure_data_dir()
    
    job_queue = application.job_queue
    
    next_check_time = datetime.now() + timedelta(seconds=30)
    
    job_queue.run_repeating(
        auto_check_job,
        interval=config.CHECK_INTERVAL_MINUTES * 60,
        first=30,
        name='auto_check'
    )
    
    print(f"[BOT] Auto-check scheduled every {config.CHECK_INTERVAL_MINUTES} minutes")
    print(f"[BOT] First check in 30 seconds")


def main():
    """Main entry point."""
    print("\n" + "="*60)
    print("   SHEIN VERSE MULTI-USER STOCK MONITOR")
    print("="*60)
    print(f"  Check Interval: {config.CHECK_INTERVAL_MINUTES} minutes")
    print(f"  Authorized Users: {', '.join(AUTHORIZED_USER_IDS)}")
    print("="*60 + "\n")
    
    database.init_db()
    stock_monitor.ensure_data_dir()
    
    pincodes = database.get_pincodes()
    auth_cookies = database.get_auth_cookies()
    print(f"[DB] Pincodes configured: {len(pincodes)}")
    print(f"[DB] Auth cookies: {'Set' if auth_cookies else 'Not set'}")
    
    for user_id in AUTHORIZED_USER_IDS:
        user_data = stock_monitor.load_user_db(user_id)
        print(f"[DB] User {user_id}: pincode={user_data.get('pincode', 'Not set')}")
    
    app = Application.builder().token(config.TELEGRAM_BOT_TOKEN).post_init(post_init).build()
    
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("status", status_command))
    app.add_handler(CommandHandler("setpin", setpin_command))
    app.add_handler(CommandHandler("seturl", seturl_command))
    app.add_handler(CommandHandler("setproduct", setproduct_command))
    app.add_handler(CommandHandler("rmpin", rmpin_command))
    app.add_handler(CommandHandler("listpin", listpin_command))
    app.add_handler(CommandHandler("settoken", settoken_command))
    app.add_handler(CommandHandler("check", check_command))
    
    print("[BOT] Bot started! Waiting for commands...")
    print("[BOT] Send /start to your bot on Telegram")
    print("[BOT] Auto-check will run automatically on schedule")
    
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
