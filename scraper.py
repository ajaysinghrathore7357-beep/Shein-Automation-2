"""
API-based Scraper for SHEIN Verse Product Availability.

This module uses SHEIN India APIs directly to check product availability
and delivery options for specified pincodes.
No browser automation - pure API requests only.
"""
import os
import re
import random
import urllib.parse
import requests
from typing import List, Optional, Dict, Any
import config
import database

# Proxy configuration - 50 proxies for rotation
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


def extract_product_id(product_url: str) -> Optional[str]:
    """Extract base product ID from URL like /p/443336453_pink"""
    match = re.search(r'/p/(\d+)', product_url)
    if match:
        return match.group(1)
    return None


def api_login_request_otp(phone_number: str) -> Dict[str, Any]:
    """
    Request OTP via SHEIN API - sends OTP to phone.
    Returns dict with 'success', 'error' keys.
    """
    try:
        print(f"[LOGIN] Requesting OTP for phone: {phone_number}")
        
        headers = {
            'authority': 'www.sheinindia.in',
            'accept': 'application/json',
            'content-type': 'application/json',
            'origin': 'https://www.sheinindia.in',
            'referer': 'https://www.sheinindia.in/login?referrer=/my-account/',
            'user-agent': 'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Mobile Safari/537.36',
            'x-tenant-id': 'SHEIN'
        }
        
        proxy = get_proxy()
        
        # Step 1: Check if account exists
        check_resp = requests.post(
            'https://www.sheinindia.in/api/auth/accountCheck',
            headers=headers,
            json={"mobileNumber": phone_number},
            proxies=proxy,
            timeout=15
        )
        print(f"[LOGIN] Account check response: {check_resp.status_code}")
        
        # Step 2: Request OTP
        otp_resp = requests.post(
            'https://www.sheinindia.in/api/auth/generateLoginOTP',
            headers=headers,
            json={"mobileNumber": phone_number},
            proxies=proxy,
            timeout=15
        )
        print(f"[LOGIN] OTP request response: {otp_resp.status_code}")
        
        if otp_resp.status_code == 200:
            print(f"[LOGIN] OTP sent to {phone_number}")
            return {"success": True, "error": None}
        else:
            error_text = otp_resp.text[:200] if otp_resp.text else "Unknown error"
            return {"success": False, "error": f"Failed to send OTP: {error_text}"}
        
    except Exception as e:
        print(f"[LOGIN] Error requesting OTP: {e}")
        return {"success": False, "error": str(e)}


def api_login_verify_otp(phone_number: str, otp: str) -> Dict[str, Any]:
    """
    Verify OTP via SHEIN API and return cookies on success.
    Returns dict with 'success', 'cookies' (string), 'error' keys.
    """
    try:
        print(f"[LOGIN] Verifying OTP for {phone_number}")
        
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
        
        proxy = get_proxy()
        
        # Submit login with OTP
        login_resp = session.post(
            'https://www.sheinindia.in/api/auth/login',
            headers=headers,
            json={"username": phone_number, "otp": otp},
            proxies=proxy,
            timeout=15
        )
        print(f"[LOGIN] Login response: {login_resp.status_code}")
        
        if login_resp.status_code == 200:
            resp_data = login_resp.json()
            
            # Extract auth cookies from session
            cookies_dict = session.cookies.get_dict()
            
            # Also extract from response headers (Set-Cookie)
            for header in login_resp.headers.get('Set-Cookie', '').split(','):
                if '=' in header:
                    parts = header.split(';')[0].strip()
                    if '=' in parts:
                        key, val = parts.split('=', 1)
                        cookies_dict[key.strip()] = val.strip()
            
            # Extract tokens from response body if present
            if 'accessToken' in resp_data:
                cookies_dict['A'] = resp_data['accessToken']
            if 'refreshToken' in resp_data:
                cookies_dict['R'] = resp_data['refreshToken']
            
            # Build cookie string for storage
            cookie_string = "; ".join([f"{k}={v}" for k, v in cookies_dict.items()])
            
            print(f"[LOGIN] Login successful! Got {len(cookies_dict)} cookies")
            
            return {
                "success": True,
                "cookies": cookie_string,
                "error": None
            }
        else:
            try:
                error_data = login_resp.json()
                error_msg = error_data.get('message', error_data.get('error', 'Unknown error'))
            except:
                error_msg = login_resp.text[:200] if login_resp.text else "Unknown error"
            return {"success": False, "cookies": None, "error": f"Login failed: {error_msg}"}
        
    except Exception as e:
        print(f"[LOGIN] Error verifying OTP: {e}")
        return {"success": False, "cookies": None, "error": str(e)}


def fetch_products_api(filtered_url: str, user_cookies: str = None) -> List[Dict[str, Any]]:
    """
    Fetch products via SHEIN API using proxy.
    Parses the filtered URL to extract category and filters.
    Returns list of product dicts with code, name, price, image, url.
    """
    try:
        # Parse the URL to build API request
        # Example: https://www.sheinindia.in/c/sverse-5939-37961?facets=genderfilter:Men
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
        print(f"[API] Fetching products from: {api_url}")
        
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


def check_delivery_via_api(product_id: str, pincode: str, user_cookies: str = None) -> Optional[bool]:
    """
    Check delivery via SHEIN India API using stored auth cookies.
    Tries common size codes (001-010) until one returns a valid response.
    Returns True if deliverable, False if not, None if unable to determine.
    """
    auth_cookies = user_cookies
    
    if not auth_cookies:
        auth_cookies = database.get_auth_cookies()
    
    if not auth_cookies:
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
        base_id = product_id[:9]
        product_codes = [product_id]
        product_codes.extend([f"{base_id}{s:03d}" for s in range(1, 11)])
    else:
        product_codes = [f"{product_id}{s:03d}" for s in range(1, 11)]
    
    proxy = get_proxy()
    
    for product_code in product_codes:
        url = f"https://www.sheinindia.in/api/edd/checkDeliveryDetails?productCode={product_code}&postalCode={pincode}&quantity=1&IsExchange=false"
        
        try:
            response = requests.get(url, headers=headers, proxies=proxy, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                
                if data:
                    # SHEIN India API uses 'servicability' field (note spelling)
                    if 'servicability' in data:
                        if data['servicability']:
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
                        if 'productDetails' in data and data['productDetails']:
                            print(f"[API] Product {product_code} DELIVERABLE to {pincode}")
                            return True
                    
                    print(f"[API] Unexpected response for {product_code}: {str(data)[:200]}")
                    continue
            
            elif response.status_code == 404:
                continue
            else:
                print(f"[API] HTTP {response.status_code} for {product_code}")
                continue
                
        except Exception as e:
            print(f"[API] Error for {product_code}: {e}")
            continue
    
    print(f"[API] Could not determine delivery for product {product_id} to pincode {pincode}")
    return None


def check_availability_via_cart(product_id: str, user_cookies: str = None) -> Optional[bool]:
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
                resp_data = response.json()
                if resp_data.get('success') or 'cartId' in resp_data:
                    print(f"[CART] Product {product_code} CAN be added to cart")
                    return True
            elif response.status_code == 400:
                # Check error message
                try:
                    error_data = response.json()
                    if 'outOfStock' in str(error_data) or 'sold out' in str(error_data).lower():
                        print(f"[CART] Product {product_code} is OUT OF STOCK")
                        return False
                except:
                    pass
            
            continue
        
        print(f"[CART] Could not determine availability for {product_id}")
        return None
        
    except Exception as e:
        print(f"[CART] Error: {e}")
        return None


class SheinScraper:
    """SHEIN product availability scraper using API-only methods."""
    
    def __init__(self):
        self.new_product_callback = None
    
    def set_new_product_callback(self, callback):
        """Set callback function to be called when new product is found."""
        self.new_product_callback = callback
    
    def fetch_products_api(self, filtered_url: str, user_cookies: str = None) -> List[Dict[str, Any]]:
        """Fetch products via SHEIN API."""
        return fetch_products_api(filtered_url, user_cookies)
    
    def check_delivery_via_api(self, product_id: str, pincode: str, user_cookies: str = None) -> Optional[bool]:
        """Check delivery via SHEIN India API."""
        return check_delivery_via_api(product_id, pincode, user_cookies)
    
    def check_availability_via_cart(self, product_id: str, user_cookies: str = None) -> Optional[bool]:
        """Check product availability using cart API."""
        return check_availability_via_cart(product_id, user_cookies)
    
    def api_login_request_otp(self, phone_number: str) -> Dict[str, Any]:
        """Request OTP via SHEIN API."""
        return api_login_request_otp(phone_number)
    
    def api_login_verify_otp(self, phone_number: str, otp: str) -> Dict[str, Any]:
        """Verify OTP via SHEIN API."""
        return api_login_verify_otp(phone_number, otp)
    
    def extract_product_id(self, product_url: str) -> Optional[str]:
        """Extract base product ID from URL."""
        return extract_product_id(product_url)
    
    def run_check(self) -> int:
        """
        Run a full availability check using API.
        Reads pincodes and URL from database dynamically.
        Returns the number of new deliverable products found.
        """
        # Get configuration from database
        filtered_url = database.get_filtered_url()
        pincodes = database.get_pincodes()
        
        if not filtered_url:
            print("[SCRAPER] No URL configured - skipping run")
            return 0
        
        if not pincodes:
            print("[SCRAPER] No pincodes configured - skipping delivery checks")
        
        print("\n" + "="*50)
        print("STARTING SHEIN AVAILABILITY CHECK (API)")
        if pincodes:
            print(f"Checking {len(pincodes)} pincodes: {', '.join(pincodes)}")
        else:
            print("No pincodes configured - product discovery only")
        print("="*50 + "\n")
        
        # Fetch products via API
        products = self.fetch_products_api(filtered_url)
        
        if not products:
            print("[SCRAPER] No products found")
            database.set_last_check_time()
            return 0
        
        # Filter out already seen products
        new_products = []
        for product in products:
            product_url = product.get('url', '')
            if product_url and not database.is_seen(product_url, filtered_url):
                new_products.append(product)
        
        print(f"[SCRAPER] {len(new_products)} new products to process (skipping {len(products) - len(new_products)} seen)")
        
        if not new_products:
            print("[SCRAPER] No new products to check")
            database.set_last_check_time()
            return 0
        
        # If no pincodes, just mark products as seen and notify
        if not pincodes:
            for product in new_products:
                product_url = product.get('url', '')
                if product_url:
                    if self.new_product_callback:
                        try:
                            self.new_product_callback(product_url)
                        except Exception as e:
                            print(f"[SCRAPER] Failed to send notification: {e}")
                    database.mark_seen(product_url, filtered_url)
            print(f"[SCRAPER] Marked {len(new_products)} products as seen (no pincode checks)")
            database.set_last_check_time()
            return 0
        
        # Process each new product
        total_deliverable = 0
        for i, product in enumerate(new_products, 1):
            product_url = product.get('url', '')
            product_id = self.extract_product_id(product_url)
            
            if not product_id:
                print(f"[SCRAPER] Could not extract product ID from: {product_url}")
                database.mark_seen(product_url, filtered_url)
                continue
            
            print(f"\n[{i}/{len(new_products)}] Product: {product_id}")
            
            # Notify about new product immediately
            if self.new_product_callback:
                try:
                    self.new_product_callback(product_url)
                    print(f"[SCRAPER] Sent new product notification")
                except Exception as e:
                    print(f"[SCRAPER] Failed to send notification: {e}")
            
            # Check each pincode
            for pincode in pincodes:
                # Skip if recently checked
                if database.is_recent(product_url, pincode, filtered_url):
                    print(f"[SCRAPER] Pincode {pincode} recently checked, skipping")
                    continue
                
                is_deliverable = self.check_delivery_via_api(product_id, pincode)
                
                if is_deliverable:
                    total_deliverable += 1
                    database.save_result(product_url, pincode, filtered_url)
                    print(f"[SCRAPER] DELIVERY AVAILABLE: {product_url} -> {pincode}")
                elif is_deliverable is False:
                    print(f"[SCRAPER] Not deliverable to {pincode}")
                else:
                    print(f"[SCRAPER] Could not determine delivery for {pincode}")
            
            # Mark product as seen after processing
            database.mark_seen(product_url, filtered_url)
        
        database.set_last_check_time()
        print(f"\n[SCRAPER] Check complete. {total_deliverable} deliverable matches found.")
        return total_deliverable


# Global scraper instance
_scraper_instance: Optional[SheinScraper] = None
_new_product_callback = None


def set_new_product_callback(callback):
    """Set callback function for new product notifications."""
    global _new_product_callback
    _new_product_callback = callback


def get_scraper() -> SheinScraper:
    """Get or create the global scraper instance."""
    global _scraper_instance
    
    if _scraper_instance is None:
        _scraper_instance = SheinScraper()
        if _new_product_callback:
            _scraper_instance.set_new_product_callback(_new_product_callback)
    
    return _scraper_instance


def run_check_new() -> int:
    """
    Run a check for new products only.
    This is the main entry point for automated checks.
    Returns the number of deliverable products found.
    """
    try:
        scraper = get_scraper()
        if _new_product_callback:
            scraper.set_new_product_callback(_new_product_callback)
        return scraper.run_check()
    except Exception as e:
        print(f"[SCRAPER] Critical error: {e}")
        return 0


def cleanup_scraper() -> None:
    """Clean up the global scraper instance."""
    global _scraper_instance
    _scraper_instance = None
