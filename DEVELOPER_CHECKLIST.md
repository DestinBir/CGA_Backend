# DEVELOPER CHECKLIST - Template Creation Phase

## 📋 Quick Reference

**Current Status:** Backend Implementation ✅ COMPLETE  
**Next Phase:** Frontend Templates (14 files needed)  
**Estimated Time:** 6-10 hours  
**Priority:** 🔴 CRITICAL

---

## ✅ DASHBOARD TEMPLATES (8 files)

### 1. `templates/dashboard/careers/job_applications_list.html`
- [ ] Create file
- [ ] Extend `dashboard_base.html`
- [ ] Add filter form (status, type, assignment, search)
- [ ] Add table with pagination
- [ ] Add "Detail" and "Archive" buttons per row
- [ ] Add statistics bar (total, new, screening, etc.)
- [ ] Include pagination template

**Key Context Variables:**
- `applications` (paginated)
- `page_title`
- `total_applications`, `new_applications`, `screening`, etc.

---

### 2. `templates/dashboard/careers/job_application_detail.html`
- [ ] Create file
- [ ] Extend `dashboard_base.html`
- [ ] Display application details (name, email, position, etc.)
- [ ] Add CV download link if exists
- [ ] Add inline status update form
- [ ] Add assignment dropdown (staff users only)
- [ ] Add notes textarea
- [ ] Add archive button
- [ ] Display timestamps

**Key Context Variables:**
- `application` (JobApplication object)
- `staff_users` (for dropdown)
- `page_title`

---

### 3. `templates/dashboard/careers/job_application_confirm_delete.html`
- [ ] Create file
- [ ] Extend `dashboard_base.html`
- [ ] Confirmation message
- [ ] Application summary
- [ ] Cancel and Confirm buttons
- [ ] Warning message (this will archive, not permanently delete)

---

### 4. `templates/dashboard/careers/job_listings_list.html`
- [ ] Create file
- [ ] Extend `dashboard_base.html`
- [ ] Add "Create Job" button
- [ ] Add filter form (status, type, search)
- [ ] Add table with columns:
  - [ ] Title
  - [ ] Job Type
  - [ ] Status
  - [ ] Applications Count
  - [ ] Salary Range
  - [ ] Actions (Edit, Delete, View)
- [ ] Add statistics (published, draft, closed)
- [ ] Add pagination

**Key Context Variables:**
- `jobs` (paginated)
- `total_jobs`, `published_jobs`, `draft_jobs`, `closed_jobs`

---

### 5. `templates/dashboard/careers/job_listing_form.html`
- [ ] Create file
- [ ] Extend `dashboard_base.html`
- [ ] Use `JobListingForm`
- [ ] Render all form fields with proper layout
- [ ] Add save/cancel buttons
- [ ] Add help texts
- [ ] Use Tailwind CSS styling (match site style)
- [ ] Add preview section (optional)

**Key Context Variables:**
- `form` (JobListingForm)
- `page_title`

---

### 6. `templates/dashboard/careers/job_listing_detail.html`
- [ ] Create file
- [ ] Extend `dashboard_base.html`
- [ ] Display full job details (title, description, salary, etc.)
- [ ] Show application statistics
- [ ] Show recent applications list
- [ ] Add Edit and Archive buttons
- [ ] Add Publish/Unpublish toggle
- [ ] Display deadline and pub date

**Key Context Variables:**
- `job` (JobListing object)
- `applications` (related)
- `application_count`

---

### 7. `templates/dashboard/careers/job_listing_confirm_delete.html`
- [ ] Create file
- [ ] Confirmation page for archiving job listing
- [ ] Show job title and current applications count
- [ ] Warning: will become unavailable to public
- [ ] Cancel and Confirm buttons

---

## ✅ PUBLIC WEBSITE TEMPLATES (3 files)

### 8. `templates/website/jobs/list.html`
- [ ] Create file
- [ ] Extend `public_base.html` or `base.html`
- [ ] Add filter sidebar:
  - [ ] Job Type filter
  - [ ] Experience Level filter
  - [ ] Remote toggle filter
  - [ ] Search box
- [ ] Display job cards grid (12 per page)
- [ ] Job card should show:
  - [ ] Title
  - [ ] Company/Location
  - [ ] Job Type badge
  - [ ] Experience Level badge
  - [ ] Salary range
  - [ ] Remote badge (if applicable)
  - [ ] Link to detail
- [ ] Add pagination
- [ ] Add "No jobs found" message

**Key Context Variables:**
- `jobs` (paginated)
- `total_jobs`
- `job_types` (for filter)
- `experience_levels` (for filter)

---

### 9. `templates/website/jobs/detail.html`
- [ ] Create file
- [ ] Extend `public_base.html`
- [ ] Display full job details:
  - [ ] Title and meta info
  - [ ] Full description (render HTML safely)
  - [ ] Salary range
  - [ ] Required skills (render as tags)
  - [ ] Team size and context
  - [ ] Application deadline
  - [ ] Pub date
- [ ] Add inline JobApplicationForm
- [ ] Add related jobs sidebar (3-5 similar jobs)
- [ ] Add application count
- [ ] Add share buttons (social media)
- [ ] Add "Back to jobs" link

**Key Context Variables:**
- `job` (JobListing object)
- `application_form` (JobApplicationForm)
- `related_jobs`
- `application_count`

---

### 10. `templates/website/careers/internships.html`
- [ ] Create file
- [ ] Extend `public_base.html`
- [ ] Same layout as jobs list but for internships only
- [ ] Filter by experience level only (internship specific)
- [ ] Display internship-specific cards
- [ ] Add "Apply for internship" button emphasis

**Key Context Variables:**
- `jobs` (paginated, type='stage')
- `total_jobs`

---

## 🎨 STYLING GUIDELINES

- [ ] Use Tailwind CSS classes (site standard)
- [ ] Use existing color scheme (check `static/css/` for colors)
- [ ] Form styling:
  - [ ] Input: `class="input"` or `class="form-control"`
  - [ ] Button: `class="btn btn-primary"`
  - [ ] Select: `class="select"`
- [ ] Badges/Pills: `class="badge badge-info"`
- [ ] Tables: standard Bootstrap/Tailwind table classes
- [ ] Cards: `class="card"` with padding
- [ ] Grid: `class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3"`

---

## 📱 RESPONSIVE DESIGN

- [ ] Mobile-first approach
- [ ] Tables should have horizontal scroll on mobile
- [ ] Forms should stack on mobile
- [ ] Navigation should collapse on mobile
- [ ] Test with mobile device or DevTools

---

## ♿ ACCESSIBILITY

- [ ] Form labels connected to inputs with `for` attribute
- [ ] Images have `alt` text
- [ ] Buttons have proper `type` attribute
- [ ] Color not only visual indicator (use text + icons)
- [ ] Proper heading hierarchy

---

## 🔗 IMPORTANT LINKS IN TEMPLATES

### Dashboard URLs
```django
{% url 'dashboard:job_application_list' %}
{% url 'dashboard:job_application_detail' app.pk %}
{% url 'dashboard:job_application_delete' app.pk %}
{% url 'dashboard:job_listing_list' %}
{% url 'dashboard:job_listing_create' %}
{% url 'dashboard:job_listing_detail' job.pk %}
{% url 'dashboard:job_listing_update' job.pk %}
{% url 'dashboard:job_listing_delete' job.pk %}
```

### Public URLs
```django
{% url 'website:job_listings' %}
{% url 'website:job_listing_detail' job.slug %}
{% url 'website:internship_listings' %}
```

---

## 📝 FORM RENDERING

### Option 1: Render all fields at once
```django
{{ form.as_p }}  {# Renders with <p> tags #}
{{ form.as_table }}  {# Renders as table #}
{{ form.as_ul }}  {# Renders as <ul> list #}
```

### Option 2: Manual field-by-field
```django
{% for field in form %}
  <div class="form-group">
    {{ field.label_tag }}
    {{ field }}
    {% if field.errors %}
      <div class="error">{{ field.errors }}</div>
    {% endif %}
  </div>
{% endfor %}
```

### Option 3: Custom styling per field
```django
<div class="form-group">
  {{ form.title.label_tag }}
  {{ form.title }}
  <small class="form-text text-muted">{{ form.title.help_text }}</small>
</div>
```

---

## 🔒 SECURITY CHECKLIST

- [ ] All forms have `{% csrf_token %}`
- [ ] Use `{{ content|escape }}` or `{{ content|safe }}` appropriately
- [ ] For HTML content from database: `{{ description|safe }}` (if from trusted source)
- [ ] Use Django template filters for user input
- [ ] No hardcoded IDs or secrets in templates

---

## 📋 TESTING CHECKLIST (Per Template)

After creating each template:

- [ ] View in browser at correct URL
- [ ] All forms submit successfully
- [ ] Pagination works
- [ ] Filters/search work correctly
- [ ] Links navigate to correct pages
- [ ] Mobile responsive
- [ ] No 404 or 500 errors
- [ ] CSS loads properly
- [ ] Dynamic content displays correctly

---

## 🚀 DEPLOYMENT CHECKLIST

Before going live:

- [ ] All 10 templates created
- [ ] All views tested with real data
- [ ] Admin interface customized (optional but recommended)
- [ ] Email notifications working (if implemented)
- [ ] Static files collected: `python manage.py collectstatic`
- [ ] Final `python manage.py check` passes
- [ ] Database backup taken
- [ ] Staging test complete

---

## 📚 REFERENCES

- Main template reference: `templates/dashboard_base.html`
- Form rendering docs: Django official docs
- Tailwind CSS: https://tailwindcss.com/docs
- Django templates: https://docs.djangoproject.com/en/5.0/topics/templates/

---

## ❓ COMMON ISSUES & SOLUTIONS

### Issue: Form not showing
**Solution:** Check that `form` is passed in context from view

### Issue: CSS not loading
**Solution:** Run `python manage.py collectstatic`

### Issue: 404 on URL
**Solution:** Check URL name matches `{% url %}` tag

### Issue: Images not showing
**Solution:** Check `{% static %}` tag is used correctly

### Issue: Pagination not working
**Solution:** Ensure `paginate_by` is set in view

---

## 📞 SUPPORT

**Need help?**
1. Check TEMPLATES_REQUIRED.md for detailed examples
2. Look at existing dashboard templates for patterns
3. Check Django documentation for template syntax
4. Run `python manage.py check` to find errors

---

## ✅ COMPLETION TRACKING

| Template | Status | Date | Notes |
|----------|--------|------|-------|
| job_applications_list.html | ⏳ | - | - |
| job_application_detail.html | ⏳ | - | - |
| job_application_confirm_delete.html | ⏳ | - | - |
| job_listings_list.html | ⏳ | - | - |
| job_listing_form.html | ⏳ | - | - |
| job_listing_detail.html | ⏳ | - | - |
| job_listing_confirm_delete.html | ⏳ | - | - |
| jobs/list.html | ⏳ | - | - |
| jobs/detail.html | ⏳ | - | - |
| careers/internships.html | ⏳ | - | - |

---

**Total Templates:** 10  
**Estimated Time:** 8-12 hours  
**Priority:** 🔴 CRITICAL - Required for feature release

---

*Checklist generated: 16 May 2026*  
*Project: CGA Backend*  
*Phase: Frontend Template Creation*
