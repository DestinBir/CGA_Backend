# TEMPLATES REQUIRED - Setup Guide

## Dashboard Templates Needed

### Careers Management
```
dashboard/careers/
├── job_applications_list.html        # List all job applications
├── job_application_detail.html       # View/edit single application  
├── job_application_confirm_delete.html # Confirm archive
├── job_listings_list.html            # List all job postings
├── job_listing_form.html             # Create/edit job listing
├── job_listing_detail.html           # View job with applications
└── job_listing_confirm_delete.html   # Confirm archive

quotes/
└── (templates likely already exist)

feedbacks/
├── list.html                         # List feedbacks
├── detail.html                       # View/approve/reject feedback
└── (templates likely exist)
```

### Content Templates
```
dashboard/content/
├── legal_form.html                   # Create/edit legal pages (likely exists)
├── legal_page_list.html              # List legal pages (likely exists)
└── legal_page_confirm_delete.html    # Confirm delete
```

---

## Website Public Templates

### Job Listings Public Pages
```
website/jobs/
├── list.html                         # Public job listings (with filters)
└── detail.html                       # Job detail with application form

website/careers/
└── internships.html                  # Internship listings view
```

---

## Template Features Reference

### dashboard/careers/job_applications_list.html
**Context:**
- `applications` (paginated list)
- `page_title`
- `total_applications`
- `new_applications`, `screening`, `interview`, `accepted`, `rejected`
- `unassigned`

**Features:**
- Filter by status, type, assignment
- Search by name/email/position
- Pagination
- Status badges
- Edit/delete buttons

---

### dashboard/careers/job_application_detail.html
**Context:**
- `application` (JobApplication object)
- `page_title`
- `staff_users` (for assignment dropdown)

**Features:**
- Display full application details
- CV download link
- Status update form
- Assignment dropdown
- Internal notes textarea
- Archive button

**Form Actions:**
- POST to same URL with `status`, `assigned_to`, or `notes`

---

### dashboard/careers/job_listings_list.html
**Context:**
- `jobs` (paginated list)
- `page_title`
- `total_jobs`
- `published_jobs`, `draft_jobs`, `closed_jobs`

**Features:**
- Filter by status, job type
- Search
- Create button
- Salary display
- Application count
- Edit/delete buttons
- Publish/unpublish toggle

---

### dashboard/careers/job_listing_form.html
**Context:**
- `form` (ModelForm for JobListing)
- `page_title`

**Fields:**
- Title, slug, description
- Job type, experience level
- Required skills (textarea)
- Location, remote flag
- Salary range
- Contact info
- Status
- Deadline

---

### dashboard/careers/job_listing_detail.html
**Context:**
- `job` (JobListing object)
- `page_title`
- `applications` (related JobApplications)
- `application_count`

**Features:**
- Job details display
- Application statistics
- Salary display helper
- List of recent applications
- Publish/archive buttons
- Edit button

---

### website/jobs/list.html
**Context:**
- `jobs` (paginated)
- `page_title`
- `total_jobs`
- `job_types` (for filter)
- `experience_levels` (for filter)

**Features:**
- Filter by job type
- Filter by experience level
- Filter by remote status
- Search
- Pagination
- Job cards with:
  - Title
  - Company/location
  - Job type badge
  - Salary range
  - Remote badge if applicable
  - Link to detail

---

### website/jobs/detail.html
**Context:**
- `job` (JobListing object)
- `page_title`
- `application_form` (JobApplicationForm)
- `related_jobs` (similar jobs)
- `application_count`

**Features:**
- Full job description
- Salary display
- Required skills list
- Team info
- Application form inline
- Related jobs sidebar
- Apply button

**Form Actions:**
- POST to same URL (JobApplicationForm)
- Shows success message with email confirmation

---

## Quick Start Template Creation

### Minimal Bootstrap Example (Job Applications List)
```django
{% extends 'dashboard_base.html' %}

{% block dashboard_content %}
    <div class="mb-6">
        <h1 class="text-3xl font-bold">{{ page_title }}</h1>
        <div class="mt-2 flex gap-4">
            <span class="badge">{{ total_applications }}</span>
            <span class="badge">New: {{ new_applications }}</span>
        </div>
    </div>

    <form method="get" class="mb-6">
        <input type="search" name="search" placeholder="Search..." class="input">
        <select name="status" class="select">
            <option value="">All Status</option>
            <option value="new">New</option>
            <option value="screening">Screening</option>
        </select>
        <button type="submit" class="btn">Filter</button>
    </form>

    <table class="w-full">
        <thead>
            <tr>
                <th>Name</th>
                <th>Position</th>
                <th>Status</th>
                <th>Actions</th>
            </tr>
        </thead>
        <tbody>
            {% for app in applications %}
            <tr>
                <td>{{ app.full_name }}</td>
                <td>{{ app.desired_position }}</td>
                <td><span class="badge">{{ app.get_status_display }}</span></td>
                <td>
                    <a href="{% url 'dashboard:job_application_detail' app.pk %}">View</a>
                    <a href="{% url 'dashboard:job_application_delete' app.pk %}">Archive</a>
                </td>
            </tr>
            {% endfor %}
        </tbody>
    </table>

    {% include 'pagination.html' %}
{% endblock %}
```

---

## Notes

1. **Use existing dashboard_base.html** for dashboard templates
2. **Use existing public_base.html** for public website templates
3. **CSS Classes** should match your Tailwind/CSS framework
4. **Pagination** - include your existing pagination.html template
5. **Permissions** - Views already have access control mixins

---

## Implementation Order

1. ✅ Dashboard application list (most basic)
2. ✅ Dashboard application detail  
3. ✅ Dashboard job listing list
4. ✅ Dashboard job listing form
5. ⏳ Dashboard job listing detail
6. ⏳ Public jobs list page
7. ⏳ Public job detail page (with apply form)
8. ⏳ Public internships list

---

**Total Templates Needed:** ~14-16 files  
**Estimated Creation Time:** 2-3 hours  
**Difficulty:** Easy to Medium

---

*This guide was auto-generated. See IMPLEMENTATION_PROGRESS.md for implementation details.*
