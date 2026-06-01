# Clinical Note Transfer Tool (Freed AI → TherapyNotes)

A browser automation tool that transfers clinical note data from Freed AI
(medical scribe) into TherapyNotes EHR using Selenium WebDriver. Built for
a private therapy practice to eliminate manual copy-paste workflows between
clinical systems.

## What it does

Connects to an existing Chrome session, reads structured note data from
Freed AI, and automatically populates the corresponding fields in
TherapyNotes — leaving the final review and save action to the clinician.

## Two Versions

**Single-Patient (`note_transfer git.py`)**
Processes one patient note at a time. The clinician opens both Freed and
TherapyNotes in Chrome, runs the script, and it handles all data extraction
and field population automatically.
Freed Note -> Extract Data -> Open TherapyNotes -> Populate Fields -> Clinician Reviews -> Save

**Batch Processing (`note_transfer_batch git.py`)**
Extends the workflow to multiple patients in sequence. Reads unread visits
from the Freed inbox, matches patients in TherapyNotes, and processes notes
one by one with clinician confirmation before each transfer.
Freed Inbox -> Patient Matching -> Open Note -> Transfer Data -> Clinician Reviews -> Next Patient

## Fields Automated

- Diagnostic Justification
- Plan
- Risk Assessment
- Historical note sections
- Patient instructions (visit summary)

## How to Use

**Requirements:**
```bash
pip install selenium pyperclip
```

**Setup:**
1. Download ChromeDriver matching your Chrome version from
   https://chromedriver.chromium.org and place it in the same folder as
   the script
2. Open Chrome and navigate to `chrome://version` to find your profile path
3. Open Freed AI in one Chrome tab and TherapyNotes in another
4. Navigate to the note you want to transfer in Freed
5. Navigate to the patient's note in TherapyNotes

**Run:**
```bash
python "note_transfer git.py"
```

The script will identify which tab is Freed and which is TherapyNotes,
then handle all extraction and population automatically.

## Project Structure

| File | Description |
|---|---|
| `note_transfer git.py` | Single-patient transfer script |
| `note_transfer_batch git.py` | Batch processing for multiple patients |

## Technical Concepts

- Browser automation with Selenium WebDriver
- Multi-tab Chrome session control
- DOM element targeting and manipulation
- Clipboard integration with pyperclip
- Data extraction and transformation from live web UIs
- Human-in-the-loop automation design
- Error handling for dynamic web content
- Healthcare EHR integration

## Roadmap

- [ ] Web application interface for non-technical users
- [ ] Dashboard for tracking transfer history
- [ ] Support for additional EHR systems
- [ ] Automated patient matching improvements

## Notes

This tool was built for and is actively used in a private therapy practice.
It is designed to reduce administrative burden on clinicians by automating
repetitive data entry between two clinical systems while keeping the
clinician in control of the final review and submission.

ChromeDriver is not included in this repository. Download the version
matching your Chrome installation from https://chromedriver.chromium.org.