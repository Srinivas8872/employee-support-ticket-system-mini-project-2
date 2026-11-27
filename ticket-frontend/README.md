# Employee Support Ticket Management System

A high-performance, accessible, and type-safe frontend web application for employee support ticket management, built with **React 19**, **TypeScript**, and **Vite**. The frontend communicates with a separate **FastAPI** backend supporting ticket lifecycle workflows, real-time status transitions, user assignments, and threaded comments.

---

## 📋 Table of Contents
- [Overview](#overview)
- [Key Features](#key-features)
- [System Architecture](#system-architecture)
- [Technology Stack](#technology-stack)
- [Verified Backend API Endpoints](#verified-backend-api-endpoints)
- [Directory Structure](#directory-structure)
- [Getting Started & Installation](#getting-started--installation)
  - [Prerequisites](#prerequisites)
  - [Backend Setup](#backend-setup)
  - [Frontend Setup](#frontend-setup)
- [Quality Assurance & Verification](#quality-assurance--verification)
  - [TypeScript & Static Analysis](#typescript--static-analysis)
  - [Live Automated Integration Testing](#live-automated-integration-testing)
  - [Lighthouse Accessibility Audit (Score: 100)](#lighthouse-accessibility-audit-score-100)
- [Documentation & Reports](#documentation--reports)
- [Engineering Learnings & Best Practices](#engineering-learnings--best-practices)

---

## 🌟 Overview

The **Employee Support Ticket Management System** provides internal employees with a streamlined portal to report workplace issues, request software/hardware access, track status progress in real-time, and collaborate via ticket comments.

Designed adhering to modern enterprise frontend standards:
- **No Mock APIs**: Integrates with live FastAPI REST endpoints.
- **Strict Type Safety**: Complete TypeScript interface definitions with zero `any` usage.
- **Resilient Error Handling**: Adheres to RFC 7807 Problem Details and provides retry mechanisms.
- **Accessibility by Design**: Exceeds WCAG 2.1 AA guidelines, achieving a **100/100 Lighthouse Accessibility Score**.

---

## ✨ Key Features

1. **Ticket Dashboard**:
   - Summary metric cards displaying total tickets, real-time breakdowns by status (`open`, `in_progress`, `resolved`, `closed`), and SLA compliance: **Active Within SLA** and **Active Overdue**.
   - Interactive multi-criteria filtering by **Status** and **Priority** (`low`, `medium`, `high`).
   - Fast client-side search across ticket titles, categories, and descriptions.
2. **Ticket Creation**:
   - Modal form with strict validation for `title` (3-200 chars), `category` (IT, Facilities, HR, Payroll, Software, Hardware), `priority`, and `user_id`.
   - Dynamic user selection populated via the backend Users API.
   - Modal keyboard trap, `Escape` key dismissal, and backdrop click handling.
3. **Employee Self-Registration**:
   - Inline employee registration modal allowing instant onboarding of new requesters directly from the ticket creation workflow or dashboard.
   - Pydantic-compliant email validation and graceful handling of HTTP 409 (duplicate email) conflicts.
4. **Ticket Details & Status Management**:
   - Dedicated detail view rendered via clean browser History API navigation (`?ticketId=:id`).
   - Full ticket metadata display: requester info, priority badge, creation timestamp, and category.
   - Live status workflow control triggering backend `PATCH /api/v1/tickets/{id}`.
5. **Threaded Ticket Comments**:
   - Chronological list of ticket comments with author names and formatted timestamps.
   - Interactive comment submission with instant UI re-render and empty state handling.
6. **Universal State Handling**:
   - Explicit loading spinners, skeletons, actionable error alerts with retry triggers, and clean empty states.
7. **SLA Tracking & Overdue Visibility**:
   - Formatted local SLA deadline timestamps displayed on ticket list cards and ticket detail headers.
   - Dynamic SLA status badges (`WITHIN SLA`, `OVERDUE`, and neutral `SLA MET` for resolved and closed tickets).
   - Priority adjustment controls on ticket detail recalculating deadlines and updating UI badges instantaneously.

---

## 🏗️ System Architecture

The frontend follows a unidirectional data flow and modular layered architecture:

```mermaid
flowchart TD
    subgraph Browser ["User Browser (http://localhost:5173)"]
        UI["React 19 Components / Pages"]
        HistoryNav["HTML5 History Navigation (?ticketId=:id)"]
        UI --> HistoryNav
    end

    subgraph FrontendApp ["ticket-frontend Architecture"]
        Components["UI Components (Tickets, Comments, Common, Layout)"]
        Services["Centralized Services (ticketService, userService, commentService)"]
        APIClient["API Client (src/services/api.ts with fetch)"]
        Config["Config (VITE_API_BASE_URL)"]

        Components --> Services
        Services --> APIClient
        Config --> APIClient
    end

    subgraph BackendSystem ["FastAPI Backend (http://localhost:8000)"]
        Router["FastAPI REST Routers (/api/v1/...)"]
        Pydantic["Pydantic Schemas & RFC 7807 Handlers"]
        DB[(SQLite Database)]

        Router --> Pydantic
        Pydantic --> DB
    end

    UI --> Components
    APIClient -->|HTTP Requests| Router
    Router -->|JSON Responses| APIClient
```

---

## 🛠️ Technology Stack

| Layer | Technology | Version | Purpose |
| :--- | :--- | :--- | :--- |
| **Framework** | React | 19.3.1 | Core UI library with modern functional components & hooks |
| **Language** | TypeScript | 6.0.3 | Strict end-to-end type definitions and compile-time safety |
| **Bundler & Dev Server** | Vite | 8.3.6 | Fast Hot Module Replacement (HMR) and optimized rollup production build |
| **Linter** | ESLint & typescript-eslint | 10.14.0 | Code quality and React Hooks compliance |
| **Styling** | Vanilla CSS (Scoped & Variables) | CSS3 | WCAG-compliant high-contrast theme, responsive layout |
| **Backend** | Python / FastAPI | 0.115+ | High-performance async REST backend |
| **Database** | SQLite + SQLAlchemy | 2.0+ | Relational persistence |

---

## 🔗 Verified Backend API Endpoints

The frontend integrates with the following FastAPI endpoints:

| Method | Endpoint | Description | Frontend Service |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/tickets` | Fetch paginated tickets (`skip`, `limit`, `status`, `priority`) | `ticketService.getTickets()` |
| `POST` | `/api/v1/tickets` | Create a new support ticket (`title`, `category`, `user_id`, `priority`) | `ticketService.createTicket()` |
| `GET` | `/api/v1/tickets/{id}` | Retrieve single ticket details with user & comment relationships | `ticketService.getTicketById()` |
| `PATCH`| `/api/v1/tickets/{id}` | Update ticket status (`status`) | `ticketService.updateTicketStatus()` |
| `GET` | `/api/v1/tickets/{id}/comments` | Retrieve chronological comments for a ticket | `commentService.getComments()` |
| `POST` | `/api/v1/tickets/{id}/comments` | Submit a comment (`content`, `user_id`) | `commentService.addComment()` |
| `GET` | `/api/v1/users` | List registered employees/requesters | `userService.getUsers()` |
| `POST` | `/api/v1/users` | Register a new employee (`name`, `email`, `role`) | `userService.createUser()` |

---

## 📁 Directory Structure

```
ticket-frontend/
├── dist/                          # Production build output
├── public/                        # Public static assets
├── reports/                       # Verified Lighthouse accessibility audits
│   ├── lighthouse-accessibility-report.html  # Dashboard audit (Score: 100)
│   └── lighthouse-ticket-details-report.html # Details audit (Score: 100)
├── src/
│   ├── components/
│   │   ├── comments/              # Comment components (CommentList, CommentForm)
│   │   ├── common/                # Shared UI (Alert, Badge, Button, Input, Modal, RegisterUserModal, Spinner)
│   │   ├── layout/                # Layout (Header, PageContainer)
│   │   └── tickets/               # Ticket components (CreateTicketForm, TicketCard, TicketFilters, TicketList, TicketStatusControl, TicketSummary)
│   ├── config/
│   │   └── api.ts                 # Centralized environment API config
│   ├── pages/
│   │   ├── TicketDetailPage.tsx   # Detailed ticket view with status management & comments
│   │   └── TicketListPage.tsx     # Primary dashboard page with filters & summaries
│   ├── services/
│   │   ├── api.ts                 # Base HTTP client with RFC 7807 error parsing
│   │   ├── commentService.ts      # Comment API communication
│   │   ├── ticketService.ts       # Ticket API communication
│   │   └── userService.ts         # User API communication
│   ├── types/
│   │   ├── api.ts                 # Standard API & ProblemDetails types
│   │   ├── comment.ts             # Comment interfaces & payload schemas
│   │   ├── ticket.ts              # Ticket interfaces, unions & filters
│   │   └── user.ts                # User model & registration types
│   ├── App.tsx                    # Root component with History query navigation
│   ├── index.css                  # Global styles, variables, and accessibility themes
│   └── main.tsx                   # React root entry point
├── AGENTS.md                      # AI agent and development architecture guidelines
├── FINAL_PROJECT_REPORT.md        # Comprehensive project completion report
├── SUBMISSION_CHECKLIST.md        # Deliverable and submission verification checklist
├── test_live_api.mjs              # Automated live API integration test suite
├── package.json                   # Dependencies and scripts
└── vite.config.ts                 # Vite bundler configuration
```

---

## 🚀 Getting Started & Installation

### Prerequisites
- **Node.js**: v18.0.0 or higher
- **npm**: v9.0.0 or higher
- **Python**: v3.10 or higher (for backend)

### 1. Backend Setup
Ensure the FastAPI backend is running on `http://localhost:8000`:

```bash
cd "F:\Seanergy.ai\AI Generalist Training\fs-api"
# Activate your virtual environment if applicable
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
Verify connectivity:
- API Root: `http://localhost:8000`
- Swagger UI: `http://localhost:8000/docs`

### 2. Frontend Setup
1. Clone or navigate to the frontend directory:
   ```bash
   cd "F:\Seanergy.ai\AI Generalist Training\ticket-frontend"
   ```
2. Install dependencies:
   ```bash
   npm install
   ```
3. Configure environment:
   ```bash
   cp .env.example .env
   # Ensure VITE_API_BASE_URL=http://localhost:8000
   ```
4. Start the development server:
   ```bash
   npm run dev
   ```
   Open `http://localhost:5173` in your browser.

---

## 🧪 Quality Assurance & Verification

### TypeScript & Static Analysis
Run linting and production type-checking:
```bash
npm run lint
npm run build
```
- **ESLint**: 0 warnings, 0 errors.
- **TypeScript**: Strict type-checking passed (`tsc -b`), 0 type errors.
- **Vite Build**: Production bundle generated in `dist/` with gzip optimization.

### Live Automated Integration Testing
An automated test runner (`test_live_api.mjs`) executes 17 end-to-end integration assertions against the live backend:

```bash
node test_live_api.mjs
```
**Test Results: 17 Passed / 0 Failed (100% Pass Rate)**
- Backend connectivity & health check.
- New user registration with valid role & email.
- HTTP 409 handling for duplicate email addresses.
- HTTP 422 handling for invalid email formats.
- Ticket creation with assigned user ID.
- Ticket list retrieval and pagination structure.
- Client-side and server-side status/priority filtering.
- Ticket status updates via `PATCH /api/v1/tickets/{id}`.
- Comment submission and chronological list ordering.
- Cross-session data persistence verification.

### Lighthouse Accessibility Audit (Score: 100)
Audited using Google Chrome DevTools Lighthouse 13.6.0:

| Application View | Initial Audit Score | Remediation Implemented | Final Audit Score |
| :--- | :---: | :--- | :---: |
| **Ticket Dashboard** | **89** | Fixed heading order, resolved aria attributes, boosted color contrast | **100 / 100** 🏆 |
| **Ticket Details View** | **95** | Added descriptive headings, aria-labels, high-contrast badges | **100 / 100** 🏆 |

Reports are stored at:
- [reports/lighthouse-accessibility-report.html](reports/lighthouse-accessibility-report.html)
- [reports/lighthouse-ticket-details-report.html](reports/lighthouse-ticket-details-report.html)

---

## 📄 Documentation & Reports

- [AGENTS.md](AGENTS.md) — Architectural principles and strict AI agent development guidelines.
- [SUBMISSION_CHECKLIST.md](SUBMISSION_CHECKLIST.md) — Comprehensive verification and deliverable checklist.
- [FINAL_PROJECT_REPORT.md](FINAL_PROJECT_REPORT.md) — Detailed engineering synthesis and verification matrix.

---

## 💡 Engineering Learnings & Best Practices

1. **RFC 7807 Problem Details Compliance**:
   FastAPI returns standardized error payloads with `detail`, `title`, and `status`. Centralizing this parsing in `src/services/api.ts` allows any component to display intuitive, actionable messages to the user.
2. **Pydantic Validation Alignment**:
   Pydantic's `EmailStr` enforces strict TLD validation. Aligning frontend input validation with backend schemas prevents unexpected 422 Unprocessable Entity errors.
3. **WCAG Accessibility Without UI Sacrifices**:
   Achieving a 100/100 Lighthouse score required adhering to strict heading hierarchies (`h1` -> `h2` -> `h3`), avoiding invalid ARIA combinations (such as redundant `role="feed"`), and tuning color contrast ratios beyond 4.5:1.
4. **Resilient Browser History Navigation**:
   By using native browser History API (`window.history.pushState` with URL query parameters `?ticketId=`), the application supports deep linking, browser Back/Forward buttons, and independent URL auditing without heavy routing dependencies.
