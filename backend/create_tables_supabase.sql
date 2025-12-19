-- PostgreSQL CREATE TABLE statements for Supabase
-- Run this in Supabase SQL Editor: https://supabase.com/dashboard/project/pfxayxyujjyidyheuerw/sql/new
-- Then run: python3 migrate_to_supabase_rest.py

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Users table
CREATE TABLE IF NOT EXISTS users (
    id VARCHAR(36) PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    phone VARCHAR(20) UNIQUE,
    password_hash TEXT,
    picture VARCHAR(500),
    session_token VARCHAR(500),
    session_expires_at TIMESTAMPTZ,
    is_admin BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_users_phone ON users(phone);

-- Workspaces table
CREATE TABLE IF NOT EXISTS workspaces (
    id VARCHAR(36) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    slug VARCHAR(255) NOT NULL UNIQUE,
    owner_user_id VARCHAR(36) NOT NULL REFERENCES users(id),
    timezone VARCHAR(50) DEFAULT 'UTC',
    locale VARCHAR(10) DEFAULT 'en',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    total_members_ever_added INTEGER DEFAULT 1,
    banner_image_url VARCHAR(500),
    workspace_color VARCHAR(7),
    header_color VARCHAR(7)
);

CREATE INDEX IF NOT EXISTS idx_workspaces_slug ON workspaces(slug);

-- Members table
CREATE TABLE IF NOT EXISTS members (
    id VARCHAR(36) PRIMARY KEY,
    workspace_id VARCHAR(36) NOT NULL REFERENCES workspaces(id),
    user_id VARCHAR(36) NOT NULL REFERENCES users(id),
    email VARCHAR(255) NOT NULL,
    display_name VARCHAR(255),
    whatsapp VARCHAR(20),
    role VARCHAR(7),
    status VARCHAR(9),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Tasks table
CREATE TABLE IF NOT EXISTS tasks (
    id VARCHAR(36) PRIMARY KEY,
    workspace_id VARCHAR(36) NOT NULL REFERENCES workspaces(id),
    title VARCHAR(100) NOT NULL,
    description TEXT,
    status VARCHAR(11) DEFAULT 'pending',
    due_at TIMESTAMPTZ,
    priority VARCHAR(6) DEFAULT 'medium',
    archived BOOLEAN DEFAULT FALSE,
    assignee_email VARCHAR(255),
    assignee_user_id VARCHAR(36) REFERENCES users(id),
    created_by_user_id VARCHAR(36) NOT NULL REFERENCES users(id),
    reminder_plan VARCHAR(8) DEFAULT 'none',
    reminder_config TEXT,
    reminder_enabled BOOLEAN DEFAULT TRUE,
    reminder_offset_days INTEGER DEFAULT 0,
    reminder_offset_hours INTEGER DEFAULT 0,
    recurring_type VARCHAR(20) DEFAULT 'none',
    recurring_interval INTEGER DEFAULT 1,
    last_reminder_sent TIMESTAMPTZ,
    next_reminder_due TIMESTAMPTZ,
    stop_reminder_after_days INTEGER,
    reminder_count INTEGER DEFAULT 0,
    max_reminder_count INTEGER,
    review_rating INTEGER,
    review_comment VARCHAR(160),
    acceptance_state VARCHAR(8) DEFAULT 'none',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    status_changed_at TIMESTAMPTZ DEFAULT NOW(),
    tags TEXT,
    special_update_recipients TEXT,
    resources TEXT,
    location_reminder_enabled BOOLEAN DEFAULT FALSE,
    location_latitude FLOAT,
    location_longitude FLOAT,
    location_address VARCHAR(500),
    location_radius INTEGER DEFAULT 100,
    completed_at TIMESTAMPTZ,
    notification_preferences VARCHAR(500)
);

-- Task Assignees table
CREATE TABLE IF NOT EXISTS task_assignees (
    id VARCHAR(36) PRIMARY KEY,
    task_id VARCHAR(36) NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    assignee_user_id VARCHAR(36) REFERENCES users(id),
    assignee_email VARCHAR(255) NOT NULL,
    assignee_whatsapp VARCHAR(20),
    is_invited BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Task Templates table
CREATE TABLE IF NOT EXISTS task_templates (
    id VARCHAR(36) PRIMARY KEY,
    workspace_id VARCHAR(36) REFERENCES workspaces(id),
    category VARCHAR(100) NOT NULL,
    subcategory VARCHAR(100) NOT NULL,
    template_name VARCHAR(255) NOT NULL,
    default_title VARCHAR(100) NOT NULL,
    default_description TEXT,
    default_priority VARCHAR(6),
    is_global BOOLEAN DEFAULT FALSE,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- User Preferences table
CREATE TABLE IF NOT EXISTS user_preferences (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL UNIQUE REFERENCES users(id),
    default_workspace_id VARCHAR(36) REFERENCES workspaces(id),
    default_tab VARCHAR(14),
    notify_digest VARCHAR(6),
    last_active_at TIMESTAMPTZ,
    account_plan VARCHAR(7) DEFAULT 'FREE',
    auto_upgrade_workspaces BOOLEAN DEFAULT FALSE,
    pro_expires_at TIMESTAMPTZ,
    auto_downgrade_enabled BOOLEAN DEFAULT FALSE,
    notification_preferences VARCHAR(500),
    timezone VARCHAR(50) DEFAULT 'UTC',
    language VARCHAR(10) DEFAULT 'en',
    date_format VARCHAR(20) DEFAULT 'MM/DD/YYYY',
    time_format VARCHAR(10) DEFAULT '12'
);

-- Workspace Plans table
CREATE TABLE IF NOT EXISTS workspace_plans (
    id VARCHAR(36) PRIMARY KEY,
    workspace_id VARCHAR(36) NOT NULL REFERENCES workspaces(id),
    plan VARCHAR(7),
    status VARCHAR(8),
    started_at TIMESTAMPTZ,
    owner_user_id VARCHAR(36) NOT NULL REFERENCES users(id),
    payment_provider VARCHAR(12),
    subscription_id VARCHAR(255),
    next_billing_date TIMESTAMPTZ,
    monthly_price INTEGER,
    zoho_subscription_id VARCHAR(255),
    razorpay_subscription_id VARCHAR(255),
    ended_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Workspace Subscriptions table
CREATE TABLE IF NOT EXISTS workspace_subscriptions (
    id VARCHAR(36) PRIMARY KEY,
    workspace_id VARCHAR(36) NOT NULL REFERENCES workspaces(id),
    razorpay_subscription_id VARCHAR(255) NOT NULL UNIQUE,
    razorpay_plan_id VARCHAR(255) NOT NULL,
    plan VARCHAR(7) NOT NULL,
    status VARCHAR(50),
    billing_cycle VARCHAR(20),
    amount INTEGER NOT NULL,
    currency VARCHAR(3) DEFAULT 'INR',
    current_period_start TIMESTAMPTZ,
    current_period_end TIMESTAMPTZ,
    next_billing_date TIMESTAMPTZ,
    cancelled_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Payment Transactions table
CREATE TABLE IF NOT EXISTS payment_transactions (
    id VARCHAR(36) PRIMARY KEY,
    workspace_id VARCHAR(36) NOT NULL REFERENCES workspaces(id),
    user_id VARCHAR(36) NOT NULL REFERENCES users(id),
    provider VARCHAR(12) NOT NULL,
    external_transaction_id VARCHAR(255),
    amount INTEGER NOT NULL,
    currency VARCHAR(3) DEFAULT 'INR',
    status VARCHAR(50),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Referrals table
CREATE TABLE IF NOT EXISTS referrals (
    id VARCHAR(36) PRIMARY KEY,
    referrer_user_id VARCHAR(36) NOT NULL REFERENCES users(id),
    referral_code VARCHAR(255) NOT NULL UNIQUE,
    referee_email VARCHAR(255) NOT NULL,
    referee_mobile VARCHAR(20) NOT NULL,
    referral_link VARCHAR(500) NOT NULL,
    referee_user_id VARCHAR(36) REFERENCES users(id),
    signup_date TIMESTAMPTZ,
    subscription_date TIMESTAMPTZ,
    reward_due_date TIMESTAMPTZ,
    status VARCHAR(11),
    reward_amount FLOAT,
    reward_paid BOOLEAN DEFAULT FALSE,
    reward_paid_date TIMESTAMPTZ,
    admin_notes TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Usage Stats table
CREATE TABLE IF NOT EXISTS usage_stats (
    id VARCHAR(36) PRIMARY KEY,
    workspace_id VARCHAR(36) NOT NULL UNIQUE REFERENCES workspaces(id),
    created_task_count INTEGER DEFAULT 0,
    last_reset_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Notification Events table
CREATE TABLE IF NOT EXISTS notification_events (
    id VARCHAR(36) PRIMARY KEY,
    workspace_id VARCHAR(36) NOT NULL REFERENCES workspaces(id),
    event_key VARCHAR(100) NOT NULL,
    description VARCHAR(255) NOT NULL,
    category VARCHAR(9),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Notification Templates table
CREATE TABLE IF NOT EXISTS notification_templates (
    id VARCHAR(36) PRIMARY KEY,
    workspace_id VARCHAR(36) NOT NULL REFERENCES workspaces(id),
    provider VARCHAR(10) NOT NULL,
    channel VARCHAR(8) NOT NULL,
    template_identifier VARCHAR(255) NOT NULL,
    template_name VARCHAR(255) NOT NULL,
    language VARCHAR(10),
    required_fields JSONB,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Notification Rules table
CREATE TABLE IF NOT EXISTS notification_rules (
    id VARCHAR(36) PRIMARY KEY,
    workspace_id VARCHAR(36) NOT NULL REFERENCES workspaces(id),
    event_id VARCHAR(36) NOT NULL REFERENCES notification_events(id),
    priority INTEGER,
    channel VARCHAR(8) NOT NULL,
    provider VARCHAR(10) NOT NULL,
    template_id VARCHAR(36) NOT NULL REFERENCES notification_templates(id),
    dedupe_window_sec INTEGER,
    rate_limit_per_user_per_hour INTEGER,
    quiet_hours JSONB,
    fallback_chain JSONB,
    enabled BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Notification Messages table
CREATE TABLE IF NOT EXISTS notification_messages (
    id VARCHAR(36) PRIMARY KEY,
    workspace_id VARCHAR(36) NOT NULL REFERENCES workspaces(id),
    event_key VARCHAR(100) NOT NULL,
    user_id VARCHAR(36) REFERENCES users(id),
    recipient VARCHAR(255) NOT NULL,
    channel VARCHAR(8) NOT NULL,
    provider VARCHAR(10) NOT NULL,
    template_identifier VARCHAR(255) NOT NULL,
    payload_json JSONB,
    status VARCHAR(7),
    error_message TEXT,
    sent_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Reminder Schedules table
CREATE TABLE IF NOT EXISTS reminder_schedules (
    id VARCHAR(36) PRIMARY KEY,
    event_type VARCHAR(20) NOT NULL,
    reference_id VARCHAR(36) NOT NULL,
    recipient_email VARCHAR(255) NOT NULL,
    reminder_stage INTEGER NOT NULL,
    scheduled_at TIMESTAMPTZ NOT NULL,
    sent_at TIMESTAMPTZ,
    is_sent BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Admin Settings table
CREATE TABLE IF NOT EXISTS admin_settings (
    id VARCHAR(36) PRIMARY KEY,
    key VARCHAR(255) NOT NULL UNIQUE,
    value TEXT,
    category VARCHAR(100),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Email Templates table
CREATE TABLE IF NOT EXISTS email_templates (
    id VARCHAR(36) PRIMARY KEY,
    template_name VARCHAR(100) NOT NULL,
    template_type VARCHAR(50) NOT NULL,
    subject VARCHAR(255) NOT NULL,
    html_content TEXT NOT NULL,
    text_content TEXT,
    variables JSONB,
    is_active BOOLEAN DEFAULT TRUE,
    is_default BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Workspace Invitations table
CREATE TABLE IF NOT EXISTS workspace_invitations (
    id VARCHAR(36) PRIMARY KEY,
    workspace_id VARCHAR(36) NOT NULL REFERENCES workspaces(id),
    email VARCHAR(255) NOT NULL,
    invited_by_user_id VARCHAR(36) NOT NULL REFERENCES users(id),
    role VARCHAR(7),
    status VARCHAR(9),
    invitation_token VARCHAR(255) NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    accepted_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Workspace Special Update Settings table
CREATE TABLE IF NOT EXISTS workspace_special_update_settings (
    id VARCHAR(36) PRIMARY KEY,
    workspace_id VARCHAR(36) NOT NULL REFERENCES workspaces(id),
    notify_on_status_change BOOLEAN DEFAULT FALSE,
    notify_on_priority_change BOOLEAN DEFAULT FALSE,
    notify_on_deadline_change BOOLEAN DEFAULT FALSE,
    notify_on_new_comments BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Workspace Template Preferences table
CREATE TABLE IF NOT EXISTS workspace_template_preferences (
    id VARCHAR(36) PRIMARY KEY,
    workspace_id VARCHAR(36) NOT NULL REFERENCES workspaces(id),
    use_global_templates BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Blog Posts table
CREATE TABLE IF NOT EXISTS blog_posts (
    id VARCHAR(36) PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    slug VARCHAR(250) NOT NULL UNIQUE,
    content TEXT NOT NULL,
    excerpt VARCHAR(300),
    status VARCHAR(20) DEFAULT 'draft',
    author_id VARCHAR(36) REFERENCES users(id),
    featured_image VARCHAR(500),
    is_featured BOOLEAN DEFAULT FALSE,
    tags TEXT,
    meta_title VARCHAR(60),
    meta_description VARCHAR(160),
    h1_tag VARCHAR(200),
    schema_markup TEXT,
    canonical_url VARCHAR(500),
    og_title VARCHAR(60),
    og_description VARCHAR(160),
    og_image VARCHAR(500),
    og_type VARCHAR(20) DEFAULT 'article',
    twitter_title VARCHAR(60),
    twitter_description VARCHAR(160),
    twitter_image VARCHAR(500),
    twitter_card VARCHAR(20) DEFAULT 'summary_large_image',
    view_count INTEGER DEFAULT 0,
    reading_time INTEGER,
    published_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Blog Categories table
CREATE TABLE IF NOT EXISTS blog_categories (
    id VARCHAR(36) PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    slug VARCHAR(120) NOT NULL UNIQUE,
    description VARCHAR(300),
    meta_title VARCHAR(60),
    meta_description VARCHAR(160),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Blog Post Categories table
CREATE TABLE IF NOT EXISTS blog_post_categories (
    id VARCHAR(36) PRIMARY KEY,
    post_id VARCHAR(36) NOT NULL REFERENCES blog_posts(id) ON DELETE CASCADE,
    category_id VARCHAR(36) NOT NULL REFERENCES blog_categories(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Contact Lists table
CREATE TABLE IF NOT EXISTS contact_lists (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL REFERENCES users(id),
    name VARCHAR(255) NOT NULL,
    email VARCHAR(255),
    whatsapp VARCHAR(20),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Feature Images table
CREATE TABLE IF NOT EXISTS feature_images (
    id VARCHAR(36) PRIMARY KEY,
    position INTEGER NOT NULL,
    title VARCHAR(100) NOT NULL,
    description VARCHAR(300),
    image_url VARCHAR(500),
    alt_text VARCHAR(200),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Plan Configurations table
CREATE TABLE IF NOT EXISTS plan_configurations (
    id VARCHAR(36) PRIMARY KEY,
    plan_name VARCHAR(50) NOT NULL UNIQUE,
    display_name VARCHAR(100) NOT NULL,
    max_members INTEGER NOT NULL,
    max_workspaces INTEGER NOT NULL,
    max_tasks_per_workspace INTEGER NOT NULL,
    analytics BOOLEAN DEFAULT FALSE,
    monthly_price INTEGER NOT NULL,
    zoho_plan_code VARCHAR(100) NOT NULL,
    zoho_billing_enabled BOOLEAN DEFAULT FALSE,
    features JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- APScheduler Jobs table (for background jobs)
CREATE TABLE IF NOT EXISTS apscheduler_jobs (
    id VARCHAR(191) PRIMARY KEY,
    next_run_time FLOAT,
    job_state BYTEA NOT NULL
);

-- Success message
DO $$
BEGIN
    RAISE NOTICE 'All tables created successfully!';
END $$;

