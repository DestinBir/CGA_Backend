# CGA Dashboard - Component Guide

## Dashboard Layout Structure

```
┌─────────────────────────────────────────────────────────┐
│  HERO SECTION                                            │
│  Welcome message + Date + System Status                  │
└─────────────────────────────────────────────────────────┘

┌────────┬────────┬────────┬────────┬────────────────────┐
│ Clients│Projects│Revenue │Partners│   Services         │
│   0    │   0    │  $0    │   0    │       0            │
└────────┴────────┴────────┴────────┴────────────────────┘

┌──────────────────────────────┬──────────────────────────┐
│  REVENUE CHART               │  PROJECT STATUS CHART    │
│  (Line Graph - 7 days)       │  (Doughnut)              │
│  Monday-Sunday               │  In Progress / Complete  │
│  with trend data             │  / Pending               │
└──────────────────────────────┴──────────────────────────┘

┌──────────────────────┬────────────────────────────────────┐
│ QUICK ACTIONS        │  RECENT PROJECTS                   │
│ + New Client         │  • Project 1                       │
│ + New Project        │  • Project 2                       │
│ + New Service        │  • Project 3 (with gradient)       │
│ + New Invoice        │  • Project 4 (status badges)       │
│                      │  → View all                        │
└──────────────────────┴────────────────────────────────────┘

┌──────────────────────────────┬──────────────────────────┐
│  NEW MESSAGES                │  SYSTEM ALERTS           │
│  • Message 1                 │  ⚠️  High alert          │
│  • Message 2                 │  ⚠️  Medium alert        │
│  • Message 3 (clipped)       │  ℹ️  Info alert          │
│  • Message 4                 │  ✅ No alerts            │
│  → View all                  │  → View all              │
└──────────────────────────────┴──────────────────────────┘
```

## Component Breakdown

### 1. Statistics Cards (5-column grid)
- **Total Clients**: Blue icon, shows total clients count
- **Projets Actifs**: Purple icon, shows active projects
- **Revenus Mensuels**: Green icon, shows monthly revenue in dollars
- **Partenaires**: Orange icon, shows partner count
- **Services**: Yellow icon, shows available services

Each card has:
- Large number (3xl bold)
- Subtitle text
- Colored icon box
- Hover effect (shadow + border color change)

### 2. Charts Section (2-column grid)

#### Revenue Chart
- **Type**: Line chart with area fill
- **Data**: 7-day period
- **Features**:
  - Smooth curve interpolation
  - Dollar formatting on Y-axis
  - Point markers with hover
  - Period selector buttons (7d, 30d, 90d)

#### Projects Chart
- **Type**: Doughnut chart
- **Labels**: En cours, Complétés, En attente
- **Colors**: Blue, Green, Orange
- **Features**:
  - Legend at bottom
  - Responsive sizing
  - Status breakdown

### 3. Quick Actions
- 4 action buttons with:
  - Color-coded icons (blue, purple, orange, green)
  - Hover animations
  - Arrow indicator
  - Links to creation pages

### 4. Recent Projects
- Shows up to 5 recent projects
- Displays:
  - Gradient avatar with first letter
  - Project name
  - Client name
  - Status badge (green/blue/yellow/gray)
- Hover effect for interactivity
- "View all" link

### 5. New Messages
- Message preview cards
- Shows:
  - Avatar with initials
  - Contact name
  - Time since sent
  - Subject line
  - Preview of message (2-line clamp)
- Empty state message

### 6. System Alerts
- Color-coded by severity:
  - **Red**: High priority (border-left red, bg-red-50)
  - **Yellow**: Medium priority (border-left yellow, bg-yellow-50)
  - **Blue**: Info (border-left blue, bg-blue-50)
- Each alert shows:
  - Icon matching severity
  - Title
  - Description text
  - Empty state when no alerts

## Responsive Breakpoints

### Mobile (< 640px)
```
- Single column layout
- Hero section stacks vertically
- All grids become single column
- Full-width cards
- Charts maintain aspect ratio
```

### Tablet (640px - 1024px)
```
- 2-column grid for statistics
- Charts stack vertically
- Content sections full width
- Actions in 1 column
```

### Desktop (> 1024px)
```
- 5-column grid for statistics
- 2-column charts side-by-side
- 3-column layout (actions + projects + messages/alerts)
- All sections at full width
```

## Styling Classes

### Cards
- `rounded-xl` - Border radius
- `border border-gray-200` - Light border
- `bg-white` - White background
- `p-6` - Padding
- `shadow-sm` - Subtle shadow
- `hover:shadow-md` - Hover effect

### Colors
- **Primary**: Blue (#3B82F6)
- **Success**: Green (#10B981)
- **Warning**: Yellow (#F59E0B)
- **Error**: Red (#EF4444)
- **Neutral**: Gray scale

### Typography
- **Page title**: `text-3xl font-bold`
- **Section heading**: `text-lg font-bold`
- **Stat label**: `text-sm font-medium text-gray-500`
- **Stat value**: `text-3xl font-bold text-gray-900`

## Data Binding

### From Django Template Variables
- `{{ total_clients }}` - Total clients count
- `{{ active_projects }}` - Active projects count
- `{{ monthly_revenue }}` - Monthly revenue (dollar format)
- `{{ total_partners }}` - Total partners
- `{{ total_services }}` - Services count
- `{{ recent_projects }}` - List of recent projects
- `{{ new_contacts }}` - New contact messages
- `{{ risk_alerts }}` - System alerts

### Chart Data
- **Revenue**: Hardcoded 7-day sample data (pulled from template data in future)
- **Projects**: Uses `active_projects` value from context

## JavaScript (Chart.js)

### Revenue Chart Configuration
```javascript
{
  type: 'line',
  data: { labels, datasets },
  options: {
    responsive: true,
    maintainAspectRatio: false,
    scales: { x: {}, y: {} }
  }
}
```

### Projects Chart Configuration
```javascript
{
  type: 'doughnut',
  data: { labels, datasets },
  options: {
    responsive: true,
    plugins: { legend: {} }
  }
}
```

## CSS Custom Styles

### Line Clamp (for message preview)
```css
.line-clamp-2 {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
```

## Future Enhancements

1. **Make Charts Dynamic**
   - Connect to actual database data
   - Implement date range filtering
   - Add real-time updates

2. **Additional Pages**
   - Apply same design to all dashboard pages
   - Consistent component library

3. **Customization**
   - Theme selector (light/dark/custom)
   - Layout customization
   - Widget reordering

4. **Analytics**
   - More chart types (bar, radar, etc.)
   - Advanced filtering
   - Export capabilities

5. **Performance**
   - Lazy load charts
   - Pagination for lists
   - Caching strategies
