"""
SHEIN Verse Product Monitor - Telegram Bot

Interactive bot with commands to configure and control monitoring.
Auto-check runs on a schedule without requiring commands.
Supports MULTIPLE USERS with isolated JSON storage per user.
"""
import asyncio
import queue
import threading
import requests
import re
from datetime import datetime, timedelta
from telegram import Update, Bot
from telegram.ext import Application, CommandHandler, ContextTypes
from telegram.error import TelegramError
import config
import user_database

user_check_in_progress = {}
user_notification_queues = {}
next_check_time = None
global_check_lock = threading.Lock()

def get_user_queue(user_id: str):
    """Get or create a notification queue for a user."""
    if user_id not in user_notification_queues:
        user_notification_queues[user_id] = queue.Queue()
    return user_notification_queues[user_id]

def is_user_check_in_progress(user_id: str) -> bool:
    """Check if a check is in progress for a specific user."""
    return user_check_in_progress.get(user_id, False)

def set_user_check_in_progress(user_id: str, in_progress: bool):
    """Set the check in progress status for a specific user."""
    user_check_in_progress[user_id] = in_progress

MEN_URL = "https://www.sheinindia.in/c/sverse-5939-37961?query=%3Arelevance%3Agenderfilter%3AMen&gridColumns=2&segmentIds=22%2C15%2C7%2C18&customerType=New&includeUnratedProducts=false&customertype=New"
WOMEN_URL = "https://www.sheinindia.in/c/sverse-5939-37961?query=%3Arelevance%3Agenderfilter%3AWomen&gridColumns=2&segmentIds=22%2C15%2C7%2C18&customerType=New&includeUnratedProducts=false&customertype=New"


def is_authorized(update: Update) -> bool:
    """Check if the user is authorized to use this bot."""
    chat_id = str(update.effective_chat.id)
    return user_database.is_authorized_user(chat_id)


def get_user_id(update: Update) -> str:
    """Get the user ID from the update."""
    return str(update.effective_chat.id)


def fetch_stock_count_with_playwright(url: str) -> int:
    """
    Fetch the total available stock count from a SHEIN category URL using Playwright.
    Scrolls to load all products and counts them.
    """
    import scraper
    import time
    
    try:
        scraper_instance = scraper.get_scraper()
        
        print(f"[STATUS] Fetching stock count from: {url[:60]}...")
        scraper_instance.page.goto(url, wait_until='domcontentloaded', timeout=60000)
        scraper_instance._random_delay(2, 3)
        
        scraper_instance.page.wait_for_selector('a[href*="/p/"]', timeout=15000)
        scraper_instance._random_delay(1, 2)
        
        page_content = scraper_instance.page.content()
        total_match = re.search(r'"total"\s*:\s*(\d+)', page_content)
        if total_match:
            total_count = int(total_match.group(1))
            print(f"[STATUS] Found total count from page data: {total_count}")
            return total_count
        
        product_urls = set()
        max_scrolls = 10
        last_count = 0
        
        for scroll in range(max_scrolls):
            links = scraper_instance.page.locator('a[href*="/p/"]').all()
            
            for link in links:
                try:
                    href = link.get_attribute('href')
                    if href and '/p/' in href:
                        base_url = href.split('?')[0]
                        product_urls.add(base_url)
                except Exception:
                    continue
            
            current_count = len(product_urls)
            print(f"[STATUS] Scroll {scroll + 1}: Found {current_count} products so far")
            
            if current_count == last_count:
                break
            
            last_count = current_count
            
            scraper_instance.page.evaluate("window.scrollBy(0, 1000)")
            time.sleep(1.5)
        
        count = len(product_urls)
        print(f"[STATUS] Final count: {count} products")
        return count
        
    except Exception as e:
        print(f"[STATUS] Error fetching stock count with Playwright: {e}")
        return 0


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command - Welcome message and setup instructions."""
    if not is_authorized(update):
        await update.message.reply_text("Sorry, you are not authorized to use this bot.")
        return
    
    user_id = get_user_id(update)
    
    welcome_message = (
        "SHEIN Verse Product Monitor\n\n"
        f"Welcome User: {user_id}\n\n"
        "I automatically check SHEIN Verse products and notify you when they're available for delivery to your pincode.\n\n"
        "COMMANDS:\n"
        "/status - View stock counts for MEN/WOMEN categories\n"
        "/mystatus - View your personal configuration\n"
        "/seturl <url> - Set your SHEIN filtered URL\n"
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
        "/status - View MEN/WOMEN stock counts\n"
        "/mystatus - View your personal configuration\n"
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
    """Handle /status command - Show MEN/WOMEN stock counts using Playwright."""
    if not is_authorized(update):
        return
    
    await update.message.reply_text("Fetching stock counts using browser... This may take a moment.")
    
    loop = asyncio.get_event_loop()
    men_count = await loop.run_in_executor(None, fetch_stock_count_with_playwright, MEN_URL)
    women_count = await loop.run_in_executor(None, fetch_stock_count_with_playwright, WOMEN_URL)
    
    status_text = (
        "SHEIN Verse Stock Status\n\n"
        f"MEN: {men_count} products available\n"
        f"WOMEN: {women_count} products available\n\n"
        f"TOTAL: {men_count + women_count} products\n\n"
        f"Checked at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )
    
    await update.message.reply_text(status_text)


async def mystatus_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /mystatus command - Show user's personal configuration."""
    if not is_authorized(update):
        return
    
    user_id = get_user_id(update)
    
    filtered_url = user_database.get_user_url(user_id)
    pincodes = user_database.get_user_pincodes(user_id)
    stats = user_database.get_user_stats(user_id)
    data = user_database.load_user_data(user_id)
    last_check = data.get("lastCheckedTimestamp")
    
    if filtered_url:
        url_display = filtered_url[:60] + "..." if len(filtered_url) > 60 else filtered_url
    else:
        url_display = "Not configured"
    
    pincodes_str = ', '.join(pincodes) if pincodes else "None configured"
    last_check_str = last_check if last_check else "Never"
    
    global next_check_time
    if next_check_time:
        next_check_str = next_check_time.strftime('%Y-%m-%d %H:%M:%S')
    else:
        next_check_str = f"Every {config.CHECK_INTERVAL_MINUTES} minutes"
    
    status_text = (
        f"Your Configuration (User: {user_id})\n\n"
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
    """Handle /seturl command - Set SHEIN filtered URL for this user."""
    if not is_authorized(update):
        return
    
    user_id = get_user_id(update)
    
    if not context.args:
        await update.message.reply_text(
            "Please provide a URL.\n\n"
            "Usage: /seturl <your-shein-url>\n\n"
            "Example:\n"
            "/seturl https://www.sheinindia.in/c/sverse-5939-37961?query=..."
        )
        return
    
    url = ' '.join(context.args)
    
    if not url.startswith('https://'):
        await update.message.reply_text("URL must start with https://")
        return
    
    if 'shein' not in url.lower():
        await update.message.reply_text("This doesn't look like a SHEIN URL.")
        return
    
    if user_database.set_user_url(user_id, url):
        url_display = url[:80] + "..." if len(url) > 80 else url
        await update.message.reply_text(
            f"URL Updated!\n\n"
            f"Saved: {url_display}\n\n"
            "Use /check to test it."
        )
    else:
        await update.message.reply_text("Failed to save URL. Please try again.")


async def setpin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /setpin command - Add pincodes for this user."""
    if not is_authorized(update):
        return
    
    user_id = get_user_id(update)
    
    if not context.args:
        await update.message.reply_text(
            "Please provide pincodes.\n\n"
            "Usage: /setpin <pincode1> <pincode2> ...\n\n"
            "Examples:\n"
            "/setpin 335704\n"
            "/setpin 335704 110001 400001"
        )
        return
    
    valid_pincodes = []
    invalid_pincodes = []
    
    for arg in context.args:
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
    
    added = user_database.add_user_pincodes(user_id, valid_pincodes)
    
    if added:
        current_pincodes = user_database.get_user_pincodes(user_id)
        await update.message.reply_text(
            f"Added: {', '.join(added)}\n\n"
            f"Current pincodes ({len(current_pincodes)}): {', '.join(current_pincodes)}"
        )
    else:
        await update.message.reply_text(
            "Pincodes already exist or nothing to add."
        )


async def rmpin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /rmpin command - Remove pincodes for this user."""
    if not is_authorized(update):
        return
    
    user_id = get_user_id(update)
    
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
    
    removed = user_database.remove_user_pincodes(user_id, pincodes_to_remove)
    
    if removed:
        current_pincodes = user_database.get_user_pincodes(user_id)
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
    """Handle /listpin command - List all pincodes for this user."""
    if not is_authorized(update):
        return
    
    user_id = get_user_id(update)
    pincodes = user_database.get_user_pincodes(user_id)
    
    if pincodes:
        await update.message.reply_text(
            f"Configured Pincodes ({len(pincodes)}):\n\n"
            + '\n'.join(pincodes)
        )
    else:
        await update.message.reply_text("No pincodes configured.")


async def settoken_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /settoken command - Set SHEIN auth cookies for this user."""
    if not is_authorized(update):
        return
    
    user_id = get_user_id(update)
    
    if not context.args:
        current_token = user_database.get_user_auth_cookies(user_id)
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
    
    if user_database.set_user_auth_cookies(user_id, cookies):
        await update.message.reply_text(
            "Auth cookies saved!\n\n"
            "API-based delivery checking is now enabled.\n"
            "Use /check to test it."
        )
    else:
        await update.message.reply_text("Failed to save cookies. Please try again.")


async def check_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /check command - Run a manual check for this user."""
    if not is_authorized(update):
        return
    
    user_id = get_user_id(update)
    
    if is_user_check_in_progress(user_id):
        await update.message.reply_text("A check is already in progress for you. Please wait...")
        return
    
    filtered_url = user_database.get_user_url(user_id)
    pincodes = user_database.get_user_pincodes(user_id)
    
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
    
    await run_check_for_user(user_id, update.effective_chat.id, context)


async def auto_check_job(context: ContextTypes.DEFAULT_TYPE):
    """Job callback for automatic scheduled checks - processes ALL users."""
    global next_check_time
    
    next_check_time = datetime.now() + timedelta(minutes=config.CHECK_INTERVAL_MINUTES)
    
    for user_id in user_database.get_all_authorized_users():
        try:
            await run_check_for_user(user_id, int(user_id), context, silent_if_empty=True)
        except Exception as e:
            print(f"[BOT] Error checking user {user_id}: {e}")


def create_user_callback(user_id: str):
    """Create a user-specific callback for new product notifications."""
    def callback(product_url: str):
        user_queue = get_user_queue(user_id)
        user_queue.put(product_url)
    return callback


async def process_notification_queue(bot, chat_id: int, user_id: str, stop_event: threading.Event):
    """Process the notification queue and send instant messages for a specific user."""
    user_queue = get_user_queue(user_id)
    
    while not stop_event.is_set():
        try:
            product_url = user_queue.get(timeout=0.5)
            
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


async def run_check_for_user(user_id: str, chat_id: int, context: ContextTypes.DEFAULT_TYPE, silent_if_empty: bool = False):
    """
    Run a product check for a specific user with their isolated data.
    Each user gets their own callback closure for complete isolation.
    Uses global lock to prevent any concurrent checks.
    """
    global global_check_lock
    import scraper
    
    if is_user_check_in_progress(user_id):
        return
    
    if not global_check_lock.acquire(blocking=False):
        if not silent_if_empty:
            bot = context.bot if context else Bot(token=config.TELEGRAM_BOT_TOKEN)
            await bot.send_message(chat_id=chat_id, text="Another check is in progress. Please wait...")
        return
    
    set_user_check_in_progress(user_id, True)
    bot = context.bot if context else Bot(token=config.TELEGRAM_BOT_TOKEN)
    
    user_queue = get_user_queue(user_id)
    while not user_queue.empty():
        try:
            user_queue.get_nowait()
        except queue.Empty:
            break
    
    user_callback = create_user_callback(user_id)
    scraper.set_new_product_callback(user_callback)
    
    stop_event = threading.Event()
    notification_task = asyncio.create_task(process_notification_queue(bot, chat_id, user_id, stop_event))
    
    try:
        print(f"\n{'='*50}")
        print(f"[BOT] Check started for user {user_id} at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"{'='*50}")
        
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, lambda: run_scraper_for_user(user_id))
        
        stop_event.set()
        await asyncio.sleep(0.5)
        notification_task.cancel()
        
        deliverables = user_database.get_user_new_deliverables(user_id)
        
        if deliverables:
            print(f"[BOT] Found {len(deliverables)} deliverable products for user {user_id}")
            
            for product_url, pincode in deliverables:
                message = (
                    "DELIVERY AVAILABLE!\n\n"
                    f"PINCODE: {pincode}\n"
                    f"LINK: {product_url}"
                )
                await bot.send_message(chat_id=chat_id, text=message)
                await asyncio.sleep(0.5)
        else:
            print(f"[BOT] No deliverable products found for user {user_id}")
            if not silent_if_empty:
                stats = user_database.get_user_stats(user_id)
                await bot.send_message(
                    chat_id=chat_id, 
                    text=(
                        "Check Complete\n\n"
                        f"Products seen: {stats['seen_products']}\n"
                        f"Deliveries found: {stats['total_deliveries']}\n"
                        "No new matches this time."
                    )
                )
        
        user_database.cleanup_user_old_entries(user_id)
        user_database.update_user_last_check(user_id)
        
        stats = user_database.get_user_stats(user_id)
        print(f"[BOT] User {user_id} Stats: {stats}")
        
    except Exception as e:
        print(f"[BOT] Error during check for user {user_id}: {e}")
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
        set_user_check_in_progress(user_id, False)
        scraper.set_new_product_callback(None)
        try:
            global_check_lock.release()
        except Exception:
            pass


def run_scraper_for_user(user_id: str):
    """Run the scraper for a specific user with their isolated configuration."""
    import scraper
    
    filtered_url = user_database.get_user_url(user_id)
    pincodes = user_database.get_user_pincodes(user_id)
    
    if not filtered_url:
        print(f"[SCRAPER] No URL configured for user {user_id} - skipping")
        return 0
    
    if not pincodes:
        print(f"[SCRAPER] No pincodes configured for user {user_id} - skipping delivery checks")
    
    print(f"\n[SCRAPER] Starting check for user {user_id}")
    print(f"[SCRAPER] URL: {filtered_url[:60]}...")
    print(f"[SCRAPER] Pincodes: {', '.join(pincodes) if pincodes else 'None'}")
    
    try:
        scraper_instance = scraper.get_scraper()
        
        product_urls = scraper_instance.collect_product_links(filtered_url)
        
        if not product_urls:
            print(f"[SCRAPER] No products found for user {user_id}")
            return 0
        
        new_products = []
        for product_url in product_urls:
            if not user_database.is_product_seen(user_id, product_url):
                new_products.append(product_url)
        
        print(f"[SCRAPER] {len(new_products)} new products to process for user {user_id}")
        
        if not new_products:
            return 0
        
        total_deliverable = 0
        callback = scraper._new_product_callback
        
        user_cookies = user_database.get_auth_cookies(user_id)
        if user_cookies:
            print(f"[SCRAPER] Using user's auth cookies for API calls")
        
        for product_url in new_products:
            if callback:
                try:
                    callback(product_url)
                    print(f"[SCRAPER] Sent new product notification for: {product_url}")
                except Exception as e:
                    print(f"[SCRAPER] Failed to send notification: {e}")
            
            product_id = scraper_instance.extract_product_id(product_url)
            if not product_id:
                user_database.mark_product_seen(user_id, product_url)
                continue
            
            for pincode in pincodes:
                is_deliverable = scraper_instance.check_delivery_via_api(product_id, pincode, user_cookies)
                
                if is_deliverable:
                    is_new = user_database.save_delivery_result(user_id, product_url, pincode)
                    if is_new:
                        total_deliverable += 1
                        print(f"[SCRAPER] DELIVERY AVAILABLE for user {user_id}: {product_url} -> {pincode}")
            
            user_database.mark_product_seen(user_id, product_url)
        
        return total_deliverable
        
    except Exception as e:
        print(f"[SCRAPER] Error for user {user_id}: {e}")
        return 0


async def post_init(application: Application):
    """Called after the application is initialized."""
    global next_check_time
    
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
    print(f"[BOT] Authorized users: {', '.join(user_database.get_all_authorized_users())}")


def main():
    """Main entry point."""
    print("\n" + "="*60)
    print("   SHEIN VERSE PRODUCT MONITOR (MULTI-USER)")
    print("="*60)
    print(f"  Check Interval: {config.CHECK_INTERVAL_MINUTES} minutes")
    print(f"  Authorized Users: {', '.join(user_database.get_all_authorized_users())}")
    print("="*60 + "\n")
    
    for user_id in user_database.get_all_authorized_users():
        data = user_database.load_user_data(user_id)
        url_configured = "Yes" if data.get("monitorUrl") else "No"
        pincodes_count = len(data.get("pincodes", []))
        print(f"[DB] User {user_id}: URL={url_configured}, Pincodes={pincodes_count}")
    
    app = Application.builder().token(config.TELEGRAM_BOT_TOKEN).post_init(post_init).build()
    
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("status", status_command))
    app.add_handler(CommandHandler("mystatus", mystatus_command))
    app.add_handler(CommandHandler("seturl", seturl_command))
    app.add_handler(CommandHandler("Seturl", seturl_command))
    app.add_handler(CommandHandler("setpin", setpin_command))
    app.add_handler(CommandHandler("rmpin", rmpin_command))
    app.add_handler(CommandHandler("listpin", listpin_command))
    app.add_handler(CommandHandler("settoken", settoken_command))
    app.add_handler(CommandHandler("check", check_command))
    
    print("[BOT] Bot started! Waiting for commands...")
    print("[BOT] Auto-check will run automatically on schedule")
    
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
