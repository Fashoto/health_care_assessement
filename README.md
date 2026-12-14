# health_care_assessement
This dashboard tracks how well Lagos State is meeting the health needs of adolescents and young people aged 10 to 24.

## Dashboard (proof of concept)

Open `index.html` (cover page) in a browser; the dashboard is `dashboard.html` and the admin console is `admin.html`. All load `data.js` from the same folder.

- **Summary**: status counts, the six domains at a glance, an LGA map with a selectable indicator, and the full indicator table.
- **Scorecard** (admins only): the thematic-area scorecard in the printed Lagos format (S/N · thematic area · indicator · source · value in percent, coloured Green 61–100%, Amber 35–60%, Red below 35%, grey for no information), with computed scores by period and thematic area. Its 28 indicators come from `YAH SCORECARD INDICATORS.xlsx` (third build argument; mapping to dashboard indicators in `SC_MATCH` in the build script); values are the dashboard's current figures, including published ones. A scorecard made in the admin Scorecard builder with **Show on the dashboard** ticked replaces it. Shown only when signed in as an Admin; this hides the page but is not access control, since the figures are also in `data.js`.
- **Domain 1–6**: one page per scorecard domain, with indicator cards (value, status, band thresholds), an LGA map limited to that domain's indicators, and the detail table.

To rebuild `data.js` from the workbook and the LGA boundaries (Lagos State only):

```
python3 scripts/build_data.py "<YAH SCORECARD INDICATORS (1) (1).xlsx>" "<lga_15042026.sqlite>" "<YAH SCORECARD INDICATORS.xlsx>"
```

Needs `openpyxl` and `geopandas`. State values come from sheets `DOM 1`–`DOM 6`, recalculated as numerator ÷ denominator × 100.
**No Data:** indicators the workbook leaves blank, and every LGA-level split except HPV doses, have no real figures. They are recorded as 0 with status "No data", tagged "No Data" on the page, and set by `DUMMY_STATE` and `add_dummy()` in the build script.

## Admin console (`admin.html`)

Linked from the dashboard sidebar ("Admin console"). Built-in admin sign-in: `usertest` / `admintestpp`.

- **Data services**: a searchable connector catalogue (CommCare, KoboToolbox, ODK Central, DHIS2, SurveyCTO, Google Sheets, Google Drive, Databricks, REST/Webhook, Excel/CSV); Google Drive and Databricks need the server-side connector. Add, edit, test and remove connections to DHIS2 (`/api/analytics`), KoboToolbox (`/api/v2/assets/{uid}/data/`), ODK Central (OData `Submissions?$count=true`), REST/JSON APIs, Google Sheets (published CSV) and Excel/CSV uploads.
- **Indicator mapping**: choose a source and query for each indicator's numerator and denominator (or a fixed number), with a per-row **Try** button.
- **Import Excel / CSV**: upload a file using the template (`indicator_id, numerator, denominator`), preview it, then load it.
- **Sync & publish**: pull every mapped indicator, review the values, and publish them. The dashboard then shows published values in place of the build figures.
- **Users** (admins only): create accounts for the team with a role: **Admin** (everything, including users), **Data manager** (the console without users) or **Viewer** (dashboard only). New accounts get a temporary password and must set their own at first sign-in. Admins can edit, reset passwords, disable or remove accounts; the last active admin cannot be removed. **Require sign-in to view the dashboard** makes the dashboard ask for an account. Accounts and sessions live in `auth.js`.
- **Scorecard builder**: compute a colour-coded scorecard (rendering shared with the dashboard in `scorecard.js`) by thematic area and period (for example the Lagos family planning indicators). Start from the family planning layout (5 thematic areas, 26 indicators, 2019–2024), from the AYP indicators in the console, or blank. Enter a value (`98.5`) or a fraction (`12/40`) per cell; each percent is rated against the score matrix (Green 61–100%, Amber 35–60%, Red below 35%, grey for no information; thresholds editable, with a per-indicator "lower is better" option). Counts are shown but not rated. Scores per period and per thematic area average Green = 100, Amber = 50, Red = 0. Export or import CSV, and print to PDF. Saved in the browser.
- **Data API**: the scorecard as JSON, to copy or download. Also an activity log and settings (DHIS2 period, org unit UID, request timeout).

**Signing in on another browser:** accounts are stored per browser, so an account created in Safari does not exist in Chrome. Sign in with the built-in admin and create it again there. Sign-in also works on plain-http addresses (a built-in SHA-256 is used when Web Crypto is unavailable) and when the browser blocks site data (the session then lasts until the tab closes).

**Before real use:** sign-in is checked in the browser against a salted SHA-256 hash, accounts exist only in the browser where they were created, and everything (including source credentials) is stored in that browser's localStorage. Many platforms block direct browser calls (CORS). Production needs server-side authentication, secret storage, and a small backend connector that runs the sync and serves `/api/v1/scorecard`.

## Appearance

The palette button in each page header opens **Theme** (Bright, Warm Paper, Cool Slate, Sepia, High contrast; Dark, Midnight, Ocean, Midnight Solid) and **Text & font** (7 text sizes, 85–150%; Inter, Atkinson Hyperlegible, Lexend, Nunito, Source Sans 3, Noto Sans, Plus Jakarta Sans). Choices are saved in the browser and shared by the dashboard and admin console (`appearance.js`, theme variables in `styles.css`).

## Filters and breakdowns

- **Expand and view details**: every chart section (headlines, scorecard by domain, LGA map, indicator cards, tables) has an expand button that opens it full screen (Esc to close). Each clickable card has a **View details** link, and the sections have a **View details** button that opens the breakdown window.

- **State / LGA filter** (every page header): choosing an LGA switches all pages to that LGA's values (LGA splits are No Data, shown as 0; HPV doses are real). Indicators with no LGA split keep the Lagos value and are tagged "State value". Only Lagos is loaded; other states appear as "not loaded".
- **Breakdown window**: click a headline card or an indicator card. **Summary** shows tiles (by LGA or by domain), **Granular** shows the table, **Explain** describes the measure, **CSV** downloads the granular table, **PDF** prints the window. **AI summary** is shown as "not set up": it needs a server-side AI key.
