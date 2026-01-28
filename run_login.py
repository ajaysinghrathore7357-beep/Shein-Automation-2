#!/usr/bin/env python3
"""
Subprocess script for SHEIN OTP login using Selenium with anti-detection.
Runs in separate process to avoid blocking the bot.
"""
import sys
import os
import json
import time
import config

def get_driver():
    """Create a Selenium WebDriver with anti-detection measures."""
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    
    options = Options()
    options.add_argument('--headless=new')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('--disable-gpu')
    options.add_argument('--window-size=1920,1080')
    options.add_argument('--disable-blink-features=AutomationControlled')
    options.add_experimental_option('excludeSwitches', ['enable-automation'])
    options.add_experimental_option('useAutomationExtension', False)
    options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
    
    browser_dir = os.path.abspath(config.BROWSER_PROFILE_DIR)
    if not os.path.exists(browser_dir):
        os.makedirs(browser_dir)
    options.add_argument(f'--user-data-dir={browser_dir}')
    
    chromium_path = "/nix/store/qa9cnw4v5xkxyip6mb9kxqfq1z4x2dx1-chromium-138.0.7204.100/bin/chromium"
    options.binary_location = chromium_path
    
    service = Service()
    driver = webdriver.Chrome(service=service, options=options)
    
    driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
        'source': '''
            Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
            Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
            Object.defineProperty(navigator, 'languages', {get: () => ['en-US', 'en']});
            window.chrome = {runtime: {}};
        '''
    })
    
    driver.set_page_load_timeout(60)
    return driver


def start_otp_login(phone_number: str) -> dict:
    """Start OTP login using Selenium with anti-detection."""
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.common.keys import Keys
    
    print(f"[LOGIN] Starting Selenium login for: {phone_number}", file=sys.stderr)
    
    driver = None
    try:
        driver = get_driver()
        
        driver.get("https://www.sheinindia.in/")
        time.sleep(3)
        
        driver.get("https://www.sheinindia.in/login")
        time.sleep(5)
        
        print(f"[LOGIN] Page title: {driver.title}", file=sys.stderr)
        print(f"[LOGIN] URL: {driver.current_url}", file=sys.stderr)
        
        if "Access Denied" in driver.title or "Access Denied" in driver.page_source:
            return {"success": False, "error": "SHEIN blocked access. Try again later or use /settoken with cookies."}
        
        phone_input = None
        wait = WebDriverWait(driver, 10)
        
        selectors = [
            (By.CSS_SELECTOR, 'input[type="number"]'),
            (By.CSS_SELECTOR, 'input[type="tel"]'),
            (By.CSS_SELECTOR, 'input[name*="phone"]'),
            (By.CSS_SELECTOR, 'input[name*="mobile"]'),
            (By.CSS_SELECTOR, 'input[placeholder*="phone" i]'),
            (By.CSS_SELECTOR, 'input[placeholder*="mobile" i]'),
            (By.CSS_SELECTOR, 'input[placeholder*="number" i]'),
            (By.XPATH, '//input[@type="text" or @type="tel" or @type="number"]'),
        ]
        
        for by, selector in selectors:
            try:
                elements = driver.find_elements(by, selector)
                if elements:
                    for elem in elements:
                        if elem.is_displayed():
                            phone_input = elem
                            print(f"[LOGIN] Found phone input with: {selector}", file=sys.stderr)
                            break
                if phone_input:
                    break
            except Exception as e:
                print(f"[LOGIN] Selector {selector} failed: {e}", file=sys.stderr)
                continue
        
        if not phone_input:
            inputs = driver.find_elements(By.TAG_NAME, 'input')
            print(f"[LOGIN] Found {len(inputs)} input elements on page", file=sys.stderr)
            for i, inp in enumerate(inputs):
                try:
                    if inp.is_displayed():
                        inp_type = inp.get_attribute('type')
                        inp_placeholder = inp.get_attribute('placeholder')
                        print(f"[LOGIN] Input {i}: type={inp_type}, placeholder={inp_placeholder}", file=sys.stderr)
                except:
                    pass
            return {"success": False, "error": "Could not find phone input field. Page may be blocked."}
        
        phone_input.click()
        time.sleep(0.5)
        phone_input.clear()
        time.sleep(0.3)
        
        for char in phone_number:
            phone_input.send_keys(char)
            time.sleep(0.1)
        
        time.sleep(1)
        
        otp_button = None
        button_selectors = [
            (By.XPATH, "//button[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'otp')]"),
            (By.XPATH, "//button[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'send')]"),
            (By.XPATH, "//button[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'get')]"),
            (By.XPATH, "//button[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'continue')]"),
            (By.CSS_SELECTOR, 'button[type="submit"]'),
            (By.CSS_SELECTOR, 'button.submit'),
        ]
        
        for by, selector in button_selectors:
            try:
                elements = driver.find_elements(by, selector)
                if elements:
                    for elem in elements:
                        if elem.is_displayed() and elem.is_enabled():
                            otp_button = elem
                            print(f"[LOGIN] Found OTP button with: {selector}", file=sys.stderr)
                            break
                if otp_button:
                    break
            except:
                continue
        
        if otp_button:
            otp_button.click()
            time.sleep(3)
            print(f"[LOGIN] OTP button clicked", file=sys.stderr)
        else:
            phone_input.send_keys(Keys.ENTER)
            time.sleep(3)
            print(f"[LOGIN] Pressed Enter to submit", file=sys.stderr)
        
        return {"success": True, "message": "OTP requested. Check your phone."}
        
    except Exception as e:
        print(f"[LOGIN] Error: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc(file=sys.stderr)
        return {"success": False, "error": str(e)}
    finally:
        if driver:
            try:
                driver.quit()
            except:
                pass


def complete_otp_login(phone_number: str, otp_code: str) -> dict:
    """Complete OTP login - enter OTP and get cookies."""
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    
    print(f"[LOGIN] Completing login with OTP for: {phone_number}", file=sys.stderr)
    
    driver = None
    try:
        driver = get_driver()
        
        driver.get("https://www.sheinindia.in/login")
        time.sleep(5)
        
        if "Access Denied" in driver.title:
            return {"success": False, "error": "SHEIN blocked access"}
        
        otp_input = None
        selectors = [
            (By.CSS_SELECTOR, 'input[name*="otp"]'),
            (By.CSS_SELECTOR, 'input[name*="code"]'),
            (By.CSS_SELECTOR, 'input[maxlength="6"]'),
            (By.CSS_SELECTOR, 'input[maxlength="4"]'),
            (By.CSS_SELECTOR, 'input[type="tel"]'),
            (By.CSS_SELECTOR, 'input[type="text"]'),
        ]
        
        for by, selector in selectors:
            try:
                elements = driver.find_elements(by, selector)
                if elements:
                    for elem in elements:
                        if elem.is_displayed():
                            otp_input = elem
                            break
                if otp_input:
                    break
            except:
                continue
        
        if otp_input:
            otp_input.click()
            otp_input.clear()
            time.sleep(0.3)
            
            for char in otp_code:
                otp_input.send_keys(char)
                time.sleep(0.1)
            
            time.sleep(1)
            
            verify_button = None
            button_texts = ['verify', 'submit', 'login', 'continue', 'confirm']
            
            for text in button_texts:
                try:
                    buttons = driver.find_elements(By.XPATH, f"//button[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{text}')]")
                    if buttons:
                        for btn in buttons:
                            if btn.is_displayed() and btn.is_enabled():
                                verify_button = btn
                                break
                    if verify_button:
                        break
                except:
                    continue
            
            if verify_button:
                verify_button.click()
            else:
                otp_input.send_keys(Keys.ENTER)
            
            time.sleep(5)
        
        driver.get("https://www.sheinindia.in/")
        time.sleep(3)
        
        cookies = driver.get_cookies()
        cookies_str = "; ".join([f"{c['name']}={c['value']}" for c in cookies])
        
        print(f"[LOGIN] Got {len(cookies)} cookies", file=sys.stderr)
        return {"success": True, "message": "Login completed", "cookies": cookies_str}
        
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
