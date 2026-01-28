"""
Playwright Scraper for SHEIN Verse Product Availability.

This module handles browser automation to check product availability
and delivery options for specified pincodes.
Reads pincodes and URL dynamically from the database.
"""
import os
import time
import random
from typing import List, Optional
from playwright.sync_api import sync_playwright, Browser, BrowserContext, Page
import config
import database


class SheinScraper:
    """SHEIN product availability scraper using Playwright."""
    
    def __init__(self):
        self.playwright = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self.is_logged_in = False
        self.new_product_callback = None  # Callback for instant new product notifications
    
    def set_new_product_callback(self, callback):
        """Set callback function to be called when new product is found."""
        self.new_product_callback = callback
    
    def _random_delay(self, min_sec: Optional[float] = None, max_sec: Optional[float] = None) -> None:
        """Add a human-like random delay."""
        min_sec = min_sec or config.DEFAULT_WAIT_MIN
        max_sec = max_sec or config.DEFAULT_WAIT_MAX
        delay = random.uniform(min_sec, max_sec)
        time.sleep(delay)
    
    def _ensure_browser_profile_dir(self) -> None:
        """Create browser profile directory if it doesn't exist."""
        if not os.path.exists(config.BROWSER_PROFILE_DIR):
            os.makedirs(config.BROWSER_PROFILE_DIR)
        
        # Clean up any stale lock files from previous runs
        lock_files = ['SingletonLock', 'SingletonCookie', 'SingletonSocket']
        for lock in lock_files:
            lock_path = os.path.join(config.BROWSER_PROFILE_DIR, lock)
            if os.path.exists(lock_path):
                try:
                    os.remove(lock_path)
                    print(f"[SCRAPER] Cleaned up stale lock: {lock}")
                except Exception:
                    pass
    
    def start_browser(self) -> None:
        """Start the browser with persistent context for login session."""
        self._ensure_browser_profile_dir()
        
        self.playwright = sync_playwright().start()
        
        # Use system chromium for better compatibility
        chromium_path = "/nix/store/qa9cnw4v5xkxyip6mb9kxqfq1z4x2dx1-chromium-138.0.7204.100/bin/chromium"
        
        # Use persistent context to maintain login session
        # Note: Running headless in server environment
        self.context = self.playwright.chromium.launch_persistent_context(
            user_data_dir=config.BROWSER_PROFILE_DIR,
            executable_path=chromium_path,
            headless=True,  # Headless for server environment
            viewport={'width': 1280, 'height': 800},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            locale='en-IN',
            timezone_id='Asia/Kolkata',
            args=['--no-sandbox', '--disable-setuid-sandbox', '--disable-dev-shm-usage']
        )
        
        self.page = self.context.new_page()
        print("[SCRAPER] Browser started successfully (headless mode)")
    
    def check_login_required(self) -> bool:
        """
        Check if login is required and wait for user to log in if needed.
        Returns True if login was successful/not needed, False otherwise.
        """
        try:
            # Navigate to SHEIN India homepage
            self.page.goto("https://www.sheinindia.in/", wait_until='domcontentloaded', timeout=30000)
            self._random_delay(2, 4)
            
            # Check for login indicators (account button or user icon)
            # If not logged in, there's usually a "Sign In" or "Log In" link
            sign_in_elements = self.page.locator('text=/sign in|log in|register/i')
            
            if sign_in_elements.count() > 0:
                print("[SCRAPER] Login page detected - continuing without login (browsing mode)")
                print("[SCRAPER] Note: Some features may require login for full functionality")
                self.is_logged_in = False
                return True
            else:
                print("[SCRAPER] Already logged in or login not required")
                self.is_logged_in = True
                return True
                
        except Exception as e:
            print(f"[SCRAPER] Error during login check: {e}")
            return True  # Continue anyway
    
    def collect_product_links(self, filtered_url: str) -> List[str]:
        """
        Collect product links from the filtered SHEIN page.
        Only collects visible products, no infinite scroll.
        """
        print(f"[SCRAPER] Opening filtered URL...")
        
        try:
            self.page.goto(filtered_url, wait_until='domcontentloaded', timeout=60000)
            self._random_delay(3, 5)
            
            # Wait for products to load
            self.page.wait_for_selector('a[href*="/p/"]', timeout=15000)
            self._random_delay(1, 2)
            
            # Collect all product links
            links = self.page.locator('a[href*="/p/"]').all()
            
            product_urls = set()
            for link in links:
                try:
                    href = link.get_attribute('href')
                    if href and '/p/' in href:
                        # Make absolute URL
                        if href.startswith('/'):
                            href = f"https://www.sheinindia.in{href}"
                        elif not href.startswith('http'):
                            href = f"https://www.sheinindia.in/{href}"
                        
                        # Clean URL - remove query params for deduplication
                        base_url = href.split('?')[0]
                        product_urls.add(base_url)
                except Exception:
                    continue
            
            # Limit to MAX_PRODUCTS
            product_list = list(product_urls)[:config.MAX_PRODUCTS]
            print(f"[SCRAPER] Found {len(product_list)} unique product links")
            
            return product_list
            
        except Exception as e:
            print(f"[SCRAPER] Error collecting product links: {e}")
            return []
    
    def select_first_available_size(self) -> bool:
        """
        Try to select the first available size on a product page.
        Returns True if ready to check delivery (size selected or not needed).
        """
        try:
            self._random_delay(1, 2)
            
            # SHEIN India specific selectors
            size_selectors = [
                'div[class*="size"] label:not([class*="disabled"])',
                'span[class*="size"]:not([class*="disabled"])',
                '[data-size]:not([class*="disabled"])',
                '.size-item:not(.disabled)',
                '.size-option:not(.disabled)',
                'label[class*="size"]:not(.disabled)',
                '.product-intro__size-radio:not(.disabled)',
                '.size-radio:not(.disabled)',
                'button[class*="size"]:not(:disabled)',
                '[role="radio"]:not([aria-disabled="true"])',
                '.goods-size__item:not(.goods-size__item_disabled)',
            ]
            
            for selector in size_selectors:
                try:
                    size_buttons = self.page.locator(selector)
                    count = size_buttons.count()
                    if count > 0:
                        # Try clicking the first available size
                        for i in range(min(count, 5)):
                            try:
                                btn = size_buttons.nth(i)
                                if btn.is_visible():
                                    btn.click()
                                    self._random_delay(0.5, 1)
                                    print(f"[SCRAPER] Size selected using: {selector}")
                                    return True
                            except Exception:
                                continue
                except Exception:
                    continue
            
            # Try generic clickable size elements
            try:
                generic_selectors = [
                    '[class*="Size"] [class*="item"]:not([class*="disabled"])',
                    '[class*="size"] [class*="button"]:not([class*="disabled"])',
                ]
                for sel in generic_selectors:
                    elements = self.page.locator(sel)
                    if elements.count() > 0 and elements.first.is_visible():
                        elements.first.click()
                        self._random_delay(0.5, 1)
                        print("[SCRAPER] Size selected (generic)")
                        return True
            except Exception:
                pass
            
            # If no size selection found, still return True to try delivery check
            # Some products may show delivery without size selection
            print("[SCRAPER] No size selector found - will try delivery check anyway")
            return True
            
        except Exception as e:
            print(f"[SCRAPER] Error selecting size: {e}")
            return True  # Still try to check delivery
    
    def check_pincode_delivery(self, pincode: str) -> Optional[bool]:
        """
        Check if delivery is available for a pincode.
        Returns True if deliverable, False if not, None if unable to determine.
        """
        try:
            # First, try to expand delivery section if collapsed
            expand_selectors = [
                '[class*="delivery"] [class*="expand"]',
                '[class*="delivery"] [class*="toggle"]',
                'text=/check delivery|delivery options|check pincode/i',
                '[class*="pincode"] button',
                '[class*="Delivery"]',
            ]
            
            for sel in expand_selectors:
                try:
                    el = self.page.locator(sel)
                    if el.count() > 0 and el.first.is_visible():
                        el.first.click()
                        self._random_delay(0.5, 1)
                        break
                except Exception:
                    continue
            
            # Look for pincode input field with expanded selectors
            pincode_selectors = [
                'input[placeholder*="pincode" i]',
                'input[placeholder*="pin" i]',
                'input[placeholder*="zip" i]',
                'input[placeholder*="postal" i]',
                'input[placeholder*="code" i]',
                'input[name*="pincode" i]',
                'input[class*="pincode" i]',
                'input[class*="pin-code" i]',
                '.delivery-pincode input',
                '[class*="delivery"] input',
                '[class*="Delivery"] input',
                'input[type="tel"]',
                'input[type="number"]',
                'input[maxlength="6"]',
                '[class*="pincode"] input',
                '[class*="check-delivery"] input',
                'input[data-testid*="pincode" i]',
            ]
            
            pincode_input = None
            for selector in pincode_selectors:
                try:
                    el = self.page.locator(selector)
                    if el.count() > 0:
                        first_el = el.first
                        if first_el.is_visible():
                            pincode_input = first_el
                            break
                except Exception:
                    continue
            
            if not pincode_input:
                print(f"[SCRAPER] Pincode input not found for {pincode}")
                return None
            
            # Clear and enter pincode
            pincode_input.click()
            self._random_delay(0.3, 0.5)
            pincode_input.fill('')
            pincode_input.fill(pincode)
            self._random_delay(0.5, 1)
            
            # Submit - try pressing Enter or clicking a check button
            try:
                # First try Enter key
                pincode_input.press('Enter')
            except Exception:
                # Try clicking a check/submit button
                check_buttons = self.page.locator('button:has-text("check"), button:has-text("submit"), button[class*="pincode"]')
                if check_buttons.count() > 0:
                    check_buttons.first.click()
            
            self._random_delay(1.5, 2.5)
            
            # Check for delivery status messages
            page_content = self.page.content().lower()
            
            # Positive indicators
            positive_patterns = [
                'deliverable',
                'delivery available',
                'can be delivered',
                'estimated delivery',
                'expected delivery',
                'free delivery',
                'days delivery',
            ]
            
            # Negative indicators
            negative_patterns = [
                'not deliverable',
                'cannot be delivered',
                'not available for delivery',
                'delivery not available',
                'pincode not serviceable',
                'not serviceable',
                'sorry',
            ]
            
            # Check for negative patterns first (they're more specific)
            for pattern in negative_patterns:
                if pattern in page_content:
                    print(f"[SCRAPER] Pincode {pincode}: NOT deliverable")
                    return False
            
            # Check for positive patterns
            for pattern in positive_patterns:
                if pattern in page_content:
                    print(f"[SCRAPER] Pincode {pincode}: DELIVERABLE!")
                    return True
            
            print(f"[SCRAPER] Pincode {pincode}: Unable to determine")
            return None
            
        except Exception as e:
            print(f"[SCRAPER] Error checking pincode {pincode}: {e}")
            return None
    
    def process_product(self, product_url: str, pincodes: List[str], source_url: str) -> List[str]:
        """
        Process a single product - check delivery for all pincodes.
        Returns list of pincodes where delivery is available.
        """
        deliverable_pincodes = []
        
        try:
            print(f"[SCRAPER] Processing: {product_url}")
            
            self.page.goto(product_url, wait_until='domcontentloaded', timeout=30000)
            self._random_delay(2, 3)
            
            # Select first available size
            if not self.select_first_available_size():
                print("[SCRAPER] No size available, skipping product")
                database.mark_seen(product_url, source_url)
                return []
            
            # Check each pincode
            for pincode in pincodes:
                # Skip if recently checked
                if database.is_recent(product_url, pincode, source_url):
                    print(f"[SCRAPER] Pincode {pincode} recently checked, skipping")
                    continue
                
                is_deliverable = self.check_pincode_delivery(pincode)
                
                if is_deliverable:
                    deliverable_pincodes.append(pincode)
                    database.save_result(product_url, pincode, source_url)
                
                self._random_delay(1, 2)
            
            # Mark product as seen after processing
            database.mark_seen(product_url, source_url)
            
        except Exception as e:
            print(f"[SCRAPER] Error processing product: {e}")
            # Still mark as seen to avoid getting stuck
            database.mark_seen(product_url, source_url)
        
        return deliverable_pincodes
    
    def run_check(self) -> int:
        """
        Run a full availability check.
        Reads pincodes and URL from database dynamically.
        Returns the number of new deliverable products found.
        """
        # Get configuration from database
        filtered_url = database.get_filtered_url()
        pincodes = database.get_pincodes()
        
        # Safety checks
        if not filtered_url:
            print("[SCRAPER] No URL configured - skipping run")
            return 0
        
        if not pincodes:
            print("[SCRAPER] No pincodes configured - skipping delivery checks")
            # Still collect products but skip pincode checks
        
        print("\n" + "="*50)
        print("STARTING SHEIN AVAILABILITY CHECK")
        if pincodes:
            print(f"Checking {len(pincodes)} pincodes: {', '.join(pincodes)}")
        else:
            print("No pincodes configured - product discovery only")
        print("="*50 + "\n")
        
        # Collect product links
        all_products = self.collect_product_links(filtered_url)
        
        if not all_products:
            print("[SCRAPER] No products found")
            database.set_last_check_time()
            return 0
        
        # Filter out already seen products
        new_products = []
        for product_url in all_products:
            if not database.is_seen(product_url, filtered_url):
                new_products.append(product_url)
        
        print(f"[SCRAPER] {len(new_products)} new products to process (skipping {len(all_products) - len(new_products)} seen)")
        
        if not new_products:
            print("[SCRAPER] No new products to check")
            database.set_last_check_time()
            return 0
        
        # If no pincodes, just mark products as seen
        if not pincodes:
            for product_url in new_products:
                database.mark_seen(product_url, filtered_url)
            print(f"[SCRAPER] Marked {len(new_products)} products as seen (no pincode checks)")
            database.set_last_check_time()
            return 0
        
        # Process each new product
        total_deliverable = 0
        for i, product_url in enumerate(new_products, 1):
            print(f"\n[{i}/{len(new_products)}] ", end="")
            
            # INSTANT NOTIFICATION: Notify about new product immediately
            if _new_product_callback:
                try:
                    _new_product_callback(product_url)
                    print(f"[SCRAPER] Sent new product notification")
                except Exception as e:
                    print(f"[SCRAPER] Failed to send notification: {e}")
            
            # Then check pincodes
            deliverable = self.process_product(product_url, pincodes, filtered_url)
            total_deliverable += len(deliverable)
            
            # Human-like pause between products
            if i < len(new_products):
                self._random_delay(2, 4)
        
        # Update last check time
        database.set_last_check_time()
        
        print(f"\n[SCRAPER] Check complete. {total_deliverable} deliverable matches found.")
        return total_deliverable
    
    def close(self) -> None:
        """Close the browser and cleanup."""
        try:
            if self.context:
                self.context.close()
            if self.playwright:
                self.playwright.stop()
            print("[SCRAPER] Browser closed")
        except Exception as e:
            print(f"[SCRAPER] Error closing browser: {e}")


# Global scraper instance (reused for session persistence)
_scraper_instance: Optional[SheinScraper] = None
_new_product_callback = None  # Module-level callback for new products


def set_new_product_callback(callback):
    """Set callback function for new product notifications."""
    global _new_product_callback
    _new_product_callback = callback


def get_scraper() -> SheinScraper:
    """Get or create the global scraper instance."""
    global _scraper_instance
    
    if _scraper_instance is None:
        _scraper_instance = SheinScraper()
        _scraper_instance.start_browser()
        _scraper_instance.check_login_required()
    
    return _scraper_instance


def run_check_new() -> int:
    """
    Run a check for new products only.
    This is the main entry point for automated checks.
    Returns the number of deliverable products found.
    """
    try:
        scraper = get_scraper()
        return scraper.run_check()
    except Exception as e:
        print(f"[SCRAPER] Critical error: {e}")
        return 0


def cleanup_scraper() -> None:
    """Clean up the global scraper instance."""
    global _scraper_instance
    if _scraper_instance:
        _scraper_instance.close()
        _scraper_instance = None
