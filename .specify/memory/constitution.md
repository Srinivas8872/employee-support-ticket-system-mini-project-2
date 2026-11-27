<!--
# Sync Impact Report
- Version change: 1.0.0 → 1.0.1 (PATCH: Clarifications and calibrations)
- List of modified principles:
  - II. Strict Type Safety & Static Verification (clarified Python type annotation scope to route signatures, public functions, and important application logic; updated SQLAlchemy reference to 2.x)
  - III. Test-Driven Verification & Isolation Gates (calibrated frontend ESLint gate to require zero errors and no newly introduced warnings)
  - IV. RFC 7807 Error Handling & Comprehensive Accessibility (scoped RFC 7807 consistency to new and modified endpoints while preserving backward compatibility unless explicitly migrated; calibrated Lighthouse 100 score as a target rather than a release blocker)
- Sections modified:
  - Technology Stack & Security Standards (updated SQLAlchemy 2.0 to SQLAlchemy 2.x)
  - Development Workflow & Quality Gates (updated frontend ESLint gate to zero errors and no newly introduced warnings)
- Removed sections:
  - None
- Follow-up TODOs:
  - None
-->

# Employee Support Ticket System Constitution

## Core Principles

### I. Contract-First & Architectural Separation
The backend API (`fs-api`) and frontend client (`ticket-frontend`) MUST maintain strict architectural isolation. All communication MUST conform to explicitly declared OpenAPI specifications and REST conventions:
- The backend MUST expose stable REST endpoints returning normalized payloads and standard HTTP status codes.
- The frontend MUST NOT modify backend code, invent undocumented endpoints, or simulate unsupported schema fields.
- API interactions MUST be encapsulated within dedicated service modules rather than invoked directly inside presentation components.
*Rationale*: Decoupling presentation from persistence guarantees independent deployability, prevents contract drift, and preserves service boundary integrity across distributed teams.

### II. Strict Type Safety & Static Verification
Every subsystem MUST enforce end-to-end type safety with zero tolerance for untyped or loosely typed exceptions:
- Frontend code MUST use TypeScript strict mode; the use of `any` is strictly FORBIDDEN. All API entities, props, state, and form models MUST be backed by formal interfaces or type unions.
- Backend code MUST use Python 3.14+ type annotations for route signatures, public functions, and important application logic without imposing unnecessary restrictions on every internal variable.
- Data transfer objects MUST use Pydantic v2 validation models, and persistent models MUST adhere to SQLAlchemy 2.x declarative mappings.
*Rationale*: Strict static verification eliminates an entire class of runtime regressions, guarantees contract compliance during refactoring, and serves as self-documenting code.

### III. Test-Driven Verification & Isolation Gates
Testing is a mandatory prerequisite for software change; code without corresponding automated verification MUST NOT be integrated:
- Backend verification MUST execute automated integration suites against isolated test databases. Tests MUST NEVER execute against or mutate operational production data (`tasks.db`).
- Database migrations MUST be managed via versioned Alembic revisions and verified via forward and rollback migration runs.
- Frontend changes MUST pass static type checking (`tsc --noEmit`), ESLint validation with zero errors and no newly introduced warnings, and production build checks (`vite build`).
- End-to-end integration flows (such as user registration, ticket lifecycle transitions, and threaded commenting) MUST be verified against live endpoints.
*Rationale*: Strict database isolation and mandatory automated validation prevent catastrophic data corruption, ensure regression detection, and maintain deployable quality at every commit.

### IV. RFC 7807 Error Handling & Comprehensive Accessibility
User and machine interactions MUST provide unambiguous, structured feedback under all conditions:
- All new and modified endpoints emitted by the backend MUST provide consistent RFC 7807 Problem Details responses (`{ type, title, status, detail }`), while preserving existing API response compatibility unless an explicit migration is approved.
- The frontend client MUST intercept RFC 7807 payloads, gracefully handle edge responses (such as empty 204 bodies), and present actionable messages across all error surfaces.
- User interfaces MUST satisfy accessibility standards, maintaining a 100/100 Lighthouse accessibility score as a target rather than a mandatory release blocker, by utilizing semantic HTML, fully labelled interactive controls, visible keyboard focus indicators, and WCAG AA contrast compliance.
*Rationale*: Predictable error representations enable resilient client recovery, while targeted accessibility guidelines ensure that software remains barrier-free without halting delivery for non-blocking variations.

### V. Simplicity, Native Standards & Dependency Discipline
Both services MUST adhere to minimal dependency overhead and leverage standard platform capabilities:
- Third-party packages MUST NOT be added when standard library utilities or native browser APIs (such as the Fetch API and CSS variables) suffice.
- Dependencies MUST be explicitly locked using deterministic package managers (`uv.lock` for Python, `package-lock.json` for Node.js).
- Components and utility functions MUST adhere to the Single Responsibility Principle, and code complexity MUST be justified prior to adoption.
*Rationale*: Minimizing external dependencies reduces supply-chain attack surfaces, decreases bundle footprints, and prevents premature technical debt.

## Technology Stack & Security Standards
All engineering efforts MUST strictly adhere to the approved technology baseline and security policies:
- **Backend Stack**: Python >= 3.14 managed via `uv`, FastAPI, Uvicorn, SQLAlchemy 2.x ORM, SQLite 3 with enforced foreign keys (`PRAGMA foreign_keys = ON`), Alembic for migrations, and Pydantic v2.
- **Frontend Stack**: React 19+ functional components, TypeScript, Vite build tool, ESLint 10, and modern responsive CSS without bloated UI frameworks.
- **Security Compliance**:
  - All database interactions MUST prevent SQL injection via parameterized SQLAlchemy queries.
  - Role-based access controls (`employee`, `support_staff`) MUST be enforced on all privileged endpoints.
  - Secret keys and environment configurations MUST NOT be hardcoded in version control and MUST be injected via environment variables.
  - Codebases MUST pass static security analyses (Bandit for Python, Semgrep for code patterns, and npm/pip vulnerability audits) prior to release.

## Development Workflow & Quality Gates
Changes to the codebase MUST pass sequential quality gates before acceptance into the repository:
1. **Branching & Scoping**: Work MUST be localized to discrete features or fixes. Agents and contributors MUST NOT alter unrelated files or refactor outside task scope.
2. **Local Static Analysis**:
   - Backend: Code must conform to modular layout rules (routes in `main.py` / routers, config in `config.py`, helpers in `utils.py`).
   - Frontend: `npm run lint` MUST exit with 0 errors and no newly introduced warnings; `npm run build` MUST compile cleanly.
3. **Automated Testing**:
   - Backend: `uv run pytest` MUST pass against isolated test fixtures.
   - Frontend: Live API integration tests (`test_live_api.mjs`) MUST pass all assertions.
4. **Security & Migration Auditing**: Any schema modification MUST include a corresponding Alembic migration script and schema definition in Pydantic.

## Governance
This constitution serves as the foundational technical standard for the Employee Support Ticket System. All design specifications, implementation plans, and automated agent workflows MUST conform to the principles and constraints articulated herein:
- **Precedence**: The provisions in this document supersede all conflicting ad-hoc guidelines, conventions, or temporary configurations.
- **Compliance Review**: All proposed pull requests and feature implementations MUST be evaluated against these principles. Violations or deviations require explicit justification and approval.
- **Amendment Procedure**: Amendments to this constitution require a formal proposal detailing rationale, potential impacts, and a corresponding migration strategy. Amendments MUST increment the semantic version:
  - **MAJOR**: Breaking structural shifts, removal of core principles, or governance redefinitions.
  - **MINOR**: Addition of new principles, sections, or materially expanded technical gates.
  - **PATCH**: Wording improvements, clarifications, typo corrections, or non-semantic refinements.

**Version**: 1.0.1 | **Ratified**: 2026-11-27 | **Last Amended**: 2026-11-27
