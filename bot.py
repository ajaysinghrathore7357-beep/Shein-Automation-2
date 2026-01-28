"""
SHEIN Verse Product Monitor - Telegram Bot

Interactive bot with commands to configure and control monitoring.
"""
import asyncio
import os
from datetime import datetime
from telegram import Update, Bot
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters
from telegram.error import TelegramError
import config
import database
import scraper


user_settings = {
    'filtered_url': config.FILTERED_URL,
    'pincodes': config.PINCODES_TO_CHECK.copy(),
    'check_interval': config.CHECK_INTERVAL_MINUTES,
    'is_monitoring': False
}

check_in_progress = False
app_instance = None


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command - Welcome message and setup instructions."""
    chat_id = update.effective_chat.id
    
    welcome_message = (
        "👋 *Welcome to SHEIN Verse Product Monitor!*\n\n"
        "I automatically check SHEIN Verse products and notify you when they're available for delivery to your pincode.\n\n"
        "*📋 Available Commands:*\n"
        "/start - Show this welcome message\n"
        "/status - View current configuration\n"
        "/seturl - Set SHEIN filtered URL\n"
        "/setpincodes - Set pincodes to check\n"
        "/setinterval - Set check interval (minutes)\n"
        "/check - Run a check now\n"
        "/startmon - Start automatic monitoring\n"
        "/stopmon - Stop automatic monitoring\n"
        "/help - Show help\n\n"
        f"*Your Chat ID:* `{chat_id}`\n\n"
        "Use /status to see your current settings!"
    )
    
    await update.message.reply_text(welcome_message, parse_mode='Markdown')


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /help command."""
    help_text = (
        "*📖 SHEIN Monitor Bot Help*\n\n"
        "*Setup Commands:*\n"
        "• /seturl `<url>` - Set your SHEIN filtered URL\n"
        "  Example: /seturl https://sheinindia.in/c/sverse...\n\n"
        "• /setpincodes `<codes>` - Set pincodes (comma-separated)\n"
        "  Example: /setpincodes 335704,110001\n\n"
        "• /setinterval `<minutes>` - Set check frequency\n"
        "  Example: /setinterval 10\n\n"
        "*Control Commands:*\n"
        "• /startmon - Start automatic monitoring\n"
        "• /stopmon - Stop automatic monitoring\n"
        "• /check - Run a manual check now\n"
        "• /status - View current configuration\n\n"
        "*How to get your SHEIN URL:*\n"
        "1. Go to sheinindia.in\n"
        "2. Browse to SHEIN Verse\n"
        "3. Apply your filters (size, gender, etc.)\n"
        "4. Copy the full URL from browser\n"
        "5. Use /seturl to save it"
    )
    await update.message.reply_text(help_text, parse_mode='Markdown')


async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /status command - Show current configuration."""
    global user_settings
    
    url_display = user_settings['filtered_url'][:60] + "..." if len(user_settings['filtered_url']) > 60 else user_settings['filtered_url']
    pincodes_str = ', '.join(user_settings['pincodes']) if user_settings['pincodes'] else 'Not set'
    
    stats = database.get_stats()
    
    status_text = (
        "*📊 Current Configuration*\n\n"
        f"*Monitoring:* {'🟢 Active' if user_settings['is_monitoring'] else '🔴 Stopped'}\n"
        f"*Check Interval:* {user_settings['check_interval']} minutes\n"
        f"*Pincodes:* {pincodes_str}\n"
        f"*URL:* `{url_display}`\n\n"
        "*📈 Statistics:*\n"
        f"• Products seen: {stats['seen_products']}\n"
        f"• Deliveries found: {stats['total_deliveries']}\n"
        f"• Pending notifications: {stats['pending_notifications']}\n\n"
        "Use /help for available commands."
    )
    
    await update.message.reply_text(status_text, parse_mode='Markdown')


async def seturl_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /seturl command - Set SHEIN filtered URL."""
    global user_settings
    
    if not context.args:
        await update.message.reply_text(
            "❌ Please provide a URL.\n\n"
            "*Usage:* /seturl `<your-shein-url>`\n\n"
            "*Example:*\n"
            "/seturl https://www.sheinindia.in/c/sverse-5939-37961?query=...",
            parse_mode='Markdown'
        )
        return
    
    url = ' '.join(context.args)
    
    if 'shein' not in url.lower():
        await update.message.reply_text("❌ This doesn't look like a SHEIN URL. Please provide a valid SHEIN link.")
        return
    
    user_settings['filtered_url'] = url
    
    await update.message.reply_text(
        f"✅ *URL Updated!*\n\n"
        f"New URL: `{url[:80]}...`\n\n"
        "Use /check to test it or /startmon to start monitoring.",
        parse_mode='Markdown'
    )


async def setpincodes_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /setpincodes command - Set pincodes to check."""
    global user_settings
    
    if not context.args:
        await update.message.reply_text(
            "❌ Please provide pincodes.\n\n"
            "*Usage:* /setpincodes `<pincode1,pincode2,...>`\n\n"
            "*Examples:*\n"
            "/setpincodes 335704\n"
            "/setpincodes 335704,110001,400001",
            parse_mode='Markdown'
        )
        return
    
    pincodes_str = ' '.join(context.args).replace(' ', '')
    pincodes = [p.strip() for p in pincodes_str.split(',') if p.strip()]
    
    if not pincodes:
        await update.message.reply_text("❌ Invalid pincodes. Please provide comma-separated pincodes.")
        return
    
    for p in pincodes:
        if not p.isdigit() or len(p) != 6:
            await update.message.reply_text(f"❌ Invalid pincode: {p}. Indian pincodes should be 6 digits.")
            return
    
    user_settings['pincodes'] = pincodes
    
    await update.message.reply_text(
        f"✅ *Pincodes Updated!*\n\n"
        f"Checking delivery for: {', '.join(pincodes)}\n\n"
        "Use /check to test or /startmon to start monitoring.",
        parse_mode='Markdown'
    )


async def setinterval_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /setinterval command - Set check interval."""
    global user_settings
    
    if not context.args:
        await update.message.reply_text(
            "❌ Please provide interval in minutes.\n\n"
            "*Usage:* /setinterval `<minutes>`\n\n"
            "*Example:* /setinterval 10",
            parse_mode='Markdown'
        )
        return
    
    try:
        interval = int(context.args[0])
        if interval < 1 or interval > 60:
            await update.message.reply_text("❌ Interval must be between 1 and 60 minutes.")
            return
    except ValueError:
        await update.message.reply_text("❌ Please provide a valid number.")
        return
    
    user_settings['check_interval'] = interval
    
    if user_settings['is_monitoring'] and context.job_queue:
        jobs = context.job_queue.get_jobs_by_name('auto_check')
        for job in jobs:
            job.schedule_removal()
        context.job_queue.run_repeating(
            auto_check_job,
            interval=interval * 60,
            first=interval * 60,
            name='auto_check',
            chat_id=update.effective_chat.id
        )
    
    await update.message.reply_text(f"✅ Check interval set to {interval} minutes.")


async def check_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /check command - Run a manual check."""
    global check_in_progress, user_settings
    
    if check_in_progress:
        await update.message.reply_text("⏳ A check is already in progress. Please wait...")
        return
    
    if not user_settings['pincodes']:
        await update.message.reply_text("❌ No pincodes configured. Use /setpincodes first.")
        return
    
    await update.message.reply_text(
        "🔍 *Starting check...*\n\n"
        f"URL: `{user_settings['filtered_url'][:50]}...`\n"
        f"Pincodes: {', '.join(user_settings['pincodes'])}\n\n"
        "This may take a few minutes...",
        parse_mode='Markdown'
    )
    
    await run_check(update.effective_chat.id)


async def startmon_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /startmon command - Start automatic monitoring."""
    global user_settings
    
    if user_settings['is_monitoring']:
        await update.message.reply_text("✅ Monitoring is already active!")
        return
    
    if not user_settings['pincodes']:
        await update.message.reply_text("❌ Please set pincodes first using /setpincodes")
        return
    
    user_settings['is_monitoring'] = True
    chat_id = update.effective_chat.id
    
    if context.job_queue:
        jobs = context.job_queue.get_jobs_by_name('auto_check')
        for job in jobs:
            job.schedule_removal()
        context.job_queue.run_repeating(
            auto_check_job,
            interval=user_settings['check_interval'] * 60,
            first=user_settings['check_interval'] * 60,
            name='auto_check',
            chat_id=chat_id
        )
    
    await update.message.reply_text(
        f"🟢 *Monitoring Started!*\n\n"
        f"⏱ Checking every {user_settings['check_interval']} minutes\n"
        f"📍 Pincodes: {', '.join(user_settings['pincodes'])}\n\n"
        "I'll notify you when products are available!\n"
        "Use /stopmon to stop.",
        parse_mode='Markdown'
    )
    
    await run_check(chat_id)


async def stopmon_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /stopmon command - Stop automatic monitoring."""
    global user_settings
    
    if not user_settings['is_monitoring']:
        await update.message.reply_text("ℹ️ Monitoring is not active.")
        return
    
    user_settings['is_monitoring'] = False
    
    if context.job_queue:
        jobs = context.job_queue.get_jobs_by_name('auto_check')
        for job in jobs:
            job.schedule_removal()
    
    await update.message.reply_text(
        "🔴 *Monitoring Stopped*\n\n"
        "Use /startmon to resume.",
        parse_mode='Markdown'
    )


async def auto_check_job(context: ContextTypes.DEFAULT_TYPE):
    """Job callback for automatic scheduled checks."""
    global user_settings
    
    if not user_settings['is_monitoring']:
        return
    
    chat_id = context.job.chat_id
    await run_check(chat_id)


async def run_check(chat_id: int):
    """Run a product check and send results."""
    global check_in_progress, user_settings
    
    if check_in_progress:
        return
    
    check_in_progress = True
    bot = Bot(token=config.TELEGRAM_BOT_TOKEN)
    
    try:
        print(f"\n{'='*50}")
        print(f"[BOT] Check started at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"{'='*50}")
        
        config.FILTERED_URL = user_settings['filtered_url']
        config.PINCODES_TO_CHECK = user_settings['pincodes']
        
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, scraper.run_check_new)
        
        deliverables = database.get_new_deliverables()
        
        if deliverables:
            for product_url, pincode in deliverables:
                message = (
                    "🚨 *NEW SHEIN VERSE PRODUCT AVAILABLE*\n\n"
                    f"✅ PINCODE: {pincode}\n"
                    f"🔗 {product_url}"
                )
                await bot.send_message(chat_id=chat_id, text=message, parse_mode='Markdown')
                await asyncio.sleep(0.5)
        
        stats = database.get_stats()
        summary = (
            f"✅ *Check Complete*\n\n"
            f"📦 Products seen: {stats['seen_products']}\n"
            f"🚚 Deliverables found: {stats['total_deliveries']}\n"
        )
        
        if deliverables:
            summary += f"\n🔔 Sent {len(deliverables)} notification(s)"
        else:
            summary += "\nNo new matches this time."
        
        await bot.send_message(chat_id=chat_id, text=summary, parse_mode='Markdown')
        
        database.cleanup_old_entries(days=7)
        
    except Exception as e:
        print(f"[BOT] Error during check: {e}")
        await bot.send_message(chat_id=chat_id, text=f"❌ Error during check: {str(e)[:100]}")
    finally:
        check_in_progress = False


def main():
    """Main entry point."""
    print("\n" + "="*60)
    print("   SHEIN VERSE PRODUCT MONITOR - INTERACTIVE BOT")
    print("="*60)
    
    database.init_db()
    
    app = Application.builder().token(config.TELEGRAM_BOT_TOKEN).build()
    
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("status", status_command))
    app.add_handler(CommandHandler("seturl", seturl_command))
    app.add_handler(CommandHandler("setpincodes", setpincodes_command))
    app.add_handler(CommandHandler("setinterval", setinterval_command))
    app.add_handler(CommandHandler("check", check_command))
    app.add_handler(CommandHandler("startmon", startmon_command))
    app.add_handler(CommandHandler("stopmon", stopmon_command))
    
    print("[BOT] Bot started! Waiting for commands...")
    print("[BOT] Send /start to your bot on Telegram")
    
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
