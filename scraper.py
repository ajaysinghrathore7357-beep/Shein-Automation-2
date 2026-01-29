"""
Playwright Scraper for SHEIN Verse Product Availability.

This module handles browser automation to check product availability
and delivery options for specified pincodes.
Reads pincodes and URL dynamically from the database.
Uses SHEIN India API for delivery checks with proxy support.
"""
import os
import time
import random
import re
import requests
from typing import List, Optional, Dict, Any
from playwright.sync_api import sync_playwright, Browser, BrowserContext, Page
import config
import database

# Proxy configuration
PROXY_LIST = [
    "196.51.218.250:8800", "196.51.85.213:8800", "170.130.62.221:8800",
    "170.130.62.251:8800", "196.51.85.127:8800", "196.51.109.6:8800",
    "170.130.62.223:8800", "77.83.170.168:8800", "196.51.82.112:8800",
    "196.51.221.158:8800", "196.51.82.238:8800", "196.51.109.52:8800",
    "77.83.170.30:8800", "196.51.221.46:8800", "196.51.109.31:8800",
    "196.51.221.125:8800", "196.51.82.106:8800", "170.130.62.211:8800",
    "196.51.106.100:8800", "196.51.106.117:8800", "196.51.106.149:8800",
    "196.51.221.174:8800", "196.51.221.102:8800", "77.83.170.124:8800",
    "196.51.85.7:8800", "196.51.218.236:8800", "196.51.218.169:8800",
    "196.51.106.30:8800", "196.51.106.69:8800", "196.51.85.59:8800",
    "196.51.109.138:8800", "77.83.170.222:8800", "196.51.85.156:8800",
    "170.130.62.24:8800", "196.51.218.179:8800", "77.83.170.79:8800",
    "196.51.82.198:8800", "196.51.218.227:8800", "196.51.218.60:8800",
    "196.51.82.59:8800", "196.51.82.120:8800", "196.51.109.8:8800",
    "196.51.109.151:8800", "196.51.106.16:8800", "77.83.170.91:8800",
    "170.130.62.27:8800", "196.51.221.38:8800", "196.51.85.207:8800",
    "170.130.62.42:8800", "170.130.62.151:8800"
]

# Check if running on Termux (no proxy needed - Indian IP)
IS_TERMUX = os.environ.get('TERMUX_VERSION') is not None or os.environ.get('NO_PROXY', '').lower() == 'true'

def get_proxy():
    """Get a random proxy with authentication. Returns None if on Termux or NO_PROXY=true."""
    if IS_TERMUX:
        return None
    
    # Check for Indian proxy first (for delivery checks)
    indian_proxy = os.environ.get('INDIAN_PROXY', '')
    if indian_proxy:
        username = os.environ.get('PROXY_USERNAME', '')
        password = os.environ.get('PROXY_PASSWORD', '')
        if username and password:
            return {
                'http': f'http://{username}:{password}@{indian_proxy}',
                'https': f'http://{username}:{password}@{indian_proxy}'
            }
        return {
            'http': f'http://{indian_proxy}',
            'https': f'http://{indian_proxy}'
        }
    
    # Fallback to regular proxy list
    proxy_ip = random.choice(PROXY_LIST)
    username = os.environ.get('PROXY_USERNAME', '')
    password = os.environ.get('PROXY_PASSWORD', '')
    if username and password:
        return {
            'http': f'http://{username}:{password}@{proxy_ip}',
            'https': f'http://{username}:{password}@{proxy_ip}'
        }
    return None

def get_indian_proxy():
    """Get Indian proxy for delivery checks (cart API). Returns None if not available."""
    if IS_TERMUX:
        return None  # No proxy needed on Termux
    
    indian_proxy = os.environ.get('INDIAN_PROXY', '')
    if indian_proxy:
        username = os.environ.get('PROXY_USERNAME', '')
        password = os.environ.get('PROXY_PASSWORD', '')
        if username and password:
            return {
                'http': f'http://{username}:{password}@{indian_proxy}',
                'https': f'http://{username}:{password}@{indian_proxy}'
            }
        return {
            'http': f'http://{indian_proxy}',
            'https': f'http://{indian_proxy}'
        }
    return None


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
    
    def close_browser(self) -> None:
        """Close the browser and clean up resources."""
        try:
            if self.context:
                self.context.close()
            if self.playwright:
                self.playwright.stop()
            print("[SCRAPER] Browser closed")
        except Exception as e:
            print(f"[SCRAPER] Error closing browser: {e}")
    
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
    
    def start_otp_login(self, phone_number: str) -> Dict[str, Any]:
        """
        Start OTP login via SHEIN API - request OTP to be sent to phone.
        Returns status dict with success/error info.
        """
        try:
            print(f"[LOGIN] Starting API-based OTP login for phone: {phone_number}")
            
            headers = {
                'authority': 'www.sheinindia.in',
                'accept': 'application/json',
                'content-type': 'application/json',
                'origin': 'https://www.sheinindia.in',
                'referer': 'https://www.sheinindia.in/login?referrer=/my-account/',
                'user-agent': 'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Mobile Safari/537.36',
                'x-tenant-id': 'SHEIN'
            }
            
            # Step 1: Check if account exists
            check_resp = requests.post(
                'https://www.sheinindia.in/api/auth/accountCheck',
                headers=headers,
                json={"mobileNumber": phone_number},
                timeout=15
            )
            print(f"[LOGIN] Account check response: {check_resp.status_code}")
            
            # Step 2: Request OTP
            otp_resp = requests.post(
                'https://www.sheinindia.in/api/auth/generateLoginOTP',
                headers=headers,
                json={"mobileNumber": phone_number},
                timeout=15
            )
            print(f"[LOGIN] OTP request response: {otp_resp.status_code}")
            
            if otp_resp.status_code == 200:
                print(f"[LOGIN] OTP sent to {phone_number}")
                return {"success": True, "message": "OTP sent to your phone"}
            else:
                error_text = otp_resp.text[:200] if otp_resp.text else "Unknown error"
                return {"success": False, "error": f"Failed to send OTP: {error_text}"}
            
        except Exception as e:
            print(f"[LOGIN] Error requesting OTP: {e}")
            return {"success": False, "error": str(e)}
    
    def complete_otp_login(self, phone_number: str, otp_code: str) -> Dict[str, Any]:
        """
        Complete OTP login via SHEIN API by submitting phone and OTP.
        Returns status dict with success/error info and cookies if successful.
        """
        try:
            print(f"[LOGIN] Completing API login with OTP for {phone_number}")
            
            session = requests.Session()
            
            headers = {
                'authority': 'www.sheinindia.in',
                'accept': 'application/json',
                'content-type': 'application/json',
                'origin': 'https://www.sheinindia.in',
                'referer': 'https://www.sheinindia.in/login/otp?referrer=/my-account/',
                'user-agent': 'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Mobile Safari/537.36',
                'x-tenant-id': 'SHEIN'
            }
            
            # Submit login with OTP
            login_resp = session.post(
                'https://www.sheinindia.in/api/auth/login',
                headers=headers,
                json={"username": phone_number, "otp": otp_code},
                timeout=15
            )
            print(f"[LOGIN] Login response: {login_resp.status_code}")
            
            if login_resp.status_code == 200:
                resp_data = login_resp.json()
                
                # Extract auth cookies from response
                cookies_dict = session.cookies.get_dict()
                
                # Also extract from response if present
                if 'accessToken' in resp_data:
                    cookies_dict['A'] = resp_data['accessToken']
                if 'refreshToken' in resp_data:
                    cookies_dict['R'] = resp_data['refreshToken']
                
                # Build cookie string for storage
                all_cookies = "; ".join([f"{k}={v}" for k, v in cookies_dict.items()])
                
                self.is_logged_in = True
                print(f"[LOGIN] Login successful! Got {len(cookies_dict)} cookies")
                
                return {
                    "success": True, 
                    "message": "Login successful!",
                    "cookies": all_cookies,
                    "cookies_dict": cookies_dict
                }
            else:
                try:
                    error_data = login_resp.json()
                    error_msg = error_data.get('message', error_data.get('error', 'Unknown error'))
                except:
                    error_msg = login_resp.text[:200] if login_resp.text else "Unknown error"
                return {"success": False, "error": f"Login failed: {error_msg}"}
            
        except Exception as e:
            print(f"[LOGIN] Error completing OTP login: {e}")
            return {"success": False, "error": str(e)}
    
    def fetch_products_via_api(self, filtered_url: str, user_cookies: str = None) -> List[Dict[str, Any]]:
        """
        Fetch products via SHEIN API using proxy.
        Parses the filtered URL to extract category and filters.
        Returns list of product dicts with code, name, price, image, url.
        """
        try:
            # Parse the URL to build API request
            # Example: https://www.sheinindia.in/c/sverse-5939-37961?facets=genderfilter:Men
            import urllib.parse
            parsed = urllib.parse.urlparse(filtered_url)
            path_parts = parsed.path.strip('/').split('/')
            
            # Extract category code
            category_code = None
            for part in path_parts:
                if 'sverse' in part.lower() or part.startswith('c/'):
                    category_code = part.replace('c/', '')
                    break
            
            if not category_code:
                # Try to extract from path
                if len(path_parts) >= 2 and path_parts[0] == 'c':
                    category_code = path_parts[1]
                elif len(path_parts) >= 1:
                    category_code = path_parts[-1]
            
            if not category_code:
                print(f"[API] Could not extract category from URL: {filtered_url}")
                return []
            
            # Parse query params for filters
            query_params = urllib.parse.parse_qs(parsed.query)
            facets = query_params.get('facets', [''])[0]
            
            # Build API URL
            api_url = f"https://www.sheinindia.in/api/category/{category_code}"
            params = {
                'fields': 'SITE',
                'currentPage': '0',
                'pageSize': '60',
                'format': 'json',
                'gridColumns': '2',
                'customerType': 'Existing',
                'includeUnratedProducts': 'false',
                'advfilter': 'true',
                'platform': 'Desktop',
                'displayRatings': 'true',
                'store': 'shein'
            }
            
            if facets:
                params['facets'] = facets
                params['query'] = f':relevance:{facets.replace(":", "%3A")}'
            
            headers = {
                'authority': 'www.sheinindia.in',
                'accept': 'application/json',
                'accept-language': 'en-GB,en-US;q=0.9,en;q=0.8',
                'accept-encoding': 'gzip, deflate, br',
                'referer': filtered_url,
                'user-agent': 'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Mobile Safari/537.36',
                'x-tenant-id': 'SHEIN',
                'sec-ch-ua': '"Chromium";v="137", "Not/A)Brand";v="24"',
                'sec-ch-ua-mobile': '?1',
                'sec-ch-ua-platform': '"Android"',
                'sec-fetch-dest': 'empty',
                'sec-fetch-mode': 'cors',
                'sec-fetch-site': 'same-origin',
            }
            
            # Essential cookies for API access
            base_cookies = 'V=1; deviceId=R8RkVsXwi4j0zW82Wu8iK; LS=LOGGED_IN; customerType=Existing; bookingType=SHEIN; storeTypes=shein;'
            if user_cookies:
                headers['cookie'] = user_cookies
            else:
                headers['cookie'] = base_cookies
            
            proxy = get_proxy()
            print(f"[API] Fetching products from: {api_url} (via proxy)")
            
            response = requests.get(api_url, params=params, headers=headers, proxies=proxy, timeout=20)
            
            if response.status_code == 200:
                data = response.json()
                products = data.get('products', [])
                
                result = []
                for p in products:
                    code = p.get('code', '')
                    if not code:
                        continue
                    
                    # Extract product info
                    color_data = p.get('fnlColorVariantData', {})
                    product_info = {
                        'code': code,
                        'name': color_data.get('brandName', '') + ' ' + p.get('name', ''),
                        'price': p.get('price', {}).get('value', 0),
                        'image': color_data.get('outfitPictureURL', ''),
                        'url': f"https://www.sheinindia.in/p/{code}"
                    }
                    result.append(product_info)
                
                print(f"[API] Found {len(result)} products via API")
                return result
            else:
                print(f"[API] Failed to fetch products: HTTP {response.status_code}")
                return []
                
        except Exception as e:
            print(f"[API] Error fetching products: {e}")
            return []
    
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
            
            # Wait for page to fully load
            self.page.wait_for_load_state('networkidle', timeout=10000)
            
            # SHEIN India specific selectors - expanded list
            size_selectors = [
                # SKU/Attribute selectors (common in SHEIN)
                '[class*="sku-item"]:not([class*="disabled"]):not([class*="sold"])',
                '[class*="attr-item"]:not([class*="disabled"]):not([class*="sold"])',
                '[class*="product-sku"] [class*="item"]:not([class*="disabled"])',
                '[class*="goods-sku"] [class*="item"]:not([class*="disabled"])',
                # Size specific
                '[class*="size-item"]:not([class*="disabled"]):not([class*="sold"])',
                '[class*="size-btn"]:not([class*="disabled"])',
                '[class*="size-radio"]:not([class*="disabled"])',
                '[class*="sizeItem"]:not([class*="disabled"])',
                # Generic buttons with size text
                'button[class*="size"]:not(:disabled):not([class*="sold"])',
                'div[class*="size"] button:not(:disabled)',
                'div[class*="size"] span:not([class*="disabled"])',
                # Radio/checkbox style
                'input[type="radio"][name*="size"]',
                'label[class*="size"]:not([class*="disabled"])',
                '[role="radio"]:not([aria-disabled="true"])',
                # Data attributes
                '[data-size]:not([class*="disabled"])',
                '[data-sku]:not([class*="disabled"])',
            ]
            
            for selector in size_selectors:
                try:
                    size_buttons = self.page.locator(selector)
                    count = size_buttons.count()
                    if count > 0:
                        for i in range(min(count, 5)):
                            try:
                                btn = size_buttons.nth(i)
                                if btn.is_visible():
                                    btn.click()
                                    self._random_delay(0.8, 1.5)
                                    print(f"[SCRAPER] Size selected using: {selector}")
                                    return True
                            except Exception:
                                continue
                except Exception:
                    continue
            
            # Try clicking on size text directly (S, M, L, XL, etc.)
            size_texts = ['S', 'M', 'L', 'XL', 'XXL', 'XS', '28', '30', '32', '34', '36']
            for size_text in size_texts:
                try:
                    # Look for exact text match in clickable elements
                    el = self.page.locator(f'button:has-text("{size_text}"), span:has-text("{size_text}"), div[class*="size"]:has-text("{size_text}")')
                    if el.count() > 0:
                        first = el.first
                        if first.is_visible():
                            # Check it's not disabled/sold out
                            class_attr = first.get_attribute('class') or ''
                            if 'disabled' not in class_attr.lower() and 'sold' not in class_attr.lower():
                                first.click()
                                self._random_delay(0.8, 1.5)
                                print(f"[SCRAPER] Size '{size_text}' selected by text")
                                return True
                except Exception:
                    continue
            
            # If no size selection found, still return True to try delivery check
            print("[SCRAPER] No size selector found - will try delivery check anyway")
            return True
            
        except Exception as e:
            print(f"[SCRAPER] Error selecting size: {e}")
            return True
    
    def extract_product_id(self, product_url: str) -> Optional[str]:
        """Extract base product ID from URL like /p/443336453_pink"""
        match = re.search(r'/p/(\d+)', product_url)
        if match:
            return match.group(1)
        return None
    
    def check_delivery_via_api(self, product_id: str, pincode: str, user_cookies: str = None) -> Optional[bool]:
        """
        Check delivery via SHEIN India API using stored auth cookies.
        Tries common size codes (001-010) until one returns a valid response.
        Returns True if deliverable, False if not, None if unable to determine.
        """
        auth_cookies = user_cookies
        
        if not auth_cookies:
            auth_cookies = database.get_auth_cookies()
        
        if not auth_cookies:
            if self.context:
                browser_cookies = self.context.cookies()
                auth_cookies = '; '.join([f"{c['name']}={c['value']}" for c in browser_cookies])
            else:
                print("[API] No auth cookies available - use /settoken to set them")
                return None
        
        headers = {
            'authority': 'www.sheinindia.in',
            'accept': 'application/json',
            'accept-language': 'en-GB,en-US;q=0.9,en;q=0.8',
            'cookie': auth_cookies,
            'referer': f'https://www.sheinindia.in/p/{product_id}',
            'user-agent': 'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Mobile Safari/537.36',
            'sec-ch-ua': '"Chromium";v="137", "Not/A)Brand";v="24"',
            'sec-ch-ua-mobile': '?1',
            'sec-ch-ua-platform': '"Android"',
            'sec-fetch-dest': 'empty',
            'sec-fetch-mode': 'cors',
            'sec-fetch-site': 'same-origin',
            'upgrade-insecure-requests': '1',
            'x-tenant-id': 'SHEIN',
        }
        
        # Build list of product codes to try
        # If product_id is already 12 digits (includes size), try as-is first
        # Otherwise try appending size codes 001-010
        if len(product_id) >= 12:
            # Already has size code, try as-is and also try base+size variants
            base_id = product_id[:9]
            product_codes = [product_id]  # Try full code first
            product_codes.extend([f"{base_id}{s:03d}" for s in range(1, 11)])
        else:
            # No size code, try appending
            product_codes = [f"{product_id}{s:03d}" for s in range(1, 11)]
        
        for product_code in product_codes:
            url = f"https://www.sheinindia.in/api/edd/checkDeliveryDetails?productCode={product_code}&postalCode={pincode}&quantity=1&IsExchange=false"
            
            try:
                # Make API request with browser cookies and proxy
                proxy = get_proxy()
                response = requests.get(url, headers=headers, proxies=proxy, timeout=15)
                
                if response.status_code == 200:
                    data = response.json()
                    
                    # Check the API response structure
                    if data:
                        # SHEIN India API uses 'servicability' field (note spelling)
                        if 'servicability' in data:
                            if data['servicability']:
                                # Get delivery date if available
                                edd = None
                                if 'productDetails' in data and data['productDetails']:
                                    edd = data['productDetails'][0].get('eddUpper', '')
                                print(f"[API] Product {product_code} DELIVERABLE to {pincode} (EDD: {edd})")
                                return True
                            else:
                                print(f"[API] Product {product_code} NOT deliverable to {pincode}")
                                return False
                        
                        # Alternative field names
                        if 'serviceable' in data:
                            if data['serviceable']:
                                print(f"[API] Product {product_code} DELIVERABLE to {pincode}")
                                return True
                            else:
                                print(f"[API] Product {product_code} NOT deliverable to {pincode}")
                                return False
                        
                        # Check status code in response body
                        if 'status' in data and data['status'].get('statusCode') == 0:
                            # Status 0 typically means success
                            if 'productDetails' in data and data['productDetails']:
                                print(f"[API] Product {product_code} DELIVERABLE to {pincode}")
                                return True
                        
                        # Log unexpected response
                        print(f"[API] Unexpected response for {product_code}: {str(data)[:200]}")
                        continue
                
                elif response.status_code == 404:
                    # Size code doesn't exist, try next
                    continue
                else:
                    print(f"[API] HTTP {response.status_code} for {product_code}")
                    continue
                    
            except Exception as e:
                print(f"[API] Error for {product_code}: {e}")
                continue
        
        print(f"[API] Could not determine delivery for product {product_id} to pincode {pincode}")
        return None
    
    def check_availability_via_cart(self, product_id: str, user_cookies: str = None) -> Optional[bool]:
        """
        Check product availability using cart API.
        Works on Termux (no proxy) or with Indian proxies.
        Returns True if product can be added to cart, False if not, None if unable to determine.
        """
        auth_cookies = user_cookies
        if not auth_cookies:
            auth_cookies = database.get_auth_cookies()
        
        if not auth_cookies:
            print("[CART] No auth cookies available - use /settoken to set them")
            return None
        
        headers = {
            'authority': 'www.sheinindia.in',
            'accept': 'application/json',
            'accept-language': 'en-GB,en-US;q=0.9,en;q=0.8',
            'content-type': 'application/json',
            'cookie': auth_cookies,
            'origin': 'https://www.sheinindia.in',
            'referer': f'https://www.sheinindia.in/p/{product_id}',
            'user-agent': 'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Mobile Safari/537.36',
            'sec-ch-ua': '"Chromium";v="137", "Not/A)Brand";v="24"',
            'sec-ch-ua-mobile': '?1',
            'sec-ch-ua-platform': '"Android"',
            'sec-fetch-dest': 'empty',
            'sec-fetch-mode': 'cors',
            'sec-fetch-site': 'same-origin',
            'x-tenant-id': 'SHEIN',
        }
        
        # Get proxy (None on Termux, Indian proxy if configured)
        proxy = get_indian_proxy()
        
        try:
            # Step 1: Create cart
            cart_url = 'https://www.sheinindia.in/api/cart/create'
            
            # Extract user email from cookies
            user_email = ''
            for cookie in auth_cookies.split(';'):
                if 'U=' in cookie or 'uI=' in cookie:
                    user_email = cookie.split('=')[1].strip()
                    break
            
            cart_data = {"user": user_email, "accessToken": ""}
            response = requests.post(cart_url, headers=headers, json=cart_data, proxies=proxy, timeout=15)
            
            if response.status_code != 200:
                if 'Access Denied' in response.text:
                    print(f"[CART] Blocked by Akamai - need Indian IP or Termux")
                    return None
                print(f"[CART] Failed to create cart: {response.status_code}")
                return None
            
            cart_response = response.json()
            cart_id = cart_response.get('cartId') or cart_response.get('id')
            
            if not cart_id:
                # Try to get existing cart from cookies
                for cookie in auth_cookies.split(';'):
                    if 'C=' in cookie:
                        cart_id = cookie.split('=')[1].strip()
                        break
            
            if not cart_id:
                print("[CART] No cart ID found")
                return None
            
            print(f"[CART] Using cart: {cart_id}")
            
            # Step 2: Try to add product to cart
            # Build product codes to try (base + size codes)
            if len(product_id) >= 12:
                base_id = product_id[:9]
                product_codes = [product_id]
                product_codes.extend([f"{base_id}{s:03d}" for s in range(1, 11)])
            else:
                product_codes = [f"{product_id}{s:03d}" for s in range(1, 11)]
            
            for product_code in product_codes:
                add_url = f'https://www.sheinindia.in/api/cart/{cart_id}/product/{product_code}/add'
                add_data = {"quantity": 1}
                
                response = requests.post(add_url, headers=headers, json=add_data, proxies=proxy, timeout=15)
                
                if response.status_code == 200:
                    result = response.json()
                    # Check if product was added successfully
                    if result.get('success') or result.get('status') == 'ok' or 'cart' in result:
                        print(f"[CART] Product {product_code} AVAILABLE - added to cart")
                        return True
                    elif result.get('error') or result.get('message'):
                        error_msg = result.get('error') or result.get('message', '')
                        if 'out of stock' in error_msg.lower() or 'not available' in error_msg.lower():
                            print(f"[CART] Product {product_code} NOT available: {error_msg}")
                            return False
                        # Try next size
                        continue
                elif response.status_code == 400:
                    # Product might not exist with this size code, try next
                    continue
                elif 'Access Denied' in response.text:
                    print(f"[CART] Blocked by Akamai - need Indian IP or Termux")
                    return None
            
            print(f"[CART] Could not determine availability for {product_id}")
            return None
            
        except requests.exceptions.Timeout:
            print(f"[CART] Request timeout for {product_id}")
            return None
        except Exception as e:
            print(f"[CART] Error checking availability: {e}")
            return None
    
    def check_pincode_delivery(self, pincode: str) -> Optional[bool]:
        """
        Check if delivery is available for a pincode (legacy UI method).
        Returns True if deliverable, False if not, None if unable to determine.
        """
        try:
            self._random_delay(0.5, 1)
            
            # Scroll down to find delivery section
            self.page.evaluate("window.scrollBy(0, 400)")
            self._random_delay(0.5, 1)
            
            # First, try to expand delivery section if collapsed
            expand_selectors = [
                'text=/check delivery|check pincode|enter pincode|delivery info/i',
                '[class*="delivery"] [class*="expand"]',
                '[class*="delivery"] [class*="toggle"]',
                '[class*="delivery"] [class*="arrow"]',
                '[class*="pincode"] button',
                '[class*="Delivery"]',
                '[class*="shipping"] [class*="check"]',
                'button:has-text("Check")',
                'span:has-text("Enter Pincode")',
                'div:has-text("Delivery Options")',
            ]
            
            for sel in expand_selectors:
                try:
                    el = self.page.locator(sel)
                    if el.count() > 0 and el.first.is_visible():
                        el.first.click()
                        self._random_delay(0.8, 1.2)
                        break
                except Exception:
                    continue
            
            # Look for pincode input field with expanded selectors
            pincode_selectors = [
                'input[placeholder*="pincode" i]',
                'input[placeholder*="pin code" i]',
                'input[placeholder*="pin" i]',
                'input[placeholder*="zip" i]',
                'input[placeholder*="postal" i]',
                'input[placeholder*="enter" i][maxlength="6"]',
                'input[name*="pincode" i]',
                'input[name*="pin" i]',
                'input[class*="pincode" i]',
                'input[class*="pin-code" i]',
                'input[class*="pin_code" i]',
                '[class*="delivery"] input[type="text"]',
                '[class*="delivery"] input[type="tel"]',
                '[class*="delivery"] input[type="number"]',
                '[class*="Delivery"] input',
                '[class*="shipping"] input',
                'input[maxlength="6"]',
                'input[type="tel"]',
                'input[type="number"][maxlength="6"]',
                '[class*="pincode"] input',
                '[class*="check-delivery"] input',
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
    
    def set_pincode_cookie(self, pincode: str):
        """Set pincode in browser cookies so SHEIN shows delivery info for that pincode."""
        try:
            self.context.add_cookies([
                {
                    'name': 'PC',
                    'value': pincode,
                    'domain': '.sheinindia.in',
                    'path': '/'
                }
            ])
            print(f"[SCRAPER] Set pincode cookie: {pincode}")
        except Exception as e:
            print(f"[SCRAPER] Error setting pincode cookie: {e}")
    
    def check_delivery_from_page(self) -> Optional[bool]:
        """
        Check delivery status from the current product page.
        Returns True if deliverable, False if not, None if unable to determine.
        """
        try:
            # Look for delivery information on the page
            page_content = self.page.content().lower()
            
            # Positive indicators
            positive_patterns = [
                'standard delivery',
                'express delivery',
                'estimated delivery',
                'delivery by',
                'get it by',
                'ships to',
                'free shipping',
                'delivery available',
            ]
            
            # Negative indicators (more specific, check first)
            negative_patterns = [
                'not deliverable',
                'not available for delivery',
                'delivery not available',
                'cannot deliver',
                'pincode not serviceable',
                'not serviceable',
                'unavailable for delivery',
            ]
            
            for pattern in negative_patterns:
                if pattern in page_content:
                    print(f"[SCRAPER] Found negative indicator: {pattern}")
                    return False
            
            for pattern in positive_patterns:
                if pattern in page_content:
                    print(f"[SCRAPER] Found positive indicator: {pattern}")
                    return True
            
            return None
            
        except Exception as e:
            print(f"[SCRAPER] Error checking delivery from page: {e}")
            return None
    
    def process_product(self, product_url: str, pincodes: List[str], source_url: str) -> List[str]:
        """
        Process a single product - check delivery for all pincodes.
        Uses cookie-based pincode setting and page content checking.
        Returns list of pincodes where delivery is available.
        """
        deliverable_pincodes = []
        
        try:
            print(f"[SCRAPER] Processing: {product_url}")
            
            # Extract product ID from URL
            product_id = self.extract_product_id(product_url)
            if not product_id:
                print(f"[SCRAPER] Could not extract product ID from: {product_url}")
                database.mark_seen(product_url, source_url)
                return []
            
            print(f"[SCRAPER] Product ID: {product_id}")
            
            # Check each pincode
            for pincode in pincodes:
                # Skip if recently checked
                if database.is_recent(product_url, pincode, source_url):
                    print(f"[SCRAPER] Pincode {pincode} recently checked, skipping")
                    continue
                
                # Set pincode cookie and visit product page
                self.set_pincode_cookie(pincode)
                self.page.goto(product_url, wait_until='domcontentloaded', timeout=30000)
                self._random_delay(2, 3)
                
                # Try API-based check first (might work with cookies set)
                is_deliverable = self.check_delivery_via_api(product_id, pincode)
                
                # If API fails, try reading from page content
                if is_deliverable is None:
                    is_deliverable = self.check_delivery_from_page()
                
                if is_deliverable:
                    deliverable_pincodes.append(pincode)
                    database.save_result(product_url, pincode, source_url)
                    print(f"[SCRAPER] DELIVERY AVAILABLE: {product_url} -> {pincode}")
                elif is_deliverable is False:
                    print(f"[SCRAPER] Not deliverable to {pincode}")
                else:
                    print(f"[SCRAPER] Could not determine delivery for {pincode}")
                
                self._random_delay(0.5, 1)
            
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
