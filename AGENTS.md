# Fixora — Repository Guidelines

## 1. Project Overview

Fixora is an AI-assisted, multi-service technician marketplace. Customers can discover and book verified technicians across configurable service categories, including AC installation, repair, and maintenance; plumbing; electrical services; and other home maintenance and repair services.

Service categories must be configurable and extensible so new categories can be added without redesigning the backend. Category-specific intake, inspection, diagnosis, estimate, scheduling, and completion workflows may differ; do not assume one workflow fits every category. Potential future configuration areas include category-specific intake fields, inspection checklists, diagnostic inputs, estimate structures, availability or scheduling settings, and job completion records. These are decision areas, not approved changes. Any future workflow configuration must preserve approved business rules unless the project owner explicitly changes them.

The platform connects customers with verified technicians. Customers can discover technicians, select services, book appointments, pay inspection fees, review estimates, and complete service requests.

AI capabilities are an important part of the platform, but AI must assist users and technicians rather than independently make financial or operational decisions.

## 2. Technology Stack

### Backend
- Python
- Django
- Django REST Framework
- PostgreSQL
- Redis
- Celery

### Frontend
- React
- React Native

### AI
- LangChain
- Retrieval-Augmented Generation (RAG)
- LLM integrations

### Infrastructure
- Docker
- CI/CD
- Cloud deployment

Do not introduce additional technologies without evaluating their necessity and explaining the trade-offs.

## 3. Repository Structure

```text
fixora/
├── AGENTS.md
├── .codex/
│   ├── config.toml
│   └── agents/
├── backend/
│   ├── apps/
│   │   ├── accounts/
│   │   └── common/
│   ├── config/
│   └── requirements/
├── frontend/
├── docs/
└── .gitignore
```

This structure represents the current foundation. Update documentation when the actual repository structure changes.

Keep Django applications modular. Each application should own its related models, serializers, views, services, URLs, tests, and background tasks where appropriate.

Use `common/` only for genuinely shared functionality.

## 4. Architecture Principles

- Use a modular monolith architecture initially.
- Keep business logic separate from HTTP views.
- Use service modules for reusable business workflows.
- Keep serializers responsible for input validation and serialization.
- Keep views thin.
- Avoid unnecessary abstraction and premature microservices.
- Maintain clear boundaries between Django applications.
- Prefer readable, maintainable code over clever implementations.

Do not introduce microservices unless there is a clear architectural reason and explicit approval.

## 5. User Roles and Permissions

Fixora has three primary roles:

- CUSTOMER
- TECHNICIAN
- ADMIN

Customers and technicians have separate profile information.

Registration must never allow a user to assign themselves an ADMIN or TECHNICIAN role through customer registration.

Enforce authorization on the backend. Hiding frontend controls is not sufficient security.

Use least-privilege permissions for all protected operations.

## 6. Core Business Rules

### Technician Discovery
- Customers can discover technicians without logging in.
- Login is required before booking.
- Service categories and services must be represented as configurable product data, not hard-coded around AC. New categories must be addable without backend redesign.
- Technicians can offer multiple services within their selected service category.
- A technician belongs to only one service category.
- Technician discovery and technician availability are separate concerns.
- Busy technicians may still appear in discovery.
- Sort technicians by rating descending, then review count descending.

### Booking
- A customer selects a technician, service, and available two-hour appointment slot.
- A technician has 15 minutes to accept or reject a booking request.
- Do not automatically assign another technician after rejection or timeout.
- An accepted request requires inspection-fee payment before booking confirmation.

### Inspection and Estimates
- The technician visits the customer and performs an inspection.
- The technician submits a diagnosis and estimate.
- The customer has 24 hours to approve the estimate.
- The inspection fee is credited against the final repair amount when the customer approves the repair.
- If the customer rejects the estimate, the technician receives 85% of the inspection fee and Fixora receives 15%.

### Cancellation
- Customers can cancel at least 12 hours before the appointment.
- Customer cancellation within the 12-hour window is not accepted.
- If a technician cancels before visiting, the inspection fee is credited to the customer's wallet.
- Preserve cancelled booking records. Never delete business history merely to represent cancellation.

### Payments and Commission
- Fixora commission is 15%.
- Technician share is 85%.
- Customer and technician financial records must be tracked separately.
- Use a proper transaction ledger for financial operations.
- Never trust payment amounts submitted by the frontend.
- Payment status must be verified through trusted payment-provider confirmation.

### Disputes and Payouts
- Customers have a seven-day dispute window after job completion.
- Technician payouts are not held while a dispute is open.
- If a customer wins a dispute after technician payout, recover the amount from future technician earnings.
- Maintain an auditable payout history.

### Data Integrity
- Preserve important business records.
- Represent cancellations and duplicates using appropriate status or flags.
- Do not permanently delete financial or booking history through ordinary application workflows.

## 7. Backend Development Standards

### Django
- Follow Django conventions.
- Use the custom User model already implemented.
- Avoid duplicating business logic across views and serializers.
- Use database transactions for operations involving multiple related records.
- Use `transaction.on_commit()` when dispatching tasks that depend on committed database data.

### Django REST Framework
- Use serializers for request validation.
- Use permission classes for authorization.
- Use API versioning under `/api/v1/`.
- Use appropriate HTTP status codes.
- Return consistent API responses.
- Avoid exposing internal exceptions, secrets, or sensitive database details.

### Services
- Place reusable business workflows in service modules.
- Keep financial operations atomic.
- Ensure important operations are safe against duplicate requests where necessary.

### Background Tasks
- Use Celery for asynchronous operations such as email delivery.
- Keep tasks idempotent where possible.
- Configure retries carefully.
- Never log passwords, OTPs, tokens, or sensitive personal data.

## 8. Authentication and Security

Current authentication foundation:
- Email-based authentication.
- Customer registration.
- Email OTP verification.
- Argon2 password hashing.
- Custom user model.

Security requirements:
- Never store passwords in plain text.
- Never store OTPs in plain text.
- Use secure OTP verification and expiration.
- Apply OTP attempt limits and resend cooldowns.
- Apply appropriate throttling to authentication endpoints.
- Protect sensitive endpoints with authentication and permissions.
- Validate uploaded documents.
- Keep credentials and secrets in environment variables.
- Never commit `.env` files or credentials.
- Never expose sensitive user information through API responses.

## 9. Database Standards

- PostgreSQL is the primary database.
- Use appropriate foreign keys and constraints.
- Add indexes where query patterns justify them.
- Use migrations for schema changes.
- Never modify an already-applied migration casually.
- Preserve referential integrity.
- Use `DecimalField` for financial amounts, not floating-point fields.
- Store timestamps consistently and respect the configured project timezone.
- Use database transactions for multi-step financial and booking operations.

## 10. AI Integration Standards


## Approved AI Features

Fixora has four approved AI features:

1. AI Inspection Report Generator
2. AI Technician Diagnosis Assistant
3. AI Service Estimate Explainer
4. AI Customer Support Assistant (RAG)

All AI workflows must use the relevant service category and workflow context.

AI agents may be used as an implementation technique where justified, but they are not a separate fifth product feature.

AI must remain assistive. It cannot independently make business, financial, payment, pricing, booking, or final diagnosis decisions.


## 11. Testing and Quality

- Use Django TestCase and DRF APIClient where appropriate.
- Test successful and unsuccessful scenarios.
- Test authentication and role-based authorization.
- Test booking state transitions.
- Test financial calculations and commission distribution.
- Test OTP expiration, attempts, and resend restrictions.
- Test Celery tasks and external service failure handling.
- Add regression tests when fixing bugs.

Run:

```powershell
python manage.py check
python manage.py test
```

Do not claim functionality is complete without appropriate verification.

## 12. Git and Documentation

- Use clear, imperative commit messages.
- Do not commit `.env`, credentials, or generated secrets.
- Document important architectural decisions.
- Update relevant documentation when changing business workflows or APIs.
- Flag database migrations and environment changes in implementation summaries.

## 13. Codex and Specialist Agent Collaboration

Specialist agents may assist with:
- Backend architecture
- Security
- Database design
- Quality assurance
- AI and RAG
- DevOps

Rules for all agents:

1. Inspect the existing implementation before making changes.
2. Read this AGENTS.md before starting work.
3. Do not assume a feature is missing without checking the repository.
4. Do not overwrite working code without understanding its dependencies.
5. Do not modify unrelated files.
6. Avoid multiple agents editing the same files simultaneously.
7. Clearly communicate proposed changes before major implementation.
8. Run relevant tests after modifications.
9. Report modified files, implementation details, test results, and known limitations.
10. Ask for approval before major architectural or business-rule changes.

## 14. General Working Principles

- Correctness before speed.
- Security before convenience.
- Maintainability before unnecessary complexity.
- Business rules must be respected across every layer.
- Prefer small, focused changes.
- Never invent requirements.
- Ask for clarification when a business decision is unclear.
- Do not silently change previously approved product decisions.


## 15. Approved Project Documentation

The `docs/` directory contains the approved Fixora product requirements, architecture, development roadmap, communication design, and AI integration plans.

These documents are the authoritative reference for project requirements.

Important documents:

- `Fixora_Product_Scope_and_Modules (1).docx`
- `Fixora_Service_System_Breakdown.docx`
- `Fixora_Updated_5_Week_Development_Roadmap.pdf`
- `Fixora_AI_Integration_Planning.txt`
- `communication.txt.txt`
- `high level design.png`
- AI architecture and feature flow diagrams.

Before implementing a feature:

1. Read the relevant approved documentation.
2. Understand its business rules and module responsibilities.
3. Inspect the existing implementation.
4. Identify conflicts between requirements and existing code.
5. Ask for clarification before changing approved business decisions.

Never silently replace approved product requirements with assumptions.

## 16. Feature-by-Feature Development Workflow

Fixora must be developed one feature at a time.

Do not implement multiple unrelated features in one task.

Follow this development cycle for every feature:

### Phase 1 — Understand
- Identify the feature and its business purpose.
- Read the relevant approved documentation.
- Identify actors, workflows, business rules, and edge cases.
- Identify dependencies on existing features.

### Phase 2 — Inspect and Plan
- Inspect existing models, serializers, views, services, URLs, and tests.
- Identify files that need modification or creation.
- Propose database changes and API contracts.
- Explain the implementation plan before making major changes.

### Phase 3 — Implement
- Implement only the agreed feature.
- Follow existing project architecture and coding conventions.
- Avoid unrelated refactoring.
- Use database transactions where necessary.
- Maintain security and data integrity.

### Phase 4 — Test
- Write unit tests and API tests.
- Test successful scenarios.
- Test invalid inputs and permission failures.
- Test important edge cases and failure scenarios.
- Run relevant existing regression tests.

### Phase 5 — Review
- Review modified files.
- Check for security problems and unintended side effects.
- Verify that existing features still work.
- Report test results and known limitations.

### Phase 6 — Completion
A feature is complete only when:
- Its agreed requirements are implemented.
- Relevant tests pass.
- API behavior is verified.
- No known critical bugs remain.
- Documentation is updated where necessary.

Do not start the next feature until the current feature is reviewed and approved by the project owner.

## 18. Current Development Strategy

Fixora follows a feature-by-feature implementation strategy.

Priority:
1. Complete the current feature.
2. Test and review it.
3. Fix identified issues.
4. Approve completion.
5. Move to the next feature.

Working principles:

- Small changes over large uncontrolled changes.
- Working functionality over unfinished modules.
- Automated tests over assumptions.
- API verification before frontend integration.
- Security and data integrity throughout development.
- No unnecessary features or premature microservices.

The project owner makes final decisions on business rules and architecture.



## Current Development Status

### Project Foundation
- Django modular monolith initialized.
- PostgreSQL configured.
- Custom User model implemented.
- Customer profile model implemented.
- Email OTP model and OTP service implemented.
- Customer registration API implemented.
- OTP email delivery integrated with Celery and Redis.
- Argon2 password hashing configured.

### Current Authentication Progress
- Customer registration: Implemented.
- OTP generation and storage: Implemented.
- OTP email delivery: Implemented.
- OTP verification and automatic customer login: Implemented.
- OTP resend: Pending.
- Standalone customer login: Pending. OTP verification returns JWT access and refresh tokens on success.

### Development Rules
- Inspect existing implementation before changing anything.
- Do not recreate already implemented functionality.
- Implement only one feature at a time.
- Write and run tests for each feature.
- Explain the implementation and report test results.
- Do not start another feature until the current feature is reviewed and approved.
- Keep this section updated when feature status changes.

## Beginner-Friendly Coding Standards (Mandatory)

All code written in Fixora must be beginner-friendly, readable, and easy to understand.

The developer is currently learning backend development, so prioritize clarity and maintainability over clever or overly advanced implementations.

### 1. Code simplicity
- Write simple, straightforward Python code.
- Prefer explicit logic over clever shortcuts.
- Use meaningful variable and function names.
- Keep functions focused on one responsibility.
- Avoid deeply nested conditions.
- Avoid unnecessarily complicated comprehensions and one-liners.
- Avoid advanced Python features unless genuinely necessary.
- Do not introduce unnecessary abstractions, design patterns, or helper classes.
- Do not over-engineer simple problems.

### 2. Django and DRF standards
- Use standard Django and Django REST Framework patterns.
- Keep serializers, views, models, and services understandable.
- Use existing project architecture consistently.
- Use database transactions and locking where business correctness or concurrency safety requires them.
- Explain why advanced database operations are necessary.
- Avoid introducing unnecessary managers, mixins, base classes, or generic frameworks.

### 3. Functions and comments
- Use descriptive function and variable names.
- Add comments when logic is not immediately obvious.
- Explain important business rules directly in comments.
- Avoid comments that simply repeat what the code already says.
- Add docstrings to important service functions and complex business operations.

### 4. Error handling
- Handle expected errors explicitly.
- Return consistent API response structures.
- Avoid broad exception handling such as `except Exception` unless there is a clear justification.
- Never silently ignore unexpected errors.
- Keep error messages understandable.

### 5. Security and production quality
Beginner-friendly does not mean insecure or careless code.

Always preserve:
- Authentication and authorization.
- Input validation.
- Database integrity.
- Transaction safety.
- Concurrency protection.
- Secure password and OTP handling.
- Proper permission checks.
- Appropriate automated tests.

Never remove necessary security protections just to simplify the code.

### 6. Avoid unnecessary complexity
Before introducing a new abstraction, library, dependency, or design pattern:
1. Check whether existing project functionality can solve the problem.
2. Prefer the simplest implementation that meets the requirements.
3. Introduce additional complexity only when technically justified.
4. Explain why the complexity is necessary.

### 7. Explanation requirements
After implementing each feature, provide:
- A simple explanation of how the feature works.
- An explanation of important functions and their responsibilities.
- A step-by-step explanation of the main execution flow.
- An explanation of important Django or Python concepts used.
- Modified files and why each was changed.
- Actual test results.

The developer should be able to read the code and explain how it works without depending entirely on AI-generated explanations.

### 8. Implementation workflow
- Inspect existing code before changing anything.
- Present an implementation plan and wait for approval.
- Implement one feature at a time.
- Do not modify unrelated modules.
- Avoid rewriting working code unnecessarily.
- Run relevant tests after implementation.
- Explain complex sections instead of hiding complexity behind unnecessary abstractions.

**Golden rule: Write code that a beginner Django developer can understand, maintain, debug, and confidently explain during a technical review.**