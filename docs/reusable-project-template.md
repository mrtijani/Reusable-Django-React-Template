# Product Requirements Document

## Reusable Full-Stack Django Project Template

## 1. Overview

Create a reusable, production-ready project template for building future web applications quickly and consistently.

The template will provide a complete full-stack foundation with:

* Django backend
* React application frontend
* Astro public website
* PostgreSQL database
* Celery background processing
* Authentication and role-based access control
* APIs
* Billing and subscription management
* Paystack integration
* Notifications and email
* Docker-based deployment
* Testing, documentation, and sprint tracking

The template should allow developers and coding agents to begin building product-specific features without repeatedly recreating foundational infrastructure.

---

## 2. Goal

Reduce the time, risk, and inconsistency involved in starting new software projects.

Every project created from the template should begin with a foundation that is:

* Scalable
* Performant
* Secure
* Testable
* Maintainable
* Clearly structured
* Ready for containerized deployment
* Suitable for human and AI-assisted development

---

## 3. Repository Structure

Each generated project will use a single Git repository with the following high-level structure:

```text
project/
├── backend/
├── frontend/
├── website/
├── docs/
├── scripts/
├── compose.yaml
├── .env.example
├── AGENTS.md
├── sprint_status.md
└── sprint_history.md
```

### Backend

Django application responsible for:

* Business logic
* Data management
* Authentication
* Authorization
* APIs
* Billing
* Subscriptions
* Notifications
* Email
* Background tasks

### Frontend

React application responsible for the authenticated product experience, dashboards, administration, and user workflows.

### Website

Astro application responsible for the public-facing website, including:

* Landing pages
* Product information
* Pricing
* Documentation or help content
* Lead generation
* Registration and subscription entry points

---

## 4. Core Capabilities

### 4.1 Authentication

The template must provide a reusable authentication foundation supporting:

* User registration
* Login and logout
* Password management
* Account activation and deactivation
* Secure API authentication
* Future extension to social or external authentication providers

### 4.2 Role-Based Access Control

The system must support:

* Roles
* Permissions
* User-role assignments
* Protected frontend routes
* Protected API operations
* Administrative access
* Product-specific permission expansion

Authorization must be enforced at the backend and not depend only on frontend visibility.

### 4.3 API Foundation

The backend must provide a consistent API foundation supporting:

* Authentication
* Authorization
* Input validation
* Error handling
* Pagination
* Filtering
* API documentation
* Versioning readiness
* Automated testing

### 4.4 Billing and Subscription Management

The template must provide reusable billing capabilities supporting:

* Subscription plans
* Monthly and annual billing
* Free trials
* Subscription activation
* Renewals
* Upgrades and downgrades
* Cancellation
* Expiration
* Payment history
* Invoices or receipts
* Grace periods
* Failed-payment handling
* Administrative subscription management

Product-specific projects should be able to define their own plans, limits, pricing, and entitlements.

### 4.5 Paystack Integration

Paystack will be the initial payment provider.

The system must support:

* Payment initialization
* Secure checkout handoff
* Payment verification
* Recurring subscription payments
* Webhook processing
* Transaction recording
* Failed-payment handling
* Refund status where applicable
* Reconciliation between Paystack and internal billing records

The billing system should remain sufficiently separated from Paystack so that another payment provider can be added later.

### 4.6 Notifications

The template must provide a reusable notification system supporting:

* In-app notifications
* Read and unread status
* Notification categories
* User preferences
* Event-based notification creation
* Background delivery
* Delivery tracking
* Future notification channels

### 4.7 Email

The system must support transactional email for:

* Account verification
* Password reset
* Invitations
* Billing events
* Payment confirmations
* Failed payments
* Subscription renewal reminders
* System notifications

Email providers should be replaceable without changing core business workflows.

### 4.8 Background Processing

Celery will handle asynchronous and scheduled work, including:

* Email delivery
* Notification processing
* Payment reconciliation
* Subscription renewal checks
* Expiration handling
* Report generation
* External service communication
* Retryable operations

Failures must be recorded and observable.

---

## 5. Architecture Principles

The template must maintain clear separation between:

* Presentation
* Application workflows
* Business logic
* Data access
* External integrations
* Middleware
* Background processing

Business rules should not be embedded directly inside views, API endpoints, React components, middleware, or Celery tasks.

Each business domain should remain modular and independently testable.

Infrastructure providers such as Paystack and email services should be replaceable through clearly defined boundaries.

---

## 6. Docker and Deployment

The project must support containerized development and deployment.

The root Docker Compose configuration should coordinate:

* Django backend
* React frontend
* Astro website
* PostgreSQL
* Redis
* Celery worker
* Celery scheduler
* Supporting services

The environment should support:

* Local development
* Automated testing
* Staging
* Production
* Health checks
* Persistent data
* Environment-based configuration
* Safe startup and migrations
* Centralized log access

---

## 7. Testing and Quality

The template must support automated testing for:

* Business logic
* APIs
* Authentication
* RBAC
* Billing
* Paystack webhooks
* Subscription states
* Notifications
* Email
* Background tasks
* Frontend workflows
* Public website behaviour

Every new product feature should include appropriate tests.

Quality checks should cover formatting, linting, type safety where applicable, migrations, security-sensitive behaviour, and build validation.

---

## 8. Coding Agent Support

The repository must be structured so that CLI coding agents can understand the project and continue work reliably.

The repository must include:

### `AGENTS.md`

Defines:

* Architectural rules
* Required reading order
* Coding expectations
* Testing requirements
* Git workflow
* Documentation requirements
* Definition of done

### `sprint_status.md`

Tracks the active sprint, including:

* Sprint objective
* Planned work
* Current priority
* Work in progress
* Completed work
* Blockers
* Acceptance conditions
* Test status

### `sprint_history.md`

Maintains detailed records of completed sprints, including:

* Scope completed
* Decisions made
* Problems encountered
* Deferred work
* Technical debt
* Lessons learned
* Recommended next steps

Coding agents must update the sprint documents as part of implementation.

---

## 9. Template Usage

The project should be maintained as a private Git template repository.

A new product should be created by:

1. Creating a repository from the template.
2. Running the project initialization process.
3. Adding the product-specific PRD.
4. Configuring environment values.
5. Preparing the first sprint.
6. Beginning product-specific development.

Each generated product must have its own independent Git history and should not depend on continuous merging from the original template.

---

## 10. Initial Delivery Phases

### Phase 1 — Project Foundation

* Repository structure
* Docker environment
* Django, React, and Astro applications
* PostgreSQL and Redis
* Testing and documentation foundations
* Sprint tracking

### Phase 2 — Identity and Access

* Authentication
* User management
* Roles and permissions
* Protected APIs and frontend routes

### Phase 3 — Billing

* Plans
* Subscriptions
* Entitlements
* Payment records
* Paystack integration
* Webhook processing

### Phase 4 — Communications

* In-app notifications
* Email
* User preferences
* Background delivery
* Billing and account messages

### Phase 5 — Production Readiness

* Health checks
* Logging
* Security review
* Deployment documentation
* Performance review
* Template validation through a sample product workflow

---

## 11. Success Criteria

The template will be considered ready when:

* A new full-stack project can be created without major restructuring.
* All core services start through Docker Compose.
* Authentication and RBAC work across APIs and frontend interfaces.
* A product can define plans and accept Paystack payments.
* Subscriptions can be activated, renewed, changed, cancelled, and expired.
* Notifications and transactional emails work reliably.
* Celery processes background and scheduled tasks.
* Automated tests cover the foundational capabilities.
* A coding agent can identify the current work, implement it, test it, and update sprint documentation.
* The template has successfully initialized and supported at least one real project.
