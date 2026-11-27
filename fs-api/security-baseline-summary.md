# Security Baseline Summary

**Project:** Employee Support Ticket Management System
- **Backend:** `F:\Seanergy.ai\AI Generalist Training\fs-api`
- **Frontend:** `F:\Seanergy.ai\AI Generalist Training\ticket-frontend`
- **Assessment Date:** 2026-11-27
- **Activity:** Day 12 – FS04 Practical Lab: Batch 5 (SAST Scanning & Dependency Auditing)

---

## 1. Scan Environment and Tool Versions

| Tool | Version | Ecosystem | Scan Scope | Execution Method |
|---|---|---|---|---|
| **Bandit** | `1.9.4` (Python 3.14.6) | Python SAST | First-party source files | `uv run bandit` |
| **Semgrep** | `1.187.0` | Python SAST / Multi-lang | First-party source files | `uvx semgrep` |
| **pip-audit** | `2.10.1` | Python Dependencies (SCA) | Resolved locked packages (`uv.lock`) | `uvx pip-audit` |
| **npm audit** | `11.17.0` (Node.js engine) | Frontend Dependencies (SCA) | Locked packages (`package-lock.json`) | `npm audit` |

### Environment Configuration:
- **Python**: 3.14.6 (pinned in `.python-version`)
- **Backend Dependency Manager**: `uv` 0.12+ (lockfile: `uv.lock`)
- **Frontend Dependency Manager**: `npm` with lockfile version 3 (`package-lock.json`)

---

## 2. Bandit Results

- **Command:**
  ```powershell
  uv run bandit -r routers security src main.py config.py database.py models.py schemas.py utils.py -f txt -o bandit-baseline-report.txt
  ```
- **Report Location:** `F:\Seanergy.ai\AI Generalist Training\fs-api\bandit-baseline-report.txt`
- **Total Files Scanned:** 13 Python source files
- **Total Lines of Code Scanned:** 975 lines
- **Total Lines Skipped (`#nosec`):** 0
- **Total Issues Identified:** 0
  - High Severity: 0
  - Medium Severity: 0
  - Low Severity: 0
- **Summary:** No static security issues or insecure standard library constructs (such as insecure hashes, hardcoded passwords, or debug settings) detected in application source code.

---

## 3. Semgrep Results

- **Command:**
  ```powershell
  uvx semgrep scan --config p/python --config p/security-audit routers security src main.py config.py database.py models.py schemas.py -o semgrep-baseline-report.txt
  ```
- **Report Location:** `F:\Seanergy.ai\AI Generalist Training\fs-api\semgrep-baseline-report.txt`
- **Rules Executed:** 200 security and code quality rules (across `p/python` and `p/security-audit` community rulesets)
- **Targets Scanned:** 12 git-tracked source files
- **Parsed Coverage:** ~100.0%
- **Total Issues Identified:** 0
  - Blocking: 0
  - Non-blocking: 0
- **Summary:** No injection flaws, authentication bypasses, open redirects, or insecure deserialization patterns detected.

---

## 4. Python Dependency Audit Results (pip-audit)

- **Command:**
  ```powershell
  uv export --format requirements-txt --no-emit-project --no-hashes --output-file scratch-requirements.txt
  uvx pip-audit -r scratch-requirements.txt -f columns -o pip-audit-baseline-report.txt
  ```
- **Report Location:** `F:\Seanergy.ai\AI Generalist Training\fs-api\pip-audit-baseline-report.txt`
- **Vulnerability Database:** PyPI / Advisory Database
- **Packages Audited:** 38 resolved packages (including production dependencies and dev packages)
  - Key packages: `fastapi==0.165.0`, `starlette==1.10.0`, `pydantic==2.14.4`, `sqlalchemy==2.1.9`, `alembic==1.20.1`, `pyjwt==2.15.1`, `pwdlib==0.4.2`, `argon2-cffi==25.1.0`, `uvicorn==0.54.0`, `httpx==0.28.1`, `pytest==9.2.0`.
- **Vulnerable Packages:** 0
- **Known Vulnerabilities Found:** 0

---

## 5. Frontend Dependency Audit Results (npm audit)

- **Command:**
  ```powershell
  Set-Location "F:\Seanergy.ai\AI Generalist Training\ticket-frontend"
  npm audit
  ```
- **Report Location:** `F:\Seanergy.ai\AI Generalist Training\fs-api\npm-audit-baseline-report.txt` (and `npm-audit-baseline-report.json`)
- **Total Dependencies Audited:** 193 packages
  - Production dependencies: 4 (`react`, `react-dom`, and core runtime)
  - Development dependencies: 190 (`vite`, `@vitejs/plugin-react`, `eslint`, `typescript`, `@types/*`, etc.)
  - Optional dependencies: 34
- **Vulnerability Breakdown:**
  - Critical: 0
  - High: 0
  - Moderate: 0
  - Low: 0
  - Info: 0
- **Total Vulnerabilities:** 0
- **Direct vs Transitive Issues:** 0 direct, 0 transitive

---

## 6. Findings Classification

| Classification | Count | Details |
|---|---|---|
| **Critical** | 0 | None identified |
| **High** | 0 | None identified |
| **Medium** | 0 | None identified |
| **Low** | 0 | None identified |
| **Informational** | 1 | StarletteDeprecationWarning during test execution |

---

## 7. Findings Requiring Investigation / Manual Review

1. **Starlette Deprecation Warning (`TestClient` vs `httpx2`)**:
   - *Observation*: During automated test runs, Starlette outputs:
     `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.`
   - *Impact*: Non-security deprecation warning in the test environment.
   - *Action for Batch 6*: Review whether upgrading or adding `httpx2` to dev dependencies is warranted, or if keeping pinned `httpx>=0.28.1` is preferred for stability.
2. **CORS Configuration & Environment Secrets Isolation**:
   - *Observation*: While static scanners found no hardcoded production credentials, production secrets management (`JWT_SECRET_KEY`) relies on `config.py` defaults if `.env` is absent.
   - *Action for Batch 6*: Verify hardening recommendations for production secret enforcement and CORS origin whitelisting.

---

## 8. False Positives Analysis

- **None Identified**: Neither Bandit nor Semgrep flagged false positives on the analyzed source code (zero suppressions `#nosec` were required).

---

## 9. Recommended Remediation Priorities (for Batch 6)

1. **Priority 1 (Hardening): Security Headers & CORS Lockdown**:
   - Ensure explicit HTTP response headers (Content-Security-Policy, X-Content-Type-Options, Strict-Transport-Security, X-Frame-Options) are configured via middleware.
2. **Priority 2 (Secrets Hygiene)**:
   - Enforce fail-fast runtime validation ensuring default development JWT secret keys cannot be used in production configurations.
3. **Priority 3 (Dependency Maintenance & CI Integration)**:
   - Integrate automated `bandit` and `pip-audit` / `npm audit` checks into regular developer workflow or pre-commit hooks to ensure regressions are caught continuously.

---

## 10. Limitations & Scans Completed

- **Scans Completed Successfully**:
  - Bandit (First-party Python SAST)
  - Semgrep (Python and multi-language SAST rulesets)
  - pip-audit (Python resolved locked dependency auditing)
  - npm audit (Frontend locked dependency auditing)
- **Tool Execution Adjustments**:
  - `pip-audit` was executed against an exported locked requirements list (`uv export --format requirements-txt --no-emit-project --no-hashes`) to audit the 38 resolved dependencies from `uv.lock`.
  - Tools were executed outside the restricted Windows sandbox where ephemeral tool directory creation or package cache network verification was required.
