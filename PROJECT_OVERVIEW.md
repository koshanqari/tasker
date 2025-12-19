# TaskChime Project Overview

## Project Summary
TaskChime is a comprehensive task management and collaboration platform built with FastAPI (Python) backend and React frontend. It provides workspace-based task management with features including analytics, notifications, billing/subscriptions, blog management, and admin capabilities.

## Architecture

### Tech Stack

#### Backend
- **Framework**: FastAPI 0.110.1
- **Database**: SQLite (default) / MySQL (via SQLAlchemy)
- **ORM**: SQLAlchemy 2.0+
- **Authentication**: Session-based with cookies, Google OAuth support
- **Payment Processing**: Razorpay, PayPal, Zoho Billing
- **Email**: SendGrid
- **SMS**: Twilio
- **Scheduler**: APScheduler (for reminders and notifications)
- **File Storage**: Local filesystem (`/app/uploads`)

#### Frontend
- **Framework**: React 19.0.0
- **Routing**: React Router DOM 7.5.1
- **UI Components**: Radix UI components (shadcn/ui style)
- **Styling**: Tailwind CSS
- **HTTP Client**: Axios
- **Rich Text Editor**: React Quill
- **Form Handling**: React Hook Form with Zod validation
- **Notifications**: Sonner (toast notifications)
- **Build Tool**: Create React App with CRACO

## Project Structure

```
TaskChime/
├── backend/
│   ├── server.py          # Main FastAPI application (13,205 lines)
│   ├── requirements.txt   # Python dependencies
│   ├── taskchime.db      # SQLite database
│   └── uploads/          # Uploaded files (banners, logos)
│       ├── banners/
│       └── logos/
│
├── frontend/
│   ├── src/
│   │   ├── App.js        # Main React application (22,927 lines)
│   │   ├── index.js      # Entry point
│   │   ├── components/
│   │   │   ├── NewHomepage.js
│   │   │   ├── WorkspaceAnalyticsPage.js
│   │   │   ├── MemberPerformanceAnalyticsPage.js
│   │   │   ├── WorkspaceDropdown.js
│   │   │   └── ui/       # Reusable UI components (shadcn/ui)
│   │   ├── contexts/
│   │   │   └── UserPreferencesContext.js
│   │   ├── hooks/
│   │   │   └── use-toast.js
│   │   ├── lib/
│   │   │   └── utils.js
│   │   └── utils/
│   │       └── dateTimeUtils.js
│   ├── public/
│   │   ├── index.html
│   │   └── _redirects
│   └── package.json
│
└── tests/                # Test files (many test scripts in root)
```

## Database Models (28 Models)

### Core Models
1. **User** - User accounts with email, name, phone, session tokens, admin flag
2. **Workspace** - Workspaces with name, slug, owner, timezone, customization (banner, colors)
3. **Member** - Workspace membership with roles (ADMIN, MANAGER, MEMBER) and status
4. **Task** - Tasks with status, priority, due dates, assignees, templates
5. **TaskAssignee** - Many-to-many relationship between tasks and assignees
6. **TaskTemplate** - Reusable task templates with categories

### Subscription & Billing
7. **WorkspacePlan** - Workspace subscription plans (FREE, PRO, PREMIUM)
8. **WorkspaceSubscription** - Active subscriptions with payment provider info
9. **PaymentTransaction** - Payment transaction history
10. **PlanConfiguration** - Plan limits and features configuration

### Notifications
11. **NotificationEvent** - Event types (task_created, task_completed, etc.)
12. **NotificationTemplate** - Email/SMS templates with variables
13. **NotificationRule** - Rules for when/how to send notifications
14. **NotificationMessage** - Sent notification history
15. **ReminderSchedule** - Scheduled reminders for tasks

### Features
16. **Referral** - Referral system with rewards
17. **WorkspaceInvitation** - Workspace invitation system
18. **UserPreference** - User preferences (timezone, notifications, etc.)
19. **UsageStat** - Workspace usage statistics
20. **ContactList** - User contact lists
21. **WorkspaceTemplatePreference** - Workspace-level template preferences
22. **WorkspaceSpecialUpdateSetting** - Special update notification settings

### Admin & Content
23. **AdminSetting** - Admin configuration settings
24. **BlogPost** - Blog posts with SEO, categories, featured status
25. **BlogCategory** - Blog categories
26. **BlogPostCategory** - Many-to-many blog post categories
27. **FeatureImage** - Feature images for homepage/blog
28. **EmailTemplate** - Email templates

## Key Features

### 1. Authentication & Authorization
- Google OAuth integration
- Mobile OTP authentication (Twilio)
- Email verification
- Session-based authentication with cookies
- Admin authentication (separate admin_token)
- Protected routes (user and admin)

### 2. Workspace Management
- Create/delete workspaces
- Workspace customization:
  - Banner image upload
  - Custom workspace color
  - Custom header color
- Workspace slug-based routing
- Member management (invite, remove, role assignment)
- Workspace-specific analytics

### 3. Task Management
- Create, update, delete tasks
- Task statuses: PENDING, IN_PROGRESS, DUE_SOON, OVERDUE, COMPLETED, CANCELED
- Priorities: LOW, MEDIUM, HIGH
- Multiple assignees per task
- Task templates with categories
- Task filtering (assigned to me, assigned by me, all)
- Due date management with timezone support

### 4. Subscription & Billing
- Three plans: FREE, PRO, PREMIUM
- Plan limits:
  - Free: 3 tasks, 1 workspace, 1 member
  - Pro/Premium: Higher limits
- Payment providers:
  - Razorpay
  - PayPal
  - Zoho Billing
- Subscription management (create, cancel, upgrade/downgrade)
- Webhook handling for payment events
- Automatic plan expiration processing

### 5. Analytics
- Personal analytics (user-level)
- Workspace analytics (workspace-level)
- Member performance analytics
- Metrics tracked:
  - Task completion rates
  - Task creation trends
  - Member activity
  - Workspace statistics
  - Time-based analytics (daily, weekly, monthly)

### 6. Notification System
- Multi-channel notifications:
  - Email (SendGrid)
  - SMS (Twilio)
  - WhatsApp (planned)
- Event-driven notifications:
  - Task created/completed/updated
  - Invitation sent/accepted
  - Reminder notifications
- Notification rules and templates
- Digest notifications (daily, weekly)
- Notification history tracking

### 7. Referral System
- Referral code generation
- Email-based referrals
- Reward tracking ($100 for 5 successful referrals)
- Referral status management
- Admin referral management

### 8. Blog System
- Blog post creation/editing
- SEO optimization (meta tags, descriptions)
- Categories and tags
- Featured posts
- Reading time calculation
- Admin blog management

### 9. Admin Dashboard
- Admin login (`/adminfqz`)
- Admin settings management
- User management (view, toggle status, bulk actions)
- Workspace management (upgrade/downgrade plans)
- Analytics dashboard
- Notification system management
- Blog management
- Feature image management
- Plan configuration management
- Referral management

### 10. Task Templates
- Pre-defined task templates
- Categories and subcategories
- Workspace-specific template preferences
- Template-based task creation

## API Endpoints (164+ endpoints)

### Authentication
- `GET /api/profile` - Get current user profile
- `POST /api/logout` - Logout
- `POST /api/auth/google/callback` - Google OAuth callback
- `POST /api/auth/mobile/send-otp` - Send mobile OTP
- `POST /api/auth/mobile/verify-otp` - Verify mobile OTP
- `POST /api/auth/email/send-verification` - Send email verification
- `POST /api/auth/email/verify-code` - Verify email code

### Workspaces
- `GET /api/workspaces` - List user's workspaces
- `POST /api/workspaces` - Create workspace
- `DELETE /api/workspaces/{workspace_slug}` - Delete workspace
- `GET /api/workspaces/{workspace_slug}/members` - Get workspace members
- `POST /api/workspaces/{workspace_slug}/invite` - Invite member
- `PUT /api/workspaces/{workspace_slug}/color` - Update workspace colors
- `POST /api/workspaces/{workspace_slug}/upload-banner` - Upload banner
- `DELETE /api/workspaces/{workspace_slug}/banner` - Delete banner

### Tasks
- `GET /api/workspaces/{workspace_slug}/tasks` - List tasks
- `GET /api/workspaces/{workspace_slug}/tasks/assigned-to-me` - Tasks assigned to me
- `GET /api/workspaces/{workspace_slug}/tasks/assigned-by-me` - Tasks assigned by me
- `GET /api/workspaces/{workspace_slug}/tasks/{task_id}` - Get task
- `POST /api/workspaces/{workspace_slug}/tasks` - Create task
- `PUT /api/workspaces/{workspace_slug}/tasks/{task_id}` - Update task
- `DELETE /api/workspaces/{workspace_slug}/tasks/{task_id}` - Delete task

### Subscriptions
- `POST /api/workspaces/{workspace_slug}/create-payment-order` - Create payment order
- `POST /api/workspaces/{workspace_slug}/verify-payment` - Verify payment
- `POST /api/workspaces/{workspace_slug}/create-subscription` - Create subscription
- `POST /api/workspaces/{workspace_slug}/cancel-subscription` - Cancel subscription
- `GET /api/workspaces/{workspace_slug}/subscription` - Get subscription
- `POST /api/webhook/razorpay/subscription` - Razorpay webhook
- `POST /api/webhook/zoho-billing` - Zoho billing webhook

### Analytics
- `GET /api/analytics/{workspace_slug}` - Workspace analytics
- `GET /api/analytics/personal` - Personal analytics (frontend route)

### Admin
- `POST /api/admin/login` - Admin login
- `GET /api/admin/dashboard` - Admin dashboard
- `GET /api/admin/analytics` - Admin analytics
- `GET /api/admin/users` - List users
- `GET /api/admin/user-workspaces` - User workspaces
- `POST /api/admin/upgrade-workspace/{workspace_slug}` - Upgrade workspace
- `POST /api/admin/downgrade-workspace/{workspace_slug}` - Downgrade workspace
- `GET /api/admin/settings` - Get admin settings
- `PUT /api/admin/settings` - Update admin settings

### Blog
- `GET /api/blog/posts` - List blog posts
- `GET /api/blog/featured` - Get featured post
- `GET /api/blog/posts/{slug}` - Get blog post
- `POST /api/admin/blog/posts` - Create blog post (admin)
- `PUT /api/admin/blog/posts/{post_id}` - Update blog post (admin)
- `DELETE /api/admin/blog/posts/{post_id}` - Delete blog post (admin)

### Notifications
- `POST /api/notify` - Send notification
- `GET /api/admin/notification-events` - List notification events
- `GET /api/admin/notification-templates` - List templates
- `GET /api/admin/notification-rules` - List rules
- `GET /api/admin/notification-messages` - Notification history

### Referrals
- `POST /api/referrals` - Create referral
- `GET /api/referrals` - List user's referrals
- `GET /api/referrals/stats` - Referral statistics
- `DELETE /api/referrals/{referral_id}` - Delete referral
- `POST /api/referrals/submit-emails` - Bulk create referrals

### Task Templates
- `GET /api/task-templates` - List templates
- `GET /api/task-templates/{template_id}` - Get template
- `POST /api/task-templates` - Create template
- `PUT /api/task-templates/{template_id}` - Update template
- `DELETE /api/task-templates/{template_id}` - Delete template

## Frontend Routes

### Public Routes
- `/` - Homepage
- `/new-homepage` - New homepage
- `/auth/callback` - OAuth callback handler
- `/onboarding` - Referral onboarding

### Protected Routes (User)
- `/dashboard` - Main dashboard
- `/settings` - User settings
- `/analytics/personal` - Personal analytics
- `/analytics/workspace` - Workspace analytics
- `/analytics/member-performance` - Member performance analytics

### Admin Routes
- `/adminfqz` - Admin dashboard
- `/admin/blog-management` - Blog management
- `/admin/homepage-management` - Homepage management

## Key Utilities & Helpers

### Backend
- `get_current_user()` - Get authenticated user from session
- `get_workspace_member()` - Get user's membership in workspace
- `check_task_limit()` - Check if workspace can create more tasks
- `check_member_limit()` - Check if workspace can add more members
- `get_plan_limits()` - Get plan configuration limits
- `generate_slug()` - Generate URL-friendly slugs
- `calculate_reading_time()` - Calculate blog post reading time

### Frontend
- `dateTimeUtils.js` - Date/time formatting and timezone utilities
- `UserPreferencesContext` - User preferences context
- Error boundary for production error handling

## Configuration

### Environment Variables (Backend)
- `DATABASE_URL` - Database connection string
- `CORS_ORIGINS` - Allowed CORS origins
- Google OAuth credentials
- SendGrid API key
- Twilio credentials
- Razorpay credentials
- Zoho Billing credentials
- Admin settings stored in database

### Environment Variables (Frontend)
- `REACT_APP_BACKEND_URL` - Backend API URL

## Deployment

### Backend
- FastAPI with Uvicorn
- Runs on port 8001
- Static file serving for uploads (`/app/uploads`)
- CORS configured for frontend communication

### Frontend
- React app built with Create React App
- Served as static files
- React Router for client-side routing
- Netlify redirects configured (`_redirects` file)

## Testing
- Extensive test files in root directory (200+ test scripts)
- Tests cover:
  - Authentication flows
  - Task creation/management
  - Workspace operations
  - Analytics
  - Admin functionality
  - Billing/subscriptions
  - Notifications
  - Blog system
  - Referrals

## Key Design Patterns

1. **Session-based Authentication** - Uses HTTP-only cookies for session management
2. **Workspace-based Multi-tenancy** - All resources scoped to workspaces
3. **Role-based Access Control** - ADMIN, MANAGER, MEMBER roles
4. **Event-driven Notifications** - Notification system based on events
5. **Plan-based Feature Gating** - Features limited by subscription plan
6. **Template System** - Reusable task templates
7. **Admin Settings** - Database-driven configuration

## Notable Features

1. **Timezone Support** - Full timezone handling for dates/times
2. **Rich Text Editor** - React Quill for task descriptions
3. **File Uploads** - Banner and logo uploads with validation
4. **Scheduled Jobs** - APScheduler for reminders and notifications
5. **Webhook Integration** - Payment provider webhooks
6. **SEO Optimization** - Blog posts with SEO metadata
7. **Analytics Dashboard** - Comprehensive analytics for users and workspaces
8. **Referral Rewards** - Automated referral reward system

## Database Schema Highlights

- UUID primary keys for all models
- Timezone-aware timestamps
- Soft deletes (status fields)
- Foreign key relationships with cascading
- Indexes on frequently queried fields (email, slug, etc.)
- JSON fields for flexible data storage

## Security Features

- Session token expiration
- HTTP-only cookies
- CORS protection
- Admin authentication separate from user auth
- File upload validation
- SQL injection protection (SQLAlchemy ORM)
- Input validation (Pydantic models)

