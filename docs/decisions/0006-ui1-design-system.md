# 0006: UI-1 design system (farmer-first, outdoor-readable)

Status: implemented and tested offline (sample-data preview at 360 px and 1280 px, light and dark). Not deployed yet.
Scope: the shared look of every page that uses `base.html`. Page-by-page redesign comes in UI-2 to UI-6.

## Colours (tokens in `static/cb.css`, top of the file)
| Token | Light (default) | Dark | Use |
|---|---|---|---|
| `--cb-brand` | #14532D | #A7D9AE | header, footer, brand accents |
| `--cb-action` | #15803D | #247A42 | buttons and selected states (white text) |
| `--cb-bg` / `--cb-surface` | #FFFFFF / #FFFFFF | #101C15 / #1C2B21 | page / cards |
| `--cb-surface-2` | #F5F8F5 | #24382B | rows, hovers, tinted sections |
| `--cb-soft` | #E8F5E9 | #24382B | chosen chips, success notes |
| `--cb-ink` / `--cb-ink-2` | #17231B / #374151 | #FFFFFF / #D1D5DB | main / secondary text |
| `--cb-line` | #D1D5DB | #46564A | card borders |
| `--cb-line-strong` | #6B7280 | #8FA394 | form fields, 3:1 or better so they stay visible in sunlight |
| `--cb-bad` | #B91C1C | #FCA5A5 | errors |
| `--cb-warn` | #92400E | #E8B796 | warnings (text and border only, never a yellow background) |

There is no yellow, gold or orange anywhere. Old names (`--cb-paddy`, `--cb-mustard`, `--cb-soil`) still exist and now point at these colours, so older pages keep working. A test enforces this.

## Type
- Bangla is Noto Sans Bengali and English is Inter, both self-hosted in `static/fonts/` (SIL OFL 1.1) with no Google request. Weights are 400, 600 and 700, and a page downloads only the weights it uses.
- Body text is 18px. Secondary text is at least 16px. Badges are 14px bold. Headings are bold with a line height of at least 1.3, so Bangla vowel signs are never clipped.

## Components
- Buttons are at least 52px tall with a 14px radius. Secondary buttons have a 2px green border.
- Inputs are 56px tall with a 2px strong border. On focus they get a 3px focus ring.
- Every interactive element shows a visible keyboard focus ring (3px, brand green). There is a "Skip to main content" link.
- Messages combine an icon, a border and words. Problems use `role="alert"`.
- Below 980px, a phone bottom bar shows 4 labelled links for the person's role plus "Menu". The farmer bar is: My farm, Sell, Orders, Ask AI, Menu.
- The light/dark switch is light by default (the phone's dark setting is ignored) and the choice is remembered. On phones it is the first row of the menu, with words.
- Icons are a Font Awesome Free subset (`static/icons/`, about 14 KB instead of about 250 KB). After using a new icon, run `scripts/build_icons.py`.

## Deliberate differences from the brief
- Bottom-bar labels are 15px, not 18 to 20px. Five labels have to fit on a 360px phone.
- Admin tables keep 16 to 17px text (UI-6).
- Card borders use #D1D5DB as the brief says. That is below 3:1, which is fine for decoration, but form fields use the stronger border.

## Checks
- axe-core (WCAG 2.2 AA) on 16 pages, light and dark, at 360px: 0 violations.
- No horizontal scrolling at 360px or 1280px.
- `tests/test_ui1_design_system.py` checks no-yellow, token contrast in both themes, minimum text size, self-hosted fonts and icons, light default, bottom bar per role, and the offline cache list.
