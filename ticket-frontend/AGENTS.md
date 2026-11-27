# Frontend AI Agent Guidelines & Architecture Rules

This document outlines the architecture, coding standards, and development rules for `ticket-frontend`. All AI agents and developers working on this codebase must adhere strictly to these guidelines.

---

## 1. Core Principles & Technology Stack

- **Framework**: React 19+ functional components with TypeScript.
- **Build Tool**: Vite.
- **Paradigm**: Declarative UI, functional components, hooks, strict TypeScript types.
- **Component Design**: Components must be reusable, composable, and focused on a single responsibility.
- **Dependencies**: Avoid unnecessary third-party dependencies. Prefer native browser APIs and standard React patterns.
- **Type Safety**: Do not use `any` unless absolutely necessary and explicitly documented with a justification. Use strict interfaces and type unions.

---

## 2. Directory & Architecture Structure

All code in `src/` must follow this structure:

```
src/
├── components/
│   ├── tickets/     # Ticket-specific UI components (lists, cards, filters, forms)
│   ├── comments/    # Comment-specific UI components (comment list, comment item, add comment form)
│   ├── common/      # Shared reusable UI components (Button, Modal, Input, Spinner, Badge, Alert)
│   └── layout/      # Layout components (Header, Navigation, Sidebar, PageContainer)
├── pages/           # Route/view level components
├── services/        # Centralized API communication and HTTP services
├── types/           # TypeScript interfaces, types, and enums
├── hooks/           # Custom reusable React hooks
├── config/          # Centralized configuration (e.g., API base URL, constants)
└── assets/          # Static assets (images, icons, svgs)
```

### Specific Placement Rules:
- Store ticket-related components inside `src/components/tickets/`.
- Store comment-related components inside `src/components/comments/`.
- Store shared UI components inside `src/components/common/`.
- Store layout components inside `src/components/layout/`.
- Store pages inside `src/pages/`.
- Store API communication inside `src/services/`.
- Store TypeScript interfaces and types inside `src/types/`.
- Store custom React hooks inside `src/hooks/`.

---

## 3. API Communication & Backend Interaction

- **Centralized Services**: Never write API `fetch` logic directly inside reusable UI components. All API requests must go through dedicated service modules in `src/services/`.
- **Environment Configuration**: Always use environment variables (`VITE_API_BASE_URL`) for backend endpoints via a centralized config file. Never hardcode URLs.
- **Backend Integrity**:
  - Never modify files in the FastAPI backend (`fs-api`).
  - Do not create mock backend endpoints.
  - Do not invent API endpoints or data fields that are not supported by the backend.
- **Backend API Rules**:
  - Base URL defaults to `http://localhost:8000`.
  - All status values must be lowercase (`'open' | 'in_progress' | 'resolved' | 'closed'`).
  - All priority values must be lowercase (`'low' | 'medium' | 'high'`).
  - Ticket creation requires `title`, `category`, and `user_id`. `priority` defaults to `'low'`. `status` defaults to `'open'`.
  - Ticket updates use `PATCH`, never `PUT`.
  - Pagination in the backend uses `skip` and `limit`, not `page`. Frontend pagination must translate `page` to `skip = (page - 1) * limit`.
  - Fields like `assigned_user` or `due_date` are not supported on tickets and must never be sent or expected.
  - There is no server-side free-text search. Any ticket search across title or description must be implemented client-side.
- **Error Handling**:
  - Gracefully handle RFC 7807 Problem Details responses (`{ type, title, status, detail }`).
  - Handle HTTP 204 responses cleanly without attempting to parse empty response bodies as JSON.
  - Handle network failures and server unavailability with clear user-friendly messages.

---

## 4. UI/UX & Accessibility Standards

- **State Handling**: Always account for and explicitly render:
  1. Loading states (spinners, skeletons, disabled action buttons)
  2. Empty states (clear guidance when no tickets/comments/users exist)
  3. Success states (confirmation messages, updated UI)
  4. Error states (actionable error banners or alerts)
- **Accessibility (a11y)**:
  - Use semantic HTML tags (`<main>`, `<nav>`, `<header>`, `<article>`, `<section>`, `<button>`).
  - Ensure all form inputs have associated `<label>` elements or accessible `aria-label` attributes.
  - Ensure all interactive elements are reachable and operable via keyboard navigation.
  - Maintain visible focus indicators for interactive elements.
