## Objective
- Finalize the dashboard profile (add skills, remove redundant pages, expose core team fields) and fix public-facing UI (partner/tech section redesign, form input text color)

## Important Details
- Project path: `/home/destin/Projets/CGA_Backend` (Django 5.0, Tailwind CSS)
- Custom user model `accounts.User` (AbstractUser) — already has `skills` (TextField, comma‑separated) with `get_skills_list()` method
- Two profile pages existed: `accounts/profile/` + `accounts/profile/edit/` (redirected to dashboard) and `dashboard/profile/` (kept)
- CoreTeamMember = `User` with `is_core_team=True`; fields: `position`, `bio`, `portfolio_bio`, `linkedin`, `display_order`, `is_core_team`
- Dashboard-forms.css styles raw `input[type="text"]` etc. (color #374151, bg white) — NOT loaded on public site; public site uses Tailwind preflight which strips default input appearance
- Partners/technologies section previously as marquee (`brand-rail`) at top of `templates/website/home.html`; redesigned as grid section at page bottom
- `ui-fixes.css` loaded on both dashboard and public site; `dashboard-forms.css` is dashboard‑only

## Work State

### Completed
- `accounts/urls.py`: Replaced `accounts:profile` and `accounts:profile_edit` views with `RedirectView.as_view(url='/dashboard/profile/')`
- `dashboard/views.py:ProfileView`: Switched from `fields = [...]` to inline `DashboardProfileForm` (ModelForm) exposing: `first_name`, `last_name`, `email`, `phone`, `avatar`, `position`, `bio`, `portfolio_bio`, `linkedin`, `skills`, `display_order`, `is_core_team` — `skills` as Textarea with placeholder; widget classes per field
- `dashboard/profile/edit.html`: Two‑column layout — left: avatar upload preview + all fields in grid (skills with tag preview via `get_skills_list`), right: security sidebar card (password change / forgot password), core‑team toggle + order in same grid
- `templates/dashboard/finance/overview.html`: Chart wrapped in `div.h-64.sm:h-80`, y‑axis `stepSize` computed dynamically (`10^floor(log10(max))/2`), all sections color‑coded with hover states
- `templates/dashboard/partners/list.html`: Logo‑centered cards (64px thumbnail, truncated website link, order badge, edit/delete)
- `templates/dashboard/content/technology_list.html`: Color‑tinted grid badges with FontAwesome icon, hover‑reveal action buttons
- `templates/dashboard/includes/page_header.html`: Added `|default:''` filter to `action_url`/`action_label` in `{% if %}` to prevent `VariableDoesNotExist` log noise
- `templates/dashboard/finance/expense_list.html`: Switched `finance:expense_edit/delete` → `dashboard:expense_update/delete`; hardcoded `{% url 'dashboard:expense_create' as create_url %}`
- `templates/website/home.html`: Replaced top‑of‑page marquee (`brand-rail`) with a new ecosystem section at the bottom after CTA — partners as logo grid cards with hover lift, technologies as styled chips with icon/color/category, both with reveal animations. Original section content preserved (just repositioned).
- `static/css/public-site.css`: Added `.form-control` class and raw `input/select/textarea` base styles (`color: #1e293b`, `background: #fff`, `border`, `border-radius`, `padding`, `focus: ring` with gold) to fix invisible text on public forms

### Active
- (none)

### Blocked
- (none)

## Next Move
- Any UI polish or feature additions as requested
