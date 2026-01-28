"""
SHEIN Verse Multi-User Stock Monitor - Telegram Bot
"""
import asyncio
from datetime import datetime, timedelta
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
import config
import database
import stock_monitor


AUTHORIZED_USER_IDS = ["7194175926", "1950577113"]
check_in_progress = False
next_check_time = None


def is_authorized(update: Update) -> bool:
    return str(update.effective_chat.id) in AUTHORIZED_USER_IDS


def get_user_id(update: Update) -> str:
    return str(update.effective_chat.id)


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update):
        await update.message.reply_text("Not authorized.")
        return
    
    await update.message.reply_text(
        "SHEIN Stock Monitor\n\n"
        "/status - View stock counts\n"
        "/check - Check stock now\n"
        "/setpin <pincode> - Set pincode\n"
        "/seturl men/women - Set category"
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update):
        return
    await update.message.reply_text(
        "/status - View stock\n"
        "/check - Manual check\n"
        "/setpin <code> - Set pincode\n"
        "/seturl men/women - Set category"
    )


async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update):
        return
    
    stock_monitor.ensure_data_dir()
    counts = stock_monitor.get_stock_counts()
    
    await update.message.reply_text(
        f"Men = {counts['men']}\n"
        f"Women = {counts['women']}"
    )


async def setpin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update):
        return
    
    user_id = get_user_id(update)
    
    if not context.args:
        await update.message.reply_text("Usage: /setpin <pincode>")
        return
    
    pincode = context.args[0].strip()
    
    if not pincode.isdigit() or len(pincode) != 6:
        await update.message.reply_text("Invalid pincode. Use 6 digits.")
        return
    
    stock_monitor.ensure_data_dir()
    
    if stock_monitor.set_user_pincode(user_id, pincode):
        database.add_pincodes([pincode])
        await update.message.reply_text(f"Pincode set: {pincode}")
    else:
        await update.message.reply_text("Failed to save.")


async def seturl_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update):
        return
    
    user_id = get_user_id(update)
    
    if not context.args:
        await update.message.reply_text("Usage: /seturl men or /seturl women")
        return
    
    category = context.args[0].strip().lower()
    
    if category == 'men':
        url = stock_monitor.SHEIN_MEN_URL
    elif category == 'women':
        url = stock_monitor.SHEIN_WOMEN_URL
    else:
        await update.message.reply_text("Use: /seturl men or /seturl women")
        return
    
    stock_monitor.ensure_data_dir()
    
    if stock_monitor.set_user_monitor_url(user_id, url):
        await update.message.reply_text(f"Monitoring: {category.capitalize()}")
    else:
        await update.message.reply_text("Failed to save.")


async def check_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_authorized(update):
        return
    
    global check_in_progress
    
    if check_in_progress:
        await update.message.reply_text("Check in progress...")
        return
    
    check_in_progress = True
    
    try:
        stock_monitor.ensure_data_dir()
        counts = stock_monitor.get_stock_counts()
        
        await update.message.reply_text(
            f"Men = {counts['men']}\n"
            f"Women = {counts['women']}"
        )
    except Exception as e:
        await update.message.reply_text(f"Error: {str(e)[:50]}")
    finally:
        check_in_progress = False


async def auto_check_job(context: ContextTypes.DEFAULT_TYPE):
    global next_check_time, check_in_progress
    
    if check_in_progress:
        return
    
    check_in_progress = True
    next_check_time = datetime.now() + timedelta(minutes=config.CHECK_INTERVAL_MINUTES)
    
    try:
        stock_monitor.ensure_data_dir()
        
        for user_id in AUTHORIZED_USER_IDS:
            try:
                result = stock_monitor.check_and_update_user(user_id)
                
                if result:
                    men_diff = result['menDiff']
                    women_diff = result['womenDiff']
                    
                    msg_parts = []
                    if men_diff != 0:
                        sign = "+" if men_diff > 0 else ""
                        msg_parts.append(f"Men: {result['newMen']} ({sign}{men_diff})")
                    if women_diff != 0:
                        sign = "+" if women_diff > 0 else ""
                        msg_parts.append(f"Women: {result['newWomen']} ({sign}{women_diff})")
                    
                    if msg_parts:
                        message = "Stock Update!\n" + "\n".join(msg_parts)
                        try:
                            await context.bot.send_message(chat_id=int(user_id), text=message)
                        except:
                            pass
                
                await asyncio.sleep(2)
            except:
                pass
    except:
        pass
    finally:
        check_in_progress = False


async def post_init(application: Application):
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


def main():
    print("SHEIN Stock Monitor Started")
    print(f"Users: {', '.join(AUTHORIZED_USER_IDS)}")
    
    database.init_db()
    stock_monitor.ensure_data_dir()
    
    app = Application.builder().token(config.TELEGRAM_BOT_TOKEN).post_init(post_init).build()
    
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("status", status_command))
    app.add_handler(CommandHandler("setpin", setpin_command))
    app.add_handler(CommandHandler("seturl", seturl_command))
    app.add_handler(CommandHandler("check", check_command))
    
    print("Bot running...")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
