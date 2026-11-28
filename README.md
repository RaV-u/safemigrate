# SafeMigrate — Sri Lanka Migrant Worker Recruitment Checker

An AI-powered verification assistant built with **Google ADK** and **Gemini** to help Sri Lankan migrant workers check recruitment agencies, job vacancies, fees, and employment contracts before paying or signing.

> **Disclaimer:** SafeMigrate provides informational checks grounded in official SLBFE data and fixed rules—not legal advice. It never declares a job "safe"; it reports **"No red flags found"**, **"Check these points"**, **"High risk, do not pay or sign"**, or **"Could not verify"**. For official verification or complaints, call the **SLBFE 24-hour hotline: 1989**.

---

## Key Features

- **Safety Pre-Router (`detect_emergency_signal`)**: Immediately detects urgent distress (held passport, abuse, unpaid wages abroad) and routes to SLBFE `1989`, Sri Lankan Embassy Labour Sections, and Police/CID.
- **Agency & License Verification (`lookup_agency`, `check_license_validity`)**: Fuzzy-matches agency names (English, Sinhala, Tamil, typos), detects **clone agencies** via phone-number mismatches, checks license expiry/suspension, and flags owner overlap with cancelled agencies.
- **Vacancy, Fee & Scam Checks (`lookup_vacancy`, `check_fee`, `detect_scam_patterns`)**: Matches ads against approved SLBFE job orders, compares demanded fees against published SLBFE limits (with outdated-formula warnings), and flags common scam patterns.
- **Contract Rules & Cross-Checking (`apply_contract_rules`, `cross_check_consistency`)**: Checks salary, working hours, illegal deductions, passport-retention clauses, and bait-and-switch mismatches between ads and contracts.
- **Deterministic Risk Scoring (`calculate_risk_score`, `create_handoff_summary`)**: Computes verdicts from fixed rules in Python (never LLM guesses) and generates privacy-safe handoff summaries.
- **Privacy by Design**: Images are resized/compressed and EXIF-stripped in memory (`preprocess_image`) and never stored on disk; no passport or NIC numbers are persisted.

---

## Tech Stack

- **Agent Framework**: Google ADK (`google-adk`) + Gemini (`google-genai`)
- **Language / Tooling**: Python 3.12+, `uv`, Pydantic, `rapidfuzz`, Pillow, `pytest`
- **Documentation**: See [docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md) for the full architecture and function-by-function reference.

---

## Quick Start

1. **Install dependencies**
   ```zsh
   uv sync
   ```

2. **Configure environment**
   ```zsh
   cp .env.example .env
   # Add your GOOGLE_API_KEY in .env
   ```

3. **Run the Google ADK Web UI**
   ```zsh
   uv run adk web src
   ```

4. **Run tests**
   ```zsh
   uv run pytest -v
   ```
