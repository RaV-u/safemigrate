# SafeMigrate: Sri Lanka Migrant Worker Recruitment Checker — Updated Technical Plan (Google ADK)

> **Working Name:** SafeMigrate  
> **Stack:** Python 3.12+ · Google ADK (`google-adk`) · Gemini (Multimodal) · FastAPI · Supabase (Postgres + pgvector) · `rapidfuzz`  
> **Languages:** Sinhala (`si`), Tamil (`ta`), English (`en`)

---

## 1. What SafeMigrate Does (Simple Overview)

SafeMigrate helps Sri Lankan migrant workers check **three things** before paying money or signing a contract:

1. **The Agency:** Is it licensed by SLBFE, is the license still valid, and do the phone/address details match the official record (catching clone or suspended agencies)?
2. **The Vacancy & Fee:** Is the job order approved, does the ad show scam patterns, and is the fee within the published SLBFE maximum?
3. **The Contract:** Are salary, working hours, deductions, and passport clauses fair and legal?

### Golden Rules
- **Never say "safe."** Always use **"No red flags found"**, **"Check these points"**, **"High risk, do not pay or sign"**, or **"Could not verify"**.
- **Facts come from official data and Python rules, never from AI memory.** The AI model only reads photos/text, routes the conversation, and explains results in plain Sinhala, Tamil, or English.
- **Minimum data:** Process passport/contract photos in memory and discard them. Never store passport numbers, NICs, or full document images.

---

## 2. Updated Tech Stack (Aligned with Google ADK)

| Layer | Choice | Why |
| :--- | :--- | :--- |
| **Python Runtime** | Python 3.12+ (`uv`) | Required for latest `google-adk`, MCP support, and active Google Cloud SDK security updates |
| **Agent Framework** | **Google ADK (`google-adk`)** | Native `LlmAgent`, `FunctionTool`, session state, Pydantic structured outputs, and `adk web` for rapid testing |
| **AI Model** | **Gemini** (via `google-genai` in ADK) | Multimodal vision for Sinhala/Tamil/English/Arabic screenshots & contracts + multilingual generation |
| **API & Gateway** | **FastAPI** | Webhook endpoint for WhatsApp Cloud API and REST/WebSocket endpoints for the mobile-first web chat |
| **Database** | **Supabase (Postgres + pgvector)** | Structured tables for agencies, job orders, fees, rules, and evals; `pgvector` for rule/guidance retrieval only |
| **Fuzzy Matching** | `rapidfuzz` + script normalizer | Handles typos, corporate suffixes, and Sinhala/Tamil ↔ English/Singlish/Tanglish name variants |
| **MVP Channel** | Mobile-first Web Chat (+ WhatsApp ready) | Avoids Meta Business verification delays during the 10-week pilot while sharing the same FastAPI gateway |

---

## 3. Key Improvements Added to the Plan

1. **Google ADK Architecture:**
   - Replace Anthropic SDK references with Google ADK agents and `FunctionTool`s.
   - Use `adk web` during Weeks 2–6 to test conversations and tool calls immediately before building the custom UI.
2. **Fast Safety Escalation Pre-Router ("Help Mode"):**
   - Every incoming message passes through a lightweight distress/emergency check *before* normal intake.
   - If the worker mentions a held passport, abuse, locked room, unpaid wages abroad, or trafficking signs, the agent immediately outputs emergency contacts (SLBFE `1989`, Sri Lankan Embassy/Mission labour section, CID/Police) without asking intake questions.
3. **Cross-Script & Romanized Agency Matching:**
   - Workers often type agency names in Sinhala, Tamil, Singlish, or Tanglish while SLBFE lists them in English.
   - Normalize corporate words (`"Pvt Ltd"`, `"Foreign Employment"`, `"Manpower"`), normalize phone numbers (`011...` / `+9411...`), and store transliterated/phonetic aliases in `agencies`.
4. **Decoupled Data Layer (No Waiting on SLBFE):**
   - Wrap database/SLBFE lookups behind clean repository interfaces (`AgencyRepository`, `JobOrderRepository`, `FeeLimitRepository`).
   - Seed with manually verified Week 1 samples so Weeks 3–6 (checkers, scoring, evals) run without waiting for official SLBFE API/data-sharing approval.
5. **Multi-Page Contracts & Per-Field Confidence:**
   - Support collecting multiple contract photos in one session (e.g., pages 1–4) and compressing/resizing them in memory before sending to Gemini.
   - Every extracted contract field carries a confidence level; blurry or unreadable fields trigger `"Please send a clearer photo"` or `"Could not verify"` rather than guessing.
6. **Focused MVP Destination Scope:**
   - Prioritize the top corridors first for `fee_limits` and `rules`: **UAE, Saudi Arabia, Kuwait, and Qatar** (domestic work, construction, hospitality).

---

## 4. How the Pipeline Works (Step-by-Step)

```text
Worker Message / Photos (Web Chat or WhatsApp)
   │
   ▼
[1] Image Preprocessor (in-memory resize/compress; never saved to disk)
   │
   ▼
[2] Safety Pre-Router (is worker abroad / passport held / in danger?)
   ├─ YES ──▶ Immediate Help Mode (SLBFE 1989, Embassy, CID contacts)
   └─ NO  ──▶ Continue to ADK Coordinator Agent
                 │
                 ├─▶ [3] Multimodal Extractors (Gemini + Pydantic schemas)
                 │      - Extract agency name/phone, ad claims, or contract fields
                 │
                 ├─▶ [4] Deterministic Checkers (Pure Python FunctionTools)
                 │      - Agency, License, Vacancy, Fee, Contract Rules, Scam Patterns
                 │
                 ├─▶ [5] Cross-Checker & Fixed Risk Scorer (Pure Python)
                 │      - Compares ad vs. contract vs. agency; computes score & verdict
                 │
                 └─▶ [6] Report Writer (Gemini)
                        - Plain-language report in Sinhala / Tamil / English
                        - Includes source + date for every finding + official next step
```

---

## 5. Function & Tool Reference (For Your Understanding)

Every capability is split into **AI/LLM tasks** (reading images, understanding intent, translating) and **Deterministic Python code** (lookups, math, rules, scoring).

### A. Safety & Preprocessing Helpers (Pure Python / Lightweight Router)

#### `preprocess_image(image_bytes: bytes) -> bytes`
- **Type:** Deterministic Python
- **Purpose:** Resizes and compresses uploaded WhatsApp/web photos in memory so vision calls are fast and cheap on slow connections. Never writes the image to disk.
- **Inputs:** Raw image bytes from the user.
- **Outputs:** Compressed JPEG bytes (max dimension capped, EXIF stripped for privacy).

#### `detect_emergency_signal(text: str, language: str) -> EmergencyCheckResult`
- **Type:** Fast pre-router (keyword rules + lightweight classifier)
- **Purpose:** Immediately catches urgent danger (held passport, physical abuse, locked inside, unpaid wages abroad, trafficking) *before* normal agency/contract questions.
- **Inputs:** User's message text and detected language (`si`, `ta`, `en`).
- **Outputs:** `is_emergency` (bool), `situation_type` (e.g., `"held_passport"`, `"abroad_distress"`), and triggers immediate Help Mode.

---

### B. Multimodal Extraction Tools (Gemini Vision + Structured Output)

#### `extract_ad_fields(images: list[bytes], caption: str | None) -> AdExtractionResult`
- **Type:** AI Vision (Gemini with Pydantic schema)
- **Purpose:** Reads a Facebook/WhatsApp job ad screenshot and extracts structured claims without guessing missing info.
- **Inputs:** One or more ad screenshot images and optional caption text.
- **Outputs:** `agency_name`, `license_no`, `phone_numbers`, `country`, `job_title`, `advertised_salary`, `currency`, `fee_mentioned`, `raw_text`, and per-field confidence (`high` / `low` / `missing`).

#### `extract_contract_fields(images: list[bytes]) -> ContractExtractionResult`
- **Type:** AI Vision (Gemini with Pydantic schema)
- **Purpose:** Reads 1 or more pages of an employment contract (including bilingual Arabic/English contracts) and pulls out key terms.
- **Inputs:** List of in-memory contract page images.
- **Outputs:** `employer_name`, `country`, `job_title`, `monthly_salary`, `currency`, `working_hours_per_day`, `contract_duration_months`, `housing_provided`, `return_ticket_provided`, `salary_deductions`, `passport_retention_clause` (bool), `unreadable_pages` (list of page numbers needing a clearer photo).

---

### C. Deterministic Checker Tools (ADK `FunctionTool`s — Pure Python + Database)

#### `lookup_agency(name: str | None, phone: str | None, address: str | None) -> AgencyLookupResult`
- **Type:** Deterministic Python + `rapidfuzz` + SQL
- **Purpose:** Searches the official SLBFE agency dataset (licensed, suspended, and cancelled lists) using normalized names, Romanized aliases, and normalized phone numbers. Detects **clone agencies** (name matches a licensed agency, but phone/address does not) and **owner overlap** with previously cancelled agencies.
- **Inputs:** Agency name, phone number, and/or address (at least one).
- **Outputs:** `match_status` (`exact`, `fuzzy`, `clone_suspected`, `not_found`), matched `agency_id`, `official_name`, `official_phones`, `official_address`, `owner_overlap_warning`, `source_url`, `last_updated`.

#### `check_license_validity(agency_id: str) -> LicenseStatusResult`
- **Type:** Deterministic Python + SQL
- **Purpose:** Checks whether a matched agency's SLBFE license is currently active, expired, suspended, or cancelled based on `expires_on` and `agency_events`.
- **Inputs:** `agency_id` from `lookup_agency`.
- **Outputs:** `status` (`active`, `expired`, `suspended`, `cancelled`), `issued_on`, `expires_on`, `days_until_expiry`, `source_url`, `last_updated`.

#### `lookup_vacancy(employer: str | None, country: str, job_title: str, agency_id: str | None) -> VacancyLookupResult`
- **Type:** Deterministic Python + SQL
- **Purpose:** Checks if an advertised job matches an approved SLBFE job order for that country, job category, and agency.
- **Inputs:** Foreign employer name (optional), destination `country`, `job_title`, and `agency_id` (optional).
- **Outputs:** `found` (bool), `matched_job_orders`, `approved_on`, `positions_count`, `source_url`, `last_updated`.

#### `check_fee(country: str, job_category: str, amount_lkr: float) -> FeeCheckResult`
- **Type:** Deterministic Python + SQL
- **Purpose:** Compares the fee demanded by the agent against the published SLBFE maximum fee in LKR, and warns if the published fee schedule is outdated (e.g., based on older SLBFE formulas).
- **Inputs:** Destination `country`, `job_category`, and `amount_lkr` asked from the worker.
- **Outputs:** `status` (`within_limit`, `above_limit`, `could_not_verify`), `max_fee_lkr`, `difference_lkr`, `effective_date`, `outdated_warning` (bool), `source_url`.

#### `apply_contract_rules(fields: ContractExtractionResult, country: str) -> ContractRulesResult`
- **Type:** Deterministic Python + Rules Table
- **Purpose:** Evaluates extracted contract terms against country-specific labour rules (e.g., flags missing salary, excessive working hours, illegal passport-holding clauses, or unexplained salary deductions).
- **Inputs:** Structured `ContractExtractionResult` and destination `country`.
- **Outputs:** List of `Finding` objects (`label`, `severity`, `evidence_text`, `source_url`) and `missing_critical_fields` (which can trigger `"Could not verify"`).

#### `detect_scam_patterns(text: str, ad_fields: AdExtractionResult | None) -> ScamPatternResult`
- **Type:** Deterministic Python (Rule Engine)
- **Purpose:** Scans ad or chat text for known recruitment scam indicators: asking payment before showing a job order, personal bank/mobile wallet payment, WhatsApp/Facebook-only contact with no office, `"no experience, very high salary"`, urgency pressure, no license number, or requesting the passport.
- **Inputs:** Raw text and optional `AdExtractionResult`.
- **Outputs:** List of triggered scam pattern `Finding` objects with plain-English/localized reasons.

---

### D. Cross-Checker, Risk Scorer & Escalation Tools (Pure Python)

#### `cross_check_consistency(agency: AgencyLookupResult | None, ad: AdExtractionResult | None, contract: ContractExtractionResult | None) -> CrossCheckResult`
- **Type:** Deterministic Python
- **Purpose:** Compares the job ad, the contract, and the official agency record against each other to catch bait-and-switch tactics (e.g., ad promises "Hotel Supervisor" for 180,000 LKR, contract says "Cleaner" for 90,000 LKR).
- **Inputs:** Results from agency lookup, ad extraction, and contract extraction.
- **Outputs:** List of mismatch `Finding` objects.

#### `calculate_risk_score(findings: list[Finding], missing_key_data: bool) -> RiskVerdict`
- **Type:** Deterministic Python (Fixed Scoring Table — never LLM)
- **Purpose:** Sums points from all findings to produce an objective, repeatable verdict:
  - `0–19`: **No red flags found**
  - `20–49`: **Check these points**
  - `50+` (or any critical finding like suspended agency / passport retention): **High risk, do not pay or sign**
  - Missing key data: **Could not verify** (overrides score so the system never gives false comfort)
- **Inputs:** Combined `Finding` list and `missing_key_data` flag.
- **Outputs:** `verdict`, `score`, `critical_override` (bool), and ordered `findings` with citations.

#### `find_contact(situation: str, location: str | None) -> ContactResult`
- **Type:** Deterministic Python + `contacts` table
- **Purpose:** Returns the exact official phone numbers, hotlines, and office/embassy details for the worker's next step (e.g., SLBFE `1989`, Sri Lankan Embassy Labour Section in Riyadh/Dubai/Doha/Kuwait, or Sri Lanka Police / CID Anti-Trafficking).
- **Inputs:** `situation` (e.g., `"verify_agency"`, `"report_scam"`, `"passport_held_abroad"`) and optional `location` (country/city).
- **Outputs:** List of verified official contacts (`body`, `purpose`, `phone`, `url`, `language_support`).

#### `create_handoff_summary(case_state: dict) -> HandoffSummary`
- **Type:** Deterministic Python + Template
- **Purpose:** Generates a short, privacy-safe summary of the findings (without passport numbers or worker identity) that the worker can read or show when calling SLBFE `1989` or visiting an NGO/legal aid helper.
- **Inputs:** Current session findings, verdict, and matched agency/country.
- **Outputs:** Concise structured summary in the worker's language + English (for official/embassy reference).

---

## 6. Suggested Next Steps Before Implementation

1. **Use Python 3.12+ with `uv`:** keep `.python-version` pinned to `3.12`, install it with `uv python install 3.12`, and sync the environment with `uv sync`. The package metadata requires Python `>=3.12`.
2. **Create the project skeleton** under `src/carrer_agent/` (or `src/safemigrate/`):
   - `agents/` (ADK coordinator & report writer)
   - `tools/` (deterministic checkers, extractors, risk scorer, contact finder)
   - `repositories/` (swappable data layer with seed JSON/SQLite or Supabase)
   - `models/` (Pydantic schemas for findings, verdicts, and extractions)
3. **Test immediately with `adk web`** using a small seeded SLBFE sample dataset (10 agencies, 10 job orders, fee limits for UAE/Saudi/Kuwait/Qatar).

---

## 7. How to Run & Test Locally

### Prerequisites
- Python `3.12+` and [`uv`](https://docs.astral.sh/uv/)
- A Google Gemini API key (`GOOGLE_API_KEY`)

### 1. Install Dependencies
```zsh
uv sync
```

### 2. Configure Environment Variables
```zsh
cp .env.example .env
```
Open `.env` and set your API key (and optionally change the model):
```env
GOOGLE_API_KEY=your-gemini-api-key-here
SAFEMIGRATE_MODEL=gemini-2.5-flash
```

### 3. Run the Interactive Google ADK Web UI
```zsh
uv run adk web src
```
Then open the local URL printed in the terminal (usually `http://127.0.0.1:8000`) and select **`carrer_agent`** (`safemigrate_checker`).

### 4. Run in Terminal (CLI Mode)
```zsh
uv run adk run src/carrer_agent
```

### 5. Run the Automated Test Suite
```zsh
uv run pytest -v
```

### Example Prompts to Try in `adk web`
- **Licensed agency check:** *"Check Lanka Horizon agency, phone 0112345678."*
- **Clone agency check:** *"Check Lanka Horizon, phone 0779999999."*
- **Fee & scam check:** *"They want 250,000 LKR for a UAE Hospitality job and asked me to pay via eZ Cash today."*
- **Emergency Help Mode:** *"I am in UAE and my sponsor took my passport and is not paying me."*

