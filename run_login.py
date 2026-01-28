#!/usr/bin/env python3
"""
Subprocess script for SHEIN OTP login using Playwright.
Runs in separate process to avoid blocking the bot.
"""
import sys
import os
import json
import time
import config

def start_otp_login(phone_number: str) -> dict:
    """Start OTP login - navigate to login page and request OTP."""
    from playwright.sync_api import sync_playwright
    
    print(f"[LOGIN] Starting Playwright login for: {phone_number}", file=sys.stderr)
    
    browser_dir = config.BROWSER_PROFILE_DIR
    if not os.path.exists(browser_dir):
        os.makedirs(browser_dir)
    
    chromium_path = "/nix/store/qa9cnw4v5xkxyip6mb9kxqfq1z4x2dx1-chromium-138.0.7204.100/bin/chromium"
    
    try:
        playwright = sync_playwright().start()
        context = playwright.chromium.launch_persistent_context(
            user_data_dir=browser_dir,
            executable_path=chromium_path,
            headless=True,
            viewport={'width': 1280, 'height': 800},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            args=['--no-sandbox', '--disable-setuid-sandbox', '--disable-dev-shm-usage']
        )
        page = context.new_page()
        
        page.goto("https://www.sheinindia.in/login", wait_until='domcontentloaded', timeout=30000)
        time.sleep(2)
        
        phone_input = page.locator('input[type="tel"], input[name*="phone"], input[name*="mobile"]').first
        if phone_input.count() == 0:
            phone_input = page.locator('input[type="text"]').first
        
        if phone_input.count() == 0:
            context.close()
            playwright.stop()
            return {"success": False, "error": "Could not find phone input"}
        
        phone_input.click()
        phone_input.fill("")
        time.sleep(0.5)
        phone_input.fill(phone_number)
        time.sleep(1)
        
        otp_button = page.locator('button:has-text("OTP"), button:has-text("Send"), button:has-text("Get"), button:has-text("Continue")').first
        if otp_button.count() == 0:
            otp_button = page.locator('button[type="submit"]').first
        
        if otp_button.count() > 0:
            otp_button.click()
            time.sleep(3)
        
        context.close()
        playwright.stop()
        
        print(f"[LOGIN] OTP requested for {phone_number}", file=sys.stderr)
        return {"success": True, "message": "OTP sent"}
        
    except Exception as e:
        print(f"[LOGIN] Error: {e}", file=sys.stderr)
        return {"success": False, "error": str(e)}


def complete_otp_login(phone_number: str, otp_code: str) -> dict:
    """Complete OTP login - enter OTP and verify login."""
    from playwright.sync_api import sync_playwright
    
    print(f"[LOGIN] Completing login with OTP for: {phone_number}", file=sys.stderr)
    
    browser_dir = config.BROWSER_PROFILE_DIR
    chromium_path = "/nix/store/qa9cnw4v5xkxyip6mb9kxqfq1z4x2dx1-chromium-138.0.7204.100/bin/chromium"
    
    try:
        playwright = sync_playwright().start()
        context = playwright.chromium.launch_persistent_context(
            user_data_dir=browser_dir,
            executable_path=chromium_path,
            headless=True,
            viewport={'width': 1280, 'height': 800},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            args=['--no-sandbox', '--disable-setuid-sandbox', '--disable-dev-shm-usage']
        )
        page = context.new_page()
        
        page.goto("https://www.sheinindia.in/login", wait_until='domcontentloaded', timeout=30000)
        time.sleep(2)
        
        otp_input = page.locator('input[type="tel"], input[name*="otp"], input[name*="code"], input[maxlength="6"], input[maxlength="4"]').first
        if otp_input.count() == 0:
            otp_input = page.locator('input:visible').first
        
        if otp_input.count() > 0:
            otp_input.click()
            otp_input.fill("")
            time.sleep(0.3)
            otp_input.fill(otp_code)
            time.sleep(1)
            
            verify_button = page.locator('button:has-text("Verify"), button:has-text("Submit"), button:has-text("Login"), button:has-text("Continue")').first
            if verify_button.count() == 0:
                verify_button = page.locator('button[type="submit"]').first
            
            if verify_button.count() > 0:
                verify_button.click()
                time.sleep(3)
        
        page.goto("https://www.sheinindia.in/", wait_until='domcontentloaded', timeout=30000)
        time.sleep(2)
        
        cookies = context.cookies()
        cookies_str = "; ".join([f"{c['name']}={c['value']}" for c in cookies])
        
        context.close()
        playwright.stop()
        
        print(f"[LOGIN] Login completed, got {len(cookies)} cookies", file=sys.stderr)
        return {"success": True, "message": "Login successful", "cookies": cookies_str}
        
    except Exception as e:
        print(f"[LOGIN] Error: {e}", file=sys.stderr)
        return {"success": False, "error": str(e)}


def main():
    if len(sys.argv) < 3:
        print(json.dumps({"error": "Usage: run_login.py <action> <phone> [otp]"}))
        sys.exit(1)
    
    action = sys.argv[1]
    phone = sys.argv[2]
    
    if action == "start":
        result = start_otp_login(phone)
    elif action == "complete":
        if len(sys.argv) < 4:
            print(json.dumps({"error": "OTP code required"}))
            sys.exit(1)
        otp = sys.argv[3]
        result = complete_otp_login(phone, otp)
    else:
        result = {"error": f"Unknown action: {action}"}
    
    print(json.dumps(result))


if __name__ == "__main__":
    main()
