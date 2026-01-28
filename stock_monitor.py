"""
SHEIN Multi-User Stock Monitor

Monitors SHEIN Verse products for multiple users with isolated databases.
Each user has their own JSON database file.
Includes Facebook Pixel tracking calls.
"""

import os
import json
import time
import requests
from datetime import datetime
from typing import Dict, List, Optional, Any


USER_IDS = ["7194175926", "1950577113"]

DATA_DIR = "data"

SHEIN_MEN_URL = "https://www.sheinindia.in/c/sverse-5939-37961?query=%3Arelevance%3Agenderfilter%3AMen&gridColumns=2&segmentIds=22%2C15%2C7%2C18&customerType=New&includeUnratedProducts=false&customertype=New"
SHEIN_WOMEN_URL = "https://www.sheinindia.in/c/sverse-5939-37961?query=%3Arelevance%3Agenderfilter%3AWomen&gridColumns=2&segmentIds=22%2C15%2C7%2C18&customerType=New&includeUnratedProducts=false&customertype=New"

CHECK_INTERVAL_SECONDS = 300

SHEIN_HEADERS = {
    'authority': 'www.sheinindia.in',
    'accept': 'application/json',
    'accept-language': 'en-GB,en-US;q=0.9,en;q=0.8',
    'content-type': 'application/json',
    'origin': 'https://www.sheinindia.in',
    'referer': 'https://www.sheinindia.in/shein-shein-elasticated-drawstring-waist-animal-print-pants/p/443336453_pink',
    'sec-ch-ua': '"Chromium";v="137", "Not/A)Brand";v="24"',
    'sec-ch-ua-mobile': '?1',
    'sec-ch-ua-platform': '"Android"',
    'sec-fetch-dest': 'empty',
    'sec-fetch-mode': 'cors',
    'sec-fetch-site': 'same-origin',
    'user-agent': 'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Mobile Safari/537.36',
    'x-tenant-id': 'SHEIN',
}

SHEIN_COOKIES = 'V=1; WZRK_G=9cc3023733b14bdf9d2cc35d748a404e; _gcl_au=1.1.1214858479.1769267592; _fbp=fb.1.1769267598529.215824826127676122; navigation_cookie=false; _fpuuid=R8RkVsXwi4j0zW82Wu8iK; deviceId=R8RkVsXwi4j0zW82Wu8iK; LS=LOGGED_IN; V=1; bookingType=SHEIN; g5_t=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJxRGd1SHh0QkRibEUrWVhGN2xFVWhNZmNENnJKVGQ4TWYzOWhlZ3BUTWY1Y0NUM3FpRHVmNnBnNmg0d3hHcjVkIiwidHlwZSI6ImFjY2VzcyIsImV4cCI6MTc2OTM0OTQ0OH0.ewsx9UF25KH7ZM4ApEoC46kgQt_PvDTAlsXSoDQu9Jk; _gid=GA1.2.1298193237.1769575777; perf=true; PC=335704; storeTypes=shein; bookingType=SHEIN; uI=boccia184yidyi1986%40newmailzone.com; R=eyJhbGciOiJSUzI1NiJ9.eyJzZXNzaW9uIjp7InNlc3Npb25JZCI6IjkzODBmMWE4LTA2NTctNDkyMy05MDQ0LWI0ODgwY2YxNGMxYSIsImNsaWVudE5hbWUiOiJ0cnVzdGVkX2NsaWVudCIsInJvbGVzIjpbeyJuYW1lIjoiUk9MRV9DVVNUT01FUkdST1VQIn1dfSwidHlwZSI6InJlZnJlc2giLCJ0ZW5hbnRJZCI6IlNIRUlOIiwic3ViIjoic2hlaW5fYm9jY2lhMTg0eWlkeWkxOTg2QG5ld21haWx6b25lLmNvbSIsImV4cCI6MTc4NTEzMjgwMiwiaWF0IjoxNzY5NTgwODAyfQ.gTABO_YGbMOYdDvdDOgLKPS48CsWYGnPKC694m7CBKTIG8FuqOC_R0RjGaUFpZlZr2vlPzmd-j9uIAJpLDPmzaOHddHyyqtUOLury_cjkaGmXDkIO-fbd-i1ziOV5hZZtsObCCI14uSLnwguxYsLgbuL-lWxCFxzG5kBgfex5i0q_dGpbAMnBv187tNOwC0rA8I5nXQDi5EdU2f1CID3FJMnWu2OizO6vGw4LEYHkEKNyYSmOK9o8Kf6gvUF7xyaJo2LgymwbIXr_qK5YdUz5iK_mX2rFVFMJIN05lx47uQGr2rYojzOOy0FbrF8UM8rSkxfxPW6hrW_sYoae0KZxQ; U=boccia184yidyi1986%40newmailzone.com; un=Ajay%20Wingh; MN=9879404839; CI=30745dd2-be2d-4935-a6a3-6facf387ec65; EI=%2Fuj0Lf5bQxd9RHF9hGhFQiSNDkfVacoyd8TrckN5J7wD6wwKVpk2Jdn7hQxzaLmm; SN=Ajay; G=M; mE=she*********************%40newmailzone.com; mN=98XXXXX839; CT=SRIBIJAYNAGAR; ST=RAJASTHAN; ZN=NORTH; PG=; customerType=New; cohortSegment=14,8,19'

FB_PIXEL_HEADERS = {
    'accept': 'image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8',
    'accept-language': 'en-GB,en-US;q=0.9,en;q=0.8',
    'attribution-reporting-eligible': 'event-source, trigger',
    'sec-ch-ua': '"Chromium";v="137", "Not/A)Brand";v="24"',
    'sec-ch-ua-mobile': '?1',
    'sec-ch-ua-platform': '"Android"',
    'sec-fetch-dest': 'image',
    'sec-fetch-mode': 'no-cors',
    'sec-fetch-site': 'cross-site',
    'cookie': 'fr=011Cdg3CYcyGA4HNy.AWcahcxXv402V9NX4dfRbsdYhSWkLfXJOF3lyWWspX5JnWTW1EA.BpdN6k..AAA.0.0.BpeRfz.AWfmK7_C4q-yw73zaNIDiANrlL4',
    'referer': 'https://www.sheinindia.in/',
    'user-agent': 'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Mobile Safari/537.36',
}

FB_PIXEL_URL_1 = 'https://www.facebook.com/privacy_sandbox/pixel/register/trigger/?id=3937009506572085&ev=SubscribedButtonClick&dl=https%3A%2F%2Fwww.sheinindia.in%2Fshein-shein-elasticated-drawstring-waist-animal-print-pants%2Fp%2F443336453_pink&rl=https%3A%2F%2Fwww.sheinindia.in%2Fc%2Fsverse-5939-37961%3Fquery%3D%253Arelevance%253Agenderfilter%253AMen%26gridColumns%3D2%26segmentIds%3D14%252C8%252C19%26customerType%3DNew%26includeUnratedProducts%3Dfalse&if=false&ts=1769597758956'

FB_PIXEL_URL_2 = 'https://www.facebook.com/privacy_sandbox/pixel/register/trigger/?id=3937009506572085&ev=SubscribedButtonClick&dl=https%3A%2F%2Fwww.sheinindia.in%2Fshein-shein-elasticated-drawstring-waist-animal-print-pants%2Fp%2F443336453_pink&rl=https%3A%2F%2Fwww.sheinindia.in%2Fc%2Fsverse-5939-37961%3Fquery%3D%253Arelevance%253Agenderfilter%253AMen%26gridColumns%3D2%26segmentIds%3D14%252C8%252C19%26customerType%3DNew%26includeUnratedProducts%3Dfalse&if=false&ts=1769597764837'


def ensure_data_dir():
    """Create data directory if it doesn't exist."""
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)
        print(f"[INIT] Created data directory: {DATA_DIR}")


def get_user_db_path(user_id: str) -> str:
    """Get the path to a user's JSON database file."""
    return os.path.join(DATA_DIR, f"user_{user_id}.json")


def load_user_db(user_id: str) -> Dict:
    """Load a user's database from JSON file."""
    db_path = get_user_db_path(user_id)
    if os.path.exists(db_path):
        try:
            with open(db_path, 'r') as f:
                return json.load(f)
        except json.JSONDecodeError:
            print(f"[DB] Error reading {db_path}, creating new database")
    
    return {
        "userId": user_id,
        "pincode": None,
        "monitorUrl": None,
        "optionCode": None,
        "lastKnownStock": 0,
        "lastCheckedTimestamp": None,
        "stockHistory": []
    }


def save_user_db(user_id: str, data: Dict) -> bool:
    """Save a user's database to JSON file."""
    db_path = get_user_db_path(user_id)
    try:
        with open(db_path, 'w') as f:
            json.dump(data, f, indent=2)
        return True
    except Exception as e:
        print(f"[DB] Error saving {db_path}: {e}")
        return False


def set_user_pincode(user_id: str, pincode: str) -> bool:
    """Set a user's pincode."""
    if user_id not in USER_IDS:
        print(f"[ERROR] Unknown user ID: {user_id}")
        return False
    
    data = load_user_db(user_id)
    data["pincode"] = pincode
    data["lastCheckedTimestamp"] = datetime.now().isoformat()
    
    if save_user_db(user_id, data):
        print(f"[DB] Set pincode {pincode} for user {user_id}")
        return True
    return False


def set_user_monitor_url(user_id: str, url: str) -> bool:
    """Set a user's monitor URL."""
    if user_id not in USER_IDS:
        print(f"[ERROR] Unknown user ID: {user_id}")
        return False
    
    data = load_user_db(user_id)
    data["monitorUrl"] = url
    data["lastCheckedTimestamp"] = datetime.now().isoformat()
    
    if save_user_db(user_id, data):
        print(f"[DB] Set monitor URL for user {user_id}")
        return True
    return False


def set_user_option_code(user_id: str, option_code: str) -> bool:
    """Set a user's product option code (size)."""
    if user_id not in USER_IDS:
        print(f"[ERROR] Unknown user ID: {user_id}")
        return False
    
    data = load_user_db(user_id)
    data["optionCode"] = option_code
    data["lastCheckedTimestamp"] = datetime.now().isoformat()
    
    if save_user_db(user_id, data):
        print(f"[DB] Set optionCode {option_code} for user {user_id}")
        return True
    return False


def fire_facebook_pixel():
    """
    Fire Facebook Pixel tracking calls.
    These MUST remain exactly as provided - DO NOT MODIFY.
    """
    try:
        requests.get(
            FB_PIXEL_URL_1,
            headers=FB_PIXEL_HEADERS,
            timeout=10
        )
        print("[FB PIXEL] Fired pixel call 1")
    except Exception as e:
        print(f"[FB PIXEL] Error on call 1: {e}")
    
    try:
        requests.get(
            FB_PIXEL_URL_2,
            headers=FB_PIXEL_HEADERS,
            timeout=10
        )
        print("[FB PIXEL] Fired pixel call 2")
    except Exception as e:
        print(f"[FB PIXEL] Error on call 2: {e}")


def check_product_serviceability(option_code: str, pincode: str, user_id: str) -> Optional[Dict]:
    """
    Check product serviceability using SHEIN India API.
    
    POST https://www.sheinindia.in/api/edd/checkProductServiceability
    
    Uses exact headers from the provided cURL command.
    """
    url = "https://www.sheinindia.in/api/edd/checkProductServiceability"
    
    headers = SHEIN_HEADERS.copy()
    headers['cookie'] = SHEIN_COOKIES
    
    payload = {
        "itemDetail": {
            "brand": "Shein",
            "brick": "830216004",
            "catalogId": "ajiogramsheinProductCatalog",
            "category": "Men",
            "mrp": 1199,
            "name": "Trousers & Pants",
            "optionCode": option_code,
            "salesPrice": 1199,
            "subCategory": "Western Wear"
        },
        "pincode": pincode,
        "userId": user_id
    }
    
    try:
        response = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=15
        )
        
        if response.status_code == 200:
            return response.json()
        else:
            print(f"[API] HTTP {response.status_code} for {option_code}")
            return None
            
    except Exception as e:
        print(f"[API] Error checking serviceability: {e}")
        return None


def extract_stock_from_response(response: Dict) -> int:
    """Extract total available stock from API response."""
    try:
        if response and 'productDetails' in response:
            product_details = response.get('productDetails', [])
            if product_details:
                stock = product_details[0].get('availableQuantity', 0)
                return int(stock) if stock else 0
        
        if response and 'availableQuantity' in response:
            return int(response.get('availableQuantity', 0))
        
        if response and 'stock' in response:
            return int(response.get('stock', 0))
            
    except Exception as e:
        print(f"[STOCK] Error extracting stock: {e}")
    
    return 0


def fetch_verse_product_count(url: str) -> int:
    """
    Fetch the number of products from a SHEIN Verse category URL.
    Returns the count of products found.
    """
    headers = {
        'User-Agent': 'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Mobile Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
        'Accept-Language': 'en-GB,en-US;q=0.9,en;q=0.8',
        'sec-ch-ua': '"Chromium";v="137", "Not/A)Brand";v="24"',
        'sec-ch-ua-mobile': '?1',
        'sec-ch-ua-platform': '"Android"',
        'cookie': SHEIN_COOKIES,
    }
    
    try:
        response = requests.get(url, headers=headers, timeout=20)
        if response.status_code == 200:
            content = response.text
            
            import re
            
            count_patterns = [
                r'"totalProducts"\s*:\s*(\d+)',
                r'"productCount"\s*:\s*(\d+)',
                r'"total"\s*:\s*(\d+)',
                r'(\d+)\s*(?:products?|items?)\s*(?:found|available)',
            ]
            
            for pattern in count_patterns:
                match = re.search(pattern, content, re.IGNORECASE)
                if match:
                    return int(match.group(1))
            
            product_matches = re.findall(r'/p/\d+', content)
            if product_matches:
                return len(set(product_matches))
                
    except Exception as e:
        print(f"[FETCH] Error fetching verse URL: {e}")
    
    return 0


def get_status() -> str:
    """
    Get status of all users and overall stock counts.
    Returns formatted status string.
    """
    status_lines = []
    status_lines.append("=" * 50)
    status_lines.append("SHEIN VERSE STOCK MONITOR STATUS")
    status_lines.append("=" * 50)
    
    men_count = fetch_verse_product_count(SHEIN_MEN_URL)
    women_count = fetch_verse_product_count(SHEIN_WOMEN_URL)
    
    status_lines.append(f"\n[SHEIN VERSE OVERVIEW]")
    status_lines.append(f"Men's Products Available: {men_count}")
    status_lines.append(f"Women's Products Available: {women_count}")
    status_lines.append(f"Total: {men_count + women_count}")
    
    status_lines.append(f"\n[USER CONFIGURATIONS]")
    
    for user_id in USER_IDS:
        data = load_user_db(user_id)
        status_lines.append(f"\n--- User ID: {user_id} ---")
        status_lines.append(f"  Pincode: {data.get('pincode', 'Not set')}")
        status_lines.append(f"  Monitor URL: {data.get('monitorUrl', 'Not set')[:50] + '...' if data.get('monitorUrl') else 'Not set'}")
        status_lines.append(f"  Option Code: {data.get('optionCode', 'Not set')}")
        status_lines.append(f"  Last Known Stock: {data.get('lastKnownStock', 0)}")
        status_lines.append(f"  Last Checked: {data.get('lastCheckedTimestamp', 'Never')}")
    
    status_lines.append("\n" + "=" * 50)
    
    return "\n".join(status_lines)


def check_stock_for_user(user_id: str) -> Optional[Dict]:
    """
    Check stock for a specific user based on their configuration.
    Returns stock change info if there was a change, None otherwise.
    """
    data = load_user_db(user_id)
    
    pincode = data.get('pincode')
    option_code = data.get('optionCode')
    
    if not pincode:
        print(f"[CHECK] User {user_id}: No pincode configured, skipping")
        return None
    
    if not option_code:
        print(f"[CHECK] User {user_id}: No optionCode configured, skipping")
        return None
    
    fire_facebook_pixel()
    
    response = check_product_serviceability(option_code, pincode, user_id)
    
    if response is None:
        print(f"[CHECK] User {user_id}: API call failed")
        return None
    
    new_stock = extract_stock_from_response(response)
    old_stock = data.get('lastKnownStock', 0)
    timestamp = datetime.now().isoformat()
    
    data['lastCheckedTimestamp'] = timestamp
    
    if new_stock != old_stock:
        difference = new_stock - old_stock
        diff_str = f"+{difference}" if difference > 0 else str(difference)
        
        stock_change = {
            "timestamp": timestamp,
            "oldStock": old_stock,
            "newStock": new_stock,
            "difference": difference
        }
        
        data['lastKnownStock'] = new_stock
        
        if 'stockHistory' not in data:
            data['stockHistory'] = []
        data['stockHistory'].append(stock_change)
        
        if len(data['stockHistory']) > 100:
            data['stockHistory'] = data['stockHistory'][-100:]
        
        save_user_db(user_id, data)
        
        print("\n" + "=" * 50)
        print("[STOCK UPDATE]")
        print(f"User ID: {user_id}")
        print(f"Old Stock: {old_stock}")
        print(f"New Stock: {new_stock}")
        print(f"Difference: {diff_str}")
        print(f"Timestamp: {timestamp}")
        print("=" * 50 + "\n")
        
        return stock_change
    else:
        save_user_db(user_id, data)
        print(f"[CHECK] User {user_id}: Stock unchanged at {new_stock}")
        return None


def run_monitoring_cycle():
    """
    Run a single monitoring cycle for all users.
    Processes users one by one to avoid race conditions.
    """
    print(f"\n{'='*60}")
    print(f"[MONITOR] Starting check cycle at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*60}")
    
    for user_id in USER_IDS:
        print(f"\n[MONITOR] Processing user: {user_id}")
        try:
            check_stock_for_user(user_id)
        except Exception as e:
            print(f"[ERROR] Error processing user {user_id}: {e}")
        
        time.sleep(2)
    
    print(f"\n[MONITOR] Check cycle complete")


def run_continuous_monitoring():
    """
    Run continuous monitoring with periodic checks.
    """
    print("\n" + "=" * 60)
    print("   SHEIN VERSE MULTI-USER STOCK MONITOR")
    print("=" * 60)
    print(f"Users configured: {', '.join(USER_IDS)}")
    print(f"Check interval: {CHECK_INTERVAL_SECONDS} seconds")
    print("=" * 60 + "\n")
    
    ensure_data_dir()
    
    for user_id in USER_IDS:
        load_user_db(user_id)
        print(f"[INIT] Initialized database for user {user_id}")
    
    while True:
        try:
            run_monitoring_cycle()
            
            print(f"[MONITOR] Next check in {CHECK_INTERVAL_SECONDS} seconds...")
            time.sleep(CHECK_INTERVAL_SECONDS)
            
        except KeyboardInterrupt:
            print("\n[MONITOR] Shutting down...")
            break
        except Exception as e:
            print(f"[ERROR] Unexpected error: {e}")
            time.sleep(60)


if __name__ == "__main__":
    ensure_data_dir()
    
    print(get_status())
    
    set_user_pincode("7194175926", "335704")
    set_user_option_code("7194175926", "443336453_pink")
    set_user_monitor_url("7194175926", SHEIN_MEN_URL)
    
    set_user_pincode("1950577113", "335704")
    set_user_option_code("1950577113", "443336453_pink")
    set_user_monitor_url("1950577113", SHEIN_WOMEN_URL)
    
    run_monitoring_cycle()
