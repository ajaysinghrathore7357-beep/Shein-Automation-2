#!/usr/bin/env python3
"""
Subprocess script for SHEIN OTP login using Selenium.
Runs in separate process to avoid blocking the bot.
"""
import sys
import os
import json
import time
import config

def get_driver():
    """Create and return a Selenium WebDriver instance."""
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    
    options = Options()
    options.add_argument('--headless=new')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('--disable-gpu')
    options.add_argument('--window-size=1280,800')
    options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
    
    browser_dir = config.BROWSER_PROFILE_DIR
    if not os.path.exists(browser_dir):
        os.makedirs(browser_dir)
    options.add_argument(f'--user-data-dir={os.path.abspath(browser_dir)}')
    
    chromium_path = "/nix/store/qa9cnw4v5xkxyip6mb9kxqfq1z4x2dx1-chromium-138.0.7204.100/bin/chromium"
    options.binary_location = chromium_path
    
    service = Service()
    driver = webdriver.Chrome(service=service, options=options)
    driver.set_page_load_timeout(60)
    
    return driver


def start_otp_login(phone_number: str) -> dict:
    """Start OTP login - navigate to login page and request OTP."""
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    
    print(f"[LOGIN] Starting Selenium login for: {phone_number}", file=sys.stderr)
    
    driver = None
    try:
        driver = get_driver()
        driver.get("https://www.sheinindia.in/login")
        time.sleep(3)
        
        phone_input = None
        selectors = [
            'input[type="tel"]',
            'input[name*="phone"]',
            'input[name*="mobile"]',
            'input[placeholder*="phone"]',
            'input[placeholder*="mobile"]',
            'input[type="text"]'
        ]
        
        for selector in selectors:
            try:
                elements = driver.find_elements(By.CSS_SELECTOR, selector)
                if elements:
                    phone_input = elements[0]
                    break
            except:
                continue
        
        if not phone_input:
            return {"success": False, "error": "Could not find phone input field"}
        
        phone_input.click()
        phone_input.clear()
        time.sleep(0.5)
        phone_input.send_keys(phone_number)
        time.sleep(1)
        
        otp_button = None
        button_texts = ['OTP', 'Send', 'Get', 'Continue', 'Submit']
        
        for text in button_texts:
            try:
                buttons = driver.find_elements(By.XPATH, f"//button[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{text.lower()}')]")
                if buttons:
                    otp_button = buttons[0]
                    break
            except:
                continue
        
        if not otp_button:
            try:
                otp_button = driver.find_element(By.CSS_SELECTOR, 'button[type="submit"]')
            except:
                pass
        
        if otp_button:
            otp_button.click()
            time.sleep(3)
        
        print(f"[LOGIN] OTP requested for {phone_number}", file=sys.stderr)
        return {"success": True, "message": "OTP sent"}
        
    except Exception as e:
        print(f"[LOGIN] Error: {e}", file=sys.stderr)
        return {"success": False, "error": str(e)}
    finally:
        if driver:
            try:
                driver.quit()
            except:
                pass


def complete_otp_login(phone_number: str, otp_code: str) -> dict:
    """Complete OTP login - enter OTP and verify login."""
    from selenium.webdriver.common.by import By
    
    print(f"[LOGIN] Completing login with OTP for: {phone_number}", file=sys.stderr)
    
    driver = None
    try:
        driver = get_driver()
        driver.get("https://www.sheinindia.in/login")
        time.sleep(3)
        
        otp_input = None
        selectors = [
            'input[name*="otp"]',
            'input[name*="code"]',
            'input[maxlength="6"]',
            'input[maxlength="4"]',
            'input[type="tel"]',
            'input[type="text"]'
        ]
        
        for selector in selectors:
            try:
                elements = driver.find_elements(By.CSS_SELECTOR, selector)
                if elements:
                    otp_input = elements[0]
                    break
            except:
                continue
        
        if otp_input:
            otp_input.click()
            otp_input.clear()
            time.sleep(0.3)
            otp_input.send_keys(otp_code)
            time.sleep(1)
            
            verify_button = None
            button_texts = ['Verify', 'Submit', 'Login', 'Continue', 'Confirm']
            
            for text in button_texts:
                try:
                    buttons = driver.find_elements(By.XPATH, f"//button[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{text.lower()}')]")
                    if buttons:
                        verify_button = buttons[0]
                        break
                except:
                    continue
            
            if not verify_button:
                try:
                    verify_button = driver.find_element(By.CSS_SELECTOR, 'button[type="submit"]')
                except:
                    pass
            
            if verify_button:
                verify_button.click()
                time.sleep(3)
        
        driver.get("https://www.sheinindia.in/")
        time.sleep(2)
        
        cookies = driver.get_cookies()
        cookies_str = "; ".join([f"{c['name']}={c['value']}" for c in cookies])
        
        print(f"[LOGIN] Login completed, got {len(cookies)} cookies", file=sys.stderr)
        return {"success": True, "message": "Login successful", "cookies": cookies_str}
        
    except Exception as e:
        print(f"[LOGIN] Error: {e}", file=sys.stderr)
        return {"success": False, "error": str(e)}
    finally:
        if driver:
            try:
                driver.quit()
            except:
                pass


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
