# Frontend

Next.js (App Router) with next-intl (ru / en / fr), Tailwind CSS and shadcn/ui.
The browser never calls the backend directly: pages and Server Actions run on the Next.js
server and call the API with a typed client, so no CORS setup is needed.

## Commands

| Command                     | What it does                                                                          |
| --------------------------- | ------------------------------------------------------------------------------------- |
| `pnpm dev`                  | Development server on http://localhost:3000                                           |
| `pnpm build` / `pnpm start` | Production build and server                                                           |
| `pnpm typecheck`            | `next typegen` and `tsc --noEmit`                                                     |
| `pnpm lint`                 | ESLint                                                                                |
| `pnpm gen:api`              | Regenerate `src/lib/api/schema.d.ts` from the running backend (http://localhost:8000) |
| `pnpm e2e` / `pnpm e2e:ui`  | Playwright tests in Firefox (the whole stack must be running)                         |

## Environment

Copy `.env.example` to `.env.local`. `API_URL` is the backend address as seen from the Next.js
server (`http://localhost:8000` locally, `http://backend:8000` in Docker Compose). It is read
at request time, never at build time.

## Structure

- `src/app/[locale]/` pages: catalog, product, custom order.
- `src/lib/api/` typed API client and one function per endpoint (`server-only`).
- `src/lib/lead-form.ts`, `src/lib/lead-errors.ts` form state and the mapping of API
  validation errors to translated messages.
- `messages/` texts for each language. All three files must have the same keys.
- `e2e/` Playwright tests.
