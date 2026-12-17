# health_care_assessement
This dashboard tracks how well Lagos State is meeting the health needs of adolescents and young people aged 10 to 24.

## Dashboard (proof of concept)

Open `index.html` (cover page) in a browser; the dashboard is `dashboard.html` and the admin console is `admin.html`. All load `data.js` from the same folder.

- **Summary**: status counts, the six domains at a glance, an LGA map with a selectable indicator, and the full indicator table.
- **Compare workbooks** (Admins and Data managers): indicator values side by side across the built-in workbook and every workbook kept for comparison in the admin console, with numerator / denominator, status colour, change in percentage points (green better, red worse), a status count per workbook and a CSV download. Workbooks are saved in the browser, so the page shows those imported in the same browser.
- **Reference sheet**: an introduction, every indicator by domain with its description, numerator, denominator and source (built from `data.js`), key definitions, synonyms and abbreviations. **Download PDF** opens the print dialog; choose “Save as PDF”. The text lives in `reference.js`.
- **Scorecard** (Manage section, every signed-in role): the YAH scorecard indicators in the printed Lagos format (S/N · domain · indicator · source · numerator · denominator · value in percent, coloured Green 61–100%, Amber 35–60%, Red below 35%, grey for no information), with computed scores by period and domain. It lists all 33 indicators in the 6 domains of the standard workbook `YAH_updated_workbook_v3.xlsx`; values are the dashboard's current figures, including published ones. A scorecard made in the admin Scorecard builder with **Show on the dashboard** ticked replaces it. Every signed-in user, Viewers included, can view it and save it with **Download PDF**; the **Edit in Scorecard builder** link shows only for Admins and Data managers.
- **Domain 1–6**: one page per scorecard domain, with indicator cards (value, status, band thresholds), an LGA map limited to that domain's indicators, and the detail table.

To rebuild `data.js` from the workbook and the LGA boundaries (Lagos State only):

```
python3 scripts/build_data.py "<YAH_updated_workbook_v3.xlsx>" "<lga_15042026.sqlite>" "<YAH SCORECARD INDICATORS (1) (1).xlsx>"
```

Needs `openpyxl` and `geopandas`. State values come from the combined 6-domain workbook (one sheet: S/N, DOMAIN, INDICATOR, numerator and denominator figures, bands, Data Source, Comment), recalculated as numerator ÷ denominator × 100 (the workbook's % PERF column is not used). Domain names are taken from the workbook. The third file supplies only the HPV doses by LGA (sheet `DOM 1`).
**No Data:** indicators the workbook leaves blank, and every LGA-level split except HPV doses, have no real figures. They are recorded as 0 with status "No data", tagged "No Data" on the page, and set by `DUMMY_STATE` and `add_dummy()` in the build script.

## Admin console (`admin.html`)

Linked from the dashboard sidebar ("Admin console"). Built-in admin sign-in: `usertest` / `admintestpp`.

- **Data & import** (one page, three tabs; `#sources`, `#mapping` and `#import` open them):
  - **Data services**: a searchable connector catalogue (CommCare, KoboToolbox, ODK Central, DHIS2, SurveyCTO, Google Sheets, Google Drive, Databricks, REST/Webhook, Excel/CSV); Google Drive and Databricks need the server-side connector. Add, edit, test and remove connections to DHIS2 (`/api/analytics`), KoboToolbox (`/api/v2/assets/{uid}/data/`), ODK Central (OData `Submissions?$count=true`), REST/JSON APIs, Google Sheets (published CSV) and Excel/CSV uploads.
  - **Indicator mapping**: choose a source and query for each indicator's numerator and denominator (or a fixed number), with a per-row **Try** button.
  - **Import Excel / CSV**: upload the template (`indicator_id, numerator, denominator`) or a YAH indicator workbook (INDICATOR, NUMERATOR, FIGURE, DENOMINATOR, FIGURE; rows matched by indicator name, every sheet read). The preview has two buttons: **Load and publish to dashboard** maps the file's indicators with figures to it and publishes them at once (rows without a figure keep their current value), and **Keep for comparison only** leaves the dashboard unchanged. Either way the workbook can be kept for comparison (ticked by default; its period must include the year, and workbooks are compared in year order). After publishing, the message says how many dashboard values actually changed, and warns when none did. Rows are matched by indicator name; position is used only when no row matches by name and the sheet has one row per indicator. A sheet that cannot be read is skipped and listed.
  - **Sync & publish** button: pulls every mapped indicator and publishes every value that comes back, in one click.
  - **Sync results** tab: sync only, review the values and publish selected ones, or unpublish all. The dashboard then shows published values in place of the build figures.
- **Users** (admins only): create accounts for the team with a role: **Admin** (everything, including users), **Data manager** (the console without users) or **Viewer** (dashboard only). New accounts get a temporary password and must set their own at first sign-in. Admins can edit, reset passwords, disable or remove accounts; the last active admin cannot be removed. **Accounts on every browser:** accounts are created in one browser; to make them work everywhere, an admin clicks **Download accounts.js** under Users and the file replaces `accounts.js` in the repository. Every page loads it and merges it with the browser's own list (newer change wins per account; accounts left out of a newer file are removed). The file holds usernames, roles and salted SHA-256 hashes, and the repository is public, so use strong passwords. The dashboard is not public: everyone must sign in (any role can view it), and the cover page shows the headline figures only to signed-in users. Accounts and sessions live in `auth.js`.
- **Scorecard builder**: scorecards on the YAH scorecard indicators only (the 33 indicators and 6 domains from the standard workbook, YAH_updated_workbook_v3.xlsx, are fixed). Start from the dashboard's current values, add earlier periods, enter each period's numerator and denominator (the percentage is calculated from them) and edit sources; each percent is rated against the score matrix (thresholds editable), with scores per period and per domain (Green = 100, Amber = 50, Red = 0). Export or import CSV with numerator, denominator and percent columns per period (rows matched by S/N), print to PDF, and choose which scorecard the dashboard shows. Saved in the browser; scorecards saved on an earlier indicator list are hidden and can be removed. Rendering is shared with the dashboard in `scorecard.js`.
- **Data API**: the scorecard as JSON, to copy or download. Also an activity log and settings (DHIS2 period, org unit UID, request timeout).

**Signing in on another browser:** accounts are stored per browser, so an account created in Safari does not exist in Chrome. Sign in with the built-in admin and create it again there. Sign-in also works on plain-http addresses (a built-in SHA-256 is used when Web Crypto is unavailable) and when the browser blocks site data (the session then lasts until the tab closes).

**Before real use:** sign-in is checked in the browser against a salted SHA-256 hash, accounts exist only in the browser where they were created, and everything (including source credentials) is stored in that browser's localStorage. Many platforms block direct browser calls (CORS). Production needs server-side authentication, secret storage, and a small backend connector that runs the sync and serves `/api/v1/scorecard`.

**Browser caching:** the pages load `styles.css`, `appearance.js`, `auth.js`, `scorecard.js` and `data.js` with a version (`?v=…`) so browsers never mix an old file with a new page. Change the version in `index.html`, `dashboard.html` and `admin.html` whenever one of those files changes (for example after rebuilding `data.js`).

## Appearance

The palette button in each page header opens **Theme** (Bright, Warm Paper, Cool Slate, Sepia, High contrast; Dark, Midnight, Ocean, Midnight Solid) and **Text & font** (7 text sizes, 85–150%; Inter, Atkinson Hyperlegible, Lexend, Nunito, Source Sans 3, Noto Sans, Plus Jakarta Sans). Choices are saved in the browser and shared by the dashboard and admin console (`appearance.js`, theme variables in `styles.css`).

## Filters and breakdowns

- **Expand and view details**: every chart section (headlines, scorecard by domain, LGA map, indicator cards, tables) has an expand button that opens it full screen (Esc to close). Each clickable card has a **View details** link, and the sections have a **View details** button that opens the breakdown window.

- **State / LGA filter** (every page header): choosing an LGA switches all pages to that LGA's values (LGA splits are No Data, shown as 0; HPV doses are real). Indicators with no LGA split keep the Lagos value and are tagged "State value". Only Lagos is loaded; other states appear as "not loaded".
- **Breakdown window**: click a headline card or an indicator card. **Summary** shows tiles (by LGA or by domain), **Granular** shows the table, **Explain** describes the measure, **CSV** downloads the granular table, **PDF** prints the window. **AI summary** is shown as "not set up": it needs a server-side AI key.
