# Plan: staff authentication and the admin panel

Do the phases in order. Each phase ends with something you can run. Check a box when the
"done when" line is true. Decisions and reasons are in [`README.md`](README.md).

## Phase 0. Decisions

- [x] Read `README.md` and answer the open questions (done: Russian only, bakers see no
      contact data, "session expired" message with `next`).
- [ ] Add `JWT_SECRET` (a `SecretStr`, at least 32 characters), `SESSION_TTL_MINUTES`
      (default 480) and `COOKIE_SECURE` (default true) to `Settings`, `.env.example` and
      `compose.yaml` (backend service only). Tests set their own value. The CI jobs
      `api-types` and `e2e` need a throwaway `JWT_SECRET` in `env:`.

## Phase 1. Backend: staff authentication

- [ ] **Domain:** add `NewStaffUser` and its rules (email normalised to lowercase, name,
      password length 12 to 128). `StaffUser` and `StaffRole` already exist.
- [ ] **Ports:** `StaffRepository` (`get_by_email`, `get_by_id`, `add`, `touch_last_login`),
      `PasswordHasher` (`hash`, `verify`), and `TokenService` (`issue`, `read`) as Protocols.
- [ ] **Infrastructure:** `SqlStaffRepository`, `Argon2PasswordHasher`, `JwtTokenService`.
- [ ] **Use cases:** `AuthenticateStaff`, `GetCurrentStaff`, `CreateStaff`. Login hashes a
      dummy password when the email is unknown.
- [ ] **API:** `POST /auth/login`, `POST /auth/logout`, `GET /auth/me`; dependencies
      `get_current_staff` and `require_admin`; cookie settings in one place.
- [ ] **Command:** `create-admin` next to the seed script. It reads the password from a
      prompt, not from an argument.
- [ ] **Tests:** unit, repository and API tests from the testing strategy.

Done when: `pytest`, `ruff` and `mypy` pass, and with `curl` you can log in, call
`/auth/me` with the cookie, and get 401 without it.

## Phase 2. Backend: lead management

- [ ] `LeadRepository`: `list(status, limit, offset)`, `count(status)`, `get(id)`,
      `update_status(id, status)`.
- [ ] Domain: allowed status transitions (a method on `Lead`).
- [ ] Use cases: `ListLeads`, `GetLead`, `ChangeLeadStatus`.
- [ ] Endpoints `GET /leads`, `GET /leads/{id}`, `PATCH /leads/{id}`, all behind login.
      `POST /leads` stays public.
- [ ] Role-based output: for `baker`, `name`, `phone` and `email` are `null` (decision 12).
      Do it in the use case or the endpoint, and test that a baker's response contains no
      contact data anywhere, including the list.
- [ ] `POST /staff` (admin only) with a test that a baker gets 403.
- [ ] Tests for 401, 403, 404, 409, 422, pagination and the status filter.

Done when: the `api-types` CI job passes after you regenerate `frontend/src/lib/api/schema.d.ts`.

## Phase 3. The Vite admin app (`admin/`)

- [ ] `pnpm create vite admin` (React + TypeScript). Add Tailwind and shadcn, as in the shop.
- [ ] Dev proxy: `/api` goes to `http://localhost:8000`, prefix removed.
- [ ] Types: `openapi-typescript` and `openapi-fetch`; the client sends cookies. Add a
      `gen:api` script like the shop's.
- [ ] All interface texts in one file (`src/messages.ts`), in Russian (decision 11).
- [ ] Router with the pages `/login`, `/` (leads list), `/leads/:id`.
- [ ] Session: call `GET /auth/me` on start (a 401 there means "not logged in": plain login
      page); one place handles 401 for every later request and redirects to
      `/login?reason=expired&next=<path>` (decision 13). Validate `next` (relative path only).
- [ ] The login page shows "Сессия истекла, войдите снова" when `reason=expired`, and goes
      back to `next` after login.
- [ ] The lead pages hide the contact block when the fields are `null` (baker).
- [ ] TanStack Query: the leads list (with pagination and status filter), the detail page,
      and a mutation for the status that refreshes the list.
- [ ] Login form and status form with validation, and server errors under the fields.
- [ ] Loading, empty and error states on every screen. Logout button.

Done when: you log in as the admin, see leads made through the shop form, change a status,
and log out.

## Phase 4. Tests for the admin app

- [ ] Vitest for pure functions and small components.
- [ ] Playwright (`admin/e2e/`): wrong password, correct login, open a lead, change status,
      logout, redirect when logged out, expired session (delete the cookie, then act) shows
      the message and returns to the same page, and a baker sees no phone or email.
- [ ] The e2e job creates an admin with `create-admin` before the tests run.

## Phase 5. Deployment and CI

- [ ] Dockerfile that builds `admin/` into static files; a Caddy route for it, with `/api`
      proxied to the backend.
- [ ] CI job for `admin/`: typecheck, lint, build, Vitest.
- [ ] Extend the `api-types` job to check `admin/src/api/schema.d.ts` too.
- [ ] Rate limit on `POST /auth/login`.
- [ ] Final pass over the security checklist in `README.md`.
