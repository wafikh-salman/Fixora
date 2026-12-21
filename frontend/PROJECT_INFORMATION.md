# Fixora Frontend Project Information

## 1. Project purpose

This frontend is the static Customer Homepage prototype for Fixora, a home-service technician marketplace. It presents the approved marketplace homepage and demonstrates local interface behavior. It is not connected to Django or any API. Services, prices, technician profiles, ratings, availability, locations, and reviews are sample content for layout illustration.

The implementation uses React, React DOM, and Vite. The homepage remains JavaScript with custom CSS; the sign-in component uses TypeScript and Tailwind CSS v4 utilities. `lucide-react` supplies password visibility icons. Inline SVGs in `src/components/Icon.jsx` continue to provide homepage icons.

## 2. Visual direction

The visual direction is **Nordic Minimal**: calm, clear, professional, and restrained. Large warm off-white areas support the page, white cards distinguish content, pale sage bands group related sections, and charcoal is reserved for strong text and selected dark surfaces. The design uses thin borders and modest corner radii to separate content without relying on heavy shadows or decorative effects.

The source of truth for frontend colors is `src/styles/tokens.css`. Use these custom properties in component styles rather than adding new independent color values:

| CSS token | Approved value | Typical use |
| --- | --- | --- |
| `--color-background` | `#F8F9F6` | Main page and soft input backgrounds |
| `--color-text` | `#252B2A` | Headings, primary content, and charcoal surfaces |
| `--color-muted` | `#68716B` | Descriptions, secondary text, and muted navigation |
| `--color-accent` | `#576158` | Primary actions, active details, and icon accents |
| `--color-sage` | `#DDE1DA` | Eyebrows, icon pads, and soft accent areas |
| `--color-border` | `#E3E7E1` | Card edges, dividers, and control outlines |
| `--color-surface` | `#FFFFFF` | Cards, forms, and elevated content |
| `--color-dark` | `#252B2A` | Dark brand capsule, footer, and charcoal surfaces |
| `--color-on-dark` | `#FFFFFF` | Text and marks on dark surfaces |

All filled primary action buttons use `--color-dark` (`#252B2A`) with `--color-on-dark` (`#FFFFFF`) text. This includes **Get Started**, hero and booking actions, service-card actions, and the final call to action. The charcoal fill gives primary actions a consistent, stronger contrast throughout the page. Hover keeps the same charcoal hue and lowers opacity slightly; it does not introduce another palette color. Secondary and icon buttons retain their white surface and subtle border so their different action hierarchy stays clear.

The final call-to-action band and the complete footer use the same `--color-dark` (`#252B2A`) charcoal surface, with white primary text and translucent white for supporting copy and dividers. This keeps the page ending visually connected to the primary button treatment and the logo capsule while staying inside the approved palette.

## 3. Typography

The interface uses the Inter family through the Google Fonts stylesheet in `src/styles/global.css`. The fallback stack is `Segoe UI`, Arial, and the system sans-serif. If Google Fonts cannot load, the page remains readable using the local fallback stack.

Typography uses weight and scale to establish hierarchy:

- Hero heading: responsive, approximately 42–57px on desktop and 37–49px on mobile; tight line height and slightly negative letter spacing.
- Section headings: responsive, approximately 28–36px; compact line height.
- Card headings: approximately 13–15px depending on card and viewport.
- Body copy: 14–16px in the hero and section introductions; smaller 10–12px supporting copy inside dense cards.
- Eyebrows and metadata: small uppercase or compact labels, usually 9–12px with stronger weight.
- Buttons and navigation: generally 12–14px with medium or semibold weight.

The exact size adjustments for narrow screens are in `src/styles/homepage.css`. Keep the existing hierarchy when changing a component; do not make body copy compete with section headings.

## 4. Surface treatments, texture, and shape

The homepage does not use a repeating texture, gradient, or decorative pattern. Its texture comes from the approved colors, thin outlines, contained photo imagery, and subtle elevation:

- Main sections use the background token. Selected section bands use a very light sage-grey tonal surface derived from the approved palette.
- Cards and the booking panel use white surfaces with a 1px border in `--color-border`.
- Cards use a restrained shadow, `--shadow-card`, approximately 2px down with low opacity. The booking panel has a slightly stronger version for separation.
- Small controls use the `--radius-sm` family (about 9px). Standard cards use about 14–15px. Larger hero and promotional surfaces use about 22px.
- Pill labels and chips use fully rounded ends. The logo capsule has a dark charcoal fill and compact padding.
- Photos use `object-fit: cover` inside fixed visual frames. This crops to the frame without stretching or distorting the image.

The defined radius variables are `--radius-sm: 9px`, `--radius-md: 14px`, and `--radius-lg: 22px`. Existing component rules may use nearby values to match their individual frames; retain the same small, medium, and large shape language.

## 5. Layout and width system

All main sections use the shared `.container` utility in `src/styles/global.css`. The desktop maximum width is `--page-width: 1440px` in `src/styles/tokens.css`. Its fluid total horizontal gutter is `clamp(36px, 8vw, 128px)`. The resulting container is centered, grows with the viewport, and stops at 1440px. Header, hero, booking panel, section grids, promotional banner, CTA content, and footer therefore share the same alignment edges.

The desktop hero uses two flexible columns with a controlled gap. The text has a maximum measure to protect line wrapping, while the image uses a fixed responsive height and `object-fit: cover`. The booking fields use weighted columns: service receives the most width, the visit selector receives less, and the action button gets enough room for its label. Content grids use their own card proportions inside the shared container rather than stretching each card to the viewport.

Background bands can span the full screen. Their inner content remains inside `.container`.

## 6. Responsive behavior

The shared container rule provides fluid gutters instead of separate desktop, tablet, and phone max-width values. Existing component breakpoints are:

- At 1050px and below, navigation gaps and hero spacing tighten, the location selector is hidden in the desktop navigation, service cards use two columns, and the booking controls adjust their row layout.
- At 720px and below, the header uses a collapsible menu, hero content stacks above the image, booking fields stack, the promotional banner stacks, and card grids adapt to narrower widths.
- At 390px and below, category, trust, and step grids move to a single column where needed.

Images retain their aspect by using cover-cropping rather than width/height stretching. Buttons and controls preserve practical touch sizes on mobile. The filter row may scroll horizontally within its own region; the page container itself should not overflow horizontally.

## 7. Logo and image assets

Assets are served from `public/assets/` and referenced at `/assets/...`:

- `fixora-logo-white.png` is the official supplied white logo with mint accent. It is unmodified. The header places it inside the charcoal capsule; the footer uses the original proportions on the dark footer surface.
- Service, promotional-home, and sample professional photos are local crops from the supplied exported homepage image. They are reference-derived demo presentation assets; they are not original Figma exports.
- The Figma MCP Starter plan call limit prevented retrieval of the original Figma image exports during the initial implementation. If approved original exports are later available, replace the corresponding local crops without changing the content structure or inventing unrelated imagery.

Each informative image has alt text in the data or component. Images that only repeat the adjacent card title are marked decorative to avoid duplicate announcements.

## 8. Homepage component map

`src/pages/CustomerHomePage.jsx` composes the page and owns the booking panel’s local selection state. `src/components/HomepageSections.jsx` exports one component per homepage section:

1. `Header` — logo capsule, navigation, location selector, and account entry point.
2. `Hero` — eyebrow, heading, description, actions, trust indicators, technician image, and pricing note.
3. `BookingPanel` — local location, service, and preferred-visit selectors.
4. `QuickCategories` — home service category grid.
5. `PopularServices` — sample service cards and category filters.
6. `PromotionalBanner` — home-care promotional copy and photo.
7. `FeaturedProfessionals` — demonstration technician profiles and controls.
8. `WhyFixora` — customer trust benefits.
9. `HowItWorks` — four booking explanation steps.
10. `CustomerReviews` — sample review cards and local previous/next controls.
11. `NeedsDiscovery` — problem-to-service shortcuts.
12. `FinalCta` — final navigation action to the booking panel.
13. `Footer` — brand summary and marketplace link groups.

Reusable pieces live in `Button.jsx`, `Cards.jsx`, `Icon.jsx`, and `SectionHeading.jsx`. Demonstration data is isolated in `src/data/homepageDemoData.js`. Design tokens are separate from global and page styles.

## 9. Static interactions and API boundary

The homepage makes no API calls and does not import an API client. Local UI state supports the sample location, service, preferred visit, category filtering, review rotation, and mobile navigation. Section links scroll within the page. The Find Professionals control scrolls to the sample service section; it does not return live search results. Technician controls do not create a profile selection or booking. Login navigation opens the local `/login` UI preview.

There is no booking submission, customer-address collection, technician search, live availability lookup, or success message. Future integration must begin only when the relevant approved API contracts and authentication flows exist. Keep UI components separate from future data-loading or API-service modules, and do not infer endpoint paths or payload structures from this prototype.

### Shared sign-in and signup UI

`src/pages/SignInPage.jsx`, `src/pages/SignUpPage.jsx`, and `src/pages/VerifyEmailPage.jsx` use the shared `src/components/ui/sign-in.tsx` layout. Its login mode retains the original Login page structure and styles. Signup and email verification reuse the same logo capsule, form column, glass-style input wrapper, button, animation classes, desktop image/testimonial panel, theme tokens, and responsive layout. Signup adds only its own fields and copy. A Signup-only compact spacing class reduces vertical gaps and control padding so the submit action is visible at common viewport heights; Login has no compact class and retains its existing appearance. Very short screens can still scroll naturally. The Login page's existing “Create account” action now navigates to `/signup`; its appearance and other behavior remain the same.

Signup fields are `full_name`, `email`, `phone`, `password`, and `confirm_password`. Forms use controlled React inputs and `noValidate`, validate on blur and submit, show red inline field errors, and avoid browser validation popups. Client validation follows the explicit serializer rules for name length/characters, email shape, Indian mobile format, password length/character classes, and confirmation matching. Django remains authoritative for email and phone uniqueness, Django password similarity/common-password rules, and any validation not reliably duplicated in the browser. Backend field errors map to their inputs. Non-field, network, throttling, and unexpected errors use the existing `ToastContext` without duplicating field messages.

Customer registration uses `POST /api/v1/accounts/register/` with JSON `{ "full_name": "...", "email": "...", "phone": "...", "password": "...", "confirm_password": "..." }`. A successful HTTP 201 response contains `success`, `message`, and `data.email`, `data.is_active` (false), and `data.expires_at`. Registration does not authenticate the customer. The frontend passes only the email and expiry timestamp in browser history state to the verification route; it does not persist the password or OTP.

The `/verify-email` route displays six controlled OTP digit boxes. Entering a digit advances focus; arrow keys and Backspace move between boxes, and paste or mobile one-time-code autofill distributes digits across the group. Verification posts `{ "email": "...", "otp": "......" }` to `POST /api/v1/accounts/verify-otp/`. The backend validates and consumes the OTP, activates the customer, and on success returns `data.user` and `data.tokens.access` / `data.tokens.refresh`. Only then does `CustomerAuthContext.verifyRegistration()` store the refresh token through the existing auth storage, keep the access token in memory, and set the authenticated customer. OTP errors are shown inline; unexpected/network failures use the existing toast provider.

The backend sets `OTP_LIFETIME_SECONDS = 300` and `OTP_RESEND_COOLDOWN_SECONDS = 60`. Initial registration returns `expires_at` but omits the OTP record's `last_sent_at` and any resend deadline. The service sets `last_sent_at` immediately before inserting the OTP record and then recalculates `expires_at` as the persisted `created_at + 300 seconds`. Therefore the initial UI derives `created_at = expires_at - 300 seconds` and `resend_available_at = created_at + 60 seconds`. Because `last_sent_at` precedes `created_at` by a small insert interval, this derived initial deadline can be slightly later than the actual backend cooldown deadline; it cannot make resend available early. Subsequent resend success and 429 responses supply `resend_available_at` and `expires_at`; these backend timestamps replace the derived values. The backend remains authoritative and enforces its cooldown, five-resends-per-hour limit, OTP expiry, and verification-attempt limit.

`src/pages/verificationContext.js` stores only the email and timing timestamps in tab-scoped `sessionStorage` under `fixora_signup_verification`. This lets `/verify-email` restore the original expiry and cooldown after refresh without resetting either timer. The saved session context takes precedence over the older history state so a successful resend's newer expiry remains in effect after reload. Passwords and OTP digits are never persisted. The verification view shows only the OTP expiry countdown directly below the Verify email button, updates it against the absolute expiry timestamp, explains when a code has expired, and disables verification while expired. It does not display the sent time. Resend is enabled only once the stored backend/derived availability deadline has passed; a backend 429 refreshes the deadline from its response when available. Resending calls the existing `POST /api/v1/accounts/resend-otp/` contract with `{ "email": "..." }`. Successful verification clears the saved context.

`App.jsx` preserves the no-router pathname switch and now renders `/login`, `/signup`, and `/verify-email`, with the homepage as the fallback. A small history navigation helper updates the existing pathname switch and passes the signup email and backend expiry metadata in history state. Successful verification returns to the homepage without reloading, so authenticated context and the toast remain available.

The testimonial cards are labelled demo testimonials and are for layout preview. Their avatars and the home image use Unsplash URLs and require network access to load.

### Customer authentication integration

Customer login uses `POST /api/v1/accounts/login/` with JSON `{ "email": "...", "password": "..." }`. The frontend reads the customer from `data.user` and the tokens from `data.tokens.access` and `data.tokens.refresh`. Login is customer-only and the backend applies a limit of 10 anonymous requests per hour per IP.

Set `VITE_API_BASE_URL` to the API root, for example `http://127.0.0.1:8000/api/v1`. The example is in `.env.example`. This is a public frontend URL setting, not a place for secrets.

Access tokens live in React authentication state in memory. The refresh token is stored in tab-scoped `sessionStorage` as `fixora_customer_refresh_token`. Session storage can be read by injected JavaScript, so this strategy does not protect against XSS. Passwords are never stored.

Access tokens last 10 minutes and refresh tokens last 7 days. Startup restoration first tries the customer profile request; an unauthorized protected request causes one call to `POST /accounts/token/refresh/` with `{ "refresh": "..." }`. A successful refresh returns `data.access` and `data.refresh`. Both are replaced before the failed protected request is retried once. Concurrent protected 401 responses share one refresh promise. Login, refresh, logout, public requests, HTTP 400/429 responses, and network failures do not enter the refresh flow. Invalid refresh responses clear local auth state and stored refresh data.

Logout uses `POST /accounts/logout/`, an authenticated customer Bearer access token, and JSON `{ "refresh": "..." }`. Local authentication is cleared even if the logout request fails.

For local API setup, copy `.env.example` to `.env.local` if a different URL is needed. Run the frontend checks from `frontend/`:

```powershell
npm run test
npm run typecheck
npm run build
```

The automated auth tests use Vitest, React Testing Library, jest-dom, and jsdom. Browser verification against a running Django server is separate from these automated tests.

## 10. Styling, TypeScript, and shadcn setup

`src/styles/index.css` imports Tailwind CSS v4 and `tw-animate-css`, maps Tailwind color utilities to Fixora’s approved palette, and defines the component entrance animations. Sign-in primary actions use charcoal `#252B2A`; secondary actions use white and pale sage. Existing homepage styles continue using the custom properties from `src/styles/tokens.css`.

`components.json` points the shadcn UI alias to `@/components/ui`, which resolves to `src/components/ui` because this Vite project keeps source under `src/`. The `@/` alias is configured in `vite.config.js` and `tsconfig.json`. This keeps CLI-added UI components within the existing source structure.

### Theme preference

`src/theme/ThemeContext.jsx` owns the shared light/dark theme state. The theme is a general website preference and is independent of authentication. The `ThemeToggle` is available in the navbar in authenticated and unauthenticated states, including while authentication is initializing.

The approved light palette and its dark equivalents are CSS custom properties in `src/styles/tokens.css`. Customer-facing components should use these semantic tokens for page backgrounds, surfaces, text, borders, controls, focus rings, and shadows. The Nordic Minimal layout, official logo, and photos remain the same in both themes.

The selected theme is stored in `localStorage` under `fixora_theme`. A saved `light` or `dark` choice takes precedence; otherwise, the browser's `prefers-color-scheme` setting is used. An early script in `index.html` applies the initial `data-theme` attribute before React starts to avoid a flash of the opposite theme. The preference is not authentication data. The sun/moon toggle has descriptive accessible labels, a keyboard-operable button, visible focus styling, and reduced-motion support.

### Authentication startup display

`CustomerAuthContext` still performs refresh-token validation and customer profile restoration at startup. The app renders the current route immediately while that work runs, so the homepage is not replaced with a session-check page. The navbar keeps the theme toggle visible and withholds Login and Get Started until initialization finishes. Afterward, those guest actions appear only when the customer is unauthenticated. Customer profile data is not rendered during restoration.

Theme and authentication-startup UI verification are included in the Vitest suite. Run `npm run test`, `npm run typecheck`, and `npm run build` from `frontend/`.

### Toast notifications

`src/toast/ToastContext.jsx` provides the reusable `ToastProvider` and fixed `ToastViewport`. Components call `useToast()` and use `showSuccess`, `showError`, `showWarning`, or `showInfo` with a short user-facing message. Toasts use a five-second automatic dismissal, a keyboard-accessible manual dismiss button, live-region semantics, and a responsive stacked viewport. New notifications stack vertically in a scrollable viewport rather than covering each other. The viewport follows the shared light/dark surface, text, border, shadow, and semantic status color tokens. It is horizontally centred near the top on desktop and mobile, with responsive side spacing. Its short entrance animation is disabled for reduced-motion users.

The sign-in form disables native browser validation with `noValidate` and uses React-controlled email and password values. It validates that both fields are present and checks only an email's basic shape before submitting; it does not impose password length or strength rules during login. Email whitespace at the edges is allowed because DRF's `EmailField` trims it. Email and password errors are shown directly under their fields, with accessible descriptions and theme-aware red error borders. A field is checked on blur and submit, and its client error clears as the value is corrected.

The backend remains authoritative. DRF field errors returned for `email` or `password` are mapped to the corresponding inline error and are not also toasted. Non-field validation responses continue through the existing toast path, as do invalid credentials, throttling, network errors, and unexpected server failures. The homepage booking panel is still a local demonstration and has no new validation rules. A successful login queues “Welcome back! You're successfully signed in.” before the existing full-page navigation.

Logout keeps the existing `finally` cleanup and redirect. A successful backend logout queues “You've been logged out successfully.” A failed or unavailable backend logout queues “You've been signed out on this device.” The short-lived handoff is isolated in `src/toast/toastHandoff.js`, stored in tab-scoped `sessionStorage`, removed as it is read, and expires after ten seconds. It contains only the notification type, message, and expiry timestamp; no authentication data is stored there.

The API client reports session expiration only after a protected request with a stored refresh token actually attempts and fails a refresh. The callback runs once inside the shared refresh promise, so concurrent requests do not create duplicate expiration toasts. Fresh unauthenticated visits and protected requests that do not attempt refresh do not show this notification. The message is “Your session has expired. Please sign in again.”

No toast dependency was added; the existing React, CSS, and icon/tooling setup is sufficient. Toast behavior and refresh deduplication are covered by Vitest tests.

### Customer navbar and profile disclosure

The header reads `customer`, `isAuthenticated`, `isInitializing`, and `logout` directly from `CustomerAuthContext`. While authentication is initializing, it keeps the theme toggle visible and hides both guest actions and customer details. Once initialization completes, unauthenticated customers see the existing Login and Get Started actions. Authenticated customers see My Bookings, a notification button, the same theme toggle, and a profile disclosure showing the restored customer's name and initials. The disclosure also shows available email and phone information and calls the context's existing logout method.

My Bookings is a disabled “Coming soon” placeholder because no bookings route or API exists. The notification button has no unread count because no notification API or notification data exists; activating it displays an informational toast that notifications are not available yet. Neither control calls an invented API.

The profile disclosure uses a regular button with `aria-expanded` and `aria-controls`, with a labelled region for its content. It does not claim ARIA menu semantics. Click, touch, and keyboard activation use native button behavior; outside pointer interaction closes it, Escape closes it and returns focus to the disclosure button, and Tab follows the normal document order to the logout action. On mobile, the existing expandable navigation remains. The theme toggle and notification button stay in the header row, while bookings and profile controls appear inside the expanded navigation to avoid crowding the initial row. The profile panel becomes an inline panel on mobile.

The authenticated navbar, dynamic initials and customer details, disclosure behavior, logout action, and expandable mobile navigation are covered by the application tests.

From `frontend/`, run `npm install`, `npm run dev`, `npm run typecheck`, and `npm run build`. For another registry component, use `npx shadcn@latest add <component-url>` and review any dependencies and styles it adds.

## 11. Accessibility and implementation notes

- Use semantic landmarks and a single page-level `h1` followed by section `h2` headings.
- The header includes a keyboard-accessible skip link, named navigation, and an expanded-state mobile menu button.
- Form controls have labels; buttons that need context have accessible names; decorative SVGs are hidden from assistive technology.
- Focus indicators remain visible. Native selects preserve keyboard operation.
- The stylesheet respects `prefers-reduced-motion` and constrains content to avoid page-level horizontal overflow.
- Keep demo wording visible when editing sample data so profiles, prices, ratings, availability, and reviews cannot be mistaken for live marketplace data.

## 12. Run and verify

From `frontend/`:

```powershell
npm install
npm run dev
npm run build
npm audit
```

`npm run preview` can serve the production build after `npm run build`. For manual review, inspect a wide desktop, standard desktop, laptop, tablet, and phone viewport; check the header and all section container edges; test keyboard navigation, mobile navigation, native selectors, filters, and review controls; and inspect the browser console. Browser-level checks must be reported only when actually performed.
