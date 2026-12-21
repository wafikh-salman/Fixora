# Fixora Customer Homepage

This folder contains the static React Customer Homepage and sign-in UI preview for Fixora. The sign-in UI does not authenticate or connect to Django.

See [PROJECT_INFORMATION.md](PROJECT_INFORMATION.md) for the detailed visual system, surface treatments, layout rules, assets, components, and interaction notes.

## Run locally

Use Node.js and npm, then run these commands from `frontend/`:

```powershell
npm install
npm run dev
```

Vite prints the local development URL. To check the production bundle:

```powershell
npm run build
npm run preview
```

## Page structure

The `/login` path displays the supplied sign-in component adapted to Fixora. It has no “keep me signed in” control. Sign-in, Google sign-in, password reset, and account creation controls show UI-only status; they do not call an API or persist entered values. The testimonials are clearly labelled demo content.

The component is stored in `src/components/ui/sign-in.tsx`. `components.json` configures shadcn CLI to use `@/components/ui`, which maps to this project’s `src/components/ui` folder. Tailwind CSS v4 is integrated through `@tailwindcss/vite`; theme utilities and entrance animations are defined in `src/styles/index.css`. The homepage continues using its existing CSS files.

`src/pages/CustomerHomePage.jsx` composes the page and owns the small amount of UI state for the booking panel. `src/components/HomepageSections.jsx` contains named section components in the design order:

1. Header and navigation
2. Hero
3. Booking panel
4. Quick service categories
5. Popular services
6. Promotional banner
7. Featured professionals
8. Why Fixora / customer trust
9. How booking works
10. Customer reviews
11. Service discovery by need
12. Final booking call to action
13. Marketplace footer

Shared UI is in `src/components/`: `Button.jsx`, `Icon.jsx`, `SectionHeading.jsx`, and `Cards.jsx`. Demonstration content is kept separately in `src/data/homepageDemoData.js`. No API service modules are present because no API contract is approved for this page.

## UI dependencies and commands

The sign-in UI uses `lucide-react` for password visibility icons, TypeScript for TSX, Tailwind CSS v4 and its Vite plugin, and `tw-animate-css` for animation utilities. From `frontend/`, use `npm install`, then `npm run dev`, `npm run typecheck`, or `npm run build`. To add another registry component, run `npx shadcn@latest add <component-url>` from `frontend/` and review its dependencies and styling before using it.

## Styling and typography

`src/styles/tokens.css` defines the approved Nordic Minimal palette:

| Token | Value |
| --- | --- |
| Background | `#F8F9F6` |
| Primary text | `#252B2A` |
| Secondary text | `#68716B` |
| Primary accent | `#576158` |
| Pale sage | `#DDE1DA` |
| Border | `#E3E7E1` |
| Surface | `#FFFFFF` |

Global rules and the Inter font request are in `src/styles/global.css`; responsive page and component styling is in `src/styles/homepage.css`. Inter loads from Google Fonts when the browser has network access, with local system font fallbacks if it does not. The mobile layout uses stacked hero and booking content, a collapsible navigation, and two-column or one-column cards as space requires.

## Assets

Static files used by the page live in `public/assets/`. The official `fixora-logo-white.png` was copied without alteration from the approved Downloads path into a charcoal capsule for the header and footer.

The local service, home, and professional demo photos are crops of the provided exported homepage image. The original Figma image exports could not be fetched because the connected Figma MCP account had reached its Starter plan call limit during this work. These crops are only local presentation assets; they do not imply live technician data. Replace them with the original Figma exports when access is available. No full-page screenshot is used as a page background.

## Static content and interactions

Prices, ratings, review text, professional profiles, availability labels, and locations are sample demonstration content. They are labelled as demo content in the UI. Users can change the sample location, service, preferred visit, service filters, review carousel position, and open or close the mobile navigation. Category and service actions move to the booking panel. The “Find Professionals” control moves to the sample popular-services section; it does not search for technicians. Technician actions only return to the booking panel. Login opens the UI-only sign-in preview. No booking or account request is submitted and no success message is shown.

## Future integration points

When approved API contracts exist, replace the contents of `src/data/homepageDemoData.js` through a separately designed data-loading boundary. Service discovery, location lookup, technician discovery, availability, customer addresses, and bookings must not be connected until their real contracts and authentication requirements are approved. Keep backend business rules authoritative.

## Verification

Current verification commands:

```powershell
npm run build
npm run typecheck
npm audit
```

For manual checks, run `npm run dev`, then inspect desktop, tablet, and mobile widths; use Tab and Shift+Tab to navigate; test the navigation menu, native selects, filter controls, review buttons, and section links; and check the browser console. There is no automated frontend test framework configured in this minimal foundation.
