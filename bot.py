"""
SHEIN Verse Product Monitor - Telegram Bot

This bot automatically monitors SHEIN Verse products for availability
and sends Telegram notifications when products are deliverable.

No manual commands required - runs on a scheduled interval.
"""
import asyncio
import signal
import sys
from datetime import datetime
from telegram import Bot
from telegram.error import TelegramError
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
import config
import database
import scraper


class SheinMonitorBot:
    """Telegram bot for SHEIN product monitoring."""
    
    def __init__(self):
        self.bot = Bot(token=config.TELEGRAM_BOT_TOKEN)
        self.scheduler = AsyncIOScheduler()
        self.is_running = False
        self.check_in_progress = False
    
    async def send_notification(self, product_url: str, pincode: str) -> bool:
        """Send a delivery notification to Telegram."""
        try:
            message = (
                "🚨 NEW SHEIN VERSE PRODUCT AVAILABLE\n\n"
                f"✅ PINCODE: {pincode}\n"
                f"🔗 {product_url}"
            )
            
            await self.bot.send_message(
                chat_id=config.TELEGRAM_CHAT_ID,
                text=message,
                disable_web_page_preview=False
            )
            print(f"[BOT] Notification sent for {product_url}")
            return True
            
        except TelegramError as e:
            print(f"[BOT] Failed to send notification: {e}")
            return False
    
    async def send_status_message(self, message: str) -> None:
        """Send a status message to Telegram (for debugging/info)."""
        try:
            await self.bot.send_message(
                chat_id=config.TELEGRAM_CHAT_ID,
                text=message
            )
        except TelegramError as e:
            print(f"[BOT] Failed to send status: {e}")
    
    async def auto_chknew(self) -> None:
        """
        Automatic check for new products.
        This is called by the scheduler at regular intervals.
        """
        if self.check_in_progress:
            print("[BOT] Check already in progress, skipping...")
            return
        
        self.check_in_progress = True
        
        try:
            print(f"\n{'='*50}")
            print(f"[BOT] Auto-check started at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"{'='*50}")
            
            # Run the scraper in a separate thread to avoid blocking
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, scraper.run_check_new)
            
            # Get new deliverable products
            deliverables = database.get_new_deliverables()
            
            if deliverables:
                print(f"[BOT] Found {len(deliverables)} new deliverable products")
                
                # Send notifications for each deliverable product
                for product_url, pincode in deliverables:
                    await self.send_notification(product_url, pincode)
                    await asyncio.sleep(0.5)  # Small delay between messages
            else:
                print("[BOT] No new deliverable products found (silent)")
            
            # Periodic cleanup (once per check)
            database.cleanup_old_entries(days=7)
            
            # Print stats
            stats = database.get_stats()
            print(f"[BOT] Stats: {stats}")
            
        except Exception as e:
            print(f"[BOT] Error during auto_chknew: {e}")
        finally:
            self.check_in_progress = False
    
    async def start(self) -> None:
        """Start the bot and scheduler."""
        print("\n" + "="*60)
        print("   SHEIN VERSE PRODUCT MONITOR")
        print("="*60)
        print(f"  Check Interval: {config.CHECK_INTERVAL_MINUTES} minutes")
        print(f"  Pincodes: {', '.join(config.PINCODES_TO_CHECK)}")
        print(f"  Max Products: {config.MAX_PRODUCTS}")
        print(f"  Chat ID: {config.TELEGRAM_CHAT_ID}")
        print("="*60 + "\n")
        
        # Initialize database
        database.init_db()
        
        # Verify Telegram connection
        try:
            bot_info = await self.bot.get_me()
            print(f"[BOT] Connected as @{bot_info.username}")
        except TelegramError as e:
            print(f"[BOT] ERROR: Cannot connect to Telegram! {e}")
            print("[BOT] Please check your TELEGRAM_BOT_TOKEN")
            return
        
        # Send startup notification
        await self.send_status_message(
            "🤖 SHEIN Monitor Bot Started\n\n"
            f"⏱ Check interval: {config.CHECK_INTERVAL_MINUTES} min\n"
            f"📍 Pincodes: {', '.join(config.PINCODES_TO_CHECK)}\n"
            f"🔢 Max products: {config.MAX_PRODUCTS}\n\n"
            "Monitoring will start shortly..."
        )
        
        # Schedule automatic checks
        self.scheduler.add_job(
            self.auto_chknew,
            IntervalTrigger(minutes=config.CHECK_INTERVAL_MINUTES),
            id='auto_chknew',
            name='Auto Check New Products',
            replace_existing=True
        )
        
        self.scheduler.start()
        self.is_running = True
        
        print(f"[BOT] Scheduler started. First check in {config.CHECK_INTERVAL_MINUTES} minutes...")
        print("[BOT] Running initial check now...")
        
        # Run first check immediately
        await self.auto_chknew()
        
        # Keep the bot running
        try:
            while self.is_running:
                await asyncio.sleep(1)
        except asyncio.CancelledError:
            pass
    
    async def stop(self) -> None:
        """Stop the bot and cleanup."""
        print("\n[BOT] Shutting down...")
        self.is_running = False
        
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)
        
        # Send shutdown notification
        try:
            await self.send_status_message("🛑 SHEIN Monitor Bot Stopped")
        except Exception:
            pass
        
        # Cleanup scraper
        scraper.cleanup_scraper()
        
        print("[BOT] Shutdown complete")


async def main():
    """Main entry point."""
    bot = SheinMonitorBot()
    
    # Handle graceful shutdown
    loop = asyncio.get_event_loop()
    
    def signal_handler(sig, frame):
        print("\n[BOT] Received shutdown signal...")
        asyncio.create_task(bot.stop())
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    try:
        await bot.start()
    except KeyboardInterrupt:
        await bot.stop()
    except Exception as e:
        print(f"[BOT] Fatal error: {e}")
        await bot.stop()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
