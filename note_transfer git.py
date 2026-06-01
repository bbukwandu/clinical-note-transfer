#!/usr/bin/env python3
"""
Freed → Therapy Notes Transfer Script
--------------------------------------
HOW TO USE:
1. Install requirements (one time only):
   pip install selenium pyperclip

2. Find your Chrome profile path:
   - Open Chrome, go to: chrome://version
   - Look for "Profile Path" and copy everything up to (not including) the last folder
   - Example: C:/Users/YourName/AppData/Local/Google/Chrome/User Data

3. Open Freed in Chrome and navigate to the note you want to transfer.
   Open Therapy Notes in another tab and navigate to the patient's most recent note.

5. Run this script:
   python note_transfer.py

6. The script will ask you which tab is Freed and which is Therapy Notes,
   then handle all copy/paste automatically.
"""

import time
import sys
import os
import pyperclip
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains

# Auto-detect chromedriver in the same folder as this script
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CHROMEDRIVER_PATH = os.path.join(SCRIPT_DIR, "chromedriver.exe")

# ─────────────────────────────────────────────
# CONFIGURATION — update this path before running
# To find it: open Chrome → chrome://version → "Profile Path"
# Copy everything UP TO (not including) the last "\" or "/" and the folder name after it
# Example Windows: "C:/Users/YourName/AppData/Local/Google/Chrome/User Data"
# Example Mac:     "/Users/YourName/Library/Application Support/Google/Chrome"
# ─────────────────────────────────────────────

WAIT = 10  # seconds to wait for elements

def connect_to_chrome():
    """Connect to existing Chrome session with your profile (already logged in)."""
    options = Options()
    options.add_argument("--user-data-dir=C:/ChromeDebug")
    options.add_argument("--profile-directory=Default")
    options.add_experimental_option("debuggerAddress", "127.0.0.1:9222")
    
    try:
        service = Service(executable_path=CHROMEDRIVER_PATH)
        driver = webdriver.Chrome(service=service, options=options)
        return driver
    except Exception as e:
        print(f"\n❌ Could not connect to Chrome: {e}")
        print("\n👉 You need to launch Chrome with remote debugging enabled.")
        print("   Close Chrome completely, then run this command in your terminal:")
        print('   Windows: "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe" --remote-debugging-port=9222')
        print('   Mac:     /Applications/Google\\ Chrome.app/Contents/MacOS/Google\\ Chrome --remote-debugging-port=9222')
        print("\n   Then log into both Freed and Therapy Notes, open the notes, and run this script again.")
        sys.exit(1)

def find_tab(driver, keyword):
    """Find a browser tab by URL keyword."""
    for handle in driver.window_handles:
        driver.switch_to.window(handle)
        if keyword.lower() in driver.current_url.lower():
            return handle
    return None

def wait_and_find(driver, by, selector, timeout=WAIT):
    """Wait for element and return it."""
    return WebDriverWait(driver, timeout).until(
        EC.presence_of_element_located((by, selector))
    )

def click_element(driver, element):
    """Click element using JS (more reliable than .click())."""
    driver.execute_script("arguments[0].click();", element)

def get_text_from_element(driver, by, selector):
    """Get inner text from an element."""
    el = wait_and_find(driver, by, selector)
    return el.get_attribute("innerText") or el.text

def set_textarea_value(driver, selector, text):
    """Overwrite a plain textarea field."""
    el = wait_and_find(driver, By.CSS_SELECTOR, selector)
    driver.execute_script("arguments[0].value = '';", el)
    el.click()
    el.send_keys(text)
    print(f"   ✅ Overwrote field: {selector}")

def append_to_prosemirror(driver, label_text, text_to_append):
    """Append text to the Plan ProseMirror rich text editor."""
    # Find the hidden input for Plan, then get the sibling contenteditable div
    hidden = wait_and_find(driver, By.ID, "ctl00_BodyContent_ctl00_TextBoxPlan_RichText")
    plan_editor = driver.execute_script("""
        var hidden = arguments[0];
        // Walk up to the psy-rich-text-editor component and find contenteditable inside it
        var el = hidden.parentElement;
        for (var i = 0; i < 6; i++) {
            if (!el) break;
            var editor = el.querySelector('div[contenteditable="true"]');
            if (editor) return editor;
            el = el.parentElement;
        }
        return null;
    """, hidden)

    if not plan_editor:
        raise Exception("Could not find Plan field editor")

    # Scroll into view, clear the field, type bold header then instructions
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", plan_editor)
    time.sleep(0.3)
    plan_editor.click()

    # Select all and delete existing content
    actions = ActionChains(driver)
    actions.key_down(Keys.CONTROL).send_keys('a').key_up(Keys.CONTROL).perform()
    time.sleep(0.2)
    plan_editor.send_keys(Keys.DELETE)
    time.sleep(0.2)

    # Type "Medication Management:" in bold using Ctrl+B
    actions2 = ActionChains(driver)
    actions2.key_down(Keys.CONTROL).send_keys('b').key_up(Keys.CONTROL).perform()
    time.sleep(0.1)
    plan_editor.send_keys("Medication Management:")
    actions3 = ActionChains(driver)
    actions3.key_down(Keys.CONTROL).send_keys('b').key_up(Keys.CONTROL).perform()
    time.sleep(0.1)

    # New line then paste the instructions
    plan_editor.send_keys(Keys.RETURN)
    plan_editor.send_keys(text_to_append)
    print(f"   ✅ Overwrote Plan field with Medication Management header + instructions")


def click_history_then_use(driver, section_div_id):
    """Click History button for a section, then click Use on the most recent entry."""
    try:
        # Scroll section into view
        section = wait_and_find(driver, By.ID, section_div_id)
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", section)
        time.sleep(0.5)
        
        # Find History button near this section
        history_btn = section.find_element(By.ID, "HistoryButton")
        click_element(driver, history_btn)
        time.sleep(1)
        
        # Click the first "Use" button in the dialog
        use_btn = WebDriverWait(driver, WAIT).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR,
                "div.FieldHistoryViewer__Dialog input[type='button'][value='Use']"))
        )
        click_element(driver, use_btn)
        time.sleep(0.5)
        print(f"   ✅ History → Use: {section_div_id}")
        
    except Exception as e:
        print(f"   ⚠️  Could not complete History→Use for {section_div_id}: {e}")

def get_freed_visit_summary(driver):
    """Get visit summary text from Freed's AI chat panel."""
    try:
        el = wait_and_find(driver, By.CSS_SELECTOR, '[data-testid="aiux-chat-visit-summary-content"]')
        text = el.get_attribute("innerText") or el.text
        return text.strip()
    except Exception as e:
        print(f"   ⚠️  Could not get visit summary: {e}")
        return ""

def get_freed_copy_all(driver):
    """Click 'Copy All' button in Freed and return clipboard text."""
    try:
        btn = wait_and_find(driver, By.CSS_SELECTOR, '[data-testid="canvas-note-copy-all-button"]')
        click_element(driver, btn)
        time.sleep(1)
        text = pyperclip.paste()
        return text.strip()
    except Exception as e:
        print(f"   ⚠️  Could not click Copy All: {e}")
        return ""

def get_freed_patient_instructions(driver):
    """Switch to Patient Instructions tab in Freed, click Copy All, return clipboard text."""
    try:
        # Click the Patient Instructions tab
        tab = wait_and_find(driver, By.CSS_SELECTOR, '[data-testid="aiux-artifact-tab-patientInstructions"]')
        click_element(driver, tab)
        time.sleep(2)  # Wait for tab content to load
        
        # Click the Patient Instructions copy button
        btn = wait_and_find(driver, By.CSS_SELECTOR, '[data-testid="patient-instructions-copy-button"]')
        click_element(driver, btn)
        time.sleep(1)
        
        # Get text from clipboard
        text = pyperclip.paste()
        return text.strip()
    except Exception as e:
        print(f"   ⚠️  Could not get patient instructions: {e}")
        return ""

def check_risk_assessment(driver):
    """Check the Patient denies all areas of risk checkbox."""
    try:
        checkbox = wait_and_find(driver, By.ID, "CheckBoxClientDenies")
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", checkbox)
        time.sleep(0.3)
        # Only click if not already checked
        if not checkbox.is_selected():
            click_element(driver, checkbox)
            time.sleep(0.3)
        print("   ✅ Risk Assessment: Patient denies all areas of risk — checked")
    except Exception as e:
        print(f"   ⚠️  Could not check Risk Assessment checkbox: {e}")

def main():
    print("\n" + "="*55)
    print("  Freed → Therapy Notes Transfer Script")
    print("="*55)
    
    print("\n📋 Connecting to Chrome...")
    driver = connect_to_chrome()
    # ── STEP 1: Find tabs ──────────────────────────────────
    print("\n🔍 Looking for Freed and Therapy Notes tabs...")
    freed_handle = find_tab(driver, "getfreed.ai")
    tn_handle = find_tab(driver, "therapynotes.com")
    
    if not freed_handle:
        print("❌ Could not find Freed tab. Make sure getfreed.ai is open in Chrome.")
        sys.exit(1)
    if not tn_handle:
        print("❌ Could not find Therapy Notes tab. Make sure therapynotes.com is open in Chrome.")
        sys.exit(1)
    
    print("   ✅ Found both tabs!")
    
    # ── STEP 2: Get data from Freed ────────────────────────
    print("\n📥 Switching to Freed...")
    driver.switch_to.window(freed_handle)
    time.sleep(1)
    
    print("   Getting visit summary...")
    visit_summary = get_freed_visit_summary(driver)
    if visit_summary:
        print(f"   ✅ Got visit summary ({len(visit_summary)} chars)")
    else:
        print("   ⚠️  Visit summary empty — make sure the AI chat panel is open in Freed")
    
    print("   Clicking Copy All for Subjective/Plan...")
    copy_all_text = get_freed_copy_all(driver)
    if copy_all_text:
        print(f"   ✅ Got Copy All text ({len(copy_all_text)} chars)")
    else:
        print("   ⚠️  Copy All returned empty")
    
    print("   Getting patient instructions...")
    patient_instructions = get_freed_patient_instructions(driver)
    if patient_instructions:
        print(f"   ✅ Got patient instructions ({len(patient_instructions)} chars)")
        print(f"   Preview: [{patient_instructions[:120]}]")
    else:
        print("   ⚠️  Patient instructions empty — clipboard may not have updated")
        print(f"   Clipboard currently contains: [{pyperclip.paste()[:120]}]")
    
    # ── STEP 3: Preview before pasting ────────────────────
    print("\n" + "─"*55)
    print("📋 PREVIEW — About to paste the following:\n")
    print(f"DIAGNOSTIC JUSTIFICATION (overwrite):")
    print(f"  [{visit_summary[:80]}...]" if len(visit_summary) > 80 else f"  [{visit_summary}]")
    print(f"  + Copy All text appended")
    print(f"\nPLAN (append underneath):")
    print(f"  [{patient_instructions[:80]}...]" if len(patient_instructions) > 80 else f"  [{patient_instructions}]")
    print("─"*55)
    
    confirm = input("\n✅ Looks good? Press Enter to continue, or type 'q' to quit: ")
    if confirm.lower() == 'q':
        print("Cancelled.")
        sys.exit(0)
    
    # ── STEP 4: Paste into Therapy Notes ──────────────────
    print("\n📤 Switching to Therapy Notes...")
    driver.switch_to.window(tn_handle)
    time.sleep(1)
    
    # Diagnostic Justification — overwrite
    print("   Pasting to Diagnostic Justification...")
    diag_text = ("Summary\n\n" + visit_summary + "\n\n" + copy_all_text).strip()
    set_textarea_value(driver, "textarea#DiagnosisNote__DiagnosticJustification", diag_text)
    
    # Plan — overwrite with Medication Management header
    print("   Overwriting Plan field...")
    append_to_prosemirror(driver, "Plan", patient_instructions)
    
    # Risk Assessment checkbox
    print("\n   Checking Risk Assessment...")
    check_risk_assessment(driver)

    # History → Use for each section
    print("\n   Running History → Use for all sections...")
    sections = [
        ("DivCurrentMentalStatus",          "Current Mental Status"),
        ("DivReviewOfSystemsHistory",        "Review of Systems"),
        ("DivSymptomDescriptionHistory",     "Symptom Description"),
        ("DivRelevantContentHistory",        "Objective Content"),
    ]
    
    for div_id, label in sections:
        print(f"   Processing: {label}...")
        click_history_then_use(driver, div_id)
        time.sleep(0.5)
    
    # ── DONE ──────────────────────────────────────────────
    print("\n" + "="*55)
    print("✅ ALL DONE! Please review all fields before saving.")
    print("="*55 + "\n")

if __name__ == "__main__":
    main()
