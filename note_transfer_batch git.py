#!/usr/bin/env python3
"""
Freed → Therapy Notes BATCH Transfer Script
---------------------------------------------
HOW TO USE:
1. Launch Chrome with debugging:
   "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 --user-data-dir="C:\ChromeDebug"

2. Log into Freed and navigate to the unread inbox
   Log into Therapy Notes (any page is fine)

3. Run this script:
   python note_transfer_batch.py

4. Enter the starting patient name when prompted
5. Confirm each patient match before the script fills the note
6. Review and save each note yourself before the script moves on
"""

import time
import sys
import os
import re
import pyperclip
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CHROMEDRIVER_PATH = os.path.join(SCRIPT_DIR, "chromedriver.exe")
WAIT = 10

# ── Driver ────────────────────────────────────────────────
def connect_to_chrome():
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
        print("\n👉 Launch Chrome with:")
        print('   "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe" --remote-debugging-port=9222 --user-data-dir="C:\\ChromeDebug"')
        sys.exit(1)

def find_tab(driver, keyword):
    for handle in driver.window_handles:
        driver.switch_to.window(handle)
        if keyword.lower() in driver.current_url.lower():
            return handle
    return None

def wait_and_find(driver, by, selector, timeout=WAIT):
    return WebDriverWait(driver, timeout).until(
        EC.presence_of_element_located((by, selector)))

def click_element(driver, element):
    driver.execute_script("arguments[0].click();", element)

# ── Freed helpers ─────────────────────────────────────────
def get_all_unread_visits(driver, freed_handle):
    """Return list of unread visits only, using visit-state-ready."""
    driver.switch_to.window(freed_handle)
    time.sleep(1)
    visits = []
    buttons = driver.find_elements(By.CSS_SELECTOR, '[data-testid="visit-item-button"]')
    for btn in buttons:
        # Get state by walking up to the container and finding the state element
        state_val = driver.execute_script("""
            var btn = arguments[0];
            var container = btn.closest('[class]');
            if (!container) return 'unknown';
            var state = container.querySelector('[data-testid^="visit-state-"]');
            return state ? state.getAttribute('data-testid') : 'unknown';
        """, btn)

        # Only include unread (ready) visits
        if state_val != 'visit-state-ready':
            continue

        raw = btn.get_attribute('innerText') or btn.text
        # Name is the first line
        name = raw.split('\n')[0].strip()
        # Remove trailing date like "5/28" or "2/5"
        name = re.sub(r'\s+\d+/\d+$', '', name).strip()

        if name:
            visits.append({'name': name, 'element': btn, 'state': state_val})

    return visits

def find_starting_visit(visits, start_name):
    """Find the index of the starting patient by name (case-insensitive partial match)."""
    start_name_lower = start_name.lower()
    for i, v in enumerate(visits):
        if start_name_lower in v['name'].lower() or v['name'].lower() in start_name_lower:
            return i
    return None

def get_freed_visit_summary(driver):
    try:
        el = wait_and_find(driver, By.CSS_SELECTOR, '[data-testid="aiux-chat-visit-summary-content"]')
        return (el.get_attribute("innerText") or el.text).strip()
    except Exception as e:
        print(f"   ⚠️  Could not get visit summary: {e}")
        return ""

def get_freed_copy_all(driver):
    try:
        btn = wait_and_find(driver, By.CSS_SELECTOR, '[data-testid="canvas-note-copy-all-button"]')
        click_element(driver, btn)
        time.sleep(1)
        return pyperclip.paste().strip()
    except Exception as e:
        print(f"   ⚠️  Could not click Copy All: {e}")
        return ""

def get_freed_patient_instructions(driver):
    try:
        tab = wait_and_find(driver, By.CSS_SELECTOR, '[data-testid="aiux-artifact-tab-patientInstructions"]')
        click_element(driver, tab)
        time.sleep(2)
        btn = wait_and_find(driver, By.CSS_SELECTOR, '[data-testid="patient-instructions-copy-button"]')
        click_element(driver, btn)
        time.sleep(1)
        return pyperclip.paste().strip()
    except Exception as e:
        print(f"   ⚠️  Could not get patient instructions: {e}")
        return ""

# ── Therapy Notes helpers ─────────────────────────────────
def search_patient_in_tn(driver, tn_handle, name):
    """Navigate to Patients tab and search for the patient."""
    driver.switch_to.window(tn_handle)
    time.sleep(0.5)

    # Type directly into the always-available sidebar search bar
    try:
        search = wait_and_find(driver, By.ID, "SidebarSearchInput")
        search.clear()
        search.send_keys(name)
        time.sleep(1.5)

        # Get first patient result from the search dropdown
        # Uses sidebar-search-match-result-patients-1-link which is the actual dropdown result
        result = WebDriverWait(driver, WAIT).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, '[data-testid="sidebar-search-match-result-patients-1-link"]'))
        )
        found_name = result.text.strip()
        return {'element': result, 'name': found_name}
    except Exception as e:
        print(f"   ⚠️  Could not find patient in search results: {e}")
        return None

def open_note_via_schedule(driver, visit_date):
    """Navigate to Schedule tab, find appointment by date, open popup, click Notes, create note."""
    try:
        # Click Schedule tab on patient page
        schedule_tab = WebDriverWait(driver, WAIT).until(
            EC.element_to_be_clickable((By.XPATH, '//a[contains(text(),"Schedule") or contains(@href,"schedule")]'))
        )
        click_element(driver, schedule_tab)
        time.sleep(1.5)

        # Find the appointment matching the visit date (e.g. "5/27")
        # Format date as M/D (no leading zero) to match TN format
        appt_links = driver.find_elements(By.XPATH, f'//a[contains(text(),"Psychiatry") and contains(text(),"{visit_date}")]')
        
        if not appt_links:
            print(f"   ⚠️  No appointment found for date {visit_date}")
            return False

        click_element(driver, appt_links[0])
        time.sleep(1.5)

        # Click Notes tab in the popup
        notes_tab = WebDriverWait(driver, WAIT).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, '[data-testid="calendarentryviewer-notes-tab"]'))
        )
        click_element(driver, notes_tab)
        time.sleep(1)

        # Click Create/Edit note link
        note_link = WebDriverWait(driver, WAIT).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, 'a[href*="/app/notes/edit/"]'))
        )
        click_element(driver, note_link)
        time.sleep(2.5)
        return True

    except Exception as e:
        print(f"   ⚠️  Could not open note via schedule: {e}")
        return False

def fill_note(driver, visit_summary, copy_all_text, patient_instructions):
    """Fill all fields in the Therapy Notes note."""
    
    # 1. Diagnostic Justification — overwrite
    print("   Filling Diagnostic Justification...")
    try:
        el = wait_and_find(driver, By.ID, "DiagnosisNote__DiagnosticJustification")
        diag_text = ("Summary\n\n" + visit_summary + "\n\n" + copy_all_text).strip()
        driver.execute_script("arguments[0].value = arguments[1];", el, diag_text)
        # Trigger input event so the page registers the change
        driver.execute_script("arguments[0].dispatchEvent(new Event('input', {bubbles:true}));", el)
        driver.execute_script("arguments[0].dispatchEvent(new Event('change', {bubbles:true}));", el)
        print("   ✅ Diagnostic Justification filled")
    except Exception as e:
        print(f"   ⚠️  Diagnostic Justification error: {e}")

    # 2. Risk Assessment checkbox
    print("   Checking Risk Assessment...")
    try:
        checkbox = wait_and_find(driver, By.ID, "CheckBoxClientDenies")
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", checkbox)
        time.sleep(0.3)
        if not checkbox.is_selected():
            click_element(driver, checkbox)
        print("   ✅ Risk Assessment checked")
    except Exception as e:
        print(f"   ⚠️  Risk Assessment error: {e}")

    # 3. History → Use for each section
    sections = [
        ("DivCurrentMentalStatus",       "Current Mental Status"),
        ("DivReviewOfSystemsHistory",     "Review of Systems"),
        ("DivSymptomDescriptionHistory",  "Symptom Description"),
        ("DivRelevantContentHistory",     "Objective Content"),
    ]
    for div_id, label in sections:
        print(f"   History → Use: {label}...")
        try:
            section = wait_and_find(driver, By.ID, div_id)
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", section)
            time.sleep(0.5)
            history_btn = section.find_element(By.ID, "HistoryButton")
            click_element(driver, history_btn)
            time.sleep(1)
            use_btn = WebDriverWait(driver, WAIT).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR,
                    "div.FieldHistoryViewer__Dialog input[type='button'][value='Use']"))
            )
            click_element(driver, use_btn)
            time.sleep(0.5)
            print(f"   ✅ {label} done")
        except Exception as e:
            print(f"   ⚠️  {label} error: {e}")

    # 5. Plan — fill last since it's at the bottom of the form
    print("   Filling Plan field...")
    try:
        hidden = wait_and_find(driver, By.ID, "ctl00_BodyContent_ctl00_TextBoxPlan_RichText")
        plan_editor = driver.execute_script("""
            var hidden = arguments[0];
            var el = hidden.parentElement;
            for (var i = 0; i < 6; i++) {
                if (!el) break;
                var editor = el.querySelector('div[contenteditable="true"]');
                if (editor) return editor;
                el = el.parentElement;
            }
            return null;
        """, hidden)
        if plan_editor:
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", plan_editor)
            time.sleep(0.3)
            plan_editor.click()
            ActionChains(driver).key_down(Keys.CONTROL).send_keys('a').key_up(Keys.CONTROL).perform()
            time.sleep(0.2)
            plan_editor.send_keys(Keys.DELETE)
            time.sleep(0.2)
            ActionChains(driver).key_down(Keys.CONTROL).send_keys('b').key_up(Keys.CONTROL).perform()
            time.sleep(0.1)
            plan_editor.send_keys("Medication Management:")
            ActionChains(driver).key_down(Keys.CONTROL).send_keys('b').key_up(Keys.CONTROL).perform()
            time.sleep(0.1)
            plan_editor.send_keys(Keys.RETURN)
            pyperclip.copy(patient_instructions)
            ActionChains(driver).key_down(Keys.CONTROL).send_keys('v').key_up(Keys.CONTROL).perform()
            print("   ✅ Plan field filled")
    except Exception as e:
        print(f"   ⚠️  Plan field error: {e}")

# ── Main ──────────────────────────────────────────────────
def main():
    print("\n" + "="*55)
    print("  Freed → Therapy Notes BATCH Transfer")
    print("="*55)

    print("\n📋 Connecting to Chrome...")
    driver = connect_to_chrome()

    freed_handle = find_tab(driver, "getfreed.ai")
    tn_handle = find_tab(driver, "therapynotes.com")

    if not freed_handle:
        print("❌ Freed tab not found. Open getfreed.ai first.")
        sys.exit(1)
    if not tn_handle:
        print("❌ Therapy Notes tab not found. Open therapynotes.com first.")
        sys.exit(1)

    print("   ✅ Found both tabs!")

    # Get starting name and date from user
    start_name = input("\n👤 Enter the starting patient name: ").strip()
    visit_date = input("📅 Enter the visit date (e.g. 5/27): ").strip()

    # Load all unread visits from Freed inbox
    print("\n🔍 Loading unread visits from Freed inbox...")
    driver.switch_to.window(freed_handle)
    time.sleep(1)
    visits = get_all_unread_visits(driver, freed_handle)
    print(f"   Found {len(visits)} visits in inbox")

    # Find starting index
    start_idx = find_starting_visit(visits, start_name)
    if start_idx is None:
        print(f"❌ Could not find '{start_name}' in the inbox. Check the name and try again.")
        sys.exit(1)

    print(f"   ✅ Starting from: {visits[start_idx]['name']} (#{start_idx+1} of {len(visits)})")

    # ── Process each visit from start_idx onwards ─────────
    for i in range(start_idx, len(visits)):
        visit = visits[i]
        freed_name = visit['name']

        print(f"\n{'='*55}")
        print(f"  Patient {i+1}/{len(visits)}: {freed_name}")
        print(f"{'='*55}")

        # Step 1: Open visit in Freed
        print(f"\n📂 Opening note in Freed...")
        # Re-fetch visit buttons since DOM may have changed
        driver.switch_to.window(freed_handle)
        time.sleep(0.5)
        buttons = driver.find_elements(By.CSS_SELECTOR, '[data-testid="visit-item-button"]')
        target_btn = None
        for btn in buttons:
            raw = btn.get_attribute('innerText') or btn.text
            name_on_btn = re.sub(r'\s+\d+/\d+$', '', raw.split('\n')[0].strip())
            if freed_name.lower() in name_on_btn.lower():
                target_btn = btn
                break
        
        if not target_btn:
            print(f"   ⚠️  Could not find {freed_name} in inbox — skipping")
            continue

        click_element(driver, target_btn)
        time.sleep(2)

        # Step 2: Grab data from Freed
        print("📥 Collecting data from Freed...")
        visit_summary = get_freed_visit_summary(driver)
        print(f"   Visit summary: {len(visit_summary)} chars")
        copy_all_text = get_freed_copy_all(driver)
        print(f"   Copy All text: {len(copy_all_text)} chars")
        patient_instructions = get_freed_patient_instructions(driver)
        print(f"   Patient instructions: {len(patient_instructions)} chars")

        # Step 3: Search for patient in Therapy Notes
        print(f"\n🔍 Searching Therapy Notes for: {freed_name}")
        result = search_patient_in_tn(driver, tn_handle, freed_name)

        manual_mode = False
        if not result:
            print(f"   ❌ Could not find '{freed_name}' in Therapy Notes")
            action = input("   Type 's' to skip, or 'm' to handle manually (navigate to the note yourself): ").strip().lower()
            if action == 's':
                print("   Skipping...")
                continue
            elif action == 'm':
                input("   Navigate to the note in Therapy Notes, then press Enter when ready: ")
                manual_mode = True
        else:
            print(f"   Found: {result['name']}")
            confirm = input(f"   ✅ Is this the right patient? Press Enter to confirm, 's' to skip, 'm' to find manually: ").strip().lower()
            if confirm == 's':
                print("   Skipping...")
                continue
            elif confirm == 'm':
                input("   Navigate to the note in Therapy Notes, then press Enter when ready: ")
                manual_mode = True
            else:
                click_element(driver, result['element'])
                time.sleep(1.5)

        # Step 4: Navigate via Schedule to the note (skip if manual)
        if not manual_mode:
            print(f"📄 Opening note via Schedule tab (date: {visit_date})...")
            success = open_note_via_schedule(driver, visit_date)
            if not success:
                action = input("   Could not open note automatically. Type 'm' to open manually, or 's' to skip: ").strip().lower()
                if action == 's':
                    continue
                else:
                    input("   Navigate to the note in Therapy Notes, then press Enter when ready: ")

        # Step 5: Fill the note
        print("\n📝 Filling note...")
        fill_note(driver, visit_summary, copy_all_text, patient_instructions)

        # Step 6: User reviews and saves
        print(f"\n✅ Done with {freed_name}!")
        next_action = input("   Review and SAVE the note, then press Enter to continue to next patient (or 'q' to quit): ")
        if next_action.lower() == 'q':
            print("\n👋 Stopping. Goodbye!")
            break

        # Go back to Freed inbox for next patient
        driver.switch_to.window(freed_handle)
        driver.back()
        time.sleep(1.5)

    print("\n" + "="*55)
    print("✅ ALL PATIENTS PROCESSED!")
    print("="*55 + "\n")

if __name__ == "__main__":
    main()
