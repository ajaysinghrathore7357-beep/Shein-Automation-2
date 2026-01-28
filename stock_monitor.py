"""
SHEIN Multi-User Stock Monitor - Uses Playwright for JS-rendered pages
"""

import os
import json
import re
import time
from datetime import datetime
from typing import Dict, Optional
from playwright.sync_api import sync_playwright


USER_IDS = ["7194175926", "1950577113"]
DATA_DIR = "data"

SHEIN_MEN_URL = "https://www.sheinindia.in/c/sverse-5939-37961?query=%3Arelevance%3Agenderfilter%3AMen&gridColumns=2&segmentIds=22%2C15%2C7%2C18&customerType=New&includeUnratedProducts=false&customertype=New"
SHEIN_WOMEN_URL = "https://www.sheinindia.in/c/sverse-5939-37961?query=%3Arelevance%3Agenderfilter%3AWomen&gridColumns=2&segmentIds=22%2C15%2C7%2C18&customerType=New&includeUnratedProducts=false&customertype=New"


def ensure_data_dir():
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)


def get_user_db_path(user_id: str) -> str:
    return os.path.join(DATA_DIR, f"user_{user_id}.json")


def load_user_db(user_id: str) -> Dict:
    db_path = get_user_db_path(user_id)
    if os.path.exists(db_path):
        try:
            with open(db_path, 'r') as f:
                return json.load(f)
        except:
            pass
    return {
        "userId": user_id,
        "pincode": None,
        "monitorUrl": None,
        "lastMenStock": 0,
        "lastWomenStock": 0,
        "lastCheckedTimestamp": None
    }


def save_user_db(user_id: str, data: Dict) -> bool:
    db_path = get_user_db_path(user_id)
    try:
        with open(db_path, 'w') as f:
            json.dump(data, f, indent=2)
        return True
    except:
        return False


def set_user_pincode(user_id: str, pincode: str) -> bool:
    if user_id not in USER_IDS:
        return False
    data = load_user_db(user_id)
    data["pincode"] = pincode
    return save_user_db(user_id, data)


def set_user_monitor_url(user_id: str, url: str) -> bool:
    if user_id not in USER_IDS:
        return False
    data = load_user_db(user_id)
    data["monitorUrl"] = url
    return save_user_db(user_id, data)


def fetch_product_count(url: str) -> int:
    playwright = None
    browser = None
    try:
        playwright = sync_playwright().start()
        
        chromium_path = "/nix/store/qa9cnw4v5xkxyip6mb9kxqfq1z4x2dx1-chromium-138.0.7204.100/bin/chromium"
        
        browser = playwright.chromium.launch(
            executable_path=chromium_path,
            headless=True,
            args=['--no-sandbox', '--disable-setuid-sandbox', '--disable-dev-shm-usage']
        )
        
        context = browser.new_context(
            viewport={'width': 1280, 'height': 800},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            locale='en-IN',
            timezone_id='Asia/Kolkata'
        )
        
        page = context.new_page()
        
        page.goto(url, wait_until='domcontentloaded', timeout=30000)
        time.sleep(3)
        
        try:
            page.wait_for_selector('a[href*="/p/"]', timeout=15000)
        except:
            pass
        
        time.sleep(2)
        
        links = page.locator('a[href*="/p/"]').all()
        
        product_urls = set()
        for link in links:
            try:
                href = link.get_attribute('href')
                if href and '/p/' in href:
                    base_url = href.split('?')[0]
                    product_urls.add(base_url)
            except:
                continue
        
        count = len(product_urls)
        
        page.close()
        context.close()
        browser.close()
        playwright.stop()
        
        return count
        
    except Exception as e:
        print(f"Error: {e}")
        if browser:
            try:
                browser.close()
            except:
                pass
        if playwright:
            try:
                playwright.stop()
            except:
                pass
        return 0


def get_stock_counts() -> Dict[str, int]:
    men = fetch_product_count(SHEIN_MEN_URL)
    women = fetch_product_count(SHEIN_WOMEN_URL)
    return {"men": men, "women": women}


def check_and_update_user(user_id: str) -> Optional[Dict]:
    data = load_user_db(user_id)
    
    counts = get_stock_counts()
    men_count = counts["men"]
    women_count = counts["women"]
    
    old_men = data.get("lastMenStock", 0)
    old_women = data.get("lastWomenStock", 0)
    
    data["lastMenStock"] = men_count
    data["lastWomenStock"] = women_count
    data["lastCheckedTimestamp"] = datetime.now().isoformat()
    save_user_db(user_id, data)
    
    men_changed = men_count != old_men
    women_changed = women_count != old_women
    
    if men_changed or women_changed:
        return {
            "oldMen": old_men,
            "newMen": men_count,
            "oldWomen": old_women,
            "newWomen": women_count,
            "menDiff": men_count - old_men,
            "womenDiff": women_count - old_women
        }
    
    return None


if __name__ == "__main__":
    ensure_data_dir()
    print("Fetching stock counts...")
    counts = get_stock_counts()
    print(f"Men = {counts['men']}")
    print(f"Women = {counts['women']}")
