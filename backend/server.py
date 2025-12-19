from fastapi import FastAPI, APIRouter, HTTPException, Depends, Response, Request, UploadFile, File
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import create_engine, Column, String, DateTime, Boolean, Integer, Text, Enum, ForeignKey, func, JSON, Float
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session, relationship, joinedload
from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import List, Optional, Dict, Any
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv
import os
import uuid
import requests
import json
import enum
import razorpay
import hmac
import hashlib
from pathlib import Path
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail
import secrets
import pytz
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.executors.pool import ThreadPoolExecutor
from twilio.rest import Client  # Add Twilio import
import atexit
import asyncio
from passlib.context import CryptContext

# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# Database setup
DATABASE_URL = os.environ.get('DATABASE_URL', 'sqlite:///./taskchime.db')
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# APScheduler setup for reminder system
jobstores = {
    'default': SQLAlchemyJobStore(url=DATABASE_URL)
}

executors = {
    'default': ThreadPoolExecutor(20),
}

job_defaults = {
    'coalesce': False,
    'max_instances': 3
}

scheduler = BackgroundScheduler(
    jobstores=jobstores, 
    executors=executors, 
    job_defaults=job_defaults,
    timezone=pytz.utc
)

# Start scheduler
scheduler.start()

# Shutdown scheduler when app stops
atexit.register(lambda: scheduler.shutdown())

# Enums for database
class RoleEnum(enum.Enum):
    ADMIN = "ADMIN"
    MANAGER = "MANAGER"
    MEMBER = "MEMBER"

class StatusEnum(enum.Enum):
    ACTIVE = "ACTIVE"
    INVITED = "INVITED"
    SUSPENDED = "SUSPENDED"

class PlanEnum(enum.Enum):
    FREE = "FREE"
    PRO = "PRO"
    PREMIUM = "PREMIUM"

class PlanStatusEnum(enum.Enum):
    ACTIVE = "Active"
    CANCELED = "Canceled"
    CANCELLED = "Cancelled"  # Alternative spelling for Zoho webhooks
    PENDING = "Pending"
    FAILED = "Failed"
    EXPIRED = "Expired"
    PAYMENT_FAILED = "Payment_Failed"

class PaymentProviderEnum(enum.Enum):
    RAZORPAY = "Razorpay"
    ZOHO_BILLING = "Zoho_Billing"
    PAYPAL = "PayPal"

class TaskStatusEnum(enum.Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    DUE_SOON = "DUE_SOON"
    OVERDUE = "OVERDUE"
    COMPLETED = "COMPLETED"
    CANCELED = "CANCELED"

class PriorityEnum(enum.Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"

class ReminderPlanEnum(enum.Enum):
    NONE = "None"
    ONE_TIME = "OneTime"
    DAILY = "Daily"
    WEEKLY = "Weekly"
    MONTHLY = "Monthly"

class AcceptanceStateEnum(enum.Enum):
    NONE = "None"
    ACCEPTED = "Accepted"
    DECLINED = "Declined"

class TabEnum(enum.Enum):
    MY = "My"
    ASSIGNED_BY_ME = "AssignedByMe"

class DigestEnum(enum.Enum):
    OFF = "Off"
    DAILY = "Daily"
    WEEKLY = "Weekly"

# Database Models
class User(Base):
    __tablename__ = "users"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    email = Column(String(255), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    phone = Column(String(20), unique=True, nullable=True, index=True)  # Added phone field
    password_hash = Column(String(255), nullable=True)  # Password hash (nullable for backward compatibility)
    picture = Column(String(500))
    session_token = Column(String(500))
    session_expires_at = Column(DateTime(timezone=True))
    is_admin = Column(Boolean, default=False)  # Admin flag for admin dashboard access
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    
    # Relationships
    memberships = relationship("Member", back_populates="user")
    created_tasks = relationship("Task", back_populates="creator", foreign_keys="Task.created_by_user_id")
    assigned_tasks = relationship("Task", back_populates="assignee_user", foreign_keys="Task.assignee_user_id")
    preferences = relationship("UserPreference", back_populates="user", uselist=False)
    referrals_made = relationship("Referral", foreign_keys="Referral.referrer_user_id", back_populates="referrer")
    referral_received = relationship("Referral", foreign_keys="Referral.referee_user_id", back_populates="referee", uselist=False)
    notification_messages = relationship("NotificationMessage", back_populates="user")

class Workspace(Base):
    __tablename__ = "workspaces"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(255), nullable=False)
    slug = Column(String(255), unique=True, nullable=False, index=True)
    owner_user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    timezone = Column(String(50), default="UTC")
    locale = Column(String(10), default="en")
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    total_members_ever_added = Column(Integer, default=1)  # Track total members including deleted ones
    
    # Banner and customization fields
    banner_image_url = Column(String(500), nullable=True)  # URL to workspace banner image
    workspace_color = Column(String(7), nullable=True)  # Hex color code for background (e.g., #FF5733)
    header_color = Column(String(7), nullable=True)  # Hex color code for header (e.g., #1e40af)
    
    # Relationships
    members = relationship("Member", back_populates="workspace")
    tasks = relationship("Task", back_populates="workspace")
    plans = relationship("WorkspacePlan", back_populates="workspace")
    usage_stats = relationship("UsageStat", back_populates="workspace", uselist=False)
    owner = relationship("User", foreign_keys=[owner_user_id])
    notification_events = relationship("NotificationEvent", back_populates="workspace")
    notification_templates = relationship("NotificationTemplate", back_populates="workspace")
    notification_rules = relationship("NotificationRule", back_populates="workspace")
    notification_messages = relationship("NotificationMessage", back_populates="workspace")
    subscription = relationship("WorkspaceSubscription", back_populates="workspace", uselist=False)

class Member(Base):
    __tablename__ = "members"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    workspace_id = Column(String(36), ForeignKey("workspaces.id"), nullable=False)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    email = Column(String(255), nullable=False)
    display_name = Column(String(255))
    whatsapp = Column(String(20), nullable=True)  # Add WhatsApp field
    role = Column(Enum(RoleEnum), default=RoleEnum.MEMBER)
    status = Column(Enum(StatusEnum), default=StatusEnum.ACTIVE)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    
    # Relationships
    workspace = relationship("Workspace", back_populates="members")
    user = relationship("User", back_populates="memberships")

class WorkspacePlan(Base):
    __tablename__ = "workspace_plans"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    workspace_id = Column(String(36), ForeignKey("workspaces.id"), nullable=False)
    plan = Column(Enum(PlanEnum), default=PlanEnum.FREE)
    status = Column(Enum(PlanStatusEnum), default=PlanStatusEnum.ACTIVE)
    started_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    owner_user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    
    # Payment fields
    payment_provider = Column(Enum(PaymentProviderEnum))
    subscription_id = Column(String(255))  # External subscription ID
    # Specific subscription IDs for different providers
    zoho_subscription_id = Column(String(255))  # Zoho Billing subscription ID
    razorpay_subscription_id = Column(String(255))  # Razorpay subscription ID
    next_billing_date = Column(DateTime(timezone=True))
    monthly_price = Column(Integer, default=1000)  # Price in cents: Free=0, Pro=$10, Premium=$67
    ended_at = Column(DateTime(timezone=True))  # When plan ended (for cancelled plans)
    
    # Relationships
    workspace = relationship("Workspace", back_populates="plans")
    owner = relationship("User", foreign_keys=[owner_user_id])

class UserPreference(Base):
    __tablename__ = "user_preferences"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id"), unique=True, nullable=False)
    default_workspace_id = Column(String(36), ForeignKey("workspaces.id"))
    default_tab = Column(Enum(TabEnum), default=TabEnum.MY)
    notify_digest = Column(Enum(DigestEnum), default=DigestEnum.OFF)
    last_active_at = Column(DateTime(timezone=True))
    
    # Premium auto-upgrade settings
    account_plan = Column(Enum(PlanEnum), default=PlanEnum.FREE)  # User's account-level plan
    auto_upgrade_workspaces = Column(Boolean, default=False)  # Auto-upgrade new workspaces to account plan
    
    # Temporary pro upgrade for gamification
    pro_expires_at = Column(DateTime(timezone=True))  # When Pro plan expires (auto-downgrade)
    auto_downgrade_enabled = Column(Boolean, default=False)  # Enable auto-downgrade after expiration
    notification_preferences = Column(String(500))  # JSON string for notification preferences
    
    # Internationalization and localization preferences
    timezone = Column(String(50), default='UTC')  # User's timezone (e.g., 'America/New_York', 'Asia/Kolkata')
    language = Column(String(10), default='en')  # Language code (e.g., 'en', 'es', 'fr')
    date_format = Column(String(20), default='MM/DD/YYYY')  # Date format preference
    time_format = Column(String(10), default='12')  # '12' for 12-hour, '24' for 24-hour
    
    
    # Relationships
    user = relationship("User", back_populates="preferences")
    default_workspace = relationship("Workspace", foreign_keys=[default_workspace_id])

class TaskAssignee(Base):
    __tablename__ = "task_assignees"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    task_id = Column(String(36), ForeignKey("tasks.id"), nullable=False)
    assignee_user_id = Column(String(36), ForeignKey("users.id"))
    assignee_email = Column(String(255), nullable=False)
    assignee_whatsapp = Column(String(20))
    is_invited = Column(Boolean, default=False)  # True if user was invited via email
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    
    # Relationships
    task = relationship("Task", back_populates="assignees")
    assignee_user = relationship("User", backref="task_assignments")

class PlanConfiguration(Base):
    __tablename__ = "plan_configurations"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    plan_name = Column(String, unique=True, nullable=False)  # FREE, PRO, PREMIUM
    display_name = Column(String, nullable=False)  # Free, Pro, Premium
    max_members = Column(Integer, nullable=False)  # -1 for unlimited
    max_workspaces = Column(Integer, nullable=False)  # -1 for unlimited
    max_tasks_per_workspace = Column(Integer, nullable=False)  # -1 for unlimited
    analytics = Column(Boolean, default=False)
    monthly_price = Column(Integer, nullable=False)  # Price in cents
    zoho_plan_code = Column(String, nullable=False)
    zoho_billing_enabled = Column(Boolean, default=True)
    features = Column(JSON, nullable=True)  # Additional features as JSON
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class Task(Base):
    __tablename__ = "tasks"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    workspace_id = Column(String(36), ForeignKey("workspaces.id"), nullable=False)
    title = Column(String(100), nullable=False)
    description = Column(Text)
    status = Column(Enum(TaskStatusEnum), default=TaskStatusEnum.PENDING)
    due_at = Column(DateTime(timezone=True))
    priority = Column(Enum(PriorityEnum), default=PriorityEnum.MEDIUM)
    archived = Column(Boolean, default=False)
    assignee_email = Column(String(255))
    assignee_user_id = Column(String(36), ForeignKey("users.id"))
    created_by_user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    reminder_plan = Column(Enum(ReminderPlanEnum), default=ReminderPlanEnum.NONE)
    reminder_config = Column(Text)  # JSON string
    # New reminder fields for enhanced functionality
    reminder_enabled = Column(Boolean, default=True)
    reminder_offset_days = Column(Integer, default=0)
    reminder_offset_hours = Column(Integer, default=0)
    recurring_type = Column(String(20), default="none")  # none, daily, weekly, monthly, custom
    recurring_interval = Column(Integer, default=1)  # for custom recurring
    last_reminder_sent = Column(DateTime(timezone=True))
    next_reminder_due = Column(DateTime(timezone=True))
    # Stop reminder settings
    stop_reminder_after_days = Column(Integer, default=None)  # Stop after X days
    reminder_count = Column(Integer, default=0)  # Count of reminders sent
    max_reminder_count = Column(Integer, default=None)  # Max reminders to send
    # Review system
    review_rating = Column(Integer, default=None)  # 1-5 star rating from task creator
    review_comment = Column(String(160), default=None)  # 160 character limit for review comment
    acceptance_state = Column(Enum(AcceptanceStateEnum), default=AcceptanceStateEnum.NONE)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    status_changed_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    
    # Tags field - JSON array of hashtags
    tags = Column(Text, nullable=True)  # JSON string of tags like ["#urgent", "#maintenance"]
    
    # Special Updates field - JSON array of external recipients for Premium feature
    special_update_recipients = Column(Text, nullable=True)  # JSON string of external contacts
    
    # Task Resources - JSON fields for storing resource data
    resources = Column(Text, nullable=True)  # JSON string of resources (notes, links, files, photos, drive links)
    
    # Location-based reminders
    location_reminder_enabled = Column(Boolean, default=False)
    location_latitude = Column(Float, nullable=True)
    location_longitude = Column(Float, nullable=True)
    location_address = Column(String(500), nullable=True)
    location_radius = Column(Integer, default=100)  # Radius in meters
    
    # Completion tracking
    completed_at = Column(DateTime(timezone=True), nullable=True)  # When task was completed
    
    # Notification preferences - CRITICAL for silent notification functionality
    notification_preferences = Column(String(500), nullable=True)  # JSON string for notification preferences
    
    # Relationships
    workspace = relationship("Workspace", back_populates="tasks")
    creator = relationship("User", back_populates="created_tasks", foreign_keys=[created_by_user_id])
    assignee_user = relationship("User", back_populates="assigned_tasks", foreign_keys=[assignee_user_id])
    assignees = relationship("TaskAssignee", back_populates="task", cascade="all, delete-orphan")

class UsageStat(Base):
    __tablename__ = "usage_stats"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    workspace_id = Column(String(36), ForeignKey("workspaces.id"), unique=True, nullable=False)
    created_task_count = Column(Integer, default=0)
    last_reset_at = Column(DateTime(timezone=True))
    
    # Relationships
    workspace = relationship("Workspace", back_populates="usage_stats")

class AdminSetting(Base):
    __tablename__ = "admin_settings"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    key = Column(String(255), unique=True, nullable=False)
    value = Column(Text)
    category = Column(String(100), default="general")  # email, payment, auth, general
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

class Referral(Base):
    __tablename__ = "referrals"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    referrer_user_id = Column(String, ForeignKey("users.id"), nullable=False)
    referral_code = Column(String, unique=True, nullable=False)
    referee_email = Column(String, nullable=False)
    referee_mobile = Column(String, nullable=False)  # 10 digit validation
    referral_link = Column(String, nullable=False)
    
    # Tracking fields
    referee_user_id = Column(String, ForeignKey("users.id"), nullable=True)  # Set when they join
    signup_date = Column(DateTime(timezone=True), nullable=True)
    subscription_date = Column(DateTime(timezone=True), nullable=True)
    reward_due_date = Column(DateTime(timezone=True), nullable=True)  # 30 days after subscription
    
    # Status tracking
    status = Column(Enum("pending", "signed_up", "subscribed", "reward_due", "reward_paid", name="referral_status"), default="pending")
    reward_amount = Column(Float, default=100.0)
    reward_paid = Column(Boolean, default=False)
    reward_paid_date = Column(DateTime(timezone=True), nullable=True)
    
    # Admin notes
    admin_notes = Column(Text, nullable=True)
    
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    
    # Relationships
    referrer = relationship("User", foreign_keys=[referrer_user_id], back_populates="referrals_made")
    referee = relationship("User", foreign_keys=[referee_user_id], back_populates="referral_received")

class EmailTemplate(Base):
    __tablename__ = "email_templates"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    template_name = Column(String(100), unique=True, nullable=False, index=True)
    template_type = Column(String(50), nullable=False, index=True)  # task_reminder, task_assignment, invitation, etc.
    subject = Column(String(255), nullable=False)
    html_content = Column(Text, nullable=False)
    text_content = Column(Text)
    variables = Column(JSON)  # Available template variables
    is_active = Column(Boolean, default=True)
    is_default = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

# Notification System Models
class NotificationEvent(Base):
    __tablename__ = "notification_events"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    workspace_id = Column(String(36), ForeignKey("workspaces.id"), nullable=False)
    event_key = Column(String(100), nullable=False)  # TASK_CREATED, TASK_DUE, etc.
    description = Column(String(255), nullable=False)
    category = Column(Enum("alerts", "marketing", "system", name="notification_category"), default="alerts")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    
    # Relationships
    workspace = relationship("Workspace", back_populates="notification_events")
    rules = relationship("NotificationRule", back_populates="event")

class NotificationTemplate(Base):
    __tablename__ = "notification_templates"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    workspace_id = Column(String(36), ForeignKey("workspaces.id"), nullable=False)
    provider = Column(Enum("sendgrid", "gallabox", "twilio_sms", "fcm_push", name="notification_provider"), nullable=False)
    channel = Column(Enum("email", "whatsapp", "sms", "push", name="notification_channel"), nullable=False)
    template_identifier = Column(String(255), nullable=False)  # External template ID
    template_name = Column(String(255), nullable=False)
    language = Column(String(10), default="en")
    required_fields = Column(JSON, default=list)  # Array of required field names
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    
    # Relationships
    workspace = relationship("Workspace", back_populates="notification_templates")
    rules = relationship("NotificationRule", back_populates="template")

class NotificationRule(Base):
    __tablename__ = "notification_rules"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    workspace_id = Column(String(36), ForeignKey("workspaces.id"), nullable=False)
    event_id = Column(String(36), ForeignKey("notification_events.id"), nullable=False)
    priority = Column(Integer, default=1)  # Lower number = higher priority
    channel = Column(Enum("email", "whatsapp", "sms", "push", name="notification_channel"), nullable=False)
    provider = Column(Enum("sendgrid", "gallabox", "twilio_sms", "fcm_push", name="notification_provider"), nullable=False)
    template_id = Column(String(36), ForeignKey("notification_templates.id"), nullable=False)
    dedupe_window_sec = Column(Integer, default=0)  # Deduplication window in seconds
    rate_limit_per_user_per_hour = Column(Integer, default=10)
    quiet_hours = Column(JSON, nullable=True)  # {start: "22:00", end: "07:00", tz: "Asia/Kolkata", policy: "delay|suppress"}
    fallback_chain = Column(JSON, default=list)  # Array of fallback rule IDs or template references
    enabled = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    
    # Relationships
    workspace = relationship("Workspace", back_populates="notification_rules")
    event = relationship("NotificationEvent", back_populates="rules")
    template = relationship("NotificationTemplate", back_populates="rules")

class ReminderSchedule(Base):
    __tablename__ = "reminder_schedules"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    event_type = Column(Enum("workspace_invitation", "referral", name="reminder_event_type"), nullable=False)
    reference_id = Column(String(36), nullable=False)  # invitation_id or referral_id
    recipient_email = Column(String(255), nullable=False)
    reminder_stage = Column(Integer, nullable=False)  # 1, 2, or 3 for 1-day, 2-day, 3-day
    scheduled_at = Column(DateTime(timezone=True), nullable=False)
    sent_at = Column(DateTime(timezone=True), nullable=True)
    is_sent = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    
    @classmethod
    def create_invitation_reminders(cls, db: Session, invitation_id: str, recipient_email: str, invitation_date: datetime):
        """Create reminder schedules for workspace invitation"""
        reminders = []
        for stage in [1, 2, 3]:
            reminder = cls(
                event_type="workspace_invitation",
                reference_id=invitation_id,
                recipient_email=recipient_email,
                reminder_stage=stage,
                scheduled_at=invitation_date + timedelta(days=stage)
            )
            reminders.append(reminder)
            db.add(reminder)
        return reminders
    
    @classmethod
    def create_referral_reminders(cls, db: Session, referral_id: str, recipient_email: str, referral_date: datetime):
        """Create reminder schedules for referral invitation"""
        reminders = []
        for stage in [1, 2, 3]:
            reminder = cls(
                event_type="referral",
                reference_id=referral_id,
                recipient_email=recipient_email,
                reminder_stage=stage,
                scheduled_at=referral_date + timedelta(days=stage)
            )
            reminders.append(reminder)
            db.add(reminder)
        return reminders

class NotificationMessage(Base):
    __tablename__ = "notification_messages"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    workspace_id = Column(String(36), ForeignKey("workspaces.id"), nullable=False)
    event_key = Column(String(100), nullable=False)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=True)
    recipient = Column(String(255), nullable=False)  # Email/phone/device_token
    channel = Column(Enum("email", "whatsapp", "sms", "push", name="notification_channel"), nullable=False)
    provider = Column(Enum("sendgrid", "gallabox", "twilio_sms", "fcm_push", name="notification_provider"), nullable=False)
    template_identifier = Column(String(255), nullable=False)
    payload_json = Column(JSON, nullable=True)
    status = Column(Enum("queued", "sent", "failed", "delayed", name="message_status"), default="queued")
    error_message = Column(Text, nullable=True)
    sent_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    
    # Relationships
    workspace = relationship("Workspace", back_populates="notification_messages")
    user = relationship("User", back_populates="notification_messages")

# Update Workspace model to include notification relationships
# Add this to the existing Workspace class relationships
    
    def __repr__(self):
        return f"<EmailTemplate {self.template_name}>"

class WorkspaceInvitation(Base):
    __tablename__ = "workspace_invitations"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    workspace_id = Column(String(36), ForeignKey("workspaces.id"), nullable=False)
    email = Column(String(255), nullable=False, index=True)
    invited_by_user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    role = Column(Enum(RoleEnum), default=RoleEnum.MEMBER)
    status = Column(Enum(StatusEnum), default=StatusEnum.INVITED)
    invitation_token = Column(String(255), unique=True, nullable=False, index=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    accepted_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    
    # Relationships
    workspace = relationship("Workspace", foreign_keys=[workspace_id])
    invited_by = relationship("User", foreign_keys=[invited_by_user_id])
    
    def __repr__(self):
        return f"<WorkspaceInvitation {self.email} to {self.workspace.name}>"

class PaymentTransaction(Base):
    __tablename__ = "payment_transactions"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    workspace_id = Column(String(36), ForeignKey("workspaces.id"), nullable=False)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    provider = Column(Enum(PaymentProviderEnum), nullable=False)
    external_transaction_id = Column(String(255))
    amount = Column(Integer, nullable=False)  # Amount in cents
    currency = Column(String(3), default="USD")
    status = Column(String(50), default="pending")  # pending, completed, failed, refunded
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    
    # Relationships
    workspace = relationship("Workspace", foreign_keys=[workspace_id])
    user = relationship("User", foreign_keys=[user_id])

class WorkspaceSubscription(Base):
    __tablename__ = "workspace_subscriptions"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    workspace_id = Column(String(36), ForeignKey("workspaces.id"), nullable=False)
    razorpay_subscription_id = Column(String(255), unique=True, nullable=False)
    razorpay_plan_id = Column(String(255), nullable=False)
    plan = Column(Enum(PlanEnum), nullable=False)
    status = Column(String(50), default="active")  # active, paused, cancelled, expired
    billing_cycle = Column(String(20), default="monthly")  # monthly, yearly
    amount = Column(Integer, nullable=False)  # Amount in cents
    currency = Column(String(3), default="USD")
    current_period_start = Column(DateTime(timezone=True))
    current_period_end = Column(DateTime(timezone=True))
    next_billing_date = Column(DateTime(timezone=True))
    cancelled_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    
    # Relationships
    workspace = relationship("Workspace", back_populates="subscription")

class TaskTemplate(Base):
    __tablename__ = "task_templates"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    workspace_id = Column(String(36), ForeignKey("workspaces.id"), nullable=True)  # Null for global templates
    category = Column(String(100), nullable=False)  # e.g., "Personal & Household"
    subcategory = Column(String(100), nullable=False)  # e.g., "Homemakers"
    template_name = Column(String(255), nullable=False)  # e.g., "Grocery shopping list"
    default_title = Column(String(100), nullable=False)
    default_description = Column(Text, nullable=True)
    default_priority = Column(Enum(PriorityEnum), default=PriorityEnum.MEDIUM)
    is_global = Column(Boolean, default=True)  # True for global templates, False for workspace-specific
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    
    # Relationships
    workspace = relationship("Workspace", foreign_keys=[workspace_id])

class WorkspaceTemplatePreference(Base):
    __tablename__ = "workspace_template_preferences"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    workspace_id = Column(String(36), ForeignKey("workspaces.id"), nullable=False)
    use_global_templates = Column(Boolean, default=True)  # True = use global, False = use workspace custom
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    
    # Relationships
    workspace = relationship("Workspace", foreign_keys=[workspace_id])

class ContactList(Base):
    __tablename__ = "contact_lists"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    name = Column(String(255), nullable=False)  # Contact name
    email = Column(String(255), nullable=True)  # Email address
    whatsapp = Column(String(20), nullable=True)  # WhatsApp number
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    
    # Relationships
    user = relationship("User", foreign_keys=[user_id])

class WorkspaceSpecialUpdateSetting(Base):
    __tablename__ = "workspace_special_update_settings"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    workspace_id = Column(String(36), ForeignKey("workspaces.id"), nullable=False)
    notify_on_status_change = Column(Boolean, default=True)
    notify_on_priority_change = Column(Boolean, default=True)
    notify_on_deadline_change = Column(Boolean, default=True)
    notify_on_new_comments = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    
    # Relationships
    workspace = relationship("Workspace", foreign_keys=[workspace_id])

# Blog System Models
class BlogPost(Base):
    __tablename__ = "blog_posts"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    title = Column(String(200), nullable=False)
    slug = Column(String(250), unique=True, nullable=False)
    content = Column(Text, nullable=False)
    excerpt = Column(String(300), nullable=True)
    status = Column(String(20), default="draft")  # draft, published, archived
    author_id = Column(String(36), ForeignKey("users.id"), nullable=True)
    featured_image = Column(String(500), nullable=True)
    is_featured = Column(Boolean, default=False)  # Whether post is featured
    tags = Column(Text, nullable=True)  # JSON array of tags
    
    # SEO fields
    meta_title = Column(String(60), nullable=True)
    meta_description = Column(String(160), nullable=True)
    h1_tag = Column(String(200), nullable=True)
    schema_markup = Column(Text, nullable=True)
    canonical_url = Column(String(500), nullable=True)
    
    # Open Graph fields
    og_title = Column(String(60), nullable=True)
    og_description = Column(String(160), nullable=True)
    og_image = Column(String(500), nullable=True)
    og_type = Column(String(20), default="article")
    
    # Twitter Card fields
    twitter_title = Column(String(60), nullable=True)
    twitter_description = Column(String(160), nullable=True)
    twitter_image = Column(String(500), nullable=True)
    twitter_card = Column(String(20), default="summary_large_image")
    
    # Analytics and metadata
    view_count = Column(Integer, default=0)
    reading_time = Column(Integer, nullable=True)  # Estimated reading time in minutes
    published_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    
    # Relationships
    author = relationship("User", foreign_keys=[author_id])

class BlogCategory(Base):
    __tablename__ = "blog_categories"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(100), unique=True, nullable=False)
    slug = Column(String(120), unique=True, nullable=False)
    description = Column(String(300), nullable=True)
    meta_title = Column(String(60), nullable=True)
    meta_description = Column(String(160), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

class BlogPostCategory(Base):
    __tablename__ = "blog_post_categories"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    post_id = Column(String(36), ForeignKey("blog_posts.id"), nullable=False)
    category_id = Column(String(36), ForeignKey("blog_categories.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    
    # Relationships
    post = relationship("BlogPost", foreign_keys=[post_id])
    category = relationship("BlogCategory", foreign_keys=[category_id])

# Homepage Feature Images Model
class FeatureImage(Base):
    __tablename__ = "feature_images"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    position = Column(Integer, nullable=False)  # 1, 2, 3, 4 for the 4 positions
    title = Column(String(100), nullable=False)
    description = Column(String(300), nullable=True)
    image_url = Column(String(500), nullable=True)  # URL to uploaded image
    alt_text = Column(String(200), nullable=True)  # SEO alt text
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

# Create tables
Base.metadata.create_all(bind=engine)

# Initialize default notification events
def get_event_template_variables():
    """Get available template variables for each event type"""
    return {
        # Task Management Events
        "TASK_CREATED": {
            "variables": ["task_title", "task_description", "task_priority", "task_due_date", "assignee_name", "assignee_email", "creator_name", "creator_email", "workspace_name"],
            "html_template": """
<h2>New Task Created: {{task_title}}</h2>
<p>Hello {{assignee_name}},</p>
<p>A new task has been assigned to you in <strong>{{workspace_name}}</strong>:</p>
<div style="border-left: 4px solid #4F46E5; padding-left: 16px; margin: 16px 0;">
    <h3>{{task_title}}</h3>
    <p>{{task_description}}</p>
    <p><strong>Priority:</strong> {{task_priority}}</p>
    <p><strong>Due Date:</strong> {{task_due_date}}</p>
    <p><strong>Created by:</strong> {{creator_name}} ({{creator_email}})</p>
</div>
<p>Please log in to TaskChime to view and manage this task.</p>
<p>Best regards,<br>TaskChime Team</p>
"""
        },
        "TASK_ASSIGNED": {
            "variables": ["task_title", "task_description", "task_priority", "task_due_date", "assignee_name", "assignee_email", "creator_name", "creator_email", "workspace_name"],
            "html_template": """
<h2>Task Assigned: {{task_title}}</h2>
<p>Hello {{assignee_name}},</p>
<p>You have been assigned a task in <strong>{{workspace_name}}</strong>:</p>
<div style="border-left: 4px solid #10B981; padding-left: 16px; margin: 16px 0;">
    <h3>{{task_title}}</h3>
    <p>{{task_description}}</p>
    <p><strong>Priority:</strong> {{task_priority}}</p>
    <p><strong>Due Date:</strong> {{task_due_date}}</p>
    <p><strong>Assigned by:</strong> {{creator_name}} ({{creator_email}})</p>
</div>
<p>Please log in to TaskChime to start working on this task.</p>
<p>Best regards,<br>TaskChime Team</p>
"""
        },
        "TASK_DUE_SOON": {
            "variables": ["task_title", "task_description", "task_priority", "task_due_date", "assignee_name", "assignee_email", "hours_until_due", "workspace_name"],
            "html_template": """
<h2>⚠️ Task Due Soon: {{task_title}}</h2>
<p>Hello {{assignee_name}},</p>
<p>This is a reminder that your task is due in <strong>{{hours_until_due}} hours</strong>:</p>
<div style="border-left: 4px solid #F59E0B; padding-left: 16px; margin: 16px 0;">
    <h3>{{task_title}}</h3>
    <p>{{task_description}}</p>
    <p><strong>Priority:</strong> {{task_priority}}</p>
    <p><strong>Due Date:</strong> {{task_due_date}}</p>
    <p><strong>Workspace:</strong> {{workspace_name}}</p>
</div>
<p>Please complete this task before the deadline.</p>
<p>Best regards,<br>TaskChime Team</p>
"""
        },
        "TASK_OVERDUE": {
            "variables": ["task_title", "task_description", "task_priority", "task_due_date", "assignee_name", "assignee_email", "days_overdue", "workspace_name"],
            "html_template": """
<h2>🚨 Overdue Task: {{task_title}}</h2>
<p>Hello {{assignee_name}},</p>
<p>Your task is now <strong>{{days_overdue}} days overdue</strong>:</p>
<div style="border-left: 4px solid #EF4444; padding-left: 16px; margin: 16px 0;">
    <h3>{{task_title}}</h3>
    <p>{{task_description}}</p>
    <p><strong>Priority:</strong> {{task_priority}}</p>
    <p><strong>Due Date:</strong> {{task_due_date}}</p>
    <p><strong>Workspace:</strong> {{workspace_name}}</p>
</div>
<p>Please complete this task as soon as possible.</p>
<p>Best regards,<br>TaskChime Team</p>
"""
        },
        "TASK_COMPLETED": {
            "variables": ["task_title", "task_description", "assignee_name", "assignee_email", "creator_name", "creator_email", "completion_date", "workspace_name"],
            "html_template": """
<h2>✅ Task Completed: {{task_title}}</h2>
<p>Hello {{creator_name}},</p>
<p>Good news! The task you assigned has been completed:</p>
<div style="border-left: 4px solid #10B981; padding-left: 16px; margin: 16px 0;">
    <h3>{{task_title}}</h3>
    <p>{{task_description}}</p>
    <p><strong>Completed by:</strong> {{assignee_name}} ({{assignee_email}})</p>
    <p><strong>Completion Date:</strong> {{completion_date}}</p>
    <p><strong>Workspace:</strong> {{workspace_name}}</p>
</div>
<p>Great work from your team!</p>
<p>Best regards,<br>TaskChime Team</p>
"""
        },
        "TASK_REMINDER": {
            "variables": ["task_title", "task_description", "task_priority", "task_due_date", "assignee_name", "assignee_email", "reminder_type", "workspace_name"],
            "html_template": """
<h2>📋 Task Reminder: {{task_title}}</h2>
<p>Hello {{assignee_name}},</p>
<p>This is a {{reminder_type}} reminder for your task:</p>
<div style="border-left: 4px solid #6366F1; padding-left: 16px; margin: 16px 0;">
    <h3>{{task_title}}</h3>
    <p>{{task_description}}</p>
    <p><strong>Priority:</strong> {{task_priority}}</p>
    <p><strong>Due Date:</strong> {{task_due_date}}</p>
    <p><strong>Workspace:</strong> {{workspace_name}}</p>
</div>
<p>Please check your progress on this task.</p>
<p>Best regards,<br>TaskChime Team</p>
"""
        },
        # Referral Events
        "REFERRAL_INVITE_SENT": {
            "variables": ["referrer_name", "referrer_email", "referee_email", "referral_link", "referral_code", "reward_amount"],
            "html_template": """
<h2>🎉 You've Been Referred to TaskChime!</h2>
<p>Hello there,</p>
<p><strong>{{referrer_name}}</strong> ({{referrer_email}}) has invited you to try TaskChime!</p>
<div style="border-left: 4px solid #8B5CF6; padding-left: 16px; margin: 16px 0; background-color: #F3F4F6; padding: 16px; border-radius: 8px;">
    <p>🎁 <strong>Special Offer:</strong> Get started with TaskChime and {{referrer_name}} earns ${{reward_amount}} when you and 4 other referred users upgrade and stay subscribed for 30+ days!</p>
    <p><strong>Your referral code:</strong> <code style="background-color: #E5E7EB; padding: 4px 8px; border-radius: 4px;">{{referral_code}}</code></p>
    <p><a href="{{referral_link}}" style="display: inline-block; background-color: #4F46E5; color: white; padding: 12px 24px; border-radius: 8px; text-decoration: none; font-weight: bold;">Sign Up Now</a></p>
</div>
<p>TaskChime helps small businesses manage tasks, set reminders, and stay organized. Join thousands of satisfied users!</p>
<p>Best regards,<br>TaskChime Team</p>
"""
        },
        "REFERRAL_SIGNUP": {
            "variables": ["referrer_name", "referrer_email", "referee_name", "referee_email", "referral_code", "signup_date"],
            "html_template": """
<h2>🎉 Your Referral Signed Up!</h2>
<p>Hello {{referrer_name}},</p>
<p>Great news! <strong>{{referee_name}}</strong> ({{referee_email}}) has signed up using your referral code.</p>
<div style="border-left: 4px solid #10B981; padding-left: 16px; margin: 16px 0;">
    <p><strong>Referral Code:</strong> {{referral_code}}</p>
    <p><strong>Sign-up Date:</strong> {{signup_date}}</p>
    <p><strong>Status:</strong> Signed up - Waiting for upgrade to earn reward</p>
</div>
<p>You'll earn your $100 referral reward when {{referee_name}} and 4 other referred users upgrade to paid plans and stay subscribed for 30+ days!</p>
<p>Best regards,<br>TaskChime Team</p>
"""
        },
        "REFERRAL_CONVERTED": {
            "variables": ["referrer_name", "referrer_email", "referee_name", "referee_email", "referral_code", "conversion_date", "reward_amount"],
            "html_template": """
<h2>💰 Referral Reward Earned!</h2>
<p>Hello {{referrer_name}},</p>
<p>Congratulations! You've reached the milestone of 5 referred users who have upgraded to paid plans and stayed subscribed for 30+ days!</p>
<div style="border-left: 4px solid #10B981; padding-left: 16px; margin: 16px 0; background-color: #F0FDF4; padding: 16px; border-radius: 8px;">
    <p>🎉 <strong>Reward Earned:</strong> ${{reward_amount}}</p>
    <p><strong>Referred User:</strong> {{referee_name}} ({{referee_email}})</p>
    <p><strong>Referral Code:</strong> {{referral_code}}</p>
    <p><strong>Conversion Date:</strong> {{conversion_date}}</p>
</div>
<p>Your reward will be processed within 30 days. Thank you for spreading the word about TaskChime!</p>
<p>Best regards,<br>TaskChime Team</p>
"""
        },
        # Member & Workspace Events
        "MEMBER_INVITED": {
            "variables": ["inviter_name", "inviter_email", "invitee_email", "workspace_name", "invitation_link", "role"],
            "html_template": """
<h2>🏢 Invitation to Join {{workspace_name}}</h2>
<p>Hello there,</p>
<p><strong>{{inviter_name}}</strong> has invited you to join the workspace <strong>{{workspace_name}}</strong> on TaskChime.</p>
<div style="border-left: 4px solid #4F46E5; padding-left: 16px; margin: 16px 0;">
    <p><strong>Role:</strong> {{role}}</p>
    <p><strong>Invited by:</strong> {{inviter_name}} ({{inviter_email}})</p>
    <p><a href="{{invitation_link}}" style="display: inline-block; background-color: #4F46E5; color: white; padding: 12px 24px; border-radius: 8px; text-decoration: none; font-weight: bold;">Accept Invitation</a></p>
</div>
<p>Join your team and start collaborating on TaskChime today!</p>
<p>Best regards,<br>TaskChime Team</p>
"""
        },
        "USER_WELCOME": {
            "variables": ["user_name", "user_email", "workspace_name", "login_url"],
            "html_template": """
<h2>🎉 Welcome to TaskChime!</h2>
<p>Hello {{user_name}},</p>
<p>Welcome to TaskChime! We're excited to help you and your team stay organized and productive.</p>
<div style="border-left: 4px solid #10B981; padding-left: 16px; margin: 16px 0;">
    <p><strong>Your account:</strong> {{user_email}}</p>
    <p><strong>First workspace:</strong> {{workspace_name}}</p>
    <p><a href="{{login_url}}" style="display: inline-block; background-color: #10B981; color: white; padding: 12px 24px; border-radius: 8px; text-decoration: none; font-weight: bold;">Get Started</a></p>
</div>
<p>Here's what you can do with TaskChime:</p>
<ul>
    <li>Create and assign tasks to team members</li>
    <li>Set up recurring reminders</li>
    <li>Track task progress and deadlines</li>
    <li>Organize work across multiple workspaces</li>
</ul>
<p>Best regards,<br>TaskChime Team</p>
"""
        }
    }

def setup_default_notification_matrix(db: Session):
    """Set up default notification templates and rules"""
    # Get first workspace for global setup
    workspace = db.query(Workspace).first()
    if not workspace:
        return
    
    # Default templates for each provider
    default_templates = [
        {
            "provider": "sendgrid",
            "channel": "email", 
            "template_identifier": "ABCD",
            "template_name": "Default Email Template",
            "required_fields": ["user_name", "subject", "message", "html_content"]
        },
        {
            "provider": "twilio_sms",
            "channel": "sms",
            "template_identifier": "ABCD", 
            "template_name": "Default SMS Template",
            "required_fields": ["user_name", "message"]
        },
        {
            "provider": "gallabox",
            "channel": "whatsapp",
            "template_identifier": "ABCD",
            "template_name": "Default WhatsApp Template", 
            "required_fields": ["user_name", "message"]
        }
    ]
    
    created_templates = {}
    
    # Create templates
    for template_data in default_templates:
        existing = db.query(NotificationTemplate).filter(
            NotificationTemplate.workspace_id == workspace.id,
            NotificationTemplate.provider == template_data["provider"],
            NotificationTemplate.template_identifier == template_data["template_identifier"]
        ).first()
        
        if not existing:
            new_template = NotificationTemplate(
                workspace_id=workspace.id,
                **template_data
            )
            db.add(new_template)
            db.commit()
            db.refresh(new_template)
            created_templates[template_data["provider"]] = new_template
        else:
            created_templates[template_data["provider"]] = existing
    
    # Get all events
    events = db.query(NotificationEvent).filter(NotificationEvent.workspace_id == workspace.id).all()
    
    # Create default rules for high-priority events
    high_priority_events = [
        "TASK_CREATED", "TASK_ASSIGNED", "TASK_DUE_SOON", "TASK_OVERDUE", 
        "MEMBER_INVITED", "USER_WELCOME", "REFERRAL_INVITE_SENT", "REFERRAL_CONVERTED"
    ]
    
    rule_priority = 1
    for event in events:
        if event.event_key in high_priority_events:
            # Create email rule
            if "sendgrid" in created_templates:
                existing_rule = db.query(NotificationRule).filter(
                    NotificationRule.workspace_id == workspace.id,
                    NotificationRule.event_id == event.id,
                    NotificationRule.provider == "sendgrid"
                ).first()
                
                if not existing_rule:
                    email_rule = NotificationRule(
                        workspace_id=workspace.id,
                        event_id=event.id,
                        priority=rule_priority,
                        channel="email",
                        provider="sendgrid", 
                        template_id=created_templates["sendgrid"].id,
                        enabled=True
                    )
                    db.add(email_rule)
                    rule_priority += 1
            
            # Create SMS rule for critical events
            critical_events = ["TASK_OVERDUE", "USER_WELCOME", "REFERRAL_CONVERTED"]
            if event.event_key in critical_events and "twilio_sms" in created_templates:
                existing_sms_rule = db.query(NotificationRule).filter(
                    NotificationRule.workspace_id == workspace.id,
                    NotificationRule.event_id == event.id,
                    NotificationRule.provider == "twilio_sms"
                ).first()
                
                if not existing_sms_rule:
                    sms_rule = NotificationRule(
                        workspace_id=workspace.id,
                        event_id=event.id,
                        priority=rule_priority,
                        channel="sms",
                        provider="twilio_sms",
                        template_id=created_templates["twilio_sms"].id,
                        enabled=True
                    )
                    db.add(sms_rule)
                    rule_priority += 1
    
    db.commit()
    print(f"✅ Default notification matrix setup completed for workspace {workspace.name}")

def initialize_default_notification_rules(db: Session, workspace_id: str):
    """Initialize default notification rules for reminder events"""
    try:
        # Get all reminder events
        reminder_events = db.query(NotificationEvent).filter(
            NotificationEvent.workspace_id == workspace_id,
            NotificationEvent.event_key.in_([
                "INVITATION_REMINDER_1DAY", "INVITATION_REMINDER_2DAY", "INVITATION_REMINDER_3DAY",
                "REFERRAL_REMINDER_1DAY", "REFERRAL_REMINDER_2DAY", "REFERRAL_REMINDER_3DAY",
                "MEMBER_INVITED", "REFERRAL_INVITE_SENT"
            ])
        ).all()
        
        # Create default templates for each event
        default_templates = [
            {
                "event_key": "MEMBER_INVITED",
                "templates": [
                    {"provider": "sendgrid", "channel": "email", "template_identifier": "d-workspace-invitation", "template_name": "Workspace Invitation Email"},
                    {"provider": "gallabox", "channel": "whatsapp", "template_identifier": "workspace_invitation_whatsapp", "template_name": "Workspace Invitation WhatsApp"}
                ]
            },
            {
                "event_key": "INVITATION_REMINDER_1DAY",
                "templates": [
                    {"provider": "sendgrid", "channel": "email", "template_identifier": "d-invitation-reminder-1day", "template_name": "Workspace Invitation Reminder 1 Day"},
                    {"provider": "gallabox", "channel": "whatsapp", "template_identifier": "invitation_reminder_1day_wa", "template_name": "Workspace Invitation Reminder 1 Day WA"}
                ]
            },
            {
                "event_key": "INVITATION_REMINDER_2DAY",
                "templates": [
                    {"provider": "sendgrid", "channel": "email", "template_identifier": "d-invitation-reminder-2day", "template_name": "Workspace Invitation Reminder 2 Days"},
                    {"provider": "gallabox", "channel": "whatsapp", "template_identifier": "invitation_reminder_2day_wa", "template_name": "Workspace Invitation Reminder 2 Days WA"}
                ]
            },
            {
                "event_key": "INVITATION_REMINDER_3DAY",
                "templates": [
                    {"provider": "sendgrid", "channel": "email", "template_identifier": "d-invitation-reminder-3day", "template_name": "Workspace Invitation Reminder 3 Days"},
                    {"provider": "gallabox", "channel": "whatsapp", "template_identifier": "invitation_reminder_3day_wa", "template_name": "Workspace Invitation Reminder 3 Days WA"}
                ]
            },
            {
                "event_key": "REFERRAL_INVITE_SENT",
                "templates": [
                    {"provider": "sendgrid", "channel": "email", "template_identifier": "d-referral-invitation", "template_name": "Referral Invitation Email"},
                    {"provider": "gallabox", "channel": "whatsapp", "template_identifier": "referral_invitation_whatsapp", "template_name": "Referral Invitation WhatsApp"}
                ]
            },
            {
                "event_key": "REFERRAL_REMINDER_1DAY",
                "templates": [
                    {"provider": "sendgrid", "channel": "email", "template_identifier": "d-referral-reminder-1day", "template_name": "Referral Reminder 1 Day"},
                    {"provider": "gallabox", "channel": "whatsapp", "template_identifier": "referral_reminder_1day_wa", "template_name": "Referral Reminder 1 Day WA"}
                ]
            },
            {
                "event_key": "REFERRAL_REMINDER_2DAY",
                "templates": [
                    {"provider": "sendgrid", "channel": "email", "template_identifier": "d-referral-reminder-2day", "template_name": "Referral Reminder 2 Days"},
                    {"provider": "gallabox", "channel": "whatsapp", "template_identifier": "referral_reminder_2day_wa", "template_name": "Referral Reminder 2 Days WA"}
                ]
            },
            {
                "event_key": "REFERRAL_REMINDER_3DAY",
                "templates": [
                    {"provider": "sendgrid", "channel": "email", "template_identifier": "d-referral-reminder-3day", "template_name": "Referral Reminder 3 Days"},
                    {"provider": "gallabox", "channel": "whatsapp", "template_identifier": "referral_reminder_3day_wa", "template_name": "Referral Reminder 3 Days WA"}
                ]
            }
        ]
        
        # Create templates and rules
        for event_data in default_templates:
            event = next((e for e in reminder_events if e.event_key == event_data["event_key"]), None)
            if not event:
                continue
            
            for template_data in event_data["templates"]:
                # Check if template already exists
                existing_template = db.query(NotificationTemplate).filter(
                    NotificationTemplate.workspace_id == workspace_id,
                    NotificationTemplate.provider == template_data["provider"],
                    NotificationTemplate.channel == template_data["channel"],
                    NotificationTemplate.template_identifier == template_data["template_identifier"]
                ).first()
                
                if not existing_template:
                    # Create template
                    template = NotificationTemplate(
                        workspace_id=workspace_id,
                        provider=template_data["provider"],
                        channel=template_data["channel"],
                        template_identifier=template_data["template_identifier"],
                        template_name=template_data["template_name"],
                        language="en",
                        required_fields=["recipient_name", "workspace_name", "invitation_link"] if "invitation" in event_data["event_key"].lower() else ["referrer_name", "referral_link"],
                        is_active=True
                    )
                    db.add(template)
                    db.flush()
                    template_id = template.id
                else:
                    template_id = existing_template.id
                
                # Check if rule already exists
                existing_rule = db.query(NotificationRule).filter(
                    NotificationRule.workspace_id == workspace_id,
                    NotificationRule.event_id == event.id,
                    NotificationRule.template_id == template_id
                ).first()
                
                if not existing_rule:
                    # Create rule
                    rule = NotificationRule(
                        workspace_id=workspace_id,
                        event_id=event.id,
                        channel=template_data["channel"],
                        provider=template_data["provider"],
                        template_id=template_id,
                        priority=1,
                        enabled=True  # Enable by default
                    )
                    db.add(rule)
        
        db.commit()
        print(f"✅ Initialized default notification rules for workspace {workspace_id}")
        
    except Exception as e:
        db.rollback()
        print(f"❌ Failed to initialize default notification rules: {str(e)}")

def initialize_default_notification_events(db: Session):
    """Initialize default notification events if they don't exist"""
    default_events = [
        # Task Management Events
        {"event_key": "TASK_CREATED", "description": "When a new task is created", "category": "alerts", "is_active": True},
        {"event_key": "TASK_ASSIGNED", "description": "When a task is assigned to a user", "category": "alerts", "is_active": True},
        {"event_key": "TASK_DUE_SOON", "description": "When a task is due within 24 hours", "category": "alerts", "is_active": True},
        {"event_key": "TASK_OVERDUE", "description": "When a task becomes overdue", "category": "alerts", "is_active": True},
        {"event_key": "TASK_COMPLETED", "description": "When a task is marked as completed", "category": "alerts", "is_active": True},
        {"event_key": "TASK_REMINDER", "description": "General task reminder notifications", "category": "alerts", "is_active": True},
        {"event_key": "TASK_REMINDER_DAILY", "description": "Daily recurring task reminder", "category": "alerts", "is_active": True},
        {"event_key": "TASK_REMINDER_WEEKLY", "description": "Weekly recurring task reminder", "category": "alerts", "is_active": True},
        {"event_key": "TASK_REMINDER_MONTHLY", "description": "Monthly recurring task reminder", "category": "alerts", "is_active": True},
        {"event_key": "TASK_REMINDER_CUSTOM", "description": "Custom interval recurring task reminder", "category": "alerts", "is_active": True},
        {"event_key": "TASK_REMINDER_FIRST", "description": "First reminder before due date", "category": "alerts", "is_active": True},
        {"event_key": "TASK_REMINDER_FOLLOW_UP", "description": "Follow-up reminder before due date", "category": "alerts", "is_active": True},
        {"event_key": "TASK_REMINDER_FINAL", "description": "Final reminder before due date", "category": "alerts", "is_active": True},
        {"event_key": "TASK_REMINDER_OVERDUE", "description": "Reminder for overdue task", "category": "alerts", "is_active": True},
        {"event_key": "REFERRAL_REWARD_EARNED", "description": "When user earns Premium reward from referrals", "category": "system", "is_active": True},
        
        # Workspace & Member Events
        {"event_key": "MEMBER_INVITED", "description": "When a new member is invited to workspace", "category": "system", "is_active": True},
        {"event_key": "MEMBER_JOINED", "description": "When a new member joins the workspace", "category": "system", "is_active": True},
        {"event_key": "INVITATION_REMINDER_1DAY", "description": "Reminder sent 1 day after workspace invitation", "category": "marketing", "is_active": True},
        {"event_key": "INVITATION_REMINDER_2DAY", "description": "Reminder sent 2 days after workspace invitation", "category": "marketing", "is_active": True},
        {"event_key": "INVITATION_REMINDER_3DAY", "description": "Reminder sent 3 days after workspace invitation", "category": "marketing", "is_active": True},
        {"event_key": "WORKSPACE_CREATED", "description": "When a new workspace is created", "category": "system", "is_active": True},
        {"event_key": "WORKSPACE_UPGRADED", "description": "When workspace is upgraded to Pro/Premium", "category": "system", "is_active": True},
        
        # Authentication & Onboarding Events
        {"event_key": "USER_WELCOME", "description": "Welcome email for new users", "category": "marketing", "is_active": True},
        {"event_key": "EMAIL_VERIFICATION", "description": "Email verification for new accounts", "category": "system", "is_active": True},
        {"event_key": "MOBILE_OTP", "description": "Mobile OTP for authentication", "category": "system", "is_active": True},
        
        # Referral System Events
        {"event_key": "REFERRAL_INVITE_SENT", "description": "When a referral invitation is sent", "category": "marketing", "is_active": True},
        {"event_key": "REFERRAL_REMINDER_1DAY", "description": "Reminder sent 1 day after referral invitation", "category": "marketing", "is_active": True},
        {"event_key": "REFERRAL_REMINDER_2DAY", "description": "Reminder sent 2 days after referral invitation", "category": "marketing", "is_active": True},
        {"event_key": "REFERRAL_REMINDER_3DAY", "description": "Reminder sent 3 days after referral invitation", "category": "marketing", "is_active": True},
        {"event_key": "REFERRAL_SIGNUP", "description": "When someone signs up via referral", "category": "marketing", "is_active": True},
        {"event_key": "REFERRAL_CONVERTED", "description": "When referred user upgrades to paid plan", "category": "marketing", "is_active": True},
        {"event_key": "REFERRAL_REWARD_EARNED", "description": "When referrer earns reward from conversion", "category": "marketing", "is_active": True},
        
        # Payment & Billing Events
        {"event_key": "PAYMENT_SUCCESS", "description": "When payment is successfully processed", "category": "system", "is_active": True},
        {"event_key": "PAYMENT_FAILED", "description": "When payment fails or is declined", "category": "alerts", "is_active": True},
        {"event_key": "SUBSCRIPTION_RENEWED", "description": "When subscription is renewed", "category": "system", "is_active": True},
        {"event_key": "SUBSCRIPTION_CANCELLED", "description": "When subscription is cancelled", "category": "alerts", "is_active": True},
        {"event_key": "TRIAL_ENDING", "description": "When trial period is about to end", "category": "marketing", "is_active": True},
        
        # System & Admin Events  
        {"event_key": "SYSTEM_MAINTENANCE", "description": "System maintenance notifications", "category": "system", "is_active": True},
        {"event_key": "SECURITY_ALERT", "description": "Security-related alerts", "category": "alerts", "is_active": True}
    ]
    
    # Get or create a default workspace for global events
    workspace = db.query(Workspace).first()
    if not workspace:
        return  # Skip if no workspace exists yet
    
    for event_data in default_events:
        existing = db.query(NotificationEvent).filter(
            NotificationEvent.event_key == event_data["event_key"],
            NotificationEvent.workspace_id == workspace.id
        ).first()
        
        if not existing:
            new_event = NotificationEvent(
                workspace_id=workspace.id,
                **event_data
            )
            db.add(new_event)
    
    try:
        db.commit()
        created_count = len([event for event in default_events])
        print(f"✅ Initialized {created_count} default notification events")
        
        # Set up default notification matrix
        setup_default_notification_matrix(db)
        
    except Exception as e:
        db.rollback()
        print(f"❌ Failed to initialize notification events: {e}")

# Initialize database
with SessionLocal() as db:
    initialize_default_notification_events(db)

def populate_default_task_templates(db: Session):
    """Populate database with default task templates based on ICP data"""
    
    # Check if templates already exist
    existing_count = db.query(TaskTemplate).filter(TaskTemplate.is_global == True).count()
    if existing_count >= 100:
        print(f"✅ Default task templates already exist ({existing_count} templates)")
        return
    
    # Delete existing templates to repopulate with complete set
    if existing_count > 0:
        db.query(TaskTemplate).filter(TaskTemplate.is_global == True).delete()
        db.commit()
        print(f"🔄 Cleared {existing_count} existing templates to repopulate with complete set")
    
    # Complete ICP Template Data - All 100 templates
    icp_templates = [
        # Personal & Household (10 templates)
        {"category": "Personal & Household", "subcategory": "Homemakers", "template_name": "Grocery shopping list", "default_title": "Weekly grocery shopping", "default_description": "Create a comprehensive grocery list for the week including essentials and meal ingredients", "default_priority": "MEDIUM"},
        {"category": "Personal & Household", "subcategory": "Homemakers", "template_name": "Pay electricity bill", "default_title": "Pay monthly electricity bill", "default_description": "Pay the monthly electricity bill by due date to avoid late fees", "default_priority": "HIGH"},
        {"category": "Personal & Household", "subcategory": "Homemakers", "template_name": "Water plants reminder", "default_title": "Water indoor plants", "default_description": "Water all indoor and outdoor plants to keep them healthy", "default_priority": "MEDIUM"},
        {"category": "Personal & Household", "subcategory": "Parents", "template_name": "Kids' school PTM", "default_title": "Attend parent-teacher meeting", "default_description": "Attend scheduled parent-teacher meeting to discuss child's progress", "default_priority": "HIGH"},
        {"category": "Personal & Household", "subcategory": "Parents", "template_name": "Vaccination schedule", "default_title": "Child vaccination appointment", "default_description": "Take child for scheduled vaccination as per immunization schedule", "default_priority": "HIGH"},
        {"category": "Personal & Household", "subcategory": "Parents", "template_name": "Birthday party prep", "default_title": "Prepare for birthday party", "default_description": "Organize decorations, cake, and activities for upcoming birthday celebration", "default_priority": "MEDIUM"},
        {"category": "Personal & Household", "subcategory": "Students", "template_name": "Submit math assignment", "default_title": "Submit math homework", "default_description": "Complete and submit math assignment before deadline", "default_priority": "HIGH"},
        {"category": "Personal & Household", "subcategory": "Students", "template_name": "Study for chemistry exam", "default_title": "Study for chemistry test", "default_description": "Review chemistry notes and practice problems for upcoming exam", "default_priority": "HIGH"},
        {"category": "Personal & Household", "subcategory": "Students", "template_name": "Group project call", "default_title": "Group project meeting", "default_description": "Join scheduled group project meeting to discuss progress and next steps", "default_priority": "MEDIUM"},
        {"category": "Personal & Household", "subcategory": "Couples", "template_name": "Anniversary dinner booking", "default_title": "Book anniversary dinner", "default_description": "Make reservation at favorite restaurant for anniversary celebration", "default_priority": "MEDIUM"},
        
        # Personal & Household continued (10 more)
        {"category": "Personal & Household", "subcategory": "Couples", "template_name": "Monthly rent payment", "default_title": "Pay monthly rent", "default_description": "Pay monthly rent on time to avoid late fees", "default_priority": "HIGH"},
        {"category": "Personal & Household", "subcategory": "Couples", "template_name": "Weekend grocery run", "default_title": "Weekend grocery shopping", "default_description": "Buy groceries and household essentials for the week", "default_priority": "MEDIUM"},
        {"category": "Personal & Household", "subcategory": "Retirees", "template_name": "Doctor's appointment", "default_title": "Visit doctor for checkup", "default_description": "Attend scheduled medical appointment for routine checkup", "default_priority": "HIGH"},
        {"category": "Personal & Household", "subcategory": "Retirees", "template_name": "Pension paperwork", "default_title": "Complete pension paperwork", "default_description": "Fill out and submit required pension documentation", "default_priority": "HIGH"},
        {"category": "Personal & Household", "subcategory": "Retirees", "template_name": "Call grandchildren", "default_title": "Video call with grandchildren", "default_description": "Schedule and make video call to connect with grandchildren", "default_priority": "LOW"},
        {"category": "Personal & Household", "subcategory": "Travelers", "template_name": "Flight check-in", "default_title": "Online flight check-in", "default_description": "Complete online check-in for upcoming flight", "default_priority": "HIGH"},
        {"category": "Personal & Household", "subcategory": "Travelers", "template_name": "Hotel reservation confirmation", "default_title": "Confirm hotel booking", "default_description": "Call hotel to confirm reservation details and special requests", "default_priority": "MEDIUM"},
        {"category": "Personal & Household", "subcategory": "Travelers", "template_name": "Pack essentials", "default_title": "Pack travel essentials", "default_description": "Pack clothes, documents, and essentials for upcoming trip", "default_priority": "MEDIUM"},
        {"category": "Personal & Household", "subcategory": "Pet Owners", "template_name": "Vet visit reminder", "default_title": "Pet veterinary appointment", "default_description": "Take pet for scheduled veterinary checkup or vaccination", "default_priority": "HIGH"},
        {"category": "Personal & Household", "subcategory": "Pet Owners", "template_name": "Buy pet food", "default_title": "Purchase pet food", "default_description": "Buy pet food and necessary supplies before running out", "default_priority": "MEDIUM"},
        
        # Professionals & Freelancers (20 templates)
        {"category": "Professionals & Freelancers", "subcategory": "Freelancers", "template_name": "Invoice client", "default_title": "Send client invoice", "default_description": "Create and send invoice to client for completed work", "default_priority": "HIGH"},
        {"category": "Professionals & Freelancers", "subcategory": "Freelancers", "template_name": "Project milestone review", "default_title": "Review project milestone", "default_description": "Review completed project milestone and prepare status report", "default_priority": "MEDIUM"},
        {"category": "Professionals & Freelancers", "subcategory": "Freelancers", "template_name": "Send design update", "default_title": "Send design update to client", "default_description": "Send latest design updates and revisions to client for approval", "default_priority": "HIGH"},
        {"category": "Professionals & Freelancers", "subcategory": "Consultants", "template_name": "Client strategy call", "default_title": "Client strategy meeting", "default_description": "Conduct strategy consultation call with client to discuss project direction", "default_priority": "HIGH"},
        {"category": "Professionals & Freelancers", "subcategory": "Consultants", "template_name": "Share feedback deck", "default_title": "Send feedback presentation", "default_description": "Share feedback and recommendations deck with client stakeholders", "default_priority": "MEDIUM"},
        {"category": "Professionals & Freelancers", "subcategory": "Consultants", "template_name": "Proposal submission", "default_title": "Submit project proposal", "default_description": "Submit detailed project proposal to potential client", "default_priority": "HIGH"},
        {"category": "Professionals & Freelancers", "subcategory": "Designers", "template_name": "Client feedback follow-up", "default_title": "Follow up on design feedback", "default_description": "Follow up with client on design feedback and next steps", "default_priority": "MEDIUM"},
        {"category": "Professionals & Freelancers", "subcategory": "Designers", "template_name": "Deliver mockups", "default_title": "Deliver design mockups", "default_description": "Deliver completed design mockups to client for review", "default_priority": "HIGH"},
        {"category": "Professionals & Freelancers", "subcategory": "Designers", "template_name": "Share design file", "default_title": "Share design files", "default_description": "Share final design files and assets with client", "default_priority": "HIGH"},
        {"category": "Professionals & Freelancers", "subcategory": "Developers", "template_name": "Bug fix follow-up", "default_title": "Follow up on bug fix", "default_description": "Follow up on reported bug fix and test resolution", "default_priority": "HIGH"},
        {"category": "Professionals & Freelancers", "subcategory": "Developers", "template_name": "Sprint planning", "default_title": "Sprint planning meeting", "default_description": "Participate in sprint planning and task estimation session", "default_priority": "HIGH"},
        {"category": "Professionals & Freelancers", "subcategory": "Developers", "template_name": "Code review reminder", "default_title": "Complete code review", "default_description": "Review team member's code and provide feedback", "default_priority": "MEDIUM"},
        {"category": "Professionals & Freelancers", "subcategory": "Marketers", "template_name": "Launch ad campaign", "default_title": "Launch marketing campaign", "default_description": "Launch new advertising campaign across selected channels", "default_priority": "HIGH"},
        {"category": "Professionals & Freelancers", "subcategory": "Marketers", "template_name": "Check social posts", "default_title": "Review social media posts", "default_description": "Review and approve scheduled social media content", "default_priority": "MEDIUM"},
        {"category": "Professionals & Freelancers", "subcategory": "Marketers", "template_name": "Report performance", "default_title": "Generate performance report", "default_description": "Create monthly marketing performance report with key metrics", "default_priority": "MEDIUM"},
        {"category": "Professionals & Freelancers", "subcategory": "PR Professionals", "template_name": "Media pitch follow-up", "default_title": "Follow up on media pitch", "default_description": "Follow up with journalists on recent media pitch", "default_priority": "HIGH"},
        {"category": "Professionals & Freelancers", "subcategory": "PR Professionals", "template_name": "Journalist check-in", "default_title": "Check in with key journalist", "default_description": "Regular check-in call with key journalist contact", "default_priority": "MEDIUM"},
        {"category": "Professionals & Freelancers", "subcategory": "PR Professionals", "template_name": "Press release review", "default_title": "Review press release draft", "default_description": "Review and finalize press release before distribution", "default_priority": "HIGH"},
        {"category": "Professionals & Freelancers", "subcategory": "Content Creators", "template_name": "Video upload", "default_title": "Upload video content", "default_description": "Upload and optimize video content for platform", "default_priority": "HIGH"},
        {"category": "Professionals & Freelancers", "subcategory": "Content Creators", "template_name": "Draft blog post", "default_title": "Write blog post draft", "default_description": "Create first draft of blog post on assigned topic", "default_priority": "MEDIUM"},
        
        # Teams & Businesses (30 templates)
        {"category": "Teams & Businesses", "subcategory": "Small Business Owners", "template_name": "Staff payroll", "default_title": "Process monthly payroll", "default_description": "Process and distribute monthly payroll for all employees", "default_priority": "HIGH"},
        {"category": "Teams & Businesses", "subcategory": "Small Business Owners", "template_name": "Vendor follow-up", "default_title": "Follow up with vendor", "default_description": "Follow up with vendor regarding delivery or service status", "default_priority": "MEDIUM"},
        {"category": "Teams & Businesses", "subcategory": "Small Business Owners", "template_name": "Inventory check", "default_title": "Monthly inventory check", "default_description": "Conduct monthly inventory check and update stock levels", "default_priority": "MEDIUM"},
        {"category": "Teams & Businesses", "subcategory": "Startup Founders", "template_name": "Investor update email", "default_title": "Send investor update", "default_description": "Send monthly investor update with key metrics and progress", "default_priority": "HIGH"},
        {"category": "Teams & Businesses", "subcategory": "Startup Founders", "template_name": "Pitch deck follow-up", "default_title": "Follow up on pitch presentation", "default_description": "Follow up with investors after pitch presentation", "default_priority": "HIGH"},
        {"category": "Teams & Businesses", "subcategory": "Startup Founders", "template_name": "Weekly sprint reminder", "default_title": "Weekly sprint review", "default_description": "Conduct weekly sprint review and planning session", "default_priority": "MEDIUM"},
        {"category": "Teams & Businesses", "subcategory": "CEOs", "template_name": "Board meeting prep", "default_title": "Prepare for board meeting", "default_description": "Prepare materials and agenda for upcoming board meeting", "default_priority": "HIGH"},
        {"category": "Teams & Businesses", "subcategory": "CEOs", "template_name": "Quarterly strategy review", "default_title": "Quarterly strategy session", "default_description": "Conduct quarterly business strategy review and planning", "default_priority": "HIGH"},
        {"category": "Teams & Businesses", "subcategory": "CEOs", "template_name": "Investor call", "default_title": "Investor relations call", "default_description": "Scheduled call with key investors and stakeholders", "default_priority": "HIGH"},
        {"category": "Teams & Businesses", "subcategory": "Managers", "template_name": "Team meeting", "default_title": "Weekly team meeting", "default_description": "Conduct weekly team meeting to discuss progress and priorities", "default_priority": "HIGH"},
        {"category": "Teams & Businesses", "subcategory": "Managers", "template_name": "Project deadline", "default_title": "Project deadline review", "default_description": "Review project progress and ensure deadline compliance", "default_priority": "HIGH"},
        {"category": "Teams & Businesses", "subcategory": "Managers", "template_name": "Staff check-in", "default_title": "One-on-one staff meeting", "default_description": "Individual check-in meeting with team member", "default_priority": "MEDIUM"},
        {"category": "Teams & Businesses", "subcategory": "HR Managers", "template_name": "Candidate interview", "default_title": "Job candidate interview", "default_description": "Conduct interview with potential new hire", "default_priority": "HIGH"},
        {"category": "Teams & Businesses", "subcategory": "HR Managers", "template_name": "Employee onboarding", "default_title": "New employee onboarding", "default_description": "Complete onboarding process for new team member", "default_priority": "HIGH"},
        {"category": "Teams & Businesses", "subcategory": "HR Managers", "template_name": "Policy reminder", "default_title": "Policy update reminder", "default_description": "Send reminder about updated company policies", "default_priority": "MEDIUM"},
        {"category": "Teams & Businesses", "subcategory": "Recruiters", "template_name": "Candidate follow-up", "default_title": "Follow up with candidate", "default_description": "Follow up with job candidate after interview", "default_priority": "HIGH"},
        {"category": "Teams & Businesses", "subcategory": "Recruiters", "template_name": "Job posting deadline", "default_title": "Job posting renewal", "default_description": "Renew or update job posting before expiration", "default_priority": "MEDIUM"},
        {"category": "Teams & Businesses", "subcategory": "Recruiters", "template_name": "Shortlist review", "default_title": "Review candidate shortlist", "default_description": "Review and finalize candidate shortlist for position", "default_priority": "HIGH"},
        {"category": "Teams & Businesses", "subcategory": "Customer Support Leads", "template_name": "Ticket escalation follow-up", "default_title": "Follow up on escalated ticket", "default_description": "Follow up on escalated customer support ticket", "default_priority": "HIGH"},
        {"category": "Teams & Businesses", "subcategory": "Customer Support Leads", "template_name": "Feedback survey", "default_title": "Send customer feedback survey", "default_description": "Send satisfaction survey to recent customers", "default_priority": "MEDIUM"},
        {"category": "Teams & Businesses", "subcategory": "Customer Support Leads", "template_name": "Client check-in", "default_title": "Proactive client check-in", "default_description": "Proactive check-in call with key client", "default_priority": "MEDIUM"},
        {"category": "Teams & Businesses", "subcategory": "Product Managers", "template_name": "Feature launch", "default_title": "Product feature launch", "default_description": "Coordinate launch of new product feature", "default_priority": "HIGH"},
        {"category": "Teams & Businesses", "subcategory": "Product Managers", "template_name": "Bug report follow-up", "default_title": "Follow up on bug report", "default_description": "Follow up on critical bug report resolution", "default_priority": "HIGH"},
        {"category": "Teams & Businesses", "subcategory": "Product Managers", "template_name": "Roadmap review", "default_title": "Product roadmap review", "default_description": "Review and update product development roadmap", "default_priority": "MEDIUM"},
        {"category": "Teams & Businesses", "subcategory": "Engineers", "template_name": "Code merge reminder", "default_title": "Code merge review", "default_description": "Review and merge pending code changes", "default_priority": "HIGH"},
        {"category": "Teams & Businesses", "subcategory": "Engineers", "template_name": "Release deadline", "default_title": "Software release preparation", "default_description": "Prepare for upcoming software release deadline", "default_priority": "HIGH"},
        {"category": "Teams & Businesses", "subcategory": "Engineers", "template_name": "Testing updates", "default_title": "Update test suite", "default_description": "Update and maintain automated test suite", "default_priority": "MEDIUM"},
        {"category": "Teams & Businesses", "subcategory": "Sales Teams", "template_name": "Lead follow-up", "default_title": "Follow up with sales lead", "default_description": "Follow up call with potential customer", "default_priority": "HIGH"},
        {"category": "Teams & Businesses", "subcategory": "Sales Teams", "template_name": "Client call", "default_title": "Client sales call", "default_description": "Scheduled sales presentation with client", "default_priority": "HIGH"},
        {"category": "Teams & Businesses", "subcategory": "Sales Teams", "template_name": "Renewal reminder", "default_title": "Contract renewal reminder", "default_description": "Remind client about upcoming contract renewal", "default_priority": "HIGH"},
        
        # Education & Learning (10 templates)
        {"category": "Education & Learning", "subcategory": "Teachers", "template_name": "Assignment collection", "default_title": "Collect student assignments", "default_description": "Collect and review student assignments for grading", "default_priority": "MEDIUM"},
        {"category": "Education & Learning", "subcategory": "Teachers", "template_name": "Grading deadline", "default_title": "Grade assignments by deadline", "default_description": "Complete grading of all assignments before reporting deadline", "default_priority": "HIGH"},
        {"category": "Education & Learning", "subcategory": "Teachers", "template_name": "Parent meeting", "default_title": "Schedule parent meeting", "default_description": "Schedule and conduct parent-teacher conference", "default_priority": "MEDIUM"},
        {"category": "Education & Learning", "subcategory": "Tutors", "template_name": "Student check-in", "default_title": "Check in with student progress", "default_description": "Review student progress and provide feedback", "default_priority": "MEDIUM"},
        {"category": "Education & Learning", "subcategory": "Tutors", "template_name": "Class reschedule", "default_title": "Reschedule tutoring session", "default_description": "Coordinate with student to reschedule tutoring session", "default_priority": "HIGH"},
        {"category": "Education & Learning", "subcategory": "Tutors", "template_name": "Homework reminder", "default_title": "Send homework reminder", "default_description": "Send reminder to student about upcoming homework deadline", "default_priority": "MEDIUM"},
        {"category": "Education & Learning", "subcategory": "University Admins", "template_name": "Exam schedule update", "default_title": "Update exam schedule", "default_description": "Update and distribute exam schedule to students", "default_priority": "HIGH"},
        {"category": "Education & Learning", "subcategory": "University Admins", "template_name": "Registration deadline", "default_title": "Course registration deadline", "default_description": "Remind students about course registration deadline", "default_priority": "HIGH"},
        {"category": "Education & Learning", "subcategory": "University Admins", "template_name": "Event reminder", "default_title": "Campus event reminder", "default_description": "Send reminder about upcoming campus event", "default_priority": "MEDIUM"},
        {"category": "Education & Learning", "subcategory": "EdTech Platforms", "template_name": "Lesson release", "default_title": "Release new lesson", "default_description": "Publish and notify students about new lesson content", "default_priority": "HIGH"},
        
        # Healthcare & Wellness (10 templates)
        {"category": "Healthcare & Wellness", "subcategory": "Doctors", "template_name": "Patient appointment", "default_title": "Patient consultation", "default_description": "Conduct patient consultation and examination", "default_priority": "HIGH"},
        {"category": "Healthcare & Wellness", "subcategory": "Doctors", "template_name": "Lab test follow-up", "default_title": "Review lab test results", "default_description": "Review patient lab test results and plan treatment", "default_priority": "HIGH"},
        {"category": "Healthcare & Wellness", "subcategory": "Doctors", "template_name": "Prescription reminder", "default_title": "Update patient prescription", "default_description": "Review and update patient prescription medications", "default_priority": "HIGH"},
        {"category": "Healthcare & Wellness", "subcategory": "Nurses", "template_name": "Medication schedule", "default_title": "Administer patient medication", "default_description": "Administer prescribed medication to patients", "default_priority": "HIGH"},
        {"category": "Healthcare & Wellness", "subcategory": "Nurses", "template_name": "Patient vitals update", "default_title": "Record patient vitals", "default_description": "Record and update patient vital signs", "default_priority": "HIGH"},
        {"category": "Healthcare & Wellness", "subcategory": "Nurses", "template_name": "Shift handover", "default_title": "Nursing shift handover", "default_description": "Complete shift handover with patient status updates", "default_priority": "HIGH"},
        {"category": "Healthcare & Wellness", "subcategory": "Clinics", "template_name": "Appointment confirmation", "default_title": "Confirm patient appointment", "default_description": "Call patient to confirm upcoming appointment", "default_priority": "MEDIUM"},
        {"category": "Healthcare & Wellness", "subcategory": "Clinics", "template_name": "Report collection follow-up", "default_title": "Follow up on report collection", "default_description": "Remind patient to collect medical reports", "default_priority": "LOW"},
        {"category": "Healthcare & Wellness", "subcategory": "Fitness Trainers", "template_name": "Client workout session", "default_title": "Personal training session", "default_description": "Conduct personal training session with client", "default_priority": "HIGH"},
        {"category": "Healthcare & Wellness", "subcategory": "Fitness Trainers", "template_name": "Progress tracking", "default_title": "Track fitness progress", "default_description": "Measure and track client's fitness progress and goals", "default_priority": "MEDIUM"},
        
        # Real Estate & Construction (10 templates)
        {"category": "Real Estate & Construction", "subcategory": "Real Estate Agents", "template_name": "Property showing", "default_title": "Schedule property showing", "default_description": "Arrange and conduct property showing for potential buyers", "default_priority": "HIGH"},
        {"category": "Real Estate & Construction", "subcategory": "Real Estate Agents", "template_name": "Buyer follow-up", "default_title": "Follow up with potential buyer", "default_description": "Follow up with potential buyer after property viewing", "default_priority": "HIGH"},
        {"category": "Real Estate & Construction", "subcategory": "Real Estate Agents", "template_name": "Paperwork deadline", "default_title": "Complete property paperwork", "default_description": "Complete and submit all required property transaction paperwork", "default_priority": "HIGH"},
        {"category": "Real Estate & Construction", "subcategory": "Property Managers", "template_name": "Rent collection", "default_title": "Monthly rent collection", "default_description": "Collect monthly rent from tenants", "default_priority": "HIGH"},
        {"category": "Real Estate & Construction", "subcategory": "Property Managers", "template_name": "Maintenance request follow-up", "default_title": "Follow up on maintenance request", "default_description": "Follow up on tenant maintenance request", "default_priority": "MEDIUM"},
        {"category": "Real Estate & Construction", "subcategory": "Property Managers", "template_name": "Lease renewal", "default_title": "Process lease renewal", "default_description": "Process lease renewal for existing tenant", "default_priority": "HIGH"},
        {"category": "Real Estate & Construction", "subcategory": "Contractors", "template_name": "Milestone update", "default_title": "Project milestone update", "default_description": "Update client on project milestone completion", "default_priority": "MEDIUM"},
        {"category": "Real Estate & Construction", "subcategory": "Contractors", "template_name": "Material order follow-up", "default_title": "Follow up on material delivery", "default_description": "Follow up with supplier on material delivery status", "default_priority": "MEDIUM"},
        {"category": "Real Estate & Construction", "subcategory": "Contractors", "template_name": "Payment reminder", "default_title": "Send payment reminder", "default_description": "Send payment reminder to client for completed work", "default_priority": "HIGH"},
        {"category": "Real Estate & Construction", "subcategory": "Architects", "template_name": "Design approval", "default_title": "Get design approval", "default_description": "Submit design for client approval", "default_priority": "HIGH"},
        
        # Hospitality & Travel (10 templates) 
        {"category": "Hospitality & Travel", "subcategory": "Event Planners", "template_name": "Vendor check-in", "default_title": "Check with event vendors", "default_description": "Follow up with vendors for upcoming event", "default_priority": "HIGH"},
        {"category": "Hospitality & Travel", "subcategory": "Event Planners", "template_name": "Guest list follow-up", "default_title": "Update guest list", "default_description": "Follow up on RSVP responses and update guest list", "default_priority": "MEDIUM"},
        {"category": "Hospitality & Travel", "subcategory": "Event Planners", "template_name": "Decor setup reminder", "default_title": "Coordinate decor setup", "default_description": "Coordinate with team for event decoration setup", "default_priority": "HIGH"},
        {"category": "Hospitality & Travel", "subcategory": "Wedding Planners", "template_name": "Venue booking", "default_title": "Confirm venue booking", "default_description": "Confirm wedding venue booking and details", "default_priority": "HIGH"},
        {"category": "Hospitality & Travel", "subcategory": "Wedding Planners", "template_name": "Client approvals", "default_title": "Get client approvals", "default_description": "Get final approvals from bride and groom", "default_priority": "HIGH"},
        {"category": "Hospitality & Travel", "subcategory": "Hotels", "template_name": "Guest check-in follow-up", "default_title": "Guest satisfaction check", "default_description": "Follow up with guests about their stay experience", "default_priority": "MEDIUM"},
        {"category": "Hospitality & Travel", "subcategory": "Hotels", "template_name": "Booking confirmation", "default_title": "Confirm hotel booking", "default_description": "Send booking confirmation to guest", "default_priority": "HIGH"},
        {"category": "Hospitality & Travel", "subcategory": "Restaurants", "template_name": "Reservation reminder", "default_title": "Confirm reservation", "default_description": "Call to confirm customer reservation", "default_priority": "MEDIUM"},
        {"category": "Hospitality & Travel", "subcategory": "Travel Agents", "template_name": "Flight booking", "default_title": "Book client flight", "default_description": "Book flight tickets for client travel", "default_priority": "HIGH"},
        {"category": "Hospitality & Travel", "subcategory": "Travel Agents", "template_name": "Client itinerary", "default_title": "Send travel itinerary", "default_description": "Send detailed travel itinerary to client", "default_priority": "HIGH"},
        
        # Retail & Supply Chain (10 templates)
        {"category": "Retail & Supply Chain", "subcategory": "E-commerce Sellers", "template_name": "Order shipment reminder", "default_title": "Ship customer order", "default_description": "Package and ship customer order", "default_priority": "HIGH"},
        {"category": "Retail & Supply Chain", "subcategory": "E-commerce Sellers", "template_name": "Inventory restock", "default_title": "Restock inventory", "default_description": "Reorder low-stock items from suppliers", "default_priority": "MEDIUM"},
        {"category": "Retail & Supply Chain", "subcategory": "E-commerce Sellers", "template_name": "Customer review request", "default_title": "Request customer review", "default_description": "Send review request to recent customers", "default_priority": "LOW"},
        {"category": "Retail & Supply Chain", "subcategory": "Marketplace Vendors", "template_name": "Stock update", "default_title": "Update stock levels", "default_description": "Update product stock levels on marketplace", "default_priority": "MEDIUM"},
        {"category": "Retail & Supply Chain", "subcategory": "Marketplace Vendors", "template_name": "Order fulfillment follow-up", "default_title": "Follow up on order fulfillment", "default_description": "Follow up on pending order fulfillment", "default_priority": "HIGH"},
        {"category": "Retail & Supply Chain", "subcategory": "Supply Chain Managers", "template_name": "Shipment status follow-up", "default_title": "Check shipment status", "default_description": "Follow up on shipment delivery status", "default_priority": "MEDIUM"},
        {"category": "Retail & Supply Chain", "subcategory": "Warehouse Managers", "template_name": "Inventory check", "default_title": "Daily inventory check", "default_description": "Conduct daily inventory count and update", "default_priority": "HIGH"},
        {"category": "Retail & Supply Chain", "subcategory": "Retail Store Owners", "template_name": "Staff schedule reminder", "default_title": "Review staff schedule", "default_description": "Review and finalize weekly staff schedule", "default_priority": "MEDIUM"},
        {"category": "Retail & Supply Chain", "subcategory": "Delivery Startups", "template_name": "Rider schedule", "default_title": "Schedule delivery riders", "default_description": "Schedule and assign delivery routes to riders", "default_priority": "HIGH"},
        {"category": "Retail & Supply Chain", "subcategory": "Logistics Companies", "template_name": "Shipment tracking", "default_title": "Update shipment tracking", "default_description": "Update tracking information for customer shipments", "default_priority": "MEDIUM"},
        
        # Finance & Legal (10 templates)
        {"category": "Finance & Legal", "subcategory": "Accountants", "template_name": "Filing reminder", "default_title": "Tax filing deadline", "default_description": "Complete tax filing for client before deadline", "default_priority": "HIGH"},
        {"category": "Finance & Legal", "subcategory": "Accountants", "template_name": "Client data collection", "default_title": "Collect client documents", "default_description": "Follow up with client for required financial documents", "default_priority": "MEDIUM"},
        {"category": "Finance & Legal", "subcategory": "Accountants", "template_name": "Payment follow-up", "default_title": "Follow up on payment", "default_description": "Follow up with client on outstanding payment", "default_priority": "HIGH"},
        {"category": "Finance & Legal", "subcategory": "Auditors", "template_name": "Compliance reminder", "default_title": "Compliance audit reminder", "default_description": "Remind client about upcoming compliance audit", "default_priority": "HIGH"},
        {"category": "Finance & Legal", "subcategory": "Financial Advisors", "template_name": "Portfolio review", "default_title": "Client portfolio review", "default_description": "Review and analyze client investment portfolio", "default_priority": "MEDIUM"},
        {"category": "Finance & Legal", "subcategory": "Tax Consultants", "template_name": "Annual filing reminders", "default_title": "Annual tax filing reminder", "default_description": "Remind client about annual tax filing requirements", "default_priority": "HIGH"},
        {"category": "Finance & Legal", "subcategory": "Lawyers", "template_name": "Court appearance reminder", "default_title": "Court hearing preparation", "default_description": "Prepare for upcoming court hearing", "default_priority": "HIGH"},
        {"category": "Finance & Legal", "subcategory": "Lawyers", "template_name": "Client meeting follow-up", "default_title": "Follow up client meeting", "default_description": "Follow up on action items from client meeting", "default_priority": "MEDIUM"},
        {"category": "Finance & Legal", "subcategory": "Legal Assistants", "template_name": "Client call reminder", "default_title": "Client call reminder", "default_description": "Remind lawyer about scheduled client call", "default_priority": "MEDIUM"},
        {"category": "Finance & Legal", "subcategory": "Notaries", "template_name": "Appointment follow-up", "default_title": "Notary appointment follow-up", "default_description": "Follow up on document notarization appointment", "default_priority": "MEDIUM"},
        
        # Community & Organizations (10 templates)
        {"category": "Community & Organizations", "subcategory": "NGOs", "template_name": "Volunteer follow-up", "default_title": "Follow up with volunteers", "default_description": "Check in with volunteers about upcoming activities", "default_priority": "MEDIUM"},
        {"category": "Community & Organizations", "subcategory": "NGOs", "template_name": "Donor update", "default_title": "Send donor update", "default_description": "Send progress update to donors and supporters", "default_priority": "MEDIUM"},
        {"category": "Community & Organizations", "subcategory": "NGOs", "template_name": "Event reminders", "default_title": "Remind about charity event", "default_description": "Send reminder about upcoming charity event", "default_priority": "MEDIUM"},
        {"category": "Community & Organizations", "subcategory": "Charities", "template_name": "Donation reminder", "default_title": "Send donation reminder", "default_description": "Send gentle reminder about donation opportunity", "default_priority": "LOW"},
        {"category": "Community & Organizations", "subcategory": "Churches", "template_name": "Service reminder", "default_title": "Weekly service preparation", "default_description": "Prepare for weekly church service", "default_priority": "MEDIUM"},
        {"category": "Community & Organizations", "subcategory": "Churches", "template_name": "Event follow-ups", "default_title": "Follow up on church event", "default_description": "Follow up with attendees after church event", "default_priority": "LOW"},
        {"category": "Community & Organizations", "subcategory": "Mosques", "template_name": "Friday prayer reminder", "default_title": "Friday prayer announcement", "default_description": "Send Friday prayer time announcement", "default_priority": "MEDIUM"},
        {"category": "Community & Organizations", "subcategory": "Sports Clubs", "template_name": "Practice session", "default_title": "Team practice session", "default_description": "Conduct team practice and training", "default_priority": "MEDIUM"},
        {"category": "Community & Organizations", "subcategory": "Music Bands", "template_name": "Rehearsal reminder", "default_title": "Band rehearsal reminder", "default_description": "Remind band members about rehearsal session", "default_priority": "MEDIUM"},
        {"category": "Community & Organizations", "subcategory": "Local Communities", "template_name": "Townhall reminder", "default_title": "Town hall meeting reminder", "default_description": "Remind residents about town hall meeting", "default_priority": "MEDIUM"}
    ]
    
    # Create templates in database
    created_count = 0
    for template_data in icp_templates:
        try:
            # Convert priority string to enum - Fix the enum values
            if template_data["default_priority"] == "HIGH":
                priority = PriorityEnum.HIGH
            elif template_data["default_priority"] == "LOW":
                priority = PriorityEnum.LOW
            else:
                priority = PriorityEnum.MEDIUM
            
            new_template = TaskTemplate(
                workspace_id=None,  # Global template
                category=template_data["category"],
                subcategory=template_data["subcategory"],
                template_name=template_data["template_name"],
                default_title=template_data["default_title"],
                default_description=template_data["default_description"],
                default_priority=priority,
                is_global=True,
                is_active=True
            )
            db.add(new_template)
            created_count += 1
        except Exception as e:
            print(f"Error creating template {template_data['template_name']}: {e}")
            continue
    
    try:
        db.commit()
        print(f"✅ Successfully created {created_count} default task templates")
        
        # Fix existing templates with incorrect priority values
        incorrect_priority_templates = db.query(TaskTemplate).filter(
            TaskTemplate.is_global == True
        ).all()
        
        fixed_count = 0
        for template in incorrect_priority_templates:
            # Fix priority enum values that are stored as strings
            if hasattr(template.default_priority, 'value'):
                priority_value = template.default_priority.value
            else:
                priority_value = str(template.default_priority)
                
            # Fix the priority values
            if priority_value in ['High', 'HIGH']:
                template.default_priority = PriorityEnum.HIGH
                fixed_count += 1
            elif priority_value in ['Low', 'LOW']:
                template.default_priority = PriorityEnum.LOW
                fixed_count += 1
            elif priority_value in ['Medium', 'MEDIUM']:
                template.default_priority = PriorityEnum.MEDIUM
                fixed_count += 1
        
        if fixed_count > 0:
            db.commit()
            print(f"✅ Fixed {fixed_count} templates with incorrect priority values")
        
        # Remove duplicate 'Inventory check' template from Teams & Businesses (keep the one in Retail & Supply Chain)
        duplicate_template = db.query(TaskTemplate).filter(
            TaskTemplate.category == "Teams & Businesses",
            TaskTemplate.subcategory == "Small Business Owners",
            TaskTemplate.template_name == "Inventory check",
            TaskTemplate.is_global == True
        ).first()
        
        if duplicate_template:
            db.delete(duplicate_template)
            db.commit()
            print(f"✅ Removed duplicate 'Inventory check' template from Teams & Businesses category")
        
        # Verify count
        total_count = db.query(TaskTemplate).filter(TaskTemplate.is_global == True).count()
        print(f"✅ Final template count in database: {total_count}")
        
    except Exception as e:
        db.rollback()
        print(f"❌ Failed to create/fix default task templates: {e}")

# Initialize default task templates
with SessionLocal() as db:
    populate_default_task_templates(db)

def get_plan_limits(plan: str, db: Session = None):
    """Get plan limits and pricing from database configurations with fallback to hardcoded values"""
    
    # If database session is provided, try to get from database first
    if db:
        try:
            plan_config = db.query(PlanConfiguration).filter(
                PlanConfiguration.plan_name == plan.upper()
            ).first()
            
            if plan_config:
                return {
                    "max_members": plan_config.max_members,
                    "max_workspaces": plan_config.max_workspaces,
                    "max_tasks_per_workspace": plan_config.max_tasks_per_workspace,
                    "analytics": plan_config.analytics,
                    "monthly_price": plan_config.monthly_price,
                    "zoho_plan_code": plan_config.zoho_plan_code,
                    "zoho_billing_enabled": plan_config.zoho_billing_enabled,
                    "features": plan_config.features or {}
                }
        except Exception as e:
            # If database query fails, fall back to hardcoded values
            print(f"Warning: Failed to get plan limits from database: {e}")
    
    # Fallback to hardcoded values for backward compatibility
    limits = {
        "FREE": {
            "max_members": 5,  # Updated: 5 members per workspace
            "max_workspaces": 3,  # NEW: 3 workspaces total for free plan
            "max_tasks_per_workspace": 3,
            "analytics": False,
            "monthly_price": 0,
            "zoho_plan_code": "TASKCHIME_FREE",
            "zoho_billing_enabled": True,
            "features": {"basic_reminders": True, "email_notifications": True}
        },
        "PRO": {
            "max_members": 10,
            "max_workspaces": -1,  # Unlimited workspaces
            "max_tasks_per_workspace": -1,  # Unlimited
            "analytics": True,
            "monthly_price": 2000,  # $20.00
            "zoho_plan_code": "TASKCHIME_PRO", 
            "zoho_billing_enabled": True,
            "features": {"basic_reminders": True, "email_notifications": True, "advanced_analytics": True, "team_management": True}
        },
        "PREMIUM": {
            "max_members": -1,  # Unlimited
            "max_workspaces": -1,  # Unlimited workspaces
            "max_tasks_per_workspace": -1,  # Unlimited
            "analytics": True,
            "monthly_price": 5000,  # $50.00
            "zoho_plan_code": "TASKCHIME_PREMIUM",
            "zoho_billing_enabled": True,
            "features": {"basic_reminders": True, "email_notifications": True, "advanced_analytics": True, "team_management": True, "location_reminders": True, "priority_support": True}
        },
        # Keep backward compatibility
        "Free": {
            "max_members": 5,  # Updated: 5 members per workspace
            "max_workspaces": 3,  # NEW: 3 workspaces total for free plan
            "max_tasks_per_workspace": 3,
            "analytics": False,
            "monthly_price": 0,
            "zoho_plan_code": "TASKCHIME_FREE",
            "zoho_billing_enabled": True,
            "features": {"basic_reminders": True, "email_notifications": True}
        },
        "Pro": {
            "max_members": 10,
            "max_workspaces": -1,  # Unlimited workspaces
            "max_tasks_per_workspace": -1,  # Unlimited
            "analytics": True,
            "monthly_price": 2000,  # $20.00
            "zoho_plan_code": "TASKCHIME_PRO", 
            "zoho_billing_enabled": True,
            "features": {"basic_reminders": True, "email_notifications": True, "advanced_analytics": True, "team_management": True}
        },
        "Premium": {
            "max_members": -1,  # Unlimited
            "max_workspaces": -1,  # Unlimited workspaces
            "max_tasks_per_workspace": -1,  # Unlimited
            "analytics": True,
            "monthly_price": 5000,  # $50.00
            "zoho_plan_code": "TASKCHIME_PREMIUM",
            "zoho_billing_enabled": True,
            "features": {"basic_reminders": True, "email_notifications": True, "advanced_analytics": True, "team_management": True, "location_reminders": True, "priority_support": True}
        }
    }
    return limits.get(plan, limits["FREE"])

def check_member_limit(workspace_id: str, db: Session):
    """Check if workspace can add more members based on plan"""
    # Get workspace and its plan
    workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not workspace:
        return False, "Workspace not found"
    
    # Get active plan
    plan = db.query(WorkspacePlan).filter(
        WorkspacePlan.workspace_id == workspace_id,
        WorkspacePlan.status == PlanStatusEnum.ACTIVE
    ).first()
    
    current_plan = plan.plan.value if plan else "Free"
    limits = get_plan_limits(current_plan, db)
    
    # Check member limit
    if limits["max_members"] == -1:  # Unlimited
        return True, "Unlimited members allowed"
    
    # Count current active members
    current_member_count = db.query(Member).filter(
        Member.workspace_id == workspace_id,
        Member.status == StatusEnum.ACTIVE
    ).count()
    
    if current_member_count >= limits["max_members"]:
        if current_plan.lower() == "free":
            return False, f"Free plan allows maximum {limits['max_members']} members per workspace. Upgrade to Pro ($20/month) for up to 10 members or Premium ($50/month) for unlimited members and workspaces."
        else:
            return False, f"{current_plan} plan allows maximum {limits['max_members']} members per workspace"
    
    return True, "Member limit OK"

def check_workspace_limit(user_id: str, db: Session):
    """Check if user can create more workspaces based on their account plan"""
    try:
        # Get user's account plan preference
        user_pref = db.query(UserPreference).filter(UserPreference.user_id == user_id).first()
        account_plan = user_pref.account_plan.value if user_pref and user_pref.account_plan else "FREE"
        
        # Count workspaces owned by user
        current_workspace_count = db.query(Workspace).filter(Workspace.owner_user_id == user_id).count()
        
        # Get plan limits
        limits = get_plan_limits(account_plan, db)
        max_workspaces = limits.get("max_workspaces", 3)  # Default to 3 for free
        
        if max_workspaces == -1:  # Unlimited
            return True, "Unlimited workspaces allowed"
        
        if current_workspace_count >= max_workspaces:
            if account_plan.lower() == "free":
                return False, f"Free plan allows maximum {max_workspaces} workspaces. You currently have {current_workspace_count}. Upgrade to Pro ($20/month) for unlimited workspaces!"
            else:
                return False, f"{account_plan} plan allows maximum {max_workspaces} workspaces"
        
        return True, "Workspace limit OK"
        
    except Exception as e:
        print(f"Error checking workspace limit: {e}")
        return True, "Error checking workspace limit, allowing creation"

# Dependency to get DB session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Password utilities
def hash_password(password: str) -> str:
    """Hash a password using bcrypt"""
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash"""
    if not hashed_password:
        return False
    return pwd_context.verify(plain_password, hashed_password)

# Security
security = HTTPBearer()

# Pydantic Models
class PlanConfigurationCreate(BaseModel):
    plan_name: str
    display_name: str
    max_members: int
    max_workspaces: int
    max_tasks_per_workspace: int
    analytics: bool = False
    monthly_price: int
    zoho_plan_code: str
    zoho_billing_enabled: bool = True
    features: Optional[Dict] = None

class PlanConfigurationUpdate(BaseModel):
    display_name: Optional[str] = None
    max_members: Optional[int] = None
    max_workspaces: Optional[int] = None
    max_tasks_per_workspace: Optional[int] = None
    analytics: Optional[bool] = None
    monthly_price: Optional[int] = None
    zoho_plan_code: Optional[str] = None
    zoho_billing_enabled: Optional[bool] = None
    features: Optional[Dict] = None

class PlanConfigurationResponse(BaseModel):
    id: str
    plan_name: str
    display_name: str
    max_members: int
    max_workspaces: int
    max_tasks_per_workspace: int
    analytics: bool
    monthly_price: int
    zoho_plan_code: str
    zoho_billing_enabled: bool
    features: Optional[Dict]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class UserResponse(BaseModel):
    id: str
    email: str
    name: str
    picture: Optional[str] = None
    session_token: Optional[str] = None
    is_admin: Optional[bool] = False
    
    class Config:
        from_attributes = True

class TaskTemplateResponse(BaseModel):
    id: str
    workspace_id: Optional[str]
    category: str
    subcategory: str
    template_name: str
    default_title: str
    default_description: Optional[str]
    default_priority: PriorityEnum
    is_global: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

class TaskTemplateCreate(BaseModel):
    workspace_id: Optional[str] = None
    category: str = Field(..., max_length=100)
    subcategory: str = Field(..., max_length=100)
    template_name: str = Field(..., max_length=255)
    default_title: str = Field(..., max_length=100)
    default_description: Optional[str] = Field(None, max_length=500)
    default_priority: PriorityEnum = PriorityEnum.MEDIUM
    is_global: bool = True

class TaskTemplateUpdate(BaseModel):
    category: Optional[str] = Field(None, max_length=100)
    subcategory: Optional[str] = Field(None, max_length=100)
    template_name: Optional[str] = Field(None, max_length=255)
    default_title: Optional[str] = Field(None, max_length=100)
    default_description: Optional[str] = Field(None, max_length=500)
    default_priority: Optional[PriorityEnum] = None
    is_active: Optional[bool] = None

class WorkspaceTemplatePreferenceResponse(BaseModel):
    id: str
    workspace_id: str
    use_global_templates: bool
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

class WorkspaceTemplatePreferenceUpdate(BaseModel):
    use_global_templates: bool

class WorkspaceResponse(BaseModel):
    id: str
    name: str
    slug: str
    owner_user_id: str
    timezone: str
    locale: str
    created_at: datetime
    plan: str  # Added plan field for paywall functionality
    banner_image_url: Optional[str] = None  # Workspace banner image URL
    workspace_color: Optional[str] = None  # Workspace background color customization
    header_color: Optional[str] = None  # Workspace header color customization
    
    class Config:
        from_attributes = True

class WorkspaceCreate(BaseModel):
    name: str
    timezone: str = "UTC"
    locale: str = "en"

class TaskAssigneeResponse(BaseModel):
    id: str
    assignee_user_id: Optional[str] = None
    assignee_email: str
    assignee_whatsapp: Optional[str] = None
    is_invited: bool = False
    
    class Config:
        from_attributes = True

class MemberResponse(BaseModel):
    id: str
    workspace_id: str
    user_id: str
    email: str
    display_name: Optional[str] = None
    whatsapp: Optional[str] = None
    role: str  # Change to string for easier frontend handling
    status: str  # Change to string for easier frontend handling
    
    class Config:
        from_attributes = True

class TaskResponse(BaseModel):
    id: str
    workspace_id: str
    title: str
    description: Optional[str] = None
    status: TaskStatusEnum
    due_at: Optional[datetime] = None
    priority: PriorityEnum
    archived: bool
    assignee_email: Optional[str] = None  # Keep for backward compatibility
    assignee_user_id: Optional[str] = None  # Keep for backward compatibility
    assignees: List[TaskAssigneeResponse] = []  # New multiple assignees field
    created_by_user_id: Optional[str] = None
    created_by_email: Optional[str] = None  # Add this field
    created_by_name: Optional[str] = None  # Add user name field
    created_by_picture: Optional[str] = None  # Add user picture field
    assigned_to_email: Optional[str] = None  # Add this field for frontend compatibility
    assignee_name: Optional[str] = None  # Add assignee name field
    assignee_picture: Optional[str] = None  # Add assignee picture field
    reminder_plan: Optional[ReminderPlanEnum] = None
    acceptance_state: Optional[AcceptanceStateEnum] = None
    # New reminder fields for frontend
    reminder_enabled: bool = True
    reminder_offset_days: int = 0
    reminder_offset_hours: int = 0
    recurring_type: str = "none"
    recurring_interval: int = 1
    # Stop reminder settings
    stop_reminder_after_days: Optional[int] = None
    max_reminder_count: Optional[int] = None
    next_reminder_due: Optional[datetime] = None
    # Review system
    review_rating: Optional[int] = None
    review_comment: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    status_changed_at: Optional[datetime] = None
    tags: List[str] = []  # Array of hashtags
    # Special Updates system (Premium feature)
    special_update_recipients: List["SpecialUpdateRecipient"] = []
    # Task Resources
    resources: Optional[Dict[str, Any]] = None  # Resources object with notes, links, files, photos, drive links
    # Location-based reminders
    location_reminder_enabled: bool = False
    location_latitude: Optional[float] = None
    location_longitude: Optional[float] = None
    location_address: Optional[str] = None
    location_radius: int = 100
    # Completion tracking
    completed_at: Optional[datetime] = None
    
    # Notification preferences - CRITICAL for silent notification functionality
    notification_preferences: Optional[Dict[str, Any]] = None
    
    @field_validator('tags', mode='before')
    @classmethod
    def parse_tags(cls, v):
        if isinstance(v, str):
            try:
                return json.loads(v) if v else []
            except (json.JSONDecodeError, TypeError):
                return []
        elif isinstance(v, list):
            return v
        else:
            return []
    
    @field_validator('special_update_recipients', mode='before')  
    @classmethod
    def parse_special_recipients(cls, v):
        if isinstance(v, str):
            try:
                recipients_data = json.loads(v) if v else []
                # Convert to SpecialUpdateRecipient objects if needed
                return recipients_data
            except (json.JSONDecodeError, TypeError):
                return []
        elif isinstance(v, list):
            return v
        else:
            return []
    
    @field_validator('resources', mode='before')
    @classmethod  
    def parse_resources(cls, v):
        if isinstance(v, str):
            try:
                return json.loads(v) if v else None
            except (json.JSONDecodeError, TypeError):
                return None
        elif isinstance(v, dict):
            return v
        else:
            return None
    
    @field_validator('notification_preferences', mode='before')
    @classmethod
    def parse_notification_preferences(cls, v):
        if isinstance(v, str):
            try:
                return json.loads(v) if v else None
            except (json.JSONDecodeError, TypeError):
                return None
        elif isinstance(v, dict):
            return v
        else:
            return None

    @classmethod
    def from_orm(cls, orm_obj):
        # The field validators will handle JSON parsing automatically
        data = orm_obj.__dict__.copy()
        
        # Handle assignees if present
        if hasattr(orm_obj, 'assignees') and orm_obj.assignees:
            data['assignees'] = [TaskAssigneeResponse.from_orm(assignee) for assignee in orm_obj.assignees]
        else:
            data['assignees'] = []
            
        return cls(**data)
    
    class Config:
        from_attributes = True

class TaskAssigneeCreate(BaseModel):
    assignee_email: str
    assignee_whatsapp: Optional[str] = None

class ContactResponse(BaseModel):
    id: str
    user_id: str
    name: str
    email: Optional[str] = None
    whatsapp: Optional[str] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

class ContactCreate(BaseModel):
    name: str = Field(..., max_length=255)
    email: Optional[str] = Field(None, max_length=255)
    whatsapp: Optional[str] = Field(None, max_length=20)

# Blog System Pydantic Models
class BlogPostSEO(BaseModel):
    h1_tag: Optional[str] = None
    meta_title: Optional[str] = None
    meta_description: Optional[str] = None
    schema_markup: Optional[str] = None
    og_title: Optional[str] = None
    og_description: Optional[str] = None
    og_image: Optional[str] = None
    twitter_title: Optional[str] = None
    twitter_description: Optional[str] = None
    twitter_image: Optional[str] = None

class BlogPostCreate(BaseModel):
    title: str = Field(..., max_length=200)
    content: str
    excerpt: Optional[str] = Field(None, max_length=300)
    status: str = Field(default="draft")
    featured_image: Optional[str] = None
    tags: List[str] = []
    seo: Optional[BlogPostSEO] = None
    category_ids: List[str] = []

class AdminBlogPostCreate(BaseModel):
    """Admin blog post creation with flat SEO structure"""
    title: str = Field(..., max_length=200)
    content: str
    excerpt: Optional[str] = Field(None, max_length=300)
    slug: Optional[str] = None
    status: str = Field(default="draft")
    meta_title: Optional[str] = Field(None, max_length=60)
    meta_description: Optional[str] = Field(None, max_length=160)
    h1_tag: Optional[str] = Field(None, max_length=200)
    is_featured: Optional[bool] = False
    featured_image: Optional[str] = None
    tags: List[str] = []
    category_ids: List[str] = []
    # Additional SEO fields
    schema_markup: Optional[str] = None
    canonical_url: Optional[str] = None
    og_title: Optional[str] = Field(None, max_length=60)
    og_description: Optional[str] = Field(None, max_length=160)
    og_image: Optional[str] = None
    og_type: Optional[str] = "article"
    twitter_title: Optional[str] = Field(None, max_length=60)
    twitter_description: Optional[str] = Field(None, max_length=160)
    twitter_image: Optional[str] = None
    twitter_card: Optional[str] = "summary_large_image"

class BlogPostUpdate(BaseModel):
    title: Optional[str] = Field(None, max_length=200)
    content: Optional[str] = None
    excerpt: Optional[str] = Field(None, max_length=300)
    status: Optional[str] = None
    featured_image: Optional[str] = None
    tags: Optional[List[str]] = None
    seo: Optional[BlogPostSEO] = None
    category_ids: Optional[List[str]] = None

class AdminBlogPostUpdate(BaseModel):
    """Admin blog post update with flat SEO structure"""
    title: Optional[str] = Field(None, max_length=200)
    content: Optional[str] = None
    excerpt: Optional[str] = Field(None, max_length=300)
    slug: Optional[str] = None
    status: Optional[str] = None
    meta_title: Optional[str] = Field(None, max_length=60)
    meta_description: Optional[str] = Field(None, max_length=160)
    h1_tag: Optional[str] = Field(None, max_length=200)
    is_featured: Optional[bool] = None
    featured_image: Optional[str] = None
    tags: Optional[List[str]] = None
    category_ids: Optional[List[str]] = None
    # Additional SEO fields
    schema_markup: Optional[str] = None
    canonical_url: Optional[str] = None
    og_title: Optional[str] = Field(None, max_length=60)
    og_description: Optional[str] = Field(None, max_length=160)
    og_image: Optional[str] = None
    og_type: Optional[str] = None
    twitter_title: Optional[str] = Field(None, max_length=60)
    twitter_description: Optional[str] = Field(None, max_length=160)
    twitter_image: Optional[str] = None
    twitter_card: Optional[str] = None

class BlogCategoryResponse(BaseModel):
    id: str
    name: str
    slug: str
    description: Optional[str]
    meta_title: Optional[str]
    meta_description: Optional[str]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

class BlogPostResponse(BaseModel):
    id: str
    title: str
    slug: str
    content: str
    excerpt: Optional[str]
    status: str
    author_id: Optional[str]  # Make nullable for admin posts
    featured_image: Optional[str]
    is_featured: bool = False
    tags: List[str] = []
    # SEO fields
    meta_title: Optional[str]
    meta_description: Optional[str]
    h1_tag: Optional[str]
    schema_markup: Optional[str]
    canonical_url: Optional[str]
    # Open Graph fields
    og_title: Optional[str]
    og_description: Optional[str]
    og_image: Optional[str]
    og_type: Optional[str] = "article"
    # Twitter Card fields
    twitter_title: Optional[str]
    twitter_description: Optional[str]
    twitter_image: Optional[str]
    twitter_card: Optional[str] = "summary_large_image"
    # Analytics
    view_count: int = 0
    reading_time: Optional[int]
    published_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    
    @classmethod
    def from_orm(cls, orm_obj):
        data = orm_obj.__dict__.copy()
        
        print(f"🔍 DEBUG from_orm: Original data keys: {list(data.keys())}")
        
        # Remove SQLAlchemy state
        data.pop('_sa_instance_state', None)
        
        print(f"🔍 DEBUG from_orm: After removing state: {list(data.keys())}")
        
        # Parse tags from JSON string
        if data.get('tags'):
            try:
                data['tags'] = json.loads(data['tags'])
            except (json.JSONDecodeError, TypeError):
                data['tags'] = []
        else:
            data['tags'] = []
            
        # Set default values for fields that might be None but are required
        if data.get('og_type') is None:
            data['og_type'] = 'article'
        if data.get('twitter_card') is None:
            data['twitter_card'] = 'summary_large_image'
        if data.get('view_count') is None:
            data['view_count'] = 0
        if data.get('reading_time') is None:
            data['reading_time'] = 1
        if data.get('published_at') is None and data.get('status') == 'published':
            data['published_at'] = data.get('created_at')
            
        print(f"🔍 DEBUG from_orm: Final data keys: {list(data.keys())}")
        print(f"🔍 DEBUG from_orm: Sample data - id: {data.get('id')}, title: {data.get('title')}")
        
        return cls(**data)
    
    class Config:
        from_attributes = True

class BlogCategoryCreate(BaseModel):
    name: str = Field(..., max_length=100)
    description: Optional[str] = Field(None, max_length=300)
    meta_title: Optional[str] = Field(None, max_length=60)
    meta_description: Optional[str] = Field(None, max_length=160)

class BlogCategoryUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = Field(None, max_length=300)
    meta_title: Optional[str] = Field(None, max_length=60)
    meta_description: Optional[str] = Field(None, max_length=160)

# Feature Images Pydantic Models
class FeatureImageCreate(BaseModel):
    position: int = Field(..., ge=1, le=4)  # Must be between 1-4
    title: str = Field(..., max_length=100)
    description: Optional[str] = Field(None, max_length=300)
    image_url: Optional[str] = Field(None, max_length=500)
    alt_text: Optional[str] = Field(None, max_length=200)
    is_active: bool = True

class FeatureImageUpdate(BaseModel):
    position: Optional[int] = Field(None, ge=1, le=4)
    title: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = Field(None, max_length=300)
    image_url: Optional[str] = Field(None, max_length=500)
    alt_text: Optional[str] = Field(None, max_length=200)
    is_active: Optional[bool] = None

class FeatureImageResponse(BaseModel):
    id: str
    position: int
    title: str
    description: Optional[str]
    image_url: Optional[str]
    alt_text: Optional[str]
    is_active: bool
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True
        orm_mode = True

def generate_slug(title: str) -> str:
    """Generate URL-friendly slug from title"""
    import re
    slug = title.lower()
    slug = re.sub(r'[^\w\s-]', '', slug)
    slug = re.sub(r'[-\s]+', '-', slug)
    return slug.strip('-')

def calculate_reading_time(content: str) -> int:
    """Calculate estimated reading time in minutes"""
    words = len(content.split())
    return max(1, words // 200)  # Average reading speed: 200 words per minute

class ContactUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=255)
    email: Optional[str] = Field(None, max_length=255)
    whatsapp: Optional[str] = Field(None, max_length=20)
    is_active: Optional[bool] = None

class SpecialUpdateRecipient(BaseModel):
    contact_id: Optional[str] = None  # Reference to ContactList if using saved contact
    name: str
    email: Optional[str] = None
    whatsapp: Optional[str] = None
    notify_via_email: bool = True
    notify_via_whatsapp: bool = False

class WorkspaceSpecialUpdateSettingResponse(BaseModel):
    id: str
    workspace_id: str
    notify_on_status_change: bool
    notify_on_priority_change: bool
    notify_on_deadline_change: bool
    notify_on_new_comments: bool
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

class WorkspaceSpecialUpdateSettingUpdate(BaseModel):
    notify_on_status_change: Optional[bool] = None
    notify_on_priority_change: Optional[bool] = None
    notify_on_deadline_change: Optional[bool] = None
    notify_on_new_comments: Optional[bool] = None

class TaskCreate(BaseModel):
    title: str = Field(..., max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    due_at: Optional[datetime] = None
    priority: PriorityEnum = PriorityEnum.MEDIUM
    # Multiple assignees support
    assignees: List[TaskAssigneeCreate] = []
    # Keep single assignee fields for backward compatibility
    assignee_email: Optional[str] = None
    assignee_user_id: Optional[str] = None
    assignee_whatsapp: Optional[str] = None
    reminder_plan: ReminderPlanEnum = ReminderPlanEnum.NONE
    # New reminder fields
    reminder_enabled: bool = True
    reminder_offset_days: int = 0
    reminder_offset_hours: int = 0
    recurring_type: str = "none"
    recurring_interval: int = 1
    # Stop reminder settings
    stop_reminder_after_days: Optional[int] = None
    max_reminder_count: Optional[int] = None
    # Review system
    review_rating: Optional[int] = None
    review_comment: Optional[str] = Field(None, max_length=160)  # 160 character limit
    # Tags system
    tags: List[str] = []  # Array of hashtags like ["urgent", "maintenance"]
    # Special Updates system (Premium feature)
    special_update_recipients: List[SpecialUpdateRecipient] = []
    # Task Resources
    resources: Optional[Dict[str, Any]] = None  # Resources object with notes, links, files, photos, drive links
    # Location-based reminders
    location_reminder_enabled: bool = False
    location_latitude: Optional[float] = None
    location_longitude: Optional[float] = None
    location_address: Optional[str] = None
    location_radius: int = 100
    # Notification preferences
    notification_preferences: Optional[Dict[str, Any]] = None  # JSON object with email, sms, whatsapp, silent flags

class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[TaskStatusEnum] = None
    due_at: Optional[datetime] = None
    priority: Optional[PriorityEnum] = None
    assignee_email: Optional[str] = None
    assignee_user_id: Optional[str] = None
    acceptance_state: Optional[AcceptanceStateEnum] = None
    # Reminder fields for updates
    reminder_enabled: Optional[bool] = None
    reminder_offset_days: Optional[int] = None
    reminder_offset_hours: Optional[int] = None
    recurring_type: Optional[str] = None
    recurring_interval: Optional[int] = None
    # Stop reminder settings
    stop_reminder_after_days: Optional[int] = None
    max_reminder_count: Optional[int] = None
    # Review system
    review_rating: Optional[int] = None
    review_comment: Optional[str] = Field(None, max_length=160)  # 160 character limit
    # Tags system
    tags: Optional[List[str]] = None  # Array of hashtags like ["urgent", "maintenance"]
    # Special Updates system (Premium feature)
    special_update_recipients: Optional[List[SpecialUpdateRecipient]] = None
    # Task Resources
    resources: Optional[Dict[str, Any]] = None  # Resources object with notes, links, files, photos, drive links
    # Location-based reminders
    location_reminder_enabled: Optional[bool] = None
    location_latitude: Optional[float] = None
    location_longitude: Optional[float] = None
    location_address: Optional[str] = None
    location_radius: Optional[int] = None

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=6, description="Password must be at least 6 characters")
    name: str = Field(..., min_length=1)

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class LoginResponse(BaseModel):
    user: UserResponse
    redirect_url: str

class AdminLoginRequest(BaseModel):
    email: str
    password: str

class AdminSettingUpdate(BaseModel):
    key: str
    value: str
    category: str = "general"

class ReferralCreate(BaseModel):
    referee_email: EmailStr
    referee_mobile: str = Field(..., pattern=r'^\+?[1-9]\d{9,14}$')  # International format, 10-15 digits

class ReferralResponse(BaseModel):
    id: str
    referrer_user_id: str
    referral_code: str
    referee_email: str
    referee_mobile: str
    referral_link: str
    status: str
    reward_amount: float
    reward_paid: bool
    signup_date: Optional[datetime] = None
    subscription_date: Optional[datetime] = None
    reward_due_date: Optional[datetime] = None
    created_at: datetime
    
    class Config:
        from_attributes = True

class ReferralAdminUpdate(BaseModel):
    status: Optional[str] = None
    reward_paid: Optional[bool] = None
    admin_notes: Optional[str] = None

# Notification System Pydantic Models
class NotificationEventCreate(BaseModel):
    event_key: str = Field(..., max_length=100)
    description: str = Field(..., max_length=255)
    category: str = Field(default="alerts", pattern="^(alerts|marketing|system)$")
    is_active: bool = True

class NotificationEventUpdate(BaseModel):
    event_key: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = Field(None, max_length=255)
    category: Optional[str] = Field(None, pattern="^(alerts|marketing|system)$")
    is_active: Optional[bool] = None

class NotificationEventResponse(BaseModel):
    id: str
    workspace_id: str
    event_key: str
    description: str
    category: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

class NotificationTemplateCreate(BaseModel):
    provider: str = Field(..., pattern="^(sendgrid|gallabox|twilio_sms|fcm_push)$")
    channel: str = Field(..., pattern="^(email|whatsapp|sms|push)$")
    template_identifier: str = Field(..., max_length=255)
    template_name: str = Field(..., max_length=255)
    language: str = Field(default="en", max_length=10)
    required_fields: List[str] = Field(default_factory=list)
    is_active: bool = True

class NotificationTemplateUpdate(BaseModel):
    provider: Optional[str] = Field(None, pattern="^(sendgrid|gallabox|twilio_sms|fcm_push)$")
    channel: Optional[str] = Field(None, pattern="^(email|whatsapp|sms|push)$")
    template_identifier: Optional[str] = Field(None, max_length=255)
    template_name: Optional[str] = Field(None, max_length=255)
    language: Optional[str] = Field(None, max_length=10)
    required_fields: Optional[List[str]] = None
    is_active: Optional[bool] = None

class NotificationTemplateResponse(BaseModel):
    id: str
    workspace_id: str
    provider: str
    channel: str
    template_identifier: str
    template_name: str
    language: str
    required_fields: List[str]
    is_active: bool
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

class NotificationRuleCreate(BaseModel):
    event_id: str
    priority: int = Field(default=1, ge=1)
    channel: str = Field(..., pattern="^(email|whatsapp|sms|push)$")
    provider: str = Field(..., pattern="^(sendgrid|gallabox|twilio_sms|fcm_push)$")
    template_id: str
    dedupe_window_sec: int = Field(default=0, ge=0)
    rate_limit_per_user_per_hour: int = Field(default=10, ge=1)
    quiet_hours: Optional[Dict[str, Any]] = None
    fallback_chain: List[str] = Field(default_factory=list)
    enabled: bool = True

class NotificationRuleUpdate(BaseModel):
    event_id: Optional[str] = None
    priority: Optional[int] = Field(None, ge=1)
    channel: Optional[str] = Field(None, pattern="^(email|whatsapp|sms|push)$")
    provider: Optional[str] = Field(None, pattern="^(sendgrid|gallabox|twilio_sms|fcm_push)$")
    template_id: Optional[str] = None
    dedupe_window_sec: Optional[int] = Field(None, ge=0)
    rate_limit_per_user_per_hour: Optional[int] = Field(None, ge=1)
    quiet_hours: Optional[Dict[str, Any]] = None
    fallback_chain: Optional[List[str]] = None
    enabled: Optional[bool] = None

class NotificationRuleResponse(BaseModel):
    id: str
    workspace_id: str
    event_id: str
    priority: int
    channel: str
    provider: str
    template_id: str
    dedupe_window_sec: int
    rate_limit_per_user_per_hour: int
    quiet_hours: Optional[Dict[str, Any]]
    fallback_chain: List[str]
    enabled: bool
    created_at: datetime
    updated_at: datetime
    
    # Related data
    event: Optional[NotificationEventResponse] = None
    template: Optional[NotificationTemplateResponse] = None
    
    class Config:
        from_attributes = True

class NotificationMessageResponse(BaseModel):
    id: str
    workspace_id: str
    event_key: str
    user_id: Optional[str]
    recipient: str
    channel: str
    provider: str
    template_identifier: str
    payload_json: Optional[Dict[str, Any]]
    status: str
    error_message: Optional[str]
    sent_at: Optional[datetime]
    created_at: datetime
    
    class Config:
        from_attributes = True

class NotifyRequest(BaseModel):
    workspace_id: str
    event_key: str
    user_id: Optional[str] = None
    recipient: str
    payload: Dict[str, Any] = Field(default_factory=dict)

class NotifyResponse(BaseModel):
    success: bool
    message: str
    notification_id: Optional[str] = None

class PaymentOrderRequest(BaseModel):
    provider: str = Field(..., pattern="^(Razorpay|PayPal|Zoho_Billing)$")
    plan: str = Field(..., pattern="^(Pro|Premium)$")

class SubscriptionCreateRequest(BaseModel):
    plan: str = Field(..., pattern="^(Pro|Premium)$")
    billing_cycle: str = Field(default="monthly", pattern="^(monthly|yearly)$")

class SubscriptionWebhookRequest(BaseModel):
    event: str
    payload: Dict[str, Any]

class SubscriptionCancelRequest(BaseModel):
    reason: str = ""

class MobileOTPRequest(BaseModel):
    mobile: str

class MobileOTPVerifyRequest(BaseModel):
    mobile: str
    otp: str

class EmailVerifyRequest(BaseModel):
    email: str

class EmailVerifyCodeRequest(BaseModel):
    email: str
    verification_code: str

class WorkspaceColorUpdate(BaseModel):
    workspace_color: str = Field(..., pattern="^#[0-9A-Fa-f]{6}$", description="Hex color code for background")
    header_color: str = Field(..., pattern="^#[0-9A-Fa-f]{6}$", description="Hex color code for header")

class WorkspaceBannerResponse(BaseModel):
    banner_image_url: str
    message: str

# Zoho Billing Management Functions
def get_zoho_billing_client():
    """Get configured Zoho Billing client"""
    db = SessionLocal()
    try:
        settings = db.query(AdminSetting).filter(AdminSetting.category == "payments").all()
        settings_dict = {setting.key: setting.value for setting in settings}
        
        zoho_api_key = settings_dict.get('ZOHO_AUTH_TOKEN')
        zoho_org_id = settings_dict.get('ZOHO_ORGANIZATION_ID')
        zoho_base_url = settings_dict.get('ZOHO_BILLING_BASE_URL', 'https://www.zohoapis.com/billing/v1')
        
        if not zoho_api_key or not zoho_org_id:
            raise ValueError("Zoho Billing credentials not configured in admin settings")
        
        return {
            'api_key': zoho_api_key,
            'org_id': zoho_org_id,
            'base_url': zoho_base_url,
            'headers': {
                'Authorization': f'Zoho-oauthtoken {zoho_api_key}',
                'X-com-zoho-subscriptions-organizationid': zoho_org_id,
                'Content-Type': 'application/json'
            }
        }
    finally:
        db.close()

def create_zoho_billing_plan(plan: str):
    """Create or get Zoho billing plan"""
    try:
        zoho_client = get_zoho_billing_client()
        
        # Get database session for plan limits
        db = SessionLocal()
        try:
            plan_limits = get_plan_limits(plan, db)
        finally:
            db.close()
        
        plan_data = {
            "plan_code": plan_limits["zoho_plan_code"],
            "name": f"TaskChime {plan} Plan",
            "description": f"TaskChime {plan} subscription - {plan_limits['max_members']} members, {'unlimited' if plan_limits['max_tasks_per_workspace'] == -1 else plan_limits['max_tasks_per_workspace']} tasks",
            "recurring_price": plan_limits["monthly_price"] / 100,  # Convert cents to dollars
            "interval": 1,
            "interval_unit": "months",
            "billing_cycles": -1,  # Unlimited billing cycles
            "setup_fee": 0,
            "status": "active"
        }
        
        # Check if plan already exists
        try:
            response = requests.get(
                f"{zoho_client['base_url']}/plans/{plan_limits['zoho_plan_code']}",
                headers=zoho_client['headers']
            )
            if response.status_code == 200:
                return response.json()
        except:
            pass
        
        # Create new plan
        response = requests.post(
            f"{zoho_client['base_url']}/plans",
            json=plan_data,
            headers=zoho_client['headers']
        )
        
        if response.status_code in [200, 201]:
            return response.json()
        else:
            raise Exception(f"Failed to create Zoho plan: {response.text}")
            
    except Exception as e:
        print(f"Error with Zoho Billing plan: {e}")
        raise

def create_zoho_billing_subscription(workspace_id: str, user_email: str, plan: str):
    """Create Zoho Billing subscription"""
    try:
        zoho_client = get_zoho_billing_client()
        
        # Get database session for plan limits
        db = SessionLocal()
        try:
            plan_limits = get_plan_limits(plan, db)
        finally:
            db.close()
        
        # Ensure plan exists
        zoho_plan = create_zoho_billing_plan(plan)
        
        subscription_data = {
            "plan_code": plan_limits["zoho_plan_code"],
            "customer": {
                "display_name": f"TaskChime User - {user_email}",
                "email": user_email
            },
            "card_id": "",  # Will be set during payment flow
            "auto_collect": True,
            "custom_fields": [
                {
                    "label": "workspace_id",
                    "value": workspace_id
                },
                {
                    "label": "plan_type", 
                    "value": plan
                }
            ]
        }
        
        response = requests.post(
            f"{zoho_client['base_url']}/subscriptions",
            json=subscription_data,
            headers=zoho_client['headers']
        )
        
        if response.status_code in [200, 201]:
            return response.json()
        else:
            raise Exception(f"Failed to create Zoho subscription: {response.text}")
            
    except Exception as e:
        print(f"Error creating Zoho Billing subscription: {e}")
        raise

def handle_zoho_billing_webhook(webhook_data):
    """Handle Zoho Billing webhook events"""
    try:
        event_type = webhook_data.get('event_type')
        subscription_data = webhook_data.get('data', {})
        
        print(f"🔔 Zoho Webhook Received: {event_type}")
        print(f"📊 Subscription Data: {subscription_data}")
        
        workspace_id = None
        for field in subscription_data.get('custom_fields', []):
            if field.get('label') == 'workspace_id':
                workspace_id = field.get('value')
                break
        
        if not workspace_id:
            print("⚠️ No workspace_id found in webhook data")
            return
        
        db = SessionLocal()
        try:
            workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
            if not workspace:
                print(f"❌ Workspace not found: {workspace_id}")
                return
            
            # Get subscription details
            subscription_id = subscription_data.get('subscription_id')
            plan_code = subscription_data.get('plan', {}).get('plan_code', '')
            plan_type = plan_code.replace('TASKCHIME_', '')
            subscription_status = subscription_data.get('status')
            
            print(f"🎯 Processing: workspace={workspace_id}, plan={plan_type}, status={subscription_status}")
            
            # Handle different webhook events
            if event_type in ['subscription_activated', 'subscription_created']:
                handle_subscription_activation(db, workspace_id, workspace.owner_user_id, plan_type, subscription_id)
                
            elif event_type == 'subscription_cancelled':
                handle_subscription_cancellation(db, workspace_id)
                
            elif event_type == 'subscription_expired':
                handle_subscription_expiration(db, workspace_id)
                
            elif event_type in ['subscription_upgraded', 'subscription_downgraded']:
                handle_subscription_plan_change(db, workspace_id, plan_type, subscription_id)
                
            elif event_type == 'payment_failed':
                handle_payment_failure(db, workspace_id, subscription_data)
            elif event_type == 'subscription_renewed':
                handle_subscription_renewed(db, workspace_id, subscription_data)
                
            elif event_type == 'payment_succeeded':
                handle_payment_success(db, workspace_id, subscription_data)
            
            else:
                print(f"🤷 Unhandled webhook event: {event_type}")
                
            db.commit()
            print(f"✅ Webhook processed successfully: {event_type}")
            
        finally:
            db.close()
            
    except Exception as e:
        print(f"❌ Error handling Zoho Billing webhook: {e}")
        import traceback
        traceback.print_exc()
        raise

def handle_subscription_activation(db, workspace_id, owner_user_id, plan_type, subscription_id):
    """Handle subscription activation"""
    workspace_plan = db.query(WorkspacePlan).filter(
        WorkspacePlan.workspace_id == workspace_id,
        WorkspacePlan.status == PlanStatusEnum.ACTIVE
    ).first()
    
    if workspace_plan:
        workspace_plan.plan = PlanEnum(plan_type)
        workspace_plan.subscription_id = subscription_id
        workspace_plan.payment_provider = PaymentProviderEnum.ZOHO_BILLING
        workspace_plan.status = PlanStatusEnum.ACTIVE
    else:
        # Create new plan record
        new_plan = WorkspacePlan(
            workspace_id=workspace_id,
            plan=PlanEnum(plan_type),
            status=PlanStatusEnum.ACTIVE,
            subscription_id=subscription_id,
            payment_provider=PaymentProviderEnum.ZOHO_BILLING,
            owner_user_id=owner_user_id
        )
        db.add(new_plan)
    
    print(f"✅ Subscription activated: {plan_type} for workspace {workspace_id}")

def handle_subscription_cancellation(db, workspace_id):
    """Handle subscription cancellation"""
    workspace_plan = db.query(WorkspacePlan).filter(
        WorkspacePlan.workspace_id == workspace_id,
        WorkspacePlan.status == PlanStatusEnum.ACTIVE
    ).first()
    
    if workspace_plan:
        workspace_plan.status = PlanStatusEnum.CANCELLED
        workspace_plan.plan = PlanEnum.FREE  # Downgrade to free
        print(f"✅ Subscription cancelled: downgraded to FREE for workspace {workspace_id}")

def handle_subscription_expiration(db, workspace_id):
    """Handle subscription expiration"""
    workspace_plan = db.query(WorkspacePlan).filter(
        WorkspacePlan.workspace_id == workspace_id,
        WorkspacePlan.status == PlanStatusEnum.ACTIVE
    ).first()
    
    if workspace_plan:
        workspace_plan.status = PlanStatusEnum.EXPIRED
        workspace_plan.plan = PlanEnum.FREE  # Downgrade to free
        print(f"✅ Subscription expired: downgraded to FREE for workspace {workspace_id}")

def handle_subscription_plan_change(db, workspace_id, new_plan_type, subscription_id):
    """Handle subscription plan upgrade/downgrade"""
    workspace_plan = db.query(WorkspacePlan).filter(
        WorkspacePlan.workspace_id == workspace_id,
        WorkspacePlan.status == PlanStatusEnum.ACTIVE
    ).first()
    
    if workspace_plan:
        old_plan = workspace_plan.plan.value
        workspace_plan.plan = PlanEnum(new_plan_type)
        workspace_plan.subscription_id = subscription_id
        print(f"✅ Plan changed: {old_plan} → {new_plan_type} for workspace {workspace_id}")

def handle_payment_failure(db, workspace_id, payment_data):
    """Handle payment failure with notification"""
    try:
        # Update workspace plan status
        workspace_plan = db.query(WorkspacePlan).filter(
            WorkspacePlan.workspace_id == workspace_id,
            WorkspacePlan.status == PlanStatusEnum.ACTIVE
        ).first()
        
        if workspace_plan:
            workspace_plan.status = PlanStatusEnum.PAYMENT_FAILED
            db.commit()
            print(f"⚠️ Payment failed for workspace {workspace_id}")
        
        # Trigger PAYMENT_FAILED notification
        workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        if workspace and workspace.owner:
            trigger_notification_async(
                workspace_id=workspace_id,
                event_key="PAYMENT_FAILED",
                user_id=workspace.owner.id,
                recipient=workspace.owner.email,
                payload={
                    "user_name": workspace.owner.name,
                    "workspace_name": workspace.name,
                    "amount": payment_data.get("amount", "N/A"),
                    "plan_name": workspace_plan.plan.display_name if workspace_plan else "Unknown",
                    "error_message": payment_data.get("error", "Payment processing failed")
                }
            )
            
    except Exception as e:
        print(f"❌ Error in handle_payment_failure: {e}")

def handle_payment_success(db, workspace_id, payment_data):
    """Handle successful payment with notification"""
    try:
        # Update workspace plan status
        workspace_plan = db.query(WorkspacePlan).filter(
            WorkspacePlan.workspace_id == workspace_id
        ).first()
        
        if workspace_plan and workspace_plan.status == PlanStatusEnum.PAYMENT_FAILED:
            workspace_plan.status = PlanStatusEnum.ACTIVE
            db.commit()
        
        # Trigger PAYMENT_SUCCESS notification
        workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        if workspace and workspace.owner:
            trigger_notification_async(
                workspace_id=workspace_id,
                event_key="PAYMENT_SUCCESS",
                user_id=workspace.owner.id,
                recipient=workspace.owner.email,
                payload={
                    "user_name": workspace.owner.name,
                    "workspace_name": workspace.name,
                    "amount": payment_data.get("amount", "N/A"),
                    "plan_name": workspace_plan.plan.display_name if workspace_plan else "Unknown"
                }
            )
            
    except Exception as e:
        print(f"❌ Error in handle_payment_success: {e}")

# Add subscription renewal notification trigger
def handle_subscription_renewed(db, workspace_id, subscription_data):
    """Handle subscription renewal with notification"""
    try:
        workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        if workspace and workspace.owner:
            trigger_notification_async(
                workspace_id=workspace_id,
                event_key="SUBSCRIPTION_RENEWED",
                user_id=workspace.owner.id,
                recipient=workspace.owner.email,
                payload={
                    "user_name": workspace.owner.name,
                    "workspace_name": workspace.name,
                    "next_billing_date": subscription_data.get("next_billing_date", "N/A"),
                    "amount": subscription_data.get("amount", "N/A")
                }
            )
            
    except Exception as e:
        print(f"❌ Error in handle_subscription_renewed: {e}")

# Add trial ending notification trigger
def handle_trial_ending(db, workspace_id):
    """Handle trial ending notification"""
    try:
        workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        if workspace and workspace.owner:
            trigger_notification_async(
                workspace_id=workspace_id,
                event_key="TRIAL_ENDING",
                user_id=workspace.owner.id,
                recipient=workspace.owner.email,
                payload={
                    "user_name": workspace.owner.name,
                    "workspace_name": workspace.name,
                    "days_remaining": "3",  # Usually 3 days notice
                    "upgrade_url": f"{os.environ.get('FRONTEND_URL', 'https://taskchime.com')}/workspace/{workspace_id}/upgrade"
                }
            )
            
    except Exception as e:
        print(f"❌ Error in handle_trial_ending: {e}")

# Add system maintenance notification trigger
def send_system_maintenance_notification(db, maintenance_data):
    """Send system maintenance notifications to all workspace owners"""
    try:
        workspaces = db.query(Workspace).all()
        for workspace in workspaces:
            if workspace.owner:
                trigger_notification_async(
                    workspace_id=workspace.id,
                    event_key="SYSTEM_MAINTENANCE",
                    user_id=workspace.owner.id,
                    recipient=workspace.owner.email,
                    payload={
                        "user_name": workspace.owner.name,
                        "maintenance_start": maintenance_data.get("start_time", "TBD"),
                        "maintenance_end": maintenance_data.get("end_time", "TBD"),
                        "description": maintenance_data.get("description", "Scheduled maintenance"),
                        "impact": maintenance_data.get("impact", "Minimal downtime expected")
                    }
                )
                
    except Exception as e:
        print(f"❌ Error in send_system_maintenance_notification: {e}")

# Add security alert notification trigger
def send_security_alert_notification(db, workspace_id, alert_data):
    """Send security alert notifications"""
    try:
        workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        if workspace and workspace.owner:
            trigger_notification_async(
                workspace_id=workspace_id,
                event_key="SECURITY_ALERT",
                user_id=workspace.owner.id,
                recipient=workspace.owner.email,
                payload={
                    "user_name": workspace.owner.name,
                    "alert_type": alert_data.get("type", "Security Alert"),
                    "description": alert_data.get("description", "Unusual activity detected"),
                    "action_required": alert_data.get("action_required", "Please review your account"),
                    "timestamp": alert_data.get("timestamp", datetime.now(timezone.utc).isoformat())
                }
            )
            
    except Exception as e:
        print(f"❌ Error in send_security_alert_notification: {e}")

# Helper function to trigger notifications asynchronously
def trigger_notification_async(workspace_id: str, event_key: str, user_id: str, recipient: str, payload: dict):
    """Trigger notification asynchronously"""
    try:
        import asyncio
        from threading import Thread
        
        def run_notification():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                # Create a new database session for the async call
                db = SessionLocal()
                loop.run_until_complete(send_notification_directly(
                    workspace_id=workspace_id,
                    event_key=event_key,
                    user_id=user_id,
                    recipient=recipient,
                    payload=payload,
                    db=db
                ))
                db.close()
            except Exception as e:
                print(f"❌ Error in async notification: {e}")
            finally:
                loop.close()
        
        # Run in separate thread to avoid blocking
        thread = Thread(target=run_notification)
        thread.daemon = True
        thread.start()
        
    except Exception as e:
        print(f"❌ Error triggering async notification: {e}")

# Direct notification sender (used by async trigger)
async def send_notification_directly(workspace_id: str, event_key: str, user_id: str, recipient: str, payload: dict, db: Session):
    """Send notification directly without request context"""
    try:
        # Get rules for the event ordered by priority
        rules = db.query(NotificationRule).filter(
            NotificationRule.workspace_id == workspace_id,
            NotificationRule.enabled == True
        ).join(NotificationEvent).filter(
            NotificationEvent.event_key == event_key,
            NotificationEvent.is_active == True
        ).order_by(NotificationRule.priority).all()
        
        if not rules:
            print(f"❌ No active rules found for event: {event_key}")
            return
        
        # Pick first enabled rule (highest priority)
        rule = rules[0]
        
        # Get template
        template = db.query(NotificationTemplate).filter(
            NotificationTemplate.id == rule.template_id,
            NotificationTemplate.is_active == True
        ).first()
        
        if not template:
            print(f"❌ Template not found or inactive for rule: {rule.id}")
            return
        
        # Create message record
        message = NotificationMessage(
            workspace_id=workspace_id,
            event_key=event_key,
            user_id=user_id,
            recipient=recipient,
            channel=rule.channel,
            provider=rule.provider,
            template_identifier=template.template_identifier,
            payload_json=payload,
            status="queued"
        )
        
        db.add(message)
        db.commit()
        db.refresh(message)
        
        # Send notification based on provider
        success = await send_notification_via_provider(
            provider=rule.provider,
            channel=rule.channel,
            recipient=recipient,
            template_id=template.template_identifier,
            payload=payload,
            db=db
        )
        
        if success:
            message.status = "sent"
            message.sent_at = datetime.now(timezone.utc)
            print(f"✅ Notification sent successfully: {event_key} to {recipient}")
        else:
            message.status = "failed"
            message.error_message = "Provider sending failed"
            print(f"❌ Notification failed: {event_key} to {recipient}")
            
        db.commit()
        
    except Exception as e:
        print(f"❌ Error in send_notification_directly: {e}")
        if 'message' in locals():
            message.status = "failed"
            message.error_message = str(e)
            db.commit()

# Razorpay Subscription Management Functions
def get_razorpay_client():
    """Get configured Razorpay client"""
    # Get Razorpay credentials from admin settings
    db = SessionLocal()
    try:
        settings = db.query(AdminSetting).filter(AdminSetting.category == "payments").all()
        settings_dict = {setting.key: setting.value for setting in settings}
        
        razorpay_key = settings_dict.get('RAZORPAY_KEY_ID')
        razorpay_secret = settings_dict.get('RAZORPAY_KEY_SECRET')
        
        if not razorpay_key or not razorpay_secret:
            raise ValueError("Razorpay credentials not configured in admin settings")
        
        import razorpay
        client = razorpay.Client(auth=(razorpay_key, razorpay_secret))
        return client
    finally:
        db.close()

def create_razorpay_subscription_plan(plan: str, billing_cycle: str = "monthly"):
    """Create or get Razorpay subscription plan"""
    try:
        client = get_razorpay_client()
        
        # Get database session for plan limits
        db = SessionLocal()
        try:
            plan_limits = get_plan_limits(plan, db)
        finally:
            db.close()
        
        # Calculate amount based on billing cycle
        monthly_amount = plan_limits["monthly_price"]
        if billing_cycle == "yearly":
            amount = monthly_amount * 12 * 0.8  # 20% discount for yearly
            interval = 12
            period = "monthly"
        else:
            amount = monthly_amount
            interval = 1
            period = "monthly"
        
        plan_id = f"taskchime_{plan.lower()}_{billing_cycle}"
        
        # Check if plan already exists
        try:
            existing_plan = client.plan.fetch(plan_id)
            return existing_plan
        except:
            # Plan doesn't exist, create it
            pass
        
        # Create new subscription plan
        plan_data = {
            "id": plan_id,
            "item": {
                "name": f"TaskChime {plan} Plan ({billing_cycle.title()})",
                "description": f"TaskChime {plan} subscription - {plan_limits['max_members']} members, {'unlimited' if plan_limits['max_tasks_per_workspace'] == -1 else plan_limits['max_tasks_per_workspace']} tasks",
                "amount": int(amount),
                "currency": "USD"
            },
            "period": period,
            "interval": interval,
            "notes": {
                "plan_type": plan,
                "billing_cycle": billing_cycle,
                "max_members": str(plan_limits["max_members"]),
                "max_tasks": str(plan_limits["max_tasks_per_workspace"])
            }
        }
        
        razorpay_plan = client.plan.create(plan_data)
        return razorpay_plan
        
    except Exception as e:
        print(f"Error creating Razorpay plan: {e}")
        raise

def create_razorpay_subscription(workspace_id: str, user_email: str, plan: str, billing_cycle: str = "monthly"):
    """Create Razorpay subscription"""
    try:
        client = get_razorpay_client()
        
        # Get or create subscription plan
        razorpay_plan = create_razorpay_subscription_plan(plan, billing_cycle)
        
        # Create subscription
        subscription_data = {
            "plan_id": razorpay_plan["id"],
            "customer_notify": 1,
            "quantity": 1,
            "total_count": 12 if billing_cycle == "yearly" else 0,  # 0 means infinite
            "notes": {
                "workspace_id": workspace_id,
                "user_email": user_email,
                "plan": plan,
                "billing_cycle": billing_cycle
            }
        }
        
        subscription = client.subscription.create(subscription_data)
        return subscription
        
    except Exception as e:
        print(f"Error creating Razorpay subscription: {e}")
        raise

# Template Management Functions
def get_email_template(template_type: str, db: Session) -> EmailTemplate:
    """Get active email template by type"""
    template = db.query(EmailTemplate).filter(
        EmailTemplate.template_type == template_type,
        EmailTemplate.is_active == True
    ).first()
    
    if not template:
        # Create default template if none exists
        template = create_default_template(template_type, db)
    
    return template

def create_default_template(template_type: str, db: Session) -> EmailTemplate:
    """Create default email template for given type"""
    templates = {
        "task_reminder": {
            "name": "Default Task Reminder",
            "subject": "⏰ Task Reminder: {{task_name}}",
            "html_content": """
            <html>
            <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
                <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                    <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 30px; text-align: center; border-radius: 8px 8px 0 0;">
                        <h1 style="color: white; margin: 0; font-size: 24px;">TaskChime Reminder</h1>
                    </div>
                    
                    <div style="background: #f8f9fa; padding: 30px; border-radius: 0 0 8px 8px;">
                        <h2 style="color: #333; margin-top: 0;">Task Reminder: {{task_name}}</h2>
                        
                        <div style="background: white; padding: 20px; border-radius: 6px; margin: 20px 0;">
                            <p><strong>Workspace:</strong> {{workspace_name}}</p>
                            <p><strong>Task:</strong> {{task_name}}</p>
                            {% if task_description %}<p><strong>Description:</strong> {{task_description}}</p>{% endif %}
                            {% if due_date %}<p><strong>Due Date:</strong> {{due_date}}</p>{% endif %}
                        </div>
                        
                        <p style="color: #666; font-size: 14px;">
                            This is an automated reminder from TaskChime. Stay productive!
                        </p>
                    </div>
                    
                    <div style="text-align: center; padding: 20px; color: #999; font-size: 12px;">
                        <p>© {{current_year}} TaskChime by KIWCO. All rights reserved.</p>
                    </div>
                </div>
            </body>
            </html>
            """,
            "variables": ["task_name", "workspace_name", "task_description", "due_date", "current_year"]
        },
        "task_assignment": {
            "name": "Default Task Assignment",
            "subject": "📋 New Task Assignment: {{task_name}}",
            "html_content": """
            <html>
            <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
                <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                    <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 30px; text-align: center; border-radius: 8px 8px 0 0;">
                        <h1 style="color: white; margin: 0; font-size: 24px;">New Task Assignment</h1>
                    </div>
                    
                    <div style="background: #f8f9fa; padding: 30px; border-radius: 0 0 8px 8px;">
                        <h2 style="color: #333; margin-top: 0;">You've been assigned a new task!</h2>
                        
                        <div style="background: white; padding: 20px; border-radius: 6px; margin: 20px 0;">
                            <p><strong>Workspace:</strong> {{workspace_name}}</p>
                            <p><strong>Task:</strong> {{task_name}}</p>
                            {% if task_description %}<p><strong>Description:</strong> {{task_description}}</p>{% endif %}
                            <p><strong>Assigned by:</strong> {{assigned_by}}</p>
                            {% if due_date %}<p><strong>Due Date:</strong> {{due_date}}</p>{% endif %}
                        </div>
                        
                        <p style="margin: 20px 0; color: #666;">
                            Login to TaskChime to view task details and update its status.
                        </p>
                    </div>
                    
                    <div style="text-align: center; padding: 20px; color: #999; font-size: 12px;">
                        <p>© {{current_year}} TaskChime by KIWCO. All rights reserved.</p>
                    </div>
                </div>
            </body>
            </html>
            """,
            "variables": ["task_name", "workspace_name", "task_description", "assigned_by", "due_date", "current_year"]
        },
        "workspace_invitation": {
            "name": "Default Workspace Invitation",
            "subject": "🏢 You're invited to join {{workspace_name}} on TaskChime",
            "html_content": """
            <html>
            <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
                <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                    <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 30px; text-align: center; border-radius: 8px 8px 0 0;">
                        <h1 style="color: white; margin: 0; font-size: 24px;">Workspace Invitation</h1>
                    </div>
                    
                    <div style="background: #f8f9fa; padding: 30px; border-radius: 0 0 8px 8px;">
                        <h2 style="color: #333; margin-top: 0;">You're invited to join {{workspace_name}}!</h2>
                        
                        <div style="background: white; padding: 20px; border-radius: 6px; margin: 20px 0;">
                            <p><strong>Workspace:</strong> {{workspace_name}}</p>
                            <p><strong>Invited by:</strong> {{invited_by}}</p>
                            <p><strong>Role:</strong> {{role}}</p>
                        </div>
                        
                        <div style="text-align: center; margin: 30px 0;">
                            <a href="{{invitation_url}}" style="background-color: #667eea; color: white; padding: 12px 30px; text-decoration: none; border-radius: 6px; font-weight: bold;">
                                Accept Invitation
                            </a>
                        </div>
                        
                        <p style="color: #666; font-size: 14px;">
                            This invitation will expire on {{expires_at}}. If you didn't expect this invitation, you can safely ignore this email.
                        </p>
                    </div>
                    
                    <div style="text-align: center; padding: 20px; color: #999; font-size: 12px;">
                        <p>© {{current_year}} TaskChime by KIWCO. All rights reserved.</p>
                    </div>
                </div>
            </body>
            </html>
            """,
            "variables": ["workspace_name", "invited_by", "role", "invitation_url", "expires_at", "current_year"]
        }
    }
    
    template_data = templates.get(template_type)
    if not template_data:
        raise ValueError(f"Unknown template type: {template_type}")
    
    template = EmailTemplate(
        template_name=template_data["name"],
        template_type=template_type,
        subject=template_data["subject"],
        html_content=template_data["html_content"],
        variables=template_data["variables"],
        is_active=True,
        is_default=True
    )
    
    db.add(template)
    db.commit()
    return template

def render_email_template(template: EmailTemplate, variables: dict) -> tuple:
    """Render email template with variables"""
    from jinja2 import Template
    
    # Add common variables
    variables.update({
        'current_year': datetime.now(timezone.utc).year
    })
    
    # Render subject
    subject_template = Template(template.subject)
    rendered_subject = subject_template.render(**variables)
    
    # Render HTML content
    html_template = Template(template.html_content)
    rendered_html = html_template.render(**variables)
    
    return rendered_subject, rendered_html

def send_templated_email(template_type: str, to_email: str, variables: dict, db: Session) -> bool:
    """Send email using template system"""
    try:
        # Get SendGrid credentials
        api_key_setting = db.query(AdminSetting).filter(AdminSetting.key == "SENDGRID_API_KEY").first()
        sender_email_setting = db.query(AdminSetting).filter(AdminSetting.key == "SENDER_EMAIL").first()
        
        if not api_key_setting or not sender_email_setting:
            print(f"Email credentials not configured")
            return False
        
        # Get template
        template = get_email_template(template_type, db)
        
        # Render template
        subject, html_content = render_email_template(template, variables)
        
        # Send email
        sg = SendGridAPIClient(api_key=api_key_setting.value)
        message = Mail(
            from_email=sender_email_setting.value,
            to_emails=to_email,
            subject=subject,
            html_content=html_content
        )
        
        response = sg.send(message)
        return response.status_code == 202
        
    except Exception as e:
        print(f"Failed to send templated email: {str(e)}")
        return False

# Pabbly Connect Integration Functions
async def send_pabbly_webhook(webhook_url: str, data: dict) -> bool:
    """Send webhook to Pabbly Connect"""
    try:
        import httpx
        async with httpx.AsyncClient() as client:
            response = await client.post(webhook_url, json=data, timeout=30.0)
            return response.status_code == 200
    except Exception as e:
        print(f"Failed to send Pabbly webhook: {str(e)}")
        return False

def get_pabbly_webhook_url(event_type: str, db: Session) -> str:
    """Get Pabbly webhook URL for specific event type"""
    setting = db.query(AdminSetting).filter(
        AdminSetting.key == f"PABBLY_WEBHOOK_{event_type.upper()}"
    ).first()
    return setting.value if setting else None

def send_reminder_email(to_email: str, task_title: str, task_description: str, due_date: str, workspace_name: str, db: Session):
    """Send task reminder email using SendGrid"""
    try:
        # Get SendGrid credentials from admin settings
        api_key_setting = db.query(AdminSetting).filter(AdminSetting.key == "SENDGRID_API_KEY").first()
        sender_email_setting = db.query(AdminSetting).filter(AdminSetting.key == "SENDER_EMAIL").first()
        
        if not api_key_setting or not api_key_setting.value:
            print("SendGrid API key not configured")
            return False
            
        if not sender_email_setting or not sender_email_setting.value:
            print("Sender email not configured")
            return False
        
        sg = SendGridAPIClient(api_key=api_key_setting.value)
        
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 30px; text-align: center; border-radius: 8px 8px 0 0;">
                    <h1 style="color: white; margin: 0; font-size: 24px;">TaskChime Reminder</h1>
                </div>
                
                <div style="background: #f8f9fa; padding: 30px; border-radius: 0 0 8px 8px;">
                    <h2 style="color: #333; margin-top: 0;">Task Reminder: {task_title}</h2>
                    
                    <div style="background: white; padding: 20px; border-radius: 6px; margin: 20px 0;">
                        <p><strong>Workspace:</strong> {workspace_name}</p>
                        <p><strong>Task:</strong> {task_title}</p>
                        {f'<p><strong>Description:</strong> {task_description}</p>' if task_description else ''}
                        {f'<p><strong>Due Date:</strong> {due_date}</p>' if due_date else ''}
                    </div>
                    
                    <p style="color: #666; font-size: 14px;">
                        This is an automated reminder from TaskChime. Stay productive!
                    </p>
                </div>
                
                <div style="text-align: center; padding: 20px; color: #999; font-size: 12px;">
                    <p>© {datetime.now(timezone.utc).year} TaskChime by KIWCO. All rights reserved.</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        message = Mail(
            from_email=sender_email_setting.value,
            to_emails=to_email,
            subject=f"Task Reminder: {task_title}",
            html_content=html_content
        )
        
        response = sg.send(message)
        return response.status_code == 202
        
    except Exception as e:
        print(f"Failed to send reminder email: {str(e)}")
        return False

def send_task_assignment_email(to_email: str, task_title: str, task_description: str, assigned_by: str, workspace_name: str, db: Session):
    """Send task assignment notification email"""
    try:
        # Get SendGrid credentials
        api_key_setting = db.query(AdminSetting).filter(AdminSetting.key == "SENDGRID_API_KEY").first()
        sender_email_setting = db.query(AdminSetting).filter(AdminSetting.key == "SENDER_EMAIL").first()
        
        if not api_key_setting or not sender_email_setting:
            return False
            
        sg = SendGridAPIClient(api_key=api_key_setting.value)
        
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 30px; text-align: center; border-radius: 8px 8px 0 0;">
                    <h1 style="color: white; margin: 0; font-size: 24px;">New Task Assignment</h1>
                </div>
                
                <div style="background: #f8f9fa; padding: 30px; border-radius: 0 0 8px 8px;">
                    <h2 style="color: #333; margin-top: 0;">You've been assigned a new task!</h2>
                    
                    <div style="background: white; padding: 20px; border-radius: 6px; margin: 20px 0;">
                        <p><strong>Workspace:</strong> {workspace_name}</p>
                        <p><strong>Task:</strong> {task_title}</p>
                        {f'<p><strong>Description:</strong> {task_description}</p>' if task_description else ''}
                        <p><strong>Assigned by:</strong> {assigned_by}</p>
                    </div>
                    
                    <p style="margin: 20px 0; color: #666;">
                        Login to TaskChime to view task details and update its status.
                    </p>
                </div>
                
                <div style="text-align: center; padding: 20px; color: #999; font-size: 12px;">
                    <p>© {datetime.now(timezone.utc).year} TaskChime by KIWCO. All rights reserved.</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        message = Mail(
            from_email=sender_email_setting.value,
            to_emails=to_email,
            subject=f"New Task Assignment: {task_title}",
            html_content=html_content
        )
        
        response = sg.send(message)
        return response.status_code == 202
        
    except Exception as e:
        print(f"Failed to send assignment email: {str(e)}")
        return False

# Helper functions
def generate_workspace_slug(name: str, db: Session) -> str:
    """Generate unique workspace slug"""
    import re
    import random
    import string
    
    base_slug = re.sub(r'[^a-zA-Z0-9\s-]', '', name.lower())
    base_slug = re.sub(r'[-\s]+', '-', base_slug).strip('-')
    
    # Add random suffix
    suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=4))
    slug = f"{base_slug}-{suffix}"
    
    # Ensure uniqueness
    existing = db.query(Workspace).filter(Workspace.slug == slug).first()
    while existing:
        suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=4))
        slug = f"{base_slug}-{suffix}"
        existing = db.query(Workspace).filter(Workspace.slug == slug).first()
    
    return slug

def check_workspace_limit(user_id: str, db: Session):
    """Check if user can create more workspaces based on their account plan"""
    try:
        # Get user's account plan preference
        user_pref = db.query(UserPreference).filter(UserPreference.user_id == user_id).first()
        account_plan = user_pref.account_plan.value if user_pref and user_pref.account_plan else "FREE"
        
        # Count workspaces owned by user
        current_workspace_count = db.query(Workspace).filter(Workspace.owner_user_id == user_id).count()
        
        # Get plan limits from database configuration
        limits = get_plan_limits(account_plan, db)
        max_workspaces = limits.get("max_workspaces", 3)  # Default to 3 for free
        
        if max_workspaces == -1:  # Unlimited
            return True, "Unlimited workspaces allowed"
        
        if current_workspace_count >= max_workspaces:
            if account_plan.lower() == "free":
                return False, f"Free plan allows maximum {max_workspaces} workspaces. You currently have {current_workspace_count}. Upgrade to Pro ($20/month) for unlimited workspaces!"
            else:
                return False, f"{account_plan} plan allows maximum {max_workspaces} workspaces"
        
        return True, "Workspace limit OK"
        
    except Exception as e:
        print(f"Error checking workspace limit: {e}")
        return True, "Error checking workspace limit, allowing creation"

async def get_admin_setting(db: Session, key: str) -> str:
    """Get admin setting value by key"""
    setting = db.query(AdminSetting).filter(AdminSetting.key == key).first()
    return setting.value if setting else None

# Timezone-aware reminder scheduling system
def calculate_reminder_time(due_date: datetime, offset_days: int, offset_hours: int, workspace_timezone: str) -> datetime:
    """Calculate when to send reminder based on workspace timezone"""
    if not due_date:
        return None
    
    # Convert due date to workspace timezone
    workspace_tz = pytz.timezone(workspace_timezone) if workspace_timezone else pytz.UTC
    
    # If due_date is naive, assume it's in workspace timezone
    if due_date.tzinfo is None:
        due_date_local = workspace_tz.localize(due_date)
    else:
        due_date_local = due_date.astimezone(workspace_tz)
    
    # Calculate reminder time by subtracting offset
    reminder_time = due_date_local - timedelta(days=offset_days, hours=offset_hours)
    
    # Convert back to UTC for storage
    return reminder_time.astimezone(pytz.UTC)

def send_pabbly_notification(webhook_url: str, task_data: dict, db: Session) -> bool:
    """Send notification via Pabbly webhook"""
    try:
        if not webhook_url:
            return False
            
        payload = {
            "event": "task_reminder",
            "task": task_data,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        response = requests.post(webhook_url, json=payload, timeout=10)
        return response.status_code == 200
        
    except Exception as e:
        print(f"Failed to send Pabbly notification: {str(e)}")
        return False

def send_sms_notification(to_phone: str, message: str, db: Session):
    """Send SMS notification using Twilio (Pro plan only)"""
    try:
        # Get Twilio credentials from admin settings
        account_sid_setting = db.query(AdminSetting).filter(AdminSetting.key == "TWILIO_ACCOUNT_SID").first()
        auth_token_setting = db.query(AdminSetting).filter(AdminSetting.key == "TWILIO_AUTH_TOKEN").first()
        phone_number_setting = db.query(AdminSetting).filter(AdminSetting.key == "TWILIO_PHONE_NUMBER").first()
        
        if not all([account_sid_setting, auth_token_setting, phone_number_setting]):
            print("Twilio credentials not configured")
            return False
            
        if not all([account_sid_setting.value, auth_token_setting.value, phone_number_setting.value]):
            print("Twilio credentials incomplete")
            return False
        
        # Initialize Twilio client
        client = Client(account_sid_setting.value, auth_token_setting.value)
        
        # Send SMS
        message = client.messages.create(
            body=message,
            from_=phone_number_setting.value,
            to=to_phone
        )
        
        print(f"SMS sent successfully: {message.sid}")
        return True
        
    except Exception as e:
        print(f"Failed to send SMS: {str(e)}")
        return False

def send_reminder_notifications(task_id: str):
    """Send reminder notifications for a task (scheduled job function)"""
    db = SessionLocal()
    try:
        # Get task with related data
        task = db.query(Task).filter(Task.id == task_id).first()
        if not task:
            return
            
        workspace = db.query(Workspace).filter(Workspace.id == task.workspace_id).first()
        if not workspace:
            return
        
        # CRITICAL: Check if silent notification is enabled - skip sending if silent
        if task.notification_preferences:
            try:
                notification_prefs = json.loads(task.notification_preferences)
                if notification_prefs.get('silent', False):
                    print(f"Task {task_id}: Silent notification enabled - skipping reminder")
                    return
            except (json.JSONDecodeError, TypeError):
                # If we can't parse preferences, proceed with normal flow
                print(f"Task {task_id}: Could not parse notification preferences, proceeding with normal flow")
        
        # Check stop reminder conditions
        should_stop = False
        
        # Check if we've reached max reminder count
        if task.max_reminder_count and task.reminder_count >= task.max_reminder_count:
            should_stop = True
            print(f"Task {task_id}: Max reminder count ({task.max_reminder_count}) reached")
        
        # Check if we've passed the stop reminder deadline
        if task.stop_reminder_after_days and task.due_at:
            stop_date = task.due_at + timedelta(days=task.stop_reminder_after_days)
            if datetime.now(timezone.utc) > stop_date:
                should_stop = True
                print(f"Task {task_id}: Stop reminder deadline passed")
        
        if should_stop:
            # Remove any future scheduled reminders for this task
            try:
                job_id = f"reminder_{task_id}"
                scheduler.remove_job(job_id)
            except:
                pass
            return
        
        # Get assignee information
        assignee_user = None
        assignee_email = task.assignee_email
        assignee_name = "User"
        
        if task.assignee_user_id:
            assignee_user = db.query(User).filter(User.id == task.assignee_user_id).first()
            if assignee_user:
                assignee_email = assignee_user.email
                assignee_name = assignee_user.name or assignee_user.email
        
        # Get creator information
        creator = db.query(User).filter(User.id == task.created_by_user_id).first()
        creator_name = creator.name if creator else "TaskChime"
        
        if not assignee_email:
            print(f"Task {task_id}: No assignee email found")
            return
        
        # Determine the appropriate reminder event based on context
        reminder_event_key = "TASK_REMINDER"  # Default
        
        # Check if task is overdue
        if task.due_at and datetime.now(timezone.utc) > task.due_at:
            reminder_event_key = "TASK_REMINDER_OVERDUE"
        # Check reminder sequence (first, follow-up, final)
        elif task.reminder_count == 0:
            reminder_event_key = "TASK_REMINDER_FIRST"
        elif task.max_reminder_count and task.reminder_count >= (task.max_reminder_count - 1):
            reminder_event_key = "TASK_REMINDER_FINAL"
        else:
            reminder_event_key = "TASK_REMINDER_FOLLOW_UP"
        
        # Override with recurrence-specific event if recurring
        if task.recurring_type and task.recurring_type != "none":
            if task.recurring_type == "daily":
                reminder_event_key = "TASK_REMINDER_DAILY"
            elif task.recurring_type == "weekly":
                reminder_event_key = "TASK_REMINDER_WEEKLY"
            elif task.recurring_type == "monthly":
                reminder_event_key = "TASK_REMINDER_MONTHLY"
            elif task.recurring_type == "custom":
                reminder_event_key = "TASK_REMINDER_CUSTOM"
        # Prepare notification payload for the determined reminder event
        due_date_formatted = ""
        if task.due_at:
            # Format date according to user preferences (you can enhance this later)
            due_date_formatted = task.due_at.strftime("%B %d, %Y at %I:%M %p")
        
        # Determine reminder context for messaging
        reminder_context = {
            "TASK_REMINDER_FIRST": "first reminder",
            "TASK_REMINDER_FOLLOW_UP": "follow-up reminder", 
            "TASK_REMINDER_FINAL": "final reminder",
            "TASK_REMINDER_OVERDUE": "overdue reminder",
            "TASK_REMINDER_DAILY": "daily recurring reminder",
            "TASK_REMINDER_WEEKLY": "weekly recurring reminder",
            "TASK_REMINDER_MONTHLY": "monthly recurring reminder",
            "TASK_REMINDER_CUSTOM": "recurring reminder"
        }.get(reminder_event_key, "reminder")
        
        notification_payload = {
            "user_name": assignee_name,
            "assignee_name": assignee_name,
            "assignee_email": assignee_email,
            "task_title": task.title,
            "task_description": task.description or "",
            "workspace_name": workspace.name,
            "due_date": due_date_formatted,
            "priority": task.priority.value if task.priority else "Medium",
            "creator_name": creator_name,
            "task_url": f"https://taskchime.com/workspace/{workspace.slug}/tasks/{task.id}",
            "workspace_url": f"https://taskchime.com/workspace/{workspace.slug}",
            "reminder_type": reminder_context,
            "reminder_count": (task.reminder_count or 0) + 1,
            "is_overdue": task.due_at and datetime.now(timezone.utc) > task.due_at,
            "recurring_type": task.recurring_type or "none",
            # Email-specific fields
            "subject": f"{reminder_context.title()}: {task.title} - Due {due_date_formatted}",
            "message": f"Hi {assignee_name},\n\nThis is a {reminder_context} that your task '{task.title}' is due {due_date_formatted}.\n\nDescription: {task.description or 'No description provided'}\n\nWorkspace: {workspace.name}\nPriority: {task.priority.value if task.priority else 'Medium'}\n\n{'This task is overdue. ' if task.due_at and datetime.now(timezone.utc) > task.due_at else ''}Please complete this task as soon as possible.\n\nBest regards,\nTaskChime Team",
            "html_content": f"""
            <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
                <h2 style="color: #333;">Task {reminder_context.title()}</h2>
                <p>Hi {assignee_name},</p>
                <p>This is a {reminder_context} that your task {'is overdue' if task.due_at and datetime.now(timezone.utc) > task.due_at else 'is due soon'}:</p>
                
                <div style="background: #f5f5f5; padding: 20px; border-radius: 8px; margin: 20px 0;">
                    <h3 style="margin: 0 0 10px 0; color: #333;">{task.title}</h3>
                    <p style="margin: 5px 0;"><strong>Due:</strong> {due_date_formatted}</p>
                    <p style="margin: 5px 0;"><strong>Priority:</strong> {task.priority.value if task.priority else 'Medium'}</p>
                    <p style="margin: 5px 0;"><strong>Workspace:</strong> {workspace.name}</p>
                    {'<p style="margin: 5px 0; color: #d73502;"><strong>Status:</strong> OVERDUE</p>' if task.due_at and datetime.now(timezone.utc) > task.due_at else ''}
                    {f'<p style="margin: 5px 0;"><strong>Recurrence:</strong> {task.recurring_type.title()}</p>' if task.recurring_type and task.recurring_type != 'none' else ''}
                    {f'<p style="margin: 10px 0 0 0;"><strong>Description:</strong><br>{task.description}</p>' if task.description else ''}
                </div>
                
                <p>Please complete this task as soon as possible.</p>
                <p>Best regards,<br>TaskChime Team</p>
            </div>
            """
        }
        
        # Trigger notification through the notification matrix system
        # This will respect user preferences and notification rules
        trigger_notification_async(
            workspace_id=workspace.id,
            event_key=reminder_event_key,  # Use the determined specific event
            user_id=task.assignee_user_id or task.created_by_user_id,
            recipient=assignee_email,
            payload=notification_payload
        )
        
        # Update reminder count
        task.reminder_count = (task.reminder_count or 0) + 1
        task.last_reminder_sent = datetime.now(timezone.utc)
        
        # Schedule next reminder if recurring
        if task.recurring_type and task.recurring_type != "none":
            schedule_next_recurring_reminder(task, workspace, db)
        
        db.commit()
        print(f"✅ Task reminder sent via notification matrix ({reminder_event_key}) for task {task_id}")
        
    except Exception as e:
        db.rollback()
        print(f"❌ Failed to send reminder for task {task_id}: {e}")
    finally:
        db.close()

def schedule_next_recurring_reminder(task: Task, workspace: Workspace, db: Session):
    """Schedule the next recurring reminder"""
    if not task.due_at or task.recurring_type == "none":
        return
    
    # Calculate next due date based on recurring type
    next_due_date = None
    
    if task.recurring_type == "daily":
        next_due_date = task.due_at + timedelta(days=1)
    elif task.recurring_type == "weekly":
        next_due_date = task.due_at + timedelta(weeks=1)
    elif task.recurring_type == "monthly":
        # Add approximately one month (30 days)
        next_due_date = task.due_at + timedelta(days=30)
    elif task.recurring_type == "custom":
        next_due_date = task.due_at + timedelta(days=task.recurring_interval)
    
    if next_due_date:
        # Calculate next reminder time
        next_reminder_time = calculate_reminder_time(
            next_due_date,
            task.reminder_offset_days,
            task.reminder_offset_hours,
            workspace.timezone
        )
        
        # Update task with next reminder time
        task.next_reminder_due = next_reminder_time
        
        # Schedule the next reminder
        if next_reminder_time > datetime.now(timezone.utc):
            schedule_task_reminder(task.id, next_reminder_time)

def schedule_task_reminder(task_id: str, reminder_time: datetime):
    """Schedule a task reminder using APScheduler"""
    try:
        job_id = f"reminder_{task_id}_{int(reminder_time.timestamp())}"
        
        # Remove any existing job for this task
        try:
            scheduler.remove_job(job_id)
        except:
            pass  # Job doesn't exist
        
        # Schedule new reminder
        scheduler.add_job(
            func=send_reminder_notifications,
            trigger="date",
            run_date=reminder_time,
            args=[task_id],
            id=job_id,
            replace_existing=True
        )
        
        print(f"Scheduled reminder for task {task_id} at {reminder_time}")
        return True
        
    except Exception as e:
        print(f"Failed to schedule reminder: {str(e)}")
        return False

def update_task_reminder_schedule(task: Task, workspace: Workspace):
    """Update reminder schedule when task is created or modified"""
    if not task.reminder_enabled or not task.due_at:
        return
    
    # Calculate reminder time
    reminder_time = calculate_reminder_time(
        task.due_at,
        task.reminder_offset_days,
        task.reminder_offset_hours,
        workspace.timezone
    )
    
    if reminder_time and reminder_time > datetime.now(timezone.utc):
        # Update task with calculated reminder time
        task.next_reminder_due = reminder_time
        
        # Schedule the reminder
        schedule_task_reminder(task.id, reminder_time)

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security), db: Session = Depends(get_db)) -> User:
    """Get current authenticated user"""
    if not credentials:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    token = credentials.credentials
    user = db.query(User).filter(
        User.session_token == token,
        User.session_expires_at > datetime.now(timezone.utc)
    ).first()
    
    if not user:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    
    return user

def get_current_user_unified(request: Request, credentials: HTTPAuthorizationCredentials = None, db: Session = Depends(get_db)) -> Optional[User]:
    """Get current user from either Authorization header OR cookie"""
    token = None
    
    # First, try Authorization header
    if credentials and credentials.credentials:
        token = credentials.credentials
    
    # If no Authorization header, try cookie
    if not token:
        token = request.cookies.get("session_token")
    
    # If still no token, return None
    if not token:
        return None
    
    # Look up user by session token
    user = db.query(User).filter(
        User.session_token == token,
        User.session_expires_at > datetime.now(timezone.utc)
    ).first()
    
    return user

def get_current_user_flexible(request: Request, db: Session = Depends(get_db)) -> Optional[User]:
    """Get current user from either Authorization header OR cookie (no security dependency)"""
    token = None
    
    # First, try Authorization header
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header.replace("Bearer ", "")
        print(f"🔍 DEBUG: Found Bearer token in Authorization header: {token[:8]}...")
    
    # If no Authorization header, try cookie
    if not token:
        token = request.cookies.get("session_token")
        if token:
            print(f"🔍 DEBUG: Found session token in cookie: {token[:8]}...")
    
    # If still no token, return None
    if not token:
        print("🔍 DEBUG: No session token found in Authorization header or cookies")
        return None
    
    # Look up user by session token
    try:
        user = db.query(User).filter(
            User.session_token == token,
            User.session_expires_at > datetime.now(timezone.utc)
        ).first()
        
        if user:
            print(f"🔍 DEBUG: Found user for token: {user.email}")
        else:
            print(f"🔍 DEBUG: No user found for token {token[:8]}... or token expired")
            
            # Check if token exists but is expired
            expired_user = db.query(User).filter(User.session_token == token).first()
            if expired_user:
                print(f"🔍 DEBUG: Token exists but expired for user: {expired_user.email}, expires_at: {expired_user.session_expires_at}")
            else:
                print(f"🔍 DEBUG: Token {token[:8]}... not found in database at all")
        
        return user
    except Exception as e:
        print(f"🔍 DEBUG: Database error during user lookup: {e}")
        return None

def get_current_user_optional(request: Request, db: Session = Depends(get_db)) -> Optional[User]:
    """Get current user from cookie (optional)"""
    token = request.cookies.get("session_token")
    if not token:
        return None
    
    user = db.query(User).filter(
        User.session_token == token,
        User.session_expires_at > datetime.now(timezone.utc)
    ).first()
    
    return user

def verify_admin_auth(request: Request) -> bool:
    """Verify admin authentication via cookie"""
    admin_token = request.cookies.get("admin_token")
    return admin_token is not None

def get_workspace_member(workspace_slug: str, user: User, db: Session) -> Member:
    """Get user's membership in workspace"""
    workspace = db.query(Workspace).filter(Workspace.slug == workspace_slug).first()
    if not workspace:
        raise HTTPException(status_code=404, detail="Workspace not found")
    
    member = db.query(Member).filter(
        Member.workspace_id == workspace.id,
        Member.user_id == user.id,
        Member.status == StatusEnum.ACTIVE
    ).first()
    
    if not member:
        raise HTTPException(status_code=403, detail="Not a member of this workspace")
    
    return member

def check_task_limit(workspace_id: str, db: Session):
    """Check if workspace can create more tasks"""
    # Get current plan
    plan = db.query(WorkspacePlan).filter(
        WorkspacePlan.workspace_id == workspace_id,
        WorkspacePlan.status == PlanStatusEnum.ACTIVE
    ).first()
    
    if plan and plan.plan == PlanEnum.FREE:
        # Count all tasks ever created (including deleted) for accurate limit check
        total_created = db.query(Task).filter(Task.workspace_id == workspace_id).count()
        if total_created >= 3:
            raise HTTPException(
                status_code=403, 
                detail="Free plan limit reached. Upgrade to Pro for unlimited tasks."
            )

# Initialize FastAPI app
app = FastAPI(title="TaskChime API", version="1.0.0")

# CORS middleware - CRITICAL for frontend-backend communication
cors_origins_env = os.environ.get('CORS_ORIGINS', 'https://workspace-custom.preview.emergentagent.com')
cors_origins = [origin.strip() for origin in cors_origins_env.split(',')]
# Add development origins
cors_origins.extend([
    "http://localhost:3000",
    "http://127.0.0.1:3000"
])

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["X-Session-ID", "Authorization", "Content-Type", "Accept", "Origin", "X-Requested-With"],
)

# Create router
api_router = APIRouter(prefix="/api")

# Add a route to handle OAuth callback (serves React app)
@app.get("/auth/callback")
async def oauth_callback():
    """Serve React app for OAuth callback handling"""
    # This endpoint should serve the React app's index.html
    # so that React Router can handle the client-side routing
    from fastapi.responses import FileResponse
    import os
    
    # Try to serve the React app's index.html
    # In production, this would typically be handled by nginx
    # but we'll add this as a fallback
    static_dir = os.path.join(os.path.dirname(__file__), "../frontend/build")
    index_path = os.path.join(static_dir, "index.html")
    
    if os.path.exists(index_path):
        return FileResponse(index_path, media_type="text/html")
    else:
        # If no build directory, return a simple HTML that will trigger React
        html_content = """
        <!DOCTYPE html>
        <html>
        <head>
            <title>TaskChime - Authentication</title>
            <script>
                // Redirect to the React app which will handle the OAuth callback
                window.location.href = '/';
            </script>
        </head>
        <body>
            <p>Redirecting...</p>
        </body>
        </html>
        """
        from fastapi.responses import HTMLResponse
        return HTMLResponse(content=html_content)

# Auth endpoints
@api_router.get("/profile")
async def get_profile(request: Request, response: Response, db: Session = Depends(get_db)):
    """Get current user profile (simplified - no Emergent auth)"""
    # Try to get from existing cookie/session or Authorization header
    user = get_current_user_flexible(request, db)
    if user:
        return {"user": UserResponse.from_orm(user)}
    raise HTTPException(status_code=401, detail="No session found - please login")
    
    # Check if user needs onboarding
    memberships = db.query(Member).filter(
        Member.user_id == user.id,
        Member.status == StatusEnum.ACTIVE
    ).count()
    
    if memberships == 0:
        # Run onboarding automation
        workspace_name = "My First Workspace"
        workspace_slug = generate_workspace_slug(workspace_name, db)
        
        # Create workspace
        workspace = Workspace(
            name=workspace_name,
            slug=workspace_slug,
            owner_user_id=user.id
        )
        db.add(workspace)
        db.flush()
        
        # Create member
        member = Member(
            workspace_id=workspace.id,
            user_id=user.id,
            email=user.email,
            display_name=user.name,
            role=RoleEnum.ADMIN,
            status=StatusEnum.ACTIVE
        )
        db.add(member)
        
        # Create plan
        plan = WorkspacePlan(
            workspace_id=workspace.id,
            plan=PlanEnum.FREE,
            status=PlanStatusEnum.ACTIVE,
            owner_user_id=user.id
        )
        db.add(plan)
        
        # Create preferences
        preferences = UserPreference(
            user_id=user.id,
            default_workspace_id=workspace.id,
            default_tab=TabEnum.MY,
            notify_digest=DigestEnum.OFF
        )
        db.add(preferences)
        
        # Create usage stats
        usage = UsageStat(
            workspace_id=workspace.id,
            created_task_count=0
        )
        db.add(usage)
        
        # Create welcome task
        welcome_task = Task(
            workspace_id=workspace.id,
            title="Welcome to TaskChime!",
            description="This is your first task. You can edit or delete it.",
            created_by_user_id=user.id,
            assignee_user_id=user.id,
            assignee_email=user.email,
            status=TaskStatusEnum.PENDING
        )
        
        db.add(welcome_task)
        
        # Update usage count
        usage.created_task_count = 1
        
        db.commit()
        
        return {
            "user": UserResponse.from_orm(user),
            "redirect_url": f"/dashboard?ws={workspace_slug}",
            "onboarding": True
        }
    
    # Get default workspace for redirect
    preferences = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    if preferences and preferences.default_workspace_id:
        workspace = db.query(Workspace).filter(Workspace.id == preferences.default_workspace_id).first()
        if workspace:
            return {
                "user": UserResponse.from_orm(user),
                "redirect_url": f"/dashboard?ws={workspace.slug}"
            }
    
    # Get first active membership
    member = db.query(Member).filter(
        Member.user_id == user.id,
        Member.status == StatusEnum.ACTIVE
    ).first()
    
    if member:
        return {
            "user": UserResponse.from_orm(user),
            "redirect_url": f"/dashboard?ws={member.workspace.slug}"
        }
    
    return {"user": UserResponse.from_orm(user)}

@api_router.post("/register")
async def register(request_data: RegisterRequest, response: Response, db: Session = Depends(get_db)):
    """Register a new user with email and password"""
    try:
        # Check if user already exists
        existing_user = db.query(User).filter(User.email == request_data.email).first()
        if existing_user:
            raise HTTPException(status_code=400, detail="User with this email already exists")
        
        # Hash password
        password_hash = hash_password(request_data.password)
        
        # Create user
        user = User(
            email=request_data.email,
            name=request_data.name,
            password_hash=password_hash
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        
        # Create session token
        session_token = secrets.token_urlsafe(32)
        user.session_token = session_token
        user.session_expires_at = datetime.now(timezone.utc) + timedelta(days=30)
        db.commit()
        
        # Set session cookie
        response.set_cookie(
            key="session_token",
            value=session_token,
            httponly=True,
            secure=False,  # Set to True in production with HTTPS
            samesite="lax",
            max_age=30 * 24 * 60 * 60  # 30 days
        )
        
        # Check if user needs onboarding
        memberships = db.query(Member).filter(Member.user_id == user.id).count()
        onboarding = memberships == 0
        
        if onboarding:
            # Run onboarding automation
            workspace_name = "My First Workspace"
            workspace_slug = generate_workspace_slug(workspace_name, db)
            
            # Create workspace
            workspace = Workspace(
                name=workspace_name,
                slug=workspace_slug,
                owner_user_id=user.id
            )
            db.add(workspace)
            db.flush()
            
            # Create member
            member = Member(
                workspace_id=workspace.id,
                user_id=user.id,
                email=user.email,
                display_name=user.name,
                role=RoleEnum.ADMIN,
                status=StatusEnum.ACTIVE
            )
            db.add(member)
            
            # Create plan
            plan = WorkspacePlan(
                workspace_id=workspace.id,
                plan=PlanEnum.FREE,
                status=PlanStatusEnum.ACTIVE,
                owner_user_id=user.id
            )
            db.add(plan)
            
            # Create preferences
            preferences = UserPreference(
                user_id=user.id,
                default_workspace_id=workspace.id,
                default_tab=TabEnum.MY,
                notify_digest=DigestEnum.OFF
            )
            db.add(preferences)
            
            # Create usage stats
            usage = UsageStat(
                workspace_id=workspace.id,
                created_task_count=0
            )
            db.add(usage)
            
            # Initialize notification system for workspace
            initialize_default_notification_rules(db, workspace.id)
            initialize_default_notification_events(db)
            setup_default_notification_matrix(db)
            
            db.commit()
        
        return {
            "user": UserResponse.from_orm(user),
            "redirect_url": "/dashboard" if not onboarding else "/onboarding",
            "onboarding": onboarding,
            "session_token": session_token
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Registration error: {e}")
        raise HTTPException(status_code=500, detail=f"Registration failed: {str(e)}")

@api_router.post("/login")
async def login(request_data: LoginRequest, response: Response, db: Session = Depends(get_db)):
    """Login with email and password"""
    try:
        # Find user by email
        user = db.query(User).filter(User.email == request_data.email).first()
        
        if not user:
            raise HTTPException(status_code=401, detail="Invalid email or password")
        
        # Check if user has a password set
        if not user.password_hash:
            raise HTTPException(status_code=401, detail="Password not set. Please use password reset or contact support.")
        
        # Verify password
        if not verify_password(request_data.password, user.password_hash):
            raise HTTPException(status_code=401, detail="Invalid email or password")
        
        # Create session token
        session_token = secrets.token_urlsafe(32)
        user.session_token = session_token
        user.session_expires_at = datetime.now(timezone.utc) + timedelta(days=30)
        db.commit()
        
        # Set session cookie
        response.set_cookie(
            key="session_token",
            value=session_token,
            httponly=True,
            secure=False,  # Set to True in production with HTTPS
            samesite="lax",
            max_age=30 * 24 * 60 * 60  # 30 days
        )
        
        # Check if user has workspaces
        memberships = db.query(Member).filter(
            Member.user_id == user.id,
            Member.status == StatusEnum.ACTIVE
        ).count()
        
        redirect_url = "/dashboard"
        if memberships > 0:
            # Get default workspace
            preferences = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
            if preferences and preferences.default_workspace_id:
                workspace = db.query(Workspace).filter(Workspace.id == preferences.default_workspace_id).first()
                if workspace:
                    redirect_url = f"/dashboard?ws={workspace.slug}"
            else:
                # Get first active membership
                member = db.query(Member).filter(
                    Member.user_id == user.id,
                    Member.status == StatusEnum.ACTIVE
                ).first()
                if member:
                    redirect_url = f"/dashboard?ws={member.workspace.slug}"
        
        return {
            "user": UserResponse.from_orm(user),
            "redirect_url": redirect_url,
            "session_token": session_token
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Login error: {e}")
        raise HTTPException(status_code=500, detail=f"Login failed: {str(e)}")

@api_router.post("/logout")
async def logout(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Logout user"""
    user.session_token = None
    user.session_expires_at = None
    db.commit()
    
    response.delete_cookie(key="session_token", path="/")
    return {"message": "Logged out successfully"}

# OAuth disabled - using password-based authentication
# @api_router.post("/auth/google/callback")
async def google_oauth_callback_disabled(request: dict, response: Response, db: Session = Depends(get_db)):
    """Handle Google OAuth callback - DISABLED: Use /api/login instead"""
    try:
        code = request.get("code")
        redirect_uri = request.get("redirect_uri")
        
        if not code:
            raise HTTPException(status_code=400, detail="Authorization code required")
        
        # Get Google OAuth settings from admin
        google_client_id = await get_admin_setting(db, "GOOGLE_CLIENT_ID")
        google_client_secret = await get_admin_setting(db, "GOOGLE_CLIENT_SECRET")
        
        if not google_client_id or not google_client_secret:
            raise HTTPException(status_code=500, detail="Google OAuth not configured")
        
        # Exchange code for access token
        token_url = "https://oauth2.googleapis.com/token"
        token_data = {
            "client_id": google_client_id,
            "client_secret": google_client_secret,
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": redirect_uri
        }
        
        import requests
        token_response = requests.post(token_url, data=token_data)
        
        # Add detailed logging for debugging
        print(f"Token request status: {token_response.status_code}")
        print(f"Token request data: {token_data}")
        print(f"Token response: {token_response.text}")
        
        if token_response.status_code != 200:
            raise HTTPException(
                status_code=400, 
                detail=f"Google OAuth token request failed: {token_response.status_code} - {token_response.text}"
            )
            
        token_info = token_response.json()
        
        if "access_token" not in token_info:
            error_detail = token_info.get("error_description", token_info.get("error", "Unknown error"))
            raise HTTPException(
                status_code=400, 
                detail=f"Failed to get access token: {error_detail}"
            )
        
        # Get user info from Google
        user_info_url = f"https://www.googleapis.com/oauth2/v2/userinfo?access_token={token_info['access_token']}"
        user_response = requests.get(user_info_url)
        
        if user_response.status_code != 200:
            raise HTTPException(
                status_code=400,
                detail=f"Failed to get user info from Google: {user_response.status_code} - {user_response.text}"
            )
            
        user_data = user_response.json()
        
        # Validate required user data
        if not user_data.get("email"):
            raise HTTPException(status_code=400, detail="No email found in Google user data")
        if not user_data.get("name"):
            raise HTTPException(status_code=400, detail="No name found in Google user data")
        
        # Create or get user
        existing_user = db.query(User).filter(User.email == user_data["email"]).first()
        
        if existing_user:
            user = existing_user
        else:
            user = User(
                email=user_data["email"],
                name=user_data["name"],
                picture=user_data.get("picture")
            )
            db.add(user)
            db.commit()
            db.refresh(user)
        
        # Check if user is member of any workspace
        memberships = db.query(Member).filter(Member.user_id == user.id).count()
        onboarding = False
        
        if memberships == 0:
            # Run onboarding automation
            workspace_name = "My First Workspace"
            workspace_slug = generate_workspace_slug(workspace_name, db)
            
            # Create workspace
            workspace = Workspace(
                name=workspace_name,
                slug=workspace_slug,
                owner_user_id=user.id
            )
            db.add(workspace)
            db.flush()
            
            # Create member
            member = Member(
                workspace_id=workspace.id,
                user_id=user.id,
                email=user.email,
                display_name=user.name,
                role=RoleEnum.ADMIN,
                status=StatusEnum.ACTIVE
            )
            db.add(member)
            
            # Create plan
            plan = WorkspacePlan(
                workspace_id=workspace.id,
                plan=PlanEnum.FREE,
                status=PlanStatusEnum.ACTIVE,
                owner_user_id=user.id
            )
            db.add(plan)
            
            db.commit()
            onboarding = True
        
        # Create session token
        session_token = str(uuid.uuid4())
        user.session_token = session_token
        user.session_expires_at = datetime.now(timezone.utc) + timedelta(days=30)
        db.commit()
        
        # Set session cookie
        response.set_cookie(
            key="session_token",
            value=session_token,
            max_age=30 * 24 * 60 * 60,  # 30 days
            httponly=True,
            secure=True,  # Set to True for production HTTPS
            samesite="lax"
        )
        
        # Convert user to response model
        user_response = UserResponse(
            id=user.id,
            email=user.email,
            name=user.name,
            picture=user.picture
        )
        
        return {
            "user": user_response,
            "redirect_url": "/dashboard",
            "onboarding": onboarding,
            "session_token": session_token
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# User profile endpoints
@api_router.get("/users/profile")
async def get_user_profile(
    request: Request,
    db: Session = Depends(get_db)
):
    """Get current user profile information"""
    user = get_current_user_flexible(request, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    try:
        # Get user preferences
        preferences = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
        
        # Get user's workspaces
        memberships = db.query(Member).filter(
            Member.user_id == user.id,
            Member.status == StatusEnum.ACTIVE
        ).all()
        
        workspaces = []
        for membership in memberships:
            workspace = db.query(Workspace).filter(Workspace.id == membership.workspace_id).first()
            if workspace:
                workspaces.append({
                    "id": workspace.id,
                    "name": workspace.name,
                    "role": membership.role
                })
        
        # Get subscription info from user's workspaces
        subscription = None
        if memberships:
            # Get subscription from the first active workspace
            workspace_ids = [m.workspace_id for m in memberships]
            subscription = db.query(WorkspaceSubscription).filter(
                WorkspaceSubscription.workspace_id.in_(workspace_ids)
            ).first()
        
        return {
            "user": UserResponse.from_orm(user),
            "preferences": {
                "default_workspace_id": preferences.default_workspace_id if preferences else None,
                "account_plan": preferences.account_plan if preferences else "FREE",
                "auto_upgrade": preferences.auto_upgrade_workspaces if preferences else False,
                "timezone": preferences.timezone if preferences else "UTC",
                "language": preferences.language if preferences else "en",
                "date_format": preferences.date_format if preferences else "MM/DD/YYYY",
                "time_format": preferences.time_format if preferences else "12"
            },
            "workspaces": workspaces,
            "subscription": {
                "plan": subscription.plan if subscription else "FREE",
                "status": subscription.status if subscription else "active",
                "next_billing_date": subscription.next_billing_date.isoformat() if subscription and subscription.next_billing_date else None
            } if subscription else None
        }
        
    except Exception as e:
        print(f"Error getting user profile: {str(e)}")
        raise HTTPException(status_code=500, detail="Error retrieving user profile")

@api_router.put("/users/profile")
async def update_user_profile(
    request: Request, 
    profile_data: dict,
    db: Session = Depends(get_db)
):
    """Update user profile information and preferences"""
    user = get_current_user_flexible(request, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # Validate and update name if provided
    if 'name' in profile_data:
        name = profile_data.get('name', '').strip()
        if not name:
            raise HTTPException(status_code=400, detail="Name is required")
        
        if len(name) > 100:
            raise HTTPException(status_code=400, detail="Name must be less than 100 characters")
        
        # Update user name
        user.name = name
        
        # Update member display names across all workspaces
        members = db.query(Member).filter(Member.user_id == user.id).all()
        for member in members:
            member.display_name = name
    
    # Handle preferences update
    if 'preferences' in profile_data:
        preferences_data = profile_data['preferences']
        
        # Get or create user preferences
        preferences = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
        if not preferences:
            preferences = UserPreference(user_id=user.id)
            db.add(preferences)
        
        # Update timezone
        if 'timezone' in preferences_data:
            timezone_val = preferences_data['timezone']
            # Basic timezone validation - you might want to add more comprehensive validation
            if timezone_val and len(timezone_val) <= 50:
                preferences.timezone = timezone_val
        
        # Update language
        if 'language' in preferences_data:
            language_val = preferences_data['language']
            if language_val in ['en', 'es', 'fr', 'de', 'it', 'pt', 'zh', 'ja', 'ko', 'hi']:  # Add more as needed
                preferences.language = language_val
        
        # Update date format
        if 'date_format' in preferences_data:
            date_format_val = preferences_data['date_format']
            if date_format_val in ['MM/DD/YYYY', 'DD/MM/YYYY', 'YYYY-MM-DD', 'DD-MM-YYYY', 'MM-DD-YYYY']:
                preferences.date_format = date_format_val
        
        # Update time format
        if 'time_format' in preferences_data:
            time_format_val = preferences_data['time_format']
            if time_format_val in ['12', '24']:
                preferences.time_format = time_format_val
    
    db.commit()
    db.refresh(user)
    
    return {
        "message": "Profile updated successfully",
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "picture": user.picture
        }
    }

# Workspace endpoints
@api_router.get("/workspaces", response_model=List[WorkspaceResponse])
async def get_user_workspaces(request: Request, db: Session = Depends(get_db)):
    """Get user's workspaces with plan information"""
    user = get_current_user_flexible(request, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    memberships = db.query(Member).filter(
        Member.user_id == user.id,
        Member.status == StatusEnum.ACTIVE
    ).all()
    
    workspaces_with_plans = []
    for membership in memberships:
        workspace = membership.workspace
        
        # Get the active plan for this workspace
        plan = db.query(WorkspacePlan).filter(
            WorkspacePlan.workspace_id == workspace.id,
            WorkspacePlan.status == PlanStatusEnum.ACTIVE
        ).first()
        
        # Create workspace response with plan information
        workspace_data = {
            "id": workspace.id,
            "name": workspace.name,
            "slug": workspace.slug,
            "owner_user_id": workspace.owner_user_id,
            "timezone": workspace.timezone,
            "locale": workspace.locale,
            "created_at": workspace.created_at,
            "plan": plan.plan.value if plan else "Free",  # Default to Free if no plan found
            "banner_image_url": workspace.banner_image_url,
            "workspace_color": workspace.workspace_color,
            "header_color": workspace.header_color
        }
        workspaces_with_plans.append(WorkspaceResponse(**workspace_data))
    
    return workspaces_with_plans

@api_router.delete("/workspaces/{workspace_slug}")
async def delete_workspace(
    workspace_slug: str,
    request: Request,
    db: Session = Depends(get_db)
):
    """Delete workspace (admin only)"""
    user = get_current_user_flexible(request, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # Get workspace
    workspace = db.query(Workspace).filter(Workspace.slug == workspace_slug).first()
    if not workspace:
        raise HTTPException(status_code=404, detail="Workspace not found")
    
    # Check if user is workspace owner or admin
    member = db.query(Member).filter(
        Member.workspace_id == workspace.id,
        Member.user_id == user.id
    ).first()
    
    if not member or (member.role != RoleEnum.ADMIN and workspace.owner_user_id != user.id):
        raise HTTPException(status_code=403, detail="Only workspace admin or owner can delete workspace")
    
    # Check if this is the user's last workspace - prevent deletion if so
    user_workspace_count = db.query(Workspace).join(
        Member, Workspace.id == Member.workspace_id
    ).filter(
        Member.user_id == user.id
    ).count()
    
    if user_workspace_count <= 1:
        raise HTTPException(status_code=400, detail="Cannot delete your last workspace. You must have at least one workspace.")
    
    try:
        # Delete all related data in correct order to avoid foreign key constraints
        
        # Delete tasks
        db.query(Task).filter(Task.workspace_id == workspace.id).delete()
        
        # Delete members
        db.query(Member).filter(Member.workspace_id == workspace.id).delete()
        
        # Delete workspace plans
        db.query(WorkspacePlan).filter(WorkspacePlan.workspace_id == workspace.id).delete()
        
        # Delete usage stats
        db.query(UsageStat).filter(UsageStat.workspace_id == workspace.id).delete()
        
        # Delete workspace
        db.delete(workspace)
        
        # Update user preferences if this was their default workspace
        preferences = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
        if preferences and preferences.default_workspace_id == workspace.id:
            # Find another workspace for the user or set to None
            remaining_workspace = db.query(Workspace).join(
                Member, Workspace.id == Member.workspace_id
            ).filter(
                Member.user_id == user.id,
                Workspace.id != workspace.id
            ).first()
            
            if remaining_workspace:
                preferences.default_workspace_id = remaining_workspace.id
            else:
                preferences.default_workspace_id = None
        
        db.commit()
        
        return {"message": "Workspace deleted successfully"}
        
    except Exception as e:
        db.rollback()
        print(f"Error deleting workspace: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to delete workspace")

@api_router.post("/workspaces", response_model=WorkspaceResponse)
async def create_workspace(
    workspace_data: WorkspaceCreate,
    request: Request,
    db: Session = Depends(get_db)
):
    """Create new workspace"""
    user = get_current_user_flexible(request, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # Check workspace limit for free users
    can_create_workspace, limit_message = check_workspace_limit(user.id, db)
    if not can_create_workspace:
        raise HTTPException(status_code=400, detail=limit_message)
    
    slug = generate_workspace_slug(workspace_data.name, db)
    
    workspace = Workspace(
        name=workspace_data.name,
        slug=slug,
        owner_user_id=user.id,
        timezone=workspace_data.timezone,
        locale=workspace_data.locale
    )
    db.add(workspace)
    db.flush()
    
    # Add user as admin member
    member = Member(
        workspace_id=workspace.id,
        user_id=user.id,
        email=user.email,
        display_name=user.name,
        role=RoleEnum.ADMIN,
        status=StatusEnum.ACTIVE
    )
    db.add(member)
    
    # Create plan - check for Premium auto-upgrade
    default_plan = PlanEnum.FREE
    
    # Check if user has Premium account plan with auto-upgrade enabled
    user_pref = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    if (user_pref and 
        user_pref.account_plan == PlanEnum.PREMIUM and 
        user_pref.auto_upgrade_workspaces):
        default_plan = PlanEnum.PREMIUM
    
    plan = WorkspacePlan(
        workspace_id=workspace.id,
        plan=default_plan,
        status=PlanStatusEnum.ACTIVE,
        owner_user_id=user.id
    )
    db.add(plan)
    
    # Create usage stats
    usage = UsageStat(
        workspace_id=workspace.id,
        created_task_count=0
    )
    db.add(usage)
    
    # Update user preferences
    preferences = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    if preferences:
        preferences.default_workspace_id = workspace.id
    
    db.commit()
    
    # Initialize default notification events and rules for this workspace
    try:
        initialize_default_notification_events(db)
        initialize_default_notification_rules(db, workspace.id)
        print(f"✅ Initialized notification system for workspace {workspace.name}")
    except Exception as e:
        print(f"❌ Failed to initialize notifications for workspace: {str(e)}")
    
    # Return workspace with plan information
    workspace_data = {
        "id": workspace.id,
        "name": workspace.name,
        "slug": workspace.slug,
        "owner_user_id": workspace.owner_user_id,
        "timezone": workspace.timezone,
        "locale": workspace.locale,
        "created_at": workspace.created_at,
        "plan": plan.plan.value  # Include the plan information
    }
    
    return WorkspaceResponse(**workspace_data)

# Task endpoints
@api_router.get("/workspaces/{workspace_slug}/tasks/assigned-to-me", response_model=List[TaskResponse])
async def get_tasks_assigned_to_me(
    workspace_slug: str,
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Get tasks assigned to current user"""
    user = get_current_user_unified(request, credentials, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    member = get_workspace_member(workspace_slug, user, db)
    
    tasks = db.query(Task).options(
        joinedload(Task.assignees)
    ).filter(
        Task.workspace_id == member.workspace_id,
        (Task.assignee_email == user.email) | (Task.assignee_user_id == user.id),
        Task.archived == False
    ).order_by(Task.created_at.desc()).all()
    
    # Convert tasks with email information
    task_responses = []
    for task in tasks:
        task_dict = task.__dict__.copy()
        # Get creator's information
        creator = db.query(User).filter(User.id == task.created_by_user_id).first()
        task_dict['created_by_email'] = creator.email if creator else None
        task_dict['created_by_name'] = creator.name if creator else None
        task_dict['created_by_picture'] = creator.picture if creator else None
        task_dict['assigned_to_email'] = task.assignee_email
        
        # Get assignee's information if exists
        if task.assignee_user_id:
            assignee = db.query(User).filter(User.id == task.assignee_user_id).first()
            task_dict['assignee_name'] = assignee.name if assignee else None
            task_dict['assignee_picture'] = assignee.picture if assignee else None
        elif task.assignee_email:
            # Try to find user by email
            assignee = db.query(User).filter(User.email == task.assignee_email).first()
            task_dict['assignee_name'] = assignee.name if assignee else None
            task_dict['assignee_picture'] = assignee.picture if assignee else None
        
        # Pydantic field validators will handle JSON parsing automatically
        task_responses.append(TaskResponse(**task_dict))
    
    return task_responses

@api_router.get("/workspaces/{workspace_slug}/tasks/count")
async def get_task_count(
    workspace_slug: str,
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Get total task count including deleted tasks"""
    user = get_current_user_unified(request, credentials, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # Get workspace member
    member = get_workspace_member(workspace_slug, user, db)
    
    # Count all tasks ever created in this workspace (including deleted)
    total_created = db.query(Task).filter(
        Task.workspace_id == member.workspace_id
    ).count()
    
    # Count active tasks
    active_tasks = db.query(Task).filter(
        Task.workspace_id == member.workspace_id,
        Task.archived == False
    ).count()
    
    return {
        "total_created": total_created,
        "active_tasks": active_tasks,
        "remaining_free": max(0, 3 - total_created) if total_created < 3 else 0
    }

@api_router.get("/workspaces/{workspace_slug}/tasks", response_model=List[TaskResponse])
async def get_workspace_tasks(
    workspace_slug: str,
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Get all tasks for a workspace"""
    user = get_current_user_unified(request, credentials, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    member = get_workspace_member(workspace_slug, user, db)
    
    # Query tasks with user information for the response
    tasks = db.query(Task).filter(
        Task.workspace_id == member.workspace_id,
        Task.archived == False
    ).all()
    
    # Convert tasks with user information
    task_responses = []
    for task in tasks:
        task_dict = task.__dict__.copy()
        # Get creator's information
        creator = db.query(User).filter(User.id == task.created_by_user_id).first()
        task_dict['created_by_email'] = creator.email if creator else None
        task_dict['created_by_name'] = creator.name if creator else None
        task_dict['created_by_picture'] = creator.picture if creator else None
        task_dict['assigned_to_email'] = task.assignee_email
        
        # Get assignee's information if exists
        if task.assignee_user_id:
            assignee = db.query(User).filter(User.id == task.assignee_user_id).first()
            task_dict['assignee_name'] = assignee.name if assignee else None
            task_dict['assignee_picture'] = assignee.picture if assignee else None
        elif task.assignee_email:
            # Try to find user by email
            assignee = db.query(User).filter(User.email == task.assignee_email).first()
            task_dict['assignee_name'] = assignee.name if assignee else None
            task_dict['assignee_picture'] = assignee.picture if assignee else None
        
        # Pydantic field validators will handle JSON parsing automatically
        task_responses.append(TaskResponse(**task_dict))
    
    return task_responses

@api_router.get("/workspaces/{workspace_slug}/tasks/assigned-by-me", response_model=List[TaskResponse])
async def get_tasks_assigned_by_me(
    workspace_slug: str,
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Get tasks created by current user"""
    user = get_current_user_unified(request, credentials, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    member = get_workspace_member(workspace_slug, user, db)
    
    tasks = db.query(Task).options(
        joinedload(Task.assignees)
    ).filter(
        Task.workspace_id == member.workspace_id,
        Task.created_by_user_id == user.id,
        Task.archived == False
    ).order_by(Task.created_at.desc()).all()
    
    # Convert tasks with email information
    task_responses = []
    for task in tasks:
        task_dict = task.__dict__.copy()
        task_dict['created_by_email'] = user.email  # Current user created these tasks
        task_dict['created_by_name'] = user.name  # Current user's name
        task_dict['created_by_picture'] = user.picture  # Current user's picture
        task_dict['assigned_to_email'] = task.assignee_email
        
        # Get assignee's information if exists
        if task.assignee_user_id:
            assignee = db.query(User).filter(User.id == task.assignee_user_id).first()
            task_dict['assignee_name'] = assignee.name if assignee else None
            task_dict['assignee_picture'] = assignee.picture if assignee else None
        elif task.assignee_email:
            # Try to find user by email
            assignee = db.query(User).filter(User.email == task.assignee_email).first()
            task_dict['assignee_name'] = assignee.name if assignee else None
            task_dict['assignee_picture'] = assignee.picture if assignee else None
        
        # Pydantic field validators will handle JSON parsing automatically
        task_responses.append(TaskResponse(**task_dict))
    
    return task_responses

@api_router.get("/workspaces/{workspace_slug}/tasks/{task_id}", response_model=TaskResponse)
async def get_single_task(
    workspace_slug: str,
    task_id: str,
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Get a single task by ID"""
    user = get_current_user_unified(request, credentials, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    member = get_workspace_member(workspace_slug, user, db)
    
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.workspace_id == member.workspace_id
    ).first()
    
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    return TaskResponse.from_orm(task)

@api_router.post("/workspaces/{workspace_slug}/tasks", response_model=TaskResponse)
async def create_task(
    workspace_slug: str,
    task_data: TaskCreate,
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Create new task with support for multiple assignees"""
    user = get_current_user_unified(request, credentials, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    member = get_workspace_member(workspace_slug, user, db)
    
    # Check task limit
    check_task_limit(member.workspace_id, db)
    
    # Create task
    task = Task(
        workspace_id=member.workspace_id,
        title=task_data.title,
        description=task_data.description,
        due_at=task_data.due_at,
        priority=task_data.priority,
        created_by_user_id=user.id,
        reminder_enabled=task_data.reminder_enabled,
        reminder_offset_days=task_data.reminder_offset_days,
        reminder_offset_hours=task_data.reminder_offset_hours,
        recurring_type=task_data.recurring_type,
        recurring_interval=task_data.recurring_interval,
        # Stop reminder settings
        stop_reminder_after_days=task_data.stop_reminder_after_days,
        max_reminder_count=task_data.max_reminder_count,
        # Location-based reminders
        location_reminder_enabled=task_data.location_reminder_enabled,
        location_latitude=task_data.location_latitude,
        location_longitude=task_data.location_longitude,
        location_address=task_data.location_address,
        location_radius=task_data.location_radius
    )
    
    # Handle resources - store as JSON string
    if task_data.resources:
        task.resources = json.dumps(task_data.resources)
    
    # Handle tags - store as JSON string
    if task_data.tags:
        task.tags = json.dumps(task_data.tags)
    
    # Handle notification preferences - store as JSON string
    if task_data.notification_preferences:
        task.notification_preferences = json.dumps(task_data.notification_preferences)
    
    # Handle special update recipients (Premium feature)
    if task_data.special_update_recipients:
        # Check if workspace has Premium plan
        workspace = db.query(Workspace).filter(Workspace.id == member.workspace_id).first()
        plan = db.query(WorkspacePlan).filter(
            WorkspacePlan.workspace_id == member.workspace_id,
            WorkspacePlan.status == PlanStatusEnum.ACTIVE
        ).first()
        
        current_plan = plan.plan.value if plan else "Free"
        if current_plan != "Premium":
            raise HTTPException(
                status_code=403, 
                detail="Special Updates is a Premium feature. Upgrade to Premium to access this feature."
            )
        
        # Store special update recipients as JSON
        recipients_data = [recipient.dict() for recipient in task_data.special_update_recipients]
        task.special_update_recipients = json.dumps(recipients_data)
    
    db.add(task)
    db.flush()  # Get task ID for assignees
    
    # Handle multiple assignees
    assignees_to_process = []
    
    # Priority 1: Use new multiple assignees format
    if task_data.assignees:
        assignees_to_process = task_data.assignees
    # Priority 2: Use backward compatibility single assignee
    elif task_data.assignee_email:
        assignees_to_process = [TaskAssigneeCreate(
            assignee_email=task_data.assignee_email,
            assignee_whatsapp=task_data.assignee_whatsapp
        )]
    # Priority 3: Self-assign if no assignees specified
    else:
        assignees_to_process = [TaskAssigneeCreate(
            assignee_email=user.email
        )]
    
    # Create TaskAssignee records
    for assignee_data in assignees_to_process:
        # Look up user if they exist in the system
        assignee_user = db.query(User).filter(User.email == assignee_data.assignee_email).first()
        
        task_assignee = TaskAssignee(
            task_id=task.id,
            assignee_email=assignee_data.assignee_email,
            assignee_whatsapp=assignee_data.assignee_whatsapp,
            assignee_user_id=assignee_user.id if assignee_user else None,
            is_invited=assignee_data.assignee_email != user.email and not assignee_user
        )
        db.add(task_assignee)
    
    # Set backward compatibility fields (use first assignee)
    if assignees_to_process:
        first_assignee = assignees_to_process[0]
        first_assignee_user = db.query(User).filter(User.email == first_assignee.assignee_email).first()
        task.assignee_email = first_assignee.assignee_email
        task.assignee_user_id = first_assignee_user.id if first_assignee_user else None
    
    # Update usage stats
    usage = db.query(UsageStat).filter(UsageStat.workspace_id == member.workspace_id).first()
    if usage:
        usage.created_task_count += 1
    
    db.commit()
    
    # Send emails to all assignees
    workspace = db.query(Workspace).filter(Workspace.id == member.workspace_id).first()
    
    for assignee_data in assignees_to_process:
        if assignee_data.assignee_email != user.email:  # Don't email task creator
            try:
                # Check if assignee is already a member
                assignee_member = db.query(Member).filter(
                    Member.workspace_id == member.workspace_id,
                    Member.email == assignee_data.assignee_email,
                    Member.status == StatusEnum.ACTIVE
                ).first()
                
                if assignee_member:
                    # Send task assignment email
                    send_templated_email(
                        template_type="task_assignment",
                        to_email=assignee_data.assignee_email,
                        variables={
                            "task_name": task.title,
                            "task_description": task.description or "",
                            "assigned_by": user.name,
                            "workspace_name": workspace.name if workspace else "Unknown Workspace",
                            "due_date": task.due_at.strftime("%Y-%m-%d %H:%M") if task.due_at else None
                        },
                        db=db
                    )
                else:
                    # Send workspace invitation email
                    invitation_token = secrets.token_urlsafe(32)
                    expires_at = datetime.now(timezone.utc) + timedelta(days=7)
                    
                    invitation = WorkspaceInvitation(
                        workspace_id=member.workspace_id,
                        email=assignee_data.assignee_email,
                        invited_by_user_id=user.id,
                        role=RoleEnum.MEMBER,
                        invitation_token=invitation_token,
                        expires_at=expires_at
                    )
                    db.add(invitation)
                    
                    # Send invitation email
                    invitation_url = f"{os.environ.get('FRONTEND_URL', 'https://taskchime.com')}/accept-invitation?token={invitation_token}"
                    send_templated_email(
                        template_type="workspace_invitation",
                        to_email=assignee_data.assignee_email,
                        variables={
                            "workspace_name": workspace.name if workspace else "Unknown Workspace",
                            "invited_by": user.name,
                            "role": "Member",
                            "invitation_url": invitation_url,
                            "expires_at": expires_at.strftime("%B %d, %Y")
                        },
                        db=db
                    )
                    
                    # Also send task assignment email
                    send_templated_email(
                        template_type="task_assignment",
                        to_email=assignee_data.assignee_email,
                        variables={
                            "task_name": task.title,
                            "task_description": task.description or "",
                            "assigned_by": user.name,
                            "workspace_name": workspace.name if workspace else "Unknown Workspace",
                            "due_date": task.due_at.strftime("%Y-%m-%d %H:%M") if task.due_at else None
                        },
                        db=db
                    )
            except Exception as e:
                print(f"Failed to send assignment email to {assignee_data.assignee_email}: {str(e)}")
    
    # Schedule reminder if enabled
    if task.reminder_enabled and task.due_at:
        try:
            if workspace:
                update_task_reminder_schedule(task, workspace)
                db.commit()  # Commit the next_reminder_due update
        except Exception as e:
            print(f"Failed to schedule reminder: {str(e)}")
    
    # Load assignees for response
    task_with_assignees = db.query(Task).options(
        joinedload(Task.assignees)
    ).filter(Task.id == task.id).first()
    
    return TaskResponse.from_orm(task_with_assignees)

@api_router.put("/workspaces/{workspace_slug}/tasks/{task_id}", response_model=TaskResponse)
async def update_task(
    workspace_slug: str,
    task_id: str,
    task_data: TaskUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update task"""
    member = get_workspace_member(workspace_slug, user, db)
    
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.workspace_id == member.workspace_id
    ).first()
    
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    # Check permissions
    can_edit = (
        task.created_by_user_id == user.id or  # Creator can edit
        task.assignee_user_id == user.id or    # Assignee can edit
        member.role in [RoleEnum.ADMIN, RoleEnum.MANAGER]  # Admin/Manager can edit
    )
    
    if not can_edit:
        raise HTTPException(status_code=403, detail="Not authorized to edit this task")
    
    # Update fields
    if task_data.title is not None:
        task.title = task_data.title
    if task_data.description is not None:
        task.description = task_data.description
    if task_data.status is not None:
        if task.status != task_data.status:
            old_status = task.status
            task.status = task_data.status
            task.status_changed_at = datetime.now(timezone.utc)
            
            # Set completed_at when task is marked as completed
            if task_data.status == TaskStatusEnum.COMPLETED:
                task.completed_at = datetime.now(timezone.utc)
            # Clear completed_at if status changes from completed to something else
            elif old_status == TaskStatusEnum.COMPLETED:
                task.completed_at = None
    if task_data.due_at is not None:
        task.due_at = task_data.due_at
    if task_data.priority is not None:
        task.priority = task_data.priority
    if task_data.assignee_email is not None:
        task.assignee_email = task_data.assignee_email
    if task_data.assignee_user_id is not None:
        task.assignee_user_id = task_data.assignee_user_id
        # Only update email if it wasn't explicitly provided and user exists
        if task_data.assignee_email is None and task_data.assignee_user_id:
            assignee = db.query(User).filter(User.id == task_data.assignee_user_id).first()
            if assignee:
                task.assignee_email = assignee.email
    if task_data.acceptance_state is not None:
        task.acceptance_state = task_data.acceptance_state
    if task_data.reminder_enabled is not None:
        task.reminder_enabled = task_data.reminder_enabled
    if task_data.reminder_offset_days is not None:
        task.reminder_offset_days = task_data.reminder_offset_days
    if task_data.reminder_offset_hours is not None:
        task.reminder_offset_hours = task_data.reminder_offset_hours
    if task_data.recurring_type is not None:
        task.recurring_type = task_data.recurring_type
    if task_data.recurring_interval is not None:
        task.recurring_interval = task_data.recurring_interval
    if task_data.stop_reminder_after_days is not None:
        task.stop_reminder_after_days = task_data.stop_reminder_after_days
    if task_data.max_reminder_count is not None:
        task.max_reminder_count = task_data.max_reminder_count
    if task_data.review_rating is not None:
        task.review_rating = task_data.review_rating
    if task_data.review_comment is not None:
        task.review_comment = task_data.review_comment
    if task_data.tags is not None:
        task.tags = json.dumps(task_data.tags) if task_data.tags else None
    
    # Handle resources
    if task_data.resources is not None:
        task.resources = json.dumps(task_data.resources) if task_data.resources else None
    
    # Handle location-based reminders
    if task_data.location_reminder_enabled is not None:
        task.location_reminder_enabled = task_data.location_reminder_enabled
    if task_data.location_latitude is not None:
        task.location_latitude = task_data.location_latitude
    if task_data.location_longitude is not None:
        task.location_longitude = task_data.location_longitude
    if task_data.location_address is not None:
        task.location_address = task_data.location_address
    if task_data.location_radius is not None:
        task.location_radius = task_data.location_radius
    
    # Handle special update recipients (Premium feature)
    if task_data.special_update_recipients is not None:
        # Only task creator can manage special recipients
        if task.created_by_user_id != user.id:
            raise HTTPException(status_code=403, detail="Only task creator can manage special recipients")
        
        # Check if workspace has Premium plan
        workspace = db.query(Workspace).filter(Workspace.id == member.workspace_id).first()
        plan = db.query(WorkspacePlan).filter(
            WorkspacePlan.workspace_id == member.workspace_id,
            WorkspacePlan.status == PlanStatusEnum.ACTIVE
        ).first()
        
        current_plan = plan.plan.value if plan else "Free"
        if current_plan != "Premium":
            raise HTTPException(
                status_code=403, 
                detail="Special Updates is a Premium feature. Upgrade to Premium to access this feature."
            )
        
        # Store special update recipients as JSON
        if task_data.special_update_recipients:
            recipients_data = [recipient.dict() for recipient in task_data.special_update_recipients]
            task.special_update_recipients = json.dumps(recipients_data)
        else:
            task.special_update_recipients = None
    
    task.updated_at = datetime.now(timezone.utc)
    
    # Update reminder schedule if reminder settings changed
    if (task_data.reminder_enabled is not None or 
        task_data.reminder_offset_days is not None or 
        task_data.reminder_offset_hours is not None or
        task_data.due_at is not None) and task.reminder_enabled and task.due_at:
        try:
            workspace = db.query(Workspace).filter(Workspace.id == member.workspace_id).first()
            if workspace:
                update_task_reminder_schedule(task, workspace)
        except Exception as e:
            print(f"Failed to update reminder schedule: {str(e)}")
    
    db.commit()
    db.refresh(task)
    
    # Reload task with assignees for proper response
    task_with_assignees = db.query(Task).options(
        joinedload(Task.assignees)
    ).filter(Task.id == task.id).first()
    
    return TaskResponse.from_orm(task_with_assignees)

# Members endpoint
@api_router.get("/workspaces/{workspace_slug}/members", response_model=List[MemberResponse])
async def get_workspace_members(
    workspace_slug: str,
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Get workspace members"""
    user = get_current_user_unified(request, credentials, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    member = get_workspace_member(workspace_slug, user, db)
    
    # Get active members
    members = db.query(Member).filter(
        Member.workspace_id == member.workspace_id
    ).all()
    
    # Get pending invitations
    invitations = db.query(WorkspaceInvitation).filter(
        WorkspaceInvitation.workspace_id == member.workspace_id,
        WorkspaceInvitation.status == StatusEnum.INVITED
    ).all()
    
    # Convert members to response format
    member_responses = []
    
    # Add active members
    for m in members:
        member_responses.append(MemberResponse(
            id=m.id,
            workspace_id=m.workspace_id,
            user_id=m.user_id,
            email=m.email,
            display_name=m.display_name,
            role=m.role.value,
            status="Active",
            whatsapp=getattr(m, 'whatsapp', None)
        ))
    
    # Add pending invitations as "members"
    for inv in invitations:
        member_responses.append(MemberResponse(
            id=inv.id,  # Use invitation ID
            workspace_id=inv.workspace_id,
            user_id="",  # No user yet
            email=inv.email,
            display_name=inv.email.split('@')[0],
            role=inv.role.value,
            status="Invited",
            whatsapp=""  # Will be set when they accept
        ))
    
    return member_responses

# Super Admin endpoints
@api_router.post("/admin/login")
async def admin_login(login_data: AdminLoginRequest, response: Response, db: Session = Depends(get_db)):
    """Super admin login"""
    if (login_data.email != os.environ.get('SUPER_ADMIN_EMAIL') or 
        login_data.password != os.environ.get('SUPER_ADMIN_PASSWORD')):
        raise HTTPException(status_code=401, detail="Invalid admin credentials")
    
    # Create admin session token
    admin_token = str(uuid.uuid4())
    
    # Use secure cookies for production HTTPS deployment
    # For local development, set to False. For production HTTPS, set to True
    is_secure = os.environ.get('ENVIRONMENT', 'development') == 'production'
    
    response.set_cookie(
        key="admin_token",
        value=admin_token,
        max_age=24 * 60 * 60,  # 24 hours
        httponly=True,
        secure=is_secure,  # False for local development, True for production HTTPS
        samesite="lax",
        path="/"
    )
    
    return {"message": "Admin login successful"}

@api_router.get("/admin/settings")
async def get_admin_settings(request: Request, db: Session = Depends(get_db)):
    """Get admin settings by category"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Not authenticated as admin")
    
    settings = db.query(AdminSetting).all()
    
    # Group by category - include all possible categories
    categorized_settings = {
        "email": {},
        "payment": {},
        "auth": {},
        "general": {},
        "analytics": {}  # Add analytics category
    }
    
    for setting in settings:
        category = setting.category or "general"
        # If category doesn't exist in our dictionary, create it
        if category not in categorized_settings:
            categorized_settings[category] = {}
        categorized_settings[category][setting.key] = setting.value
    
    print(f"✅ Loaded admin settings: {len(settings)} total settings across {len(categorized_settings)} categories")
    
    return categorized_settings

@api_router.get("/admin/dashboard")
async def get_admin_dashboard(request: Request, db: Session = Depends(get_db)):
    """Get admin dashboard overview data"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Not authenticated as admin")
    
    # Get basic statistics
    total_users = db.query(User).count()
    total_workspaces = db.query(Workspace).count()
    total_tasks = db.query(Task).count()
    active_users = db.query(User).filter(User.created_at >= datetime.now(timezone.utc) - timedelta(days=30)).count()
    
    return {
        "total_users": total_users,
        "total_workspaces": total_workspaces,
        "total_tasks": total_tasks,
        "active_users": active_users,
        "recent_activity": "Dashboard loaded successfully"
    }

@api_router.get("/admin/analytics")
async def get_admin_analytics(request: Request, db: Session = Depends(get_db)):
    """Get admin analytics data"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Not authenticated as admin")
    
    # Return basic analytics data
    return {
        "users_growth": [],
        "workspaces_growth": [],
        "tasks_completion": [],
        "revenue_data": []
    }

@api_router.get("/admin/overview")
async def get_admin_overview(request: Request, db: Session = Depends(get_db)):
    """Get admin overview data"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Not authenticated as admin")
    
    return {
        "status": "active",
        "system_health": "good",
        "last_updated": datetime.now(timezone.utc).isoformat()
    }

@api_router.get("/admin/stats")
async def get_admin_stats(request: Request, db: Session = Depends(get_db)):
    """Get admin statistics"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Not authenticated as admin")
    
    return {
        "daily_active_users": 0,
        "monthly_active_users": 0,
        "conversion_rate": 0,
        "churn_rate": 0
    }

@api_router.get("/admin/user-workspaces")
async def get_admin_user_workspaces(request: Request, db: Session = Depends(get_db)):
    """Get user workspaces for admin (without email parameter)"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Not authenticated as admin")
    
    # Return empty list or sample data
    return []

@api_router.get("/public/auth-config")
async def get_public_auth_config(db: Session = Depends(get_db)):
    """Get public authentication configuration for login page"""
    try:
        google_client_id = db.query(AdminSetting).filter(AdminSetting.key == "GOOGLE_CLIENT_ID").first()
        logo_url = db.query(AdminSetting).filter(AdminSetting.key == "TASKCHIME_LOGO_URL").first()
        
        return {
            "google_client_id": google_client_id.value if google_client_id else None,
            "logo_url": logo_url.value if logo_url else None,
            "mobile_login_enabled": True  # Always enable mobile login
        }
    except Exception as e:
        print(f"Error fetching public auth config: {e}")
        return {
            "google_client_id": None,
            "logo_url": None,
            "mobile_login_enabled": True
        }

@api_router.get("/public/analytics-config")
async def get_public_analytics_config(db: Session = Depends(get_db)):
    """Get public analytics configuration"""
    try:
        ga4_id = db.query(AdminSetting).filter(AdminSetting.key == "GOOGLE_ANALYTICS_ID").first()
        gtm_id = db.query(AdminSetting).filter(AdminSetting.key == "GOOGLE_TAG_MANAGER_ID").first()
        
        return {
            "ga4_measurement_id": ga4_id.value if ga4_id else None,
            "gtm_container_id": gtm_id.value if gtm_id else None
        }
    except Exception as e:
        print(f"Error fetching public analytics config: {e}")
        return {
            "ga4_measurement_id": None,
            "gtm_container_id": None
        }

# Mobile OTP storage (in production, use Redis or database)
mobile_otps = {}

@api_router.post("/auth/mobile/send-otp")
async def send_mobile_otp(request: MobileOTPRequest, db: Session = Depends(get_db)):
    """Send OTP to mobile number"""
    import random
    import re
    
    # Validate mobile number (basic validation)
    mobile = re.sub(r'\D', '', request.mobile)  # Remove non-digits
    
    # Special handling for test number
    if mobile == "19862019":
        pass  # Test number is valid
    elif len(mobile) < 10:
        raise HTTPException(status_code=400, detail="Invalid mobile number")
    
    # Remove test credentials logic and ensure real OTP integration
    # Special handling for test number
    if mobile == "19862019":
        otp = "198620"  # Fixed test OTP for development/testing
        print(f"📱 TEST CREDENTIALS: Using test OTP {otp} for mobile {mobile}")
    else:
        # Generate 6-digit OTP for real users
        otp = str(random.randint(100000, 999999))
        print(f"📱 Generated OTP for {mobile}: {otp}")
    
    # Store OTP (expires in 5 minutes)
    from datetime import datetime, timedelta
    mobile_otps[mobile] = {
        "otp": otp,
        "expires": datetime.now() + timedelta(minutes=5),
        "attempts": 0
    }
    
    # TODO: Send OTP via SMS service configured in admin settings
    # Check admin settings for SMS provider and send actual SMS
    await send_sms_otp(mobile, otp, db)
    
    return {
        "message": "OTP sent successfully",
        "mobile": mobile,
        "otp": otp if mobile.endswith("19862019") else None,  # Show OTP only for test number
        "expires_in": 300  # 5 minutes
    }

async def send_sms_otp(mobile: str, otp: str, db: Session):
    """Send OTP via SMS using configured provider from admin settings"""
    try:
        # Get SMS provider settings from admin settings
        settings = db.query(AdminSetting).filter(
            AdminSetting.key.in_([
                'TWILIO_ACCOUNT_SID', 'TWILIO_AUTH_TOKEN', 'TWILIO_PHONE_NUMBER',
                'MSG91_API_KEY', 'MSG91_SENDER_ID', 'MSG91_TEMPLATE_ID',
                'GALLABOX_API_KEY', 'GALLABOX_PHONE_NUMBER_ID', 'GALLABOX_TEMPLATE_NAME',
                'SMS_PROVIDER_PREFERENCE'  # TWILIO, MSG91, or GALLABOX
            ])
        ).all()
        
        settings_dict = {setting.key: setting.value for setting in settings}
        provider_preference = settings_dict.get('SMS_PROVIDER_PREFERENCE', 'TWILIO')
        
        # Send via preferred provider first, then fallback
        if provider_preference == 'GALLABOX' and all(k in settings_dict for k in ['GALLABOX_API_KEY', 'GALLABOX_PHONE_NUMBER_ID']):
            await send_gallabox_otp(mobile, otp, settings_dict)
            return
        elif provider_preference == 'TWILIO' and all(k in settings_dict for k in ['TWILIO_ACCOUNT_SID', 'TWILIO_AUTH_TOKEN', 'TWILIO_PHONE_NUMBER']):
            await send_twilio_sms(mobile, otp, settings_dict)
            return
        elif provider_preference == 'MSG91' and all(k in settings_dict for k in ['MSG91_API_KEY', 'MSG91_SENDER_ID']):
            await send_msg91_sms(mobile, otp, settings_dict)
            return
        
        # Fallback logic - try any available provider
        if all(k in settings_dict for k in ['GALLABOX_API_KEY', 'GALLABOX_PHONE_NUMBER_ID']):
            await send_gallabox_otp(mobile, otp, settings_dict)
            return
        elif all(k in settings_dict for k in ['TWILIO_ACCOUNT_SID', 'TWILIO_AUTH_TOKEN', 'TWILIO_PHONE_NUMBER']):
            await send_twilio_sms(mobile, otp, settings_dict)
            return
        elif all(k in settings_dict for k in ['MSG91_API_KEY', 'MSG91_SENDER_ID']):
            await send_msg91_sms(mobile, otp, settings_dict)
            return
            
        # If no SMS provider configured, just log
        print(f"📱 No SMS provider configured. OTP {otp} for {mobile} (configure Twilio, MSG91, or Gallabox in admin settings)")
        
    except Exception as e:
        print(f"❌ SMS sending failed: {e}")

async def send_gallabox_otp(mobile: str, otp: str, settings: dict):
    """Send OTP via Gallabox WhatsApp"""
    try:
        import requests
        
        api_key = settings['GALLABOX_API_KEY']
        phone_number_id = settings['GALLABOX_PHONE_NUMBER_ID']
        template_name = settings.get('GALLABOX_TEMPLATE_NAME', 'taskchime_otp')
        
        # Format mobile number for WhatsApp (ensure + prefix and country code)
        to_number = f"+{mobile}" if not mobile.startswith('+') else mobile
        
        url = f"https://server.gallabox.com/devapi/messages/whatsapp"
        
        headers = {
            'apiKey': api_key,
            'Content-Type': 'application/json'
        }
        
        # WhatsApp template message for OTP
        payload = {
            "channelId": phone_number_id,
            "recipient": to_number,
            "type": "template",
            "template": {
                "templateName": template_name,
                "bodyValues": [otp, "5"],  # OTP and validity in minutes
                "language": "en"
            }
        }
        
        response = requests.post(url, json=payload, headers=headers)
        
        if response.status_code == 200:
            print(f"✅ Gallabox WhatsApp OTP sent to {mobile}")
        else:
            print(f"❌ Gallabox WhatsApp OTP failed: {response.text}")
            
    except Exception as e:
        print(f"❌ Gallabox WhatsApp OTP error: {e}")

async def send_twilio_sms(mobile: str, otp: str, settings: dict):
    """Send SMS via Twilio"""
    try:
        import requests
        
        account_sid = settings['TWILIO_ACCOUNT_SID']
        auth_token = settings['TWILIO_AUTH_TOKEN'] 
        from_number = settings['TWILIO_PHONE_NUMBER']
        
        # Format mobile number for Twilio (ensure + prefix)
        to_number = f"+{mobile}" if not mobile.startswith('+') else mobile
        
        message = f"Your TaskChime login OTP is: {otp}. Valid for 5 minutes."
        
        url = f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"
        
        response = requests.post(
            url,
            auth=(account_sid, auth_token),
            data={
                'From': from_number,
                'To': to_number,
                'Body': message
            }
        )
        
        if response.status_code == 201:
            print(f"✅ Twilio SMS sent to {mobile}")
        else:
            print(f"❌ Twilio SMS failed: {response.text}")
            
    except Exception as e:
        print(f"❌ Twilio SMS error: {e}")

async def send_msg91_sms(mobile: str, otp: str, settings: dict):
    """Send SMS via MSG91"""
    try:
        import requests
        
        api_key = settings['MSG91_API_KEY']
        sender_id = settings['MSG91_SENDER_ID']
        template_id = settings.get('MSG91_TEMPLATE_ID', '')
        
        message = f"Your TaskChime login OTP is: {otp}. Valid for 5 minutes."
        
        url = "https://api.msg91.com/api/sendhttp.php"
        
        params = {
            'authkey': api_key,
            'mobiles': mobile,
            'message': message,
            'sender': sender_id,
            'route': '4',
            'country': '0'
        }
        
        if template_id:
            params['DLT_TE_ID'] = template_id
            
        response = requests.get(url, params=params)
        
        if response.status_code == 200:
            print(f"✅ MSG91 SMS sent to {mobile}")
        else:
            print(f"❌ MSG91 SMS failed: {response.text}")
            
    except Exception as e:
        print(f"❌ MSG91 SMS error: {e}")

# Email verification storage (in production, use Redis or database)
email_verifications = {}

@api_router.post("/auth/email/send-verification")
async def send_email_verification(request: EmailVerifyRequest, db: Session = Depends(get_db)):
    """Send email verification code"""
    import random
    import re
    
    # Validate email format
    email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    if not re.match(email_pattern, request.email):
        raise HTTPException(status_code=400, detail="Invalid email format")
    
    # Generate 6-digit verification code
    verification_code = str(random.randint(100000, 999999))
    
    # Store verification code (expires in 10 minutes)
    from datetime import datetime, timedelta
    email_verifications[request.email] = {
        "code": verification_code,
        "expires": datetime.now() + timedelta(minutes=10),
        "attempts": 0
    }
    
    # Send email via configured provider
    await send_verification_email(request.email, verification_code, db)
    
    return {
        "message": "Verification email sent successfully",
        "email": request.email,
        "expires_in": 600  # 10 minutes
    }

@api_router.post("/auth/email/verify-code")
async def verify_email_code(request: EmailVerifyCodeRequest, db: Session = Depends(get_db)):
    """Verify email verification code and update user email"""
    from datetime import datetime
    
    # Check if verification code exists and is valid
    if request.email not in email_verifications:
        raise HTTPException(status_code=400, detail="Verification code not found or expired")
    
    verification_data = email_verifications[request.email]
    
    # Check expiry
    if datetime.now() > verification_data["expires"]:
        del email_verifications[request.email]
        raise HTTPException(status_code=400, detail="Verification code expired")
    
    # Check attempts
    if verification_data["attempts"] >= 3:
        del email_verifications[request.email]
        raise HTTPException(status_code=400, detail="Too many failed attempts")
    
    # Verify code
    if request.verification_code != verification_data["code"]:
        email_verifications[request.email]["attempts"] += 1
        raise HTTPException(status_code=400, detail="Invalid verification code")
    
    # Code verified, clean up
    del email_verifications[request.email]
    
    return {
        "message": "Email verified successfully",
        "email": request.email,
        "verified": True
    }

async def send_verification_email(email: str, code: str, db: Session):
    """Send email verification code via SendGrid"""
    try:
        # Get email settings from admin settings
        sendgrid_key = db.query(AdminSetting).filter(AdminSetting.key == "SENDGRID_API_KEY").first()
        
        if sendgrid_key and sendgrid_key.value:
            import requests
            
            # Send via SendGrid
            url = "https://api.sendgrid.com/v3/mail/send"
            headers = {
                "Authorization": f"Bearer {sendgrid_key.value}",
                "Content-Type": "application/json"
            }
            
            data = {
                "personalizations": [{"to": [{"email": email}]}],
                "from": {"email": "noreply@taskchime.com", "name": "TaskChime"},
                "subject": "Verify your email address",
                "content": [{
                    "type": "text/html",
                    "value": f"""
                    <h2>Verify your email address</h2>
                    <p>Your email verification code is:</p>
                    <h1 style="font-size: 32px; color: #4F46E5; letter-spacing: 8px; font-family: monospace;">{code}</h1>
                    <p>This code will expire in 10 minutes.</p>
                    <p>If you didn't request this verification, please ignore this email.</p>
                    """
                }]
            }
            
            response = requests.post(url, headers=headers, json=data)
            
            if response.status_code == 202:
                print(f"✅ Verification email sent to {email}")
            else:
                print(f"❌ SendGrid email failed: {response.text}")
        else:
            # If no email provider configured, just log
            print(f"📧 Verification code {code} for {email} (configure SendGrid in admin settings)")
            
    except Exception as e:
        print(f"❌ Email sending failed: {e}")

@api_router.post("/auth/mobile/verify-otp")  
async def verify_mobile_otp(request: MobileOTPVerifyRequest, response: Response, db: Session = Depends(get_db)):
    """Verify OTP and create user session"""
    import re
    from datetime import datetime, timezone, timedelta
    
    mobile = re.sub(r'\D', '', request.mobile)
    
    # Check if OTP exists and is valid
    if mobile not in mobile_otps:
        raise HTTPException(status_code=400, detail="OTP not found or expired")
    
    otp_data = mobile_otps[mobile]
    
    # Check expiry
    if datetime.now() > otp_data["expires"]:
        del mobile_otps[mobile]
        raise HTTPException(status_code=400, detail="OTP expired")
    
    # Check attempts
    if otp_data["attempts"] >= 3:
        del mobile_otps[mobile]
        raise HTTPException(status_code=400, detail="Too many failed attempts")
    
    # Verify OTP
    if request.otp != otp_data["otp"]:
        mobile_otps[mobile]["attempts"] += 1
        raise HTTPException(status_code=400, detail="Invalid OTP")
    
    # OTP verified, clean up
    del mobile_otps[mobile]
    
    # Find or create user
    try:
        print(f"🔍 Looking for user with phone: {mobile}")
        user = db.query(User).filter(User.phone == mobile).first()
        print(f"🔍 User found: {user is not None}")
    except Exception as e:
        print(f"❌ Error querying user: {e}")
        raise HTTPException(status_code=500, detail=f"Database error: {e}")
    
    if not user:
        # Create new user with mobile number
        user = User(
            id=str(uuid.uuid4()),
            name=f"User {mobile[-4:]}",  # Use last 4 digits as name
            email=f"{mobile}@mobile.taskchime.com",  # Generate email from mobile
            phone=mobile,
            created_at=datetime.now(timezone.utc)
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        
        # Create initial workspace for new user
        workspace = Workspace(
            id=str(uuid.uuid4()),
            name=f"{user.name}'s Workspace",
            slug=f"workspace-{mobile[-4:]}-{str(uuid.uuid4())[:8]}",
            owner_user_id=user.id,
            created_at=datetime.now(timezone.utc)
        )
        db.add(workspace)
        
        # Add user as admin member of workspace
        member = Member(
            id=str(uuid.uuid4()),
            workspace_id=workspace.id,
            user_id=user.id,
            email=user.email,
            role=RoleEnum.ADMIN,
            status=StatusEnum.ACTIVE,
            created_at=datetime.now(timezone.utc)
        )
        db.add(member)
        
        # Create plan
        plan = WorkspacePlan(
            workspace_id=workspace.id,
            plan=PlanEnum.FREE,
            status=PlanStatusEnum.ACTIVE,
            started_at=datetime.now(timezone.utc),
            owner_user_id=user.id
        )
        db.add(plan)
        
        # Create usage tracking
        usage = UsageStat(
            workspace_id=workspace.id,
            created_task_count=1
        )
        db.add(usage)
        
        # Create welcome task
        welcome_task = Task(
            workspace_id=workspace.id,
            title="Welcome to TaskChime!",
            description="This is your first task. You can edit or delete it.",
            created_by_user_id=user.id,
            assignee_user_id=user.id,
            assignee_email=user.email,
            status=TaskStatusEnum.PENDING
        )
        db.add(welcome_task)
        
        db.commit()
        
        onboarding = True
    else:
        onboarding = False
    
    # Create session token
    session_token = str(uuid.uuid4())
    
    # Update user with session info
    user.session_token = session_token
    user.session_expires_at = datetime.now(timezone.utc) + timedelta(days=30)
    db.commit()
    
    response.set_cookie(
        key="session_token",
        value=session_token,
        httponly=False,  # Allow JavaScript access for frontend authentication
        max_age=86400 * 30,  # Match database session expiry (30 days)
        samesite="lax",
        secure=True  # Enable secure requirement for production HTTPS
    )
    
    return {
        "message": "Login successful",
        "user": UserResponse.from_orm(user),
        "onboarding": onboarding,
        "session_token": session_token
    }

@api_router.put("/admin/settings")
async def update_admin_setting(
    setting_data: AdminSettingUpdate,
    request: Request,
    db: Session = Depends(get_db)
):
    """Update admin setting"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Not authenticated as admin")
    
    # Use the category from the request data, with fallback to auto-detection
    category = setting_data.category
    if not category or category == "general":
        # Auto-detect category based on key prefix for backward compatibility
        # Check analytics patterns first (more specific) before general GOOGLE_ prefix
        if setting_data.key.startswith(("GOOGLE_ANALYTICS_", "FACEBOOK_PIXEL_", "GTM_")) or "ANALYTICS" in setting_data.key or "PIXEL" in setting_data.key or "CUSTOM_HEADER" in setting_data.key or "CUSTOM_FOOTER" in setting_data.key:
            category = "analytics"
        elif setting_data.key.startswith("SENDGRID_") or setting_data.key.startswith("SENDER_"):
            category = "email"
        elif setting_data.key.startswith(("RAZORPAY_", "ZOHO_", "PAYPAL_")):
            category = "payment"
        elif setting_data.key.startswith(("GOOGLE_", "OAUTH_")):
            category = "auth"
        else:
            category = "general"
    
    setting = db.query(AdminSetting).filter(AdminSetting.key == setting_data.key).first()
    if setting:
        setting.value = setting_data.value
        setting.category = category
        setting.updated_at = datetime.now(timezone.utc)
    else:
        setting = AdminSetting(
            key=setting_data.key,
            value=setting_data.value,
            category=category
        )
        db.add(setting)
    
    db.commit()
    
    # Update environment variable for immediate use
    if setting_data.key in ['SENDGRID_API_KEY', 'SENDER_EMAIL']:
        os.environ[setting_data.key] = setting_data.value
    
    print(f"✅ Updated admin setting: {setting_data.key} = {setting_data.value} (category: {category})")
    
    return {"message": f"Setting {setting_data.key} updated successfully", "category": category}

@api_router.get("/admin/user-workspaces/{user_email}")
async def get_user_workspaces(
    user_email: str,
    request: Request,
    db: Session = Depends(get_db)
):
    """Admin endpoint to get all workspaces for a specific user"""
    # Verify admin authentication
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Admin authentication required")
    
    try:
        # Find user by email
        user = db.query(User).filter(User.email == user_email).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Get all workspaces owned by this user
        owned_workspaces = db.query(Workspace).filter(Workspace.owner_user_id == user.id).all()
        
        # Get workspaces where user is a member
        memberships = db.query(Member).filter(Member.user_id == user.id).all()
        member_workspace_ids = [m.workspace_id for m in memberships]
        member_workspaces = db.query(Workspace).filter(Workspace.id.in_(member_workspace_ids)).all() if member_workspace_ids else []
        
        # Combine all workspaces (remove duplicates)
        all_workspaces = list({ws.id: ws for ws in owned_workspaces + member_workspaces}.values())
        
        # Get workspace details with current plans
        workspace_data = []
        for workspace in all_workspaces:
            # Get current plan
            plan = db.query(WorkspacePlan).filter(WorkspacePlan.workspace_id == workspace.id).first()
            current_plan = plan.plan if plan else "Free"
            
            # Get member count
            member_count = db.query(Member).filter(Member.workspace_id == workspace.id).count()
            
            # Check if user is owner
            is_owner = workspace.owner_user_id == user.id
            
            workspace_data.append({
                "slug": workspace.slug,
                "name": workspace.name,
                "current_plan": current_plan,
                "member_count": member_count,
                "is_owner": is_owner,
                "created_at": workspace.created_at.isoformat() if workspace.created_at else None
            })
        
        return {
            "user_email": user_email,
            "user_name": user.name,
            "workspaces": workspace_data
        }
        
    except Exception as e:
        print(f"Error getting user workspaces: {e}")
        raise HTTPException(status_code=500, detail="Failed to get user workspaces")

@api_router.post("/admin/upgrade-workspace/{workspace_slug}")
async def admin_upgrade_workspace(
    workspace_slug: str,
    request: Request,
    plan_data: dict = None,
    db: Session = Depends(get_db)
):
    """Admin endpoint to manually upgrade workspace to specified plan"""
    # Verify admin authentication
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Admin authentication required")
    
    # Handle email-based upgrade
    if "@" in workspace_slug:
        # Find user by email and upgrade their default workspace
        user = db.query(User).filter(User.email == workspace_slug).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Find user's workspaces
        workspaces = db.query(Workspace).filter(Workspace.owner_user_id == user.id).all()
        if not workspaces:
            raise HTTPException(status_code=404, detail="No workspaces found for user")
        
        workspace = workspaces[0]  # Upgrade first/primary workspace
        workspace_slug = workspace.slug
    else:
        # Find workspace by slug
        workspace = db.query(Workspace).filter(Workspace.slug == workspace_slug).first()
        if not workspace:
            raise HTTPException(status_code=404, detail="Workspace not found")
    
    # Get target plan from request or default to Pro
    target_plan = plan_data.get('plan', 'Pro') if plan_data else 'Pro'
    target_plan_enum = PlanEnum.PRO if target_plan == 'Pro' else PlanEnum.PREMIUM if target_plan == 'Premium' else PlanEnum.FREE
    
    # Find current plan
    current_plan = db.query(WorkspacePlan).filter(
        WorkspacePlan.workspace_id == workspace.id,
        WorkspacePlan.status == PlanStatusEnum.ACTIVE
    ).first()
    
    if current_plan:
        if current_plan.plan == target_plan_enum:
            return {"message": f"Workspace '{workspace.name}' is already on {target_plan} plan"}
        
        # Upgrade to target plan
        current_plan.plan = target_plan_enum
        current_plan.next_billing_date = datetime.now(timezone.utc) + timedelta(days=30)
    else:
        # Create new plan
        new_plan = WorkspacePlan(
            workspace_id=workspace.id,
            plan=target_plan_enum,
            status=PlanStatusEnum.ACTIVE,
            owner_user_id=workspace.owner_user_id,
            next_billing_date=datetime.now(timezone.utc) + timedelta(days=30)
        )
        db.add(new_plan)
    
    db.commit()
    
    return {"message": f"Workspace '{workspace.name}' upgraded to {target_plan} plan successfully"}

@api_router.post("/admin/downgrade-workspace/{workspace_slug}")
async def admin_downgrade_workspace(
    workspace_slug: str,
    request: Request,
    plan_data: dict = None,
    db: Session = Depends(get_db)
):
    """Admin endpoint to manually downgrade workspace to specified plan"""
    # Verify admin authentication
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Admin authentication required")
    
    # Handle email-based downgrade
    if "@" in workspace_slug:
        # Find user by email and downgrade their default workspace
        user = db.query(User).filter(User.email == workspace_slug).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Find user's workspaces
        workspaces = db.query(Workspace).filter(Workspace.owner_user_id == user.id).all()
        if not workspaces:
            raise HTTPException(status_code=404, detail="No workspaces found for user")
        
        workspace = workspaces[0]  # Downgrade first/primary workspace
        workspace_slug = workspace.slug
    else:
        # Find workspace by slug
        workspace = db.query(Workspace).filter(Workspace.slug == workspace_slug).first()
        if not workspace:
            raise HTTPException(status_code=404, detail="Workspace not found")
    
    # Get target plan from request or default to Free
    target_plan = plan_data.get('plan', 'Free') if plan_data else 'Free'
    target_plan_enum = PlanEnum.FREE if target_plan == 'Free' else PlanEnum.PRO if target_plan == 'Pro' else PlanEnum.PREMIUM
    
    # Check current plan
    current_plan = db.query(WorkspacePlan).filter(
        WorkspacePlan.workspace_id == workspace.id,
        WorkspacePlan.status == PlanStatusEnum.ACTIVE
    ).first()
    
    if current_plan:
        if current_plan.plan == target_plan_enum:
            return {"message": f"Workspace '{workspace.name}' is already on {target_plan} plan"}
        
        # Change to target plan
        current_plan.plan = target_plan_enum
        # Set billing date only for paid plans
        if target_plan_enum in [PlanEnum.PRO, PlanEnum.PREMIUM]:
            current_plan.next_billing_date = datetime.now(timezone.utc) + timedelta(days=30)
        else:
            current_plan.next_billing_date = None
    else:
        # Create new plan
        billing_date = datetime.now(timezone.utc) + timedelta(days=30) if target_plan_enum in [PlanEnum.PRO, PlanEnum.PREMIUM] else None
        new_plan = WorkspacePlan(
            workspace_id=workspace.id,
            plan=target_plan_enum,
            status=PlanStatusEnum.ACTIVE,
            owner_user_id=workspace.owner_user_id,
            next_billing_date=billing_date
        )
        db.add(new_plan)
    
    db.commit()
    
    return {"message": f"Workspace '{workspace.name}' changed to {target_plan} plan successfully"}

# Plan Configuration Management Endpoints (Admin Only)
@api_router.get("/plan-configurations", response_model=List[dict])
async def get_public_plan_configurations(db: Session = Depends(get_db)):
    """Get plan configurations for public use (pricing pages, paywalls)"""
    try:
        plans = db.query(PlanConfiguration).order_by(PlanConfiguration.monthly_price).all()
        
        return [{
            "id": plan.id,
            "plan_name": plan.plan_name,
            "display_name": plan.display_name,
            "monthly_price": plan.monthly_price,
            "max_members": plan.max_members,
            "max_workspaces": plan.max_workspaces,
            "max_tasks_per_workspace": plan.max_tasks_per_workspace,
            "analytics": plan.analytics,
            "zoho_plan_code": plan.zoho_plan_code
        } for plan in plans]
    except Exception as e:
        print(f"Error fetching plan configurations: {e}")
        # Return fallback values if database is not available
        return [
            {
                "id": "free",
                "plan_name": "FREE",
                "display_name": "Free",
                "monthly_price": 0,
                "max_members": 15,
                "max_workspaces": 99,
                "max_tasks_per_workspace": 3,
                "analytics": True,
                "zoho_plan_code": ""
            },
            {
                "id": "pro",
                "plan_name": "PRO",
                "display_name": "Pro",
                "monthly_price": 2000,
                "max_members": 20,
                "max_workspaces": -1,
                "max_tasks_per_workspace": -1,
                "analytics": True,
                "zoho_plan_code": "pro"
            },
            {
                "id": "premium",
                "plan_name": "PREMIUM",
                "display_name": "Premium",
                "monthly_price": 5000,
                "max_members": -1,
                "max_workspaces": -1,
                "max_tasks_per_workspace": -1,
                "analytics": True,
                "zoho_plan_code": "premium"
            }
        ]

@api_router.get("/admin/plan-configurations", response_model=List[PlanConfigurationResponse])
async def get_plan_configurations(request: Request, db: Session = Depends(get_db)):
    """Get all plan configurations (Admin only)"""
    # Verify admin authentication
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Admin authentication required")
    
    plans = db.query(PlanConfiguration).all()
    return plans

@api_router.post("/admin/plan-configurations", response_model=PlanConfigurationResponse)
async def create_plan_configuration(
    plan_data: PlanConfigurationCreate,
    request: Request,
    db: Session = Depends(get_db)
):
    """Create new plan configuration (Admin only)"""
    # Verify admin authentication
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Admin authentication required")
    
    # Check if plan already exists
    existing_plan = db.query(PlanConfiguration).filter(
        PlanConfiguration.plan_name == plan_data.plan_name
    ).first()
    
    if existing_plan:
        raise HTTPException(status_code=400, detail="Plan with this name already exists")
    
    # Create new plan
    new_plan = PlanConfiguration(**plan_data.dict())
    db.add(new_plan)
    db.commit()
    db.refresh(new_plan)
    
    return new_plan

@api_router.put("/admin/plan-configurations/{plan_id}", response_model=PlanConfigurationResponse)
async def update_plan_configuration(
    plan_id: str,
    plan_data: PlanConfigurationUpdate,
    request: Request,
    db: Session = Depends(get_db)
):
    """Update plan configuration (Admin only)"""
    # Verify admin authentication
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Admin authentication required")
    
    plan = db.query(PlanConfiguration).filter(PlanConfiguration.id == plan_id).first()
    
    if not plan:
        raise HTTPException(status_code=404, detail="Plan configuration not found")
    
    # Update fields
    update_data = plan_data.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(plan, field, value)
    
    plan.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(plan)
    
    return plan

@api_router.delete("/admin/plan-configurations/{plan_id}")
async def delete_plan_configuration(
    plan_id: str,
    request: Request,
    db: Session = Depends(get_db)
):
    """Delete plan configuration (Admin only)"""
    # Verify admin authentication
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Admin authentication required")
    
    plan = db.query(PlanConfiguration).filter(PlanConfiguration.id == plan_id).first()
    
    if not plan:
        raise HTTPException(status_code=404, detail="Plan configuration not found")
    
    db.delete(plan)
    db.commit()
    
    return {"message": "Plan configuration deleted successfully"}

@api_router.post("/admin/initialize-default-plans")
async def initialize_default_plans(request: Request, db: Session = Depends(get_db)):
    """Initialize default plan configurations if they don't exist"""
    # Verify admin authentication
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Admin authentication required")
    
    default_plans = [
        {
            "plan_name": "FREE",
            "display_name": "Free",
            "max_members": 5,
            "max_workspaces": 3,
            "max_tasks_per_workspace": 3,
            "analytics": False,
            "monthly_price": 0,
            "zoho_plan_code": "TASKCHIME_FREE",
            "zoho_billing_enabled": True,
            "features": {"basic_reminders": True, "email_notifications": True}
        },
        {
            "plan_name": "PRO",
            "display_name": "Pro",
            "max_members": 10,
            "max_workspaces": -1,
            "max_tasks_per_workspace": -1,
            "analytics": True,
            "monthly_price": 1000,
            "zoho_plan_code": "TASKCHIME_PRO",
            "zoho_billing_enabled": True,
            "features": {"basic_reminders": True, "email_notifications": True, "advanced_analytics": True, "team_management": True}
        },
        {
            "plan_name": "PREMIUM",
            "display_name": "Premium",
            "max_members": -1,
            "max_workspaces": -1,
            "max_tasks_per_workspace": -1,
            "analytics": True,
            "monthly_price": 6700,
            "zoho_plan_code": "TASKCHIME_PREMIUM",
            "zoho_billing_enabled": True,
            "features": {"basic_reminders": True, "email_notifications": True, "advanced_analytics": True, "team_management": True, "location_reminders": True, "priority_support": True}
        }
    ]
    
    created_plans = []
    for plan_data in default_plans:
        existing_plan = db.query(PlanConfiguration).filter(
            PlanConfiguration.plan_name == plan_data["plan_name"]
        ).first()
        
        if not existing_plan:
            new_plan = PlanConfiguration(**plan_data)
            db.add(new_plan)
            created_plans.append(plan_data["plan_name"])
    
    db.commit()
    
    return {"message": f"Initialized {len(created_plans)} default plans", "created_plans": created_plans}

# Referral System Endpoints
@api_router.post("/referrals/submit-emails")
async def submit_referral_emails(
    request: Request,
    email_data: dict,
    db: Session = Depends(get_db)
):
    """Submit referral emails for first-time setup with gamification and pro upgrade"""
    user = get_current_user_flexible(request, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    try:
        emails = email_data.get('emails', [])
        notifications = email_data.get('notifications', {})
        qualifies_for_pro = email_data.get('qualifies_for_pro', False)
        
        if not emails:
            raise HTTPException(status_code=400, detail="At least one email is required")
        
        # Create referrals for each email
        created_referrals = []
        for email in emails:
            if email and '@' in email:
                # Check if referral already exists
                existing_referral = db.query(Referral).filter(
                    Referral.referrer_user_id == user.id,
                    Referral.referee_email == email
                ).first()
                
                if not existing_referral:
                    # Generate unique referral code
                    referral_code = f"TC{secrets.token_hex(4).upper()}"
                    while db.query(Referral).filter(Referral.referral_code == referral_code).first():
                        referral_code = f"TC{secrets.token_hex(4).upper()}"
                    
                    # Generate referral link
                    referral_link = f"{os.environ.get('FRONTEND_URL', 'https://taskchime.com')}/signup?ref={referral_code}"
                    
                    referral = Referral(
                        id=str(uuid.uuid4()),
                        referrer_user_id=user.id,
                        referee_email=email,
                        referee_mobile="",  # Will be filled later if needed
                        referral_code=referral_code,
                        referral_link=referral_link,
                        status="pending",
                        created_at=datetime.now(timezone.utc)
                    )
                    db.add(referral)
                    created_referrals.append(referral)
        
        # Update user notification preferences
        preferences = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
        if not preferences:
            preferences = UserPreference(
                id=str(uuid.uuid4()),
                user_id=user.id,
                account_plan=PlanEnum.FREE,
                auto_upgrade_workspaces=False
            )
            db.add(preferences)
        
        # Store notification preferences as JSON
        import json
        if notifications:
            preferences.notification_preferences = json.dumps(notifications)
        
        # Handle Pro upgrade for 3 emails (gamification)
        plan_upgrade_message = ""
        if qualifies_for_pro and len(emails) >= 3:
            # Upgrade user to Pro for 2 months
            current_time = datetime.now(timezone.utc)
            pro_end_date = current_time + timedelta(days=60)  # 2 months
            
            # Update preferences to Pro with expiration
            preferences.account_plan = PlanEnum.PRO
            preferences.pro_expires_at = pro_end_date
            preferences.auto_downgrade_enabled = True  # Auto downgrade after expiration
            
            plan_upgrade_message = " You've been upgraded to Pro Plan for 2 months (includes WhatsApp reminders)!"
            
            # Log the upgrade for tracking
            print(f"✅ User {user.email} upgraded to Pro Plan until {pro_end_date}")
        else:
            # Just unlock free plan forever
            preferences.account_plan = PlanEnum.FREE
            
        db.commit()
        
        # Send referral invitation emails for each created referral
        for referral in created_referrals:
            try:
                # Get the first workspace for the user (needed for notification context)
                user_workspace = db.query(Workspace).filter(
                    Workspace.owner_user_id == user.id
                ).first()
                
                workspace_id = user_workspace.id if user_workspace else None
                
                # Send referral invitation email
                await send_notification(
                    db=db,
                    event_key="REFERRAL_INVITE_SENT",
                    workspace_id=workspace_id,
                    recipient=referral.referee_email,
                    payload={
                        "referrer_name": user.name,
                        "referrer_email": user.email,
                        "referee_email": referral.referee_email,
                        "referral_link": referral.referral_link,
                        "referral_code": referral.referral_code,
                        "reward_amount": str(referral.reward_amount)
                    },
                    user_id=user.id
                )
                print(f"✅ Sent referral invitation to {referral.referee_email}")
                
            except Exception as e:
                print(f"❌ Failed to send referral invitation to {referral.referee_email}: {str(e)}")
                # Continue processing other emails even if one fails
        
        # Prepare success message
        if qualifies_for_pro:
            success_message = f"Congratulations! Pro Plan unlocked for 2 months + Free Plan Forever!{plan_upgrade_message} Invitation emails sent to {len(created_referrals)} friends."
        else:
            success_message = f"Free Plan Forever unlocked! Invitation emails sent to {len(created_referrals)} friends. Add 3 emails next time to unlock Pro Plan!"
        
        return {
            "success": True,
            "message": success_message,
            "referrals_created": len(created_referrals),
            "emails_sent": len(created_referrals),
            "pro_upgraded": qualifies_for_pro,
            "notification_preferences": notifications
        }
        
    except Exception as e:
        db.rollback()
        print(f"Error submitting referral emails: {str(e)}")
        raise HTTPException(status_code=500, detail="Error processing referral emails")

# Auto-downgrade expired Pro plans
@api_router.post("/system/process-expired-plans")
async def process_expired_pro_plans(db: Session = Depends(get_db)):
    """Process expired Pro plans and downgrade users back to Free plan"""
    try:
        current_time = datetime.now(timezone.utc)
        
        # Find users with expired Pro plans
        expired_users = db.query(UserPreference).filter(
            UserPreference.account_plan == PlanEnum.PRO,
            UserPreference.auto_downgrade_enabled == True,
            UserPreference.pro_expires_at <= current_time
        ).all()
        
        downgraded_count = 0
        for user_pref in expired_users:
            try:
                # Downgrade to Free plan
                user_pref.account_plan = PlanEnum.FREE
                user_pref.auto_downgrade_enabled = False
                user_pref.pro_expires_at = None
                
                # Get user for notification
                user = db.query(User).filter(User.id == user_pref.user_id).first()
                if user:
                    print(f"✅ Downgraded user {user.email} from Pro to Free (expired)")
                    
                    # Optional: Send notification about downgrade
                    try:
                        # Get user's first workspace for notification context
                        user_workspace = db.query(Workspace).filter(
                            Workspace.owner_user_id == user.id
                        ).first()
                        
                        if user_workspace:
                            await send_notification(
                                db=db,
                                event_key="PLAN_DOWNGRADE_NOTIFICATION",
                                workspace_id=user_workspace.id,
                                recipient=user.email,
                                payload={
                                    "user_name": user.name,
                                    "previous_plan": "Pro",
                                    "current_plan": "Free",
                                    "reason": "2-month trial period expired"
                                },
                                user_id=user.id
                            )
                    except Exception as e:
                        print(f"Failed to send downgrade notification to {user.email}: {str(e)}")
                
                downgraded_count += 1
                
            except Exception as e:
                print(f"Error downgrading user {user_pref.user_id}: {str(e)}")
                continue
        
        db.commit()
        
        return {
            "success": True,
            "message": f"Processed {downgraded_count} expired Pro plans",
            "downgraded_users": downgraded_count
        }
        
    except Exception as e:
        db.rollback()
        print(f"Error processing expired Pro plans: {str(e)}")
        raise HTTPException(status_code=500, detail="Error processing expired plans")

@api_router.post("/referrals", response_model=ReferralResponse)
async def create_referral(
    referral_data: ReferralCreate,
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Create a new referral"""
    user = get_current_user_unified(request, credentials, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # Validate mobile number (10 digits for US, international format allowed)
    mobile = referral_data.referee_mobile.strip()
    if not mobile.startswith('+'):
        if len(mobile) == 10 and mobile.isdigit():
            mobile = f"+1{mobile}"  # Default US format
        else:
            raise HTTPException(status_code=400, detail="Mobile number must be 10 digits or international format")
    
    # Check if referral already exists for this email
    existing_referral = db.query(Referral).filter(
        Referral.referee_email == referral_data.referee_email
    ).first()
    
    if existing_referral:
        raise HTTPException(status_code=400, detail="Referral already exists for this email")
    
    # Generate unique referral code
    referral_code = f"TC{secrets.token_hex(4).upper()}"
    while db.query(Referral).filter(Referral.referral_code == referral_code).first():
        referral_code = f"TC{secrets.token_hex(4).upper()}"
    
    # Generate referral link
    referral_link = f"{os.environ.get('FRONTEND_URL', 'https://taskchime.com')}/signup?ref={referral_code}"
    
    # Create referral
    referral = Referral(
        referrer_user_id=user.id,
        referral_code=referral_code,
        referee_email=referral_data.referee_email,
        referee_mobile=mobile,
        referral_link=referral_link
    )
    
    db.add(referral)
    db.commit()
    db.refresh(referral)
    
    # Create reminder schedules for the referral
    try:
        ReminderSchedule.create_referral_reminders(
            db=db,
            referral_id=referral.id,
            recipient_email=referral_data.referee_email,
            referral_date=datetime.now(timezone.utc)
        )
        db.commit()
        print(f"✅ Created reminder schedules for referral {referral.id}")
    except Exception as e:
        print(f"❌ Failed to create reminder schedules: {str(e)}")
    
    # Send initial referral notification via the notification system
    try:
        await send_notification(
            db=db,
            event_key="REFERRAL_INVITE_SENT",
            workspace_id=None,  # Referrals are not workspace-specific
            recipient=referral_data.referee_email,
            payload={
                "referrer_name": user.name or user.email,
                "referral_link": referral_link,
                "referral_code": referral_code
            },
            user_id=user.id
        )
    except Exception as e:
        print(f"❌ Failed to send referral notification: {str(e)}")
    
    # Send referral notifications
    try:
        await send_referral_notifications(referral, user, db)
    except Exception as e:
        print(f"Failed to send referral notifications: {str(e)}")
    
    return ReferralResponse.from_orm(referral)

@api_router.get("/referrals", response_model=List[ReferralResponse])
async def get_user_referrals(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Get all referrals made by current user"""
    user = get_current_user_unified(request, credentials, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    referrals = db.query(Referral).filter(Referral.referrer_user_id == user.id).all()
    return [ReferralResponse.from_orm(ref) for ref in referrals]

@api_router.get("/referrals/stats")
async def get_referral_stats(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Get referral statistics for current user"""
    user = get_current_user_unified(request, credentials, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    stats = {
        "total_referrals": db.query(Referral).filter(Referral.referrer_user_id == user.id).count(),
        "pending": db.query(Referral).filter(Referral.referrer_user_id == user.id, Referral.status == "pending").count(),
        "signed_up": db.query(Referral).filter(Referral.referrer_user_id == user.id, Referral.status == "signed_up").count(),
        "subscribed": db.query(Referral).filter(Referral.referrer_user_id == user.id, Referral.status == "subscribed").count(),
        "total_rewards_due": db.query(func.sum(Referral.reward_amount)).filter(
            Referral.referrer_user_id == user.id,
            Referral.status == "reward_due"
        ).scalar() or 0,
        "total_rewards_paid": db.query(func.sum(Referral.reward_amount)).filter(
            Referral.referrer_user_id == user.id,
            Referral.reward_paid == True
        ).scalar() or 0
    }
    
    return stats

@api_router.delete("/referrals/{referral_id}")
async def delete_referral(
    referral_id: str,
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Delete a referral (only by the referrer)"""
    user = get_current_user_unified(request, credentials, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # Find the referral
    referral = db.query(Referral).filter(
        Referral.id == referral_id,
        Referral.referrer_user_id == user.id  # Only allow deletion by the referrer
    ).first()
    
    if not referral:
        raise HTTPException(status_code=404, detail="Referral not found or not authorized to delete")
    
    # Don't allow deletion of referrals that have already paid rewards
    if referral.reward_paid:
        raise HTTPException(status_code=400, detail="Cannot delete referrals with paid rewards")
    
    # Delete the referral
    db.delete(referral)
    db.commit()
    
    return {"message": "Referral deleted successfully"}

# Admin Referral Management
@api_router.get("/admin/referrals", response_model=List[ReferralResponse])
async def get_all_referrals(
    request: Request,
    status: Optional[str] = None,
    reward_paid: Optional[bool] = None,
    db: Session = Depends(get_db)
):
    """Get all referrals (admin only) with optional filters"""
    # Verify admin authentication
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Admin authentication required")
    
    query = db.query(Referral)
    
    if status:
        query = query.filter(Referral.status == status)
    if reward_paid is not None:
        query = query.filter(Referral.reward_paid == reward_paid)
    
    referrals = query.order_by(Referral.created_at.desc()).all()
    return [ReferralResponse.from_orm(ref) for ref in referrals]

@api_router.put("/admin/referrals/{referral_id}")
async def update_referral_admin(
    referral_id: str,
    update_data: ReferralAdminUpdate,
    request: Request,
    db: Session = Depends(get_db)
):
    """Update referral status (admin only)"""
    # Verify admin authentication
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Admin authentication required")
    
    referral = db.query(Referral).filter(Referral.id == referral_id).first()
    if not referral:
        raise HTTPException(status_code=404, detail="Referral not found")
    
    if update_data.status:
        referral.status = update_data.status
    if update_data.reward_paid is not None:
        referral.reward_paid = update_data.reward_paid
        if update_data.reward_paid:
            referral.reward_paid_date = datetime.now(timezone.utc)
    if update_data.admin_notes is not None:
        referral.admin_notes = update_data.admin_notes
    
    referral.updated_at = datetime.now(timezone.utc)
    db.commit()
    
    return {"message": "Referral updated successfully"}

@api_router.put("/admin/referrals/{referral_id}/status")
async def update_referral_status(
    referral_id: str,
    status_data: dict,
    request: Request,
    db: Session = Depends(get_db)
):
    """Update referral status (admin only)"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Admin authentication required")
    
    referral = db.query(Referral).filter(Referral.id == referral_id).first()
    if not referral:
        raise HTTPException(status_code=404, detail="Referral not found")
    
    new_status = status_data.get('status')
    if new_status not in ['pending', 'signed_up', 'subscribed', 'reward_due', 'reward_paid']:
        raise HTTPException(status_code=400, detail="Invalid status")
    
    referral.status = new_status
    referral.updated_at = datetime.now(timezone.utc)
    
    # If status is reward_due, set reward amount
    if new_status == 'reward_due':
        referral.reward_amount = 100.0
    
    db.commit()
    return {"message": "Referral status updated successfully"}

@api_router.put("/admin/referrals/{referral_id}/reward-paid")
async def mark_reward_as_paid(
    referral_id: str,
    payment_data: dict,
    request: Request,
    db: Session = Depends(get_db)
):
    """Mark referral reward as paid (admin only)"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Admin authentication required")
    
    referral = db.query(Referral).filter(Referral.id == referral_id).first()
    if not referral:
        raise HTTPException(status_code=404, detail="Referral not found")
    
    referral.reward_paid = payment_data.get('reward_paid', True)
    referral.updated_at = datetime.now(timezone.utc)
    
    # If marking as paid, also update status
    if referral.reward_paid:
        referral.status = 'reward_paid'
    
    db.commit()
    return {"message": "Referral reward payment status updated successfully"}

async def send_referral_notifications(referral: Referral, referrer: User, db: Session):
    """Send referral invitation via email and SMS"""
    try:
        # Email invitation
        subject = f"{referrer.name} invited you to join TaskChime!"
        html_content = f"""
        <h2>You're invited to join TaskChime!</h2>
        <p>{referrer.name} ({referrer.email}) has invited you to try TaskChime - the ultimate task management platform.</p>
        <p><strong>Join now and get started:</strong></p>
        <p><a href="{referral.referral_link}" style="background-color: #4F46E5; color: white; padding: 12px 24px; text-decoration: none; border-radius: 6px;">Join TaskChime</a></p>
        <p>Your referral code: <strong>{referral.referral_code}</strong></p>
        <p>Benefits of joining TaskChime:</p>
        <ul>
            <li>Free plan with unlimited workspaces</li>
            <li>Up to 3 tasks per workspace</li>
            <li>Email reminders and notifications</li>
            <li>Pro plan available for unlimited tasks</li>
        </ul>
        """
        
        send_templated_email(
            to_email=referral.referee_email,
            subject=subject,
            html_content=html_content,
            db=db
        )
        
        # SMS invitation (Pro plan feature)
        sms_message = f"Hi! {referrer.name} invited you to join TaskChime task management. Join now: {referral.referral_link} Code: {referral.referral_code}"
        send_sms_notification(referral.referee_mobile, sms_message, db)
        
        # WhatsApp invitation via Pabbly (Pro plan feature)
        pabbly_referral_setting = db.query(AdminSetting).filter(
            AdminSetting.key == "PABBLY_WEBHOOK_REFERRAL"
        ).first()
        
        if pabbly_referral_setting and pabbly_referral_setting.value:
            whatsapp_data = {
                "referrer_name": referrer.name,
                "referrer_email": referrer.email,
                "referee_email": referral.referee_email,
                "referee_mobile": referral.referee_mobile,
                "referral_link": referral.referral_link,
                "referral_code": referral.referral_code,
                "message": sms_message,
                "notification_type": "referral_invitation"
            }
            send_pabbly_notification(pabbly_referral_setting.value, whatsapp_data, db)
        
        # Galabox WhatsApp invitation (alternative to Pabbly)
        galabox_url_setting = db.query(AdminSetting).filter(
            AdminSetting.key == "GALABOX_API_URL"
        ).first()
        galabox_key_setting = db.query(AdminSetting).filter(
            AdminSetting.key == "GALABOX_API_KEY"
        ).first()
        
        if galabox_url_setting and galabox_key_setting and galabox_url_setting.value and galabox_key_setting.value:
            try:
                import requests
                galabox_data = {
                    "phone": referral.referee_mobile,
                    "message": sms_message,
                    "type": "referral_invitation"
                }
                headers = {
                    "Authorization": f"Bearer {galabox_key_setting.value}",
                    "Content-Type": "application/json"
                }
                response = requests.post(galabox_url_setting.value, json=galabox_data, headers=headers, timeout=30)
                if response.status_code == 200:
                    print(f"Galabox WhatsApp referral sent to {referral.referee_mobile}")
                else:
                    print(f"Galabox WhatsApp referral failed: {response.status_code}")
            except Exception as e:
                print(f"Failed to send Galabox WhatsApp referral: {str(e)}")
        
        print(f"Referral notifications (Email, SMS, WhatsApp) sent for {referral.referee_email}")
        
    except Exception as e:
        print(f"Failed to send referral notifications: {str(e)}")

# Payment endpoints
@api_router.post("/workspaces/{workspace_slug}/create-payment-order")
async def create_payment_order(
    workspace_slug: str,
    provider: PaymentProviderEnum,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create payment order for workspace upgrade"""
    member = get_workspace_member(workspace_slug, user, db)
    
    # Only admin can upgrade
    if member.role != RoleEnum.ADMIN:
        raise HTTPException(status_code=403, detail="Only workspace admin can upgrade")
    
    # Check if already pro
    current_plan = db.query(WorkspacePlan).filter(
        WorkspacePlan.workspace_id == member.workspace_id,
        WorkspacePlan.status == PlanStatusEnum.ACTIVE
    ).first()
    
    if current_plan and current_plan.plan == PlanEnum.PRO:
        raise HTTPException(status_code=400, detail="Workspace is already on Pro plan")
    
    # Create payment transaction record
    transaction = PaymentTransaction(
        workspace_id=member.workspace_id,
        user_id=user.id,
        provider=provider,
        amount=2000,  # $20.00 in cents
        currency="USD",
        status="pending"
    )
    db.add(transaction)
    db.commit()
    
    # Create payment order based on provider
    if provider == PaymentProviderEnum.RAZORPAY:
        # Get Razorpay credentials from admin settings
        razorpay_key = db.query(AdminSetting).filter(AdminSetting.key == "RAZORPAY_KEY_ID").first()
        razorpay_secret = db.query(AdminSetting).filter(AdminSetting.key == "RAZORPAY_KEY_SECRET").first()
        
        if not razorpay_key or not razorpay_secret:
            raise HTTPException(status_code=400, detail="Razorpay not configured. Contact admin.")
        
        try:
            client = razorpay.Client(auth=(razorpay_key.value, razorpay_secret.value))
            
            # Convert USD to INR (approximate rate: 1 USD = 83 INR)
            amount_inr = 20 * 83 * 100  # Amount in paise (smallest currency unit)
            
            order = client.order.create({
                "amount": amount_inr,
                "currency": "INR",
                "payment_capture": 1,
                "notes": {
                    "workspace_id": member.workspace_id,
                    "transaction_id": transaction.id,
                    "user_email": user.email
                }
            })
            
            # Update transaction with order ID
            transaction.external_transaction_id = order["id"]
            db.commit()
            
            return {
                "provider": "razorpay",
                "order_id": order["id"],
                "amount": amount_inr,
                "currency": "INR",
                "key": razorpay_key.value,
                "transaction_id": transaction.id
            }
            
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to create Razorpay order: {str(e)}")
    
    elif provider == PaymentProviderEnum.PAYPAL:
        # PayPal integration would go here
        raise HTTPException(status_code=501, detail="PayPal integration pending")
        
    elif provider == PaymentProviderEnum.ZOHO_BILLING:
        # Zoho Billing integration would go here  
        raise HTTPException(status_code=501, detail="Zoho Billing integration pending")
    
    else:
        raise HTTPException(status_code=400, detail="Unsupported payment provider")

@api_router.post("/payment/webhook/razorpay")
async def razorpay_webhook(request: Request, db: Session = Depends(get_db)):
    """Handle Razorpay webhook for payment confirmation"""
    try:
        payload = await request.body()
        signature = request.headers.get('X-Razorpay-Signature', '')
        
        # Get webhook secret from admin settings
        webhook_secret = db.query(AdminSetting).filter(AdminSetting.key == "RAZORPAY_WEBHOOK_SECRET").first()
        if not webhook_secret:
            raise HTTPException(status_code=400, detail="Webhook secret not configured")
        
        # Verify webhook signature
        expected_signature = hmac.new(
            webhook_secret.value.encode(),
            payload,
            hashlib.sha256
        ).hexdigest()
        
        if not hmac.compare_digest(signature, expected_signature):
            raise HTTPException(status_code=400, detail="Invalid webhook signature")
        
        # Parse webhook data
        webhook_data = json.loads(payload.decode())
        event = webhook_data.get('event')
        payment_data = webhook_data.get('payload', {}).get('payment', {})
        
        if event == 'payment.captured':
            # Find transaction by order ID
            order_id = payment_data.get('order_id')
            transaction = db.query(PaymentTransaction).filter(
                PaymentTransaction.external_transaction_id == order_id
            ).first()
            
            if transaction:
                # Update transaction status
                transaction.status = "completed"
                
                # Upgrade workspace to Pro
                current_plan = db.query(WorkspacePlan).filter(
                    WorkspacePlan.workspace_id == transaction.workspace_id,
                    WorkspacePlan.status == PlanStatusEnum.ACTIVE
                ).first()
                
                if current_plan:
                    current_plan.plan = PlanEnum.PRO
                    current_plan.payment_provider = PaymentProviderEnum.RAZORPAY
                    current_plan.subscription_id = payment_data.get('id')
                    current_plan.next_billing_date = datetime.now(timezone.utc) + timedelta(days=30)
                
                db.commit()
                
                return {"status": "success", "message": "Payment processed successfully"}
        
        return {"status": "ignored", "message": "Event not handled"}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Webhook processing failed: {str(e)}")

@api_router.post("/workspaces/{workspace_slug}/verify-payment")
async def verify_payment(
    workspace_slug: str,
    payment_data: dict,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Verify payment and upgrade workspace"""
    member = get_workspace_member(workspace_slug, user, db)
    
    try:
        # Get Razorpay credentials
        razorpay_key = db.query(AdminSetting).filter(AdminSetting.key == "RAZORPAY_KEY_ID").first()
        razorpay_secret = db.query(AdminSetting).filter(AdminSetting.key == "RAZORPAY_KEY_SECRET").first()
        
        if not razorpay_key or not razorpay_secret:
            raise HTTPException(status_code=400, detail="Payment verification failed")
        
        client = razorpay.Client(auth=(razorpay_key.value, razorpay_secret.value))
        
        # Verify payment signature
        params_dict = {
            'razorpay_order_id': payment_data.get('razorpay_order_id'),
            'razorpay_payment_id': payment_data.get('razorpay_payment_id'),
            'razorpay_signature': payment_data.get('razorpay_signature')
        }
        
        client.utility.verify_payment_signature(params_dict)
        
        # Find and update transaction
        transaction = db.query(PaymentTransaction).filter(
            PaymentTransaction.external_transaction_id == payment_data.get('razorpay_order_id')
        ).first()
        
        if transaction:
            transaction.status = "completed"
            
            # Upgrade workspace to Pro
            current_plan = db.query(WorkspacePlan).filter(
                WorkspacePlan.workspace_id == member.workspace_id,
                WorkspacePlan.status == PlanStatusEnum.ACTIVE
            ).first()
            
            if current_plan:
                current_plan.plan = PlanEnum.PRO
                current_plan.payment_provider = PaymentProviderEnum.RAZORPAY
                current_plan.subscription_id = payment_data.get('razorpay_payment_id')
                current_plan.next_billing_date = datetime.now(timezone.utc) + timedelta(days=30)
            
            db.commit()
            
            return {"status": "success", "message": "Workspace upgraded to Pro successfully"}
        else:
            raise HTTPException(status_code=404, detail="Transaction not found")
            
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Payment verification failed: {str(e)}")

@api_router.post("/workspaces/{workspace_slug}/create-subscription")
async def create_workspace_subscription(
    workspace_slug: str,
    subscription_data: SubscriptionCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create subscription for workspace upgrade"""
    member = get_workspace_member(workspace_slug, user, db)
    
    # Only admin can create subscriptions
    if member.role != RoleEnum.ADMIN:
        raise HTTPException(status_code=403, detail="Only workspace admin can create subscriptions")
    
    workspace = db.query(Workspace).filter(Workspace.id == member.workspace_id).first()
    
    # Check if workspace already has an active subscription
    existing_subscription = db.query(WorkspaceSubscription).filter(
        WorkspaceSubscription.workspace_id == workspace.id,
        WorkspaceSubscription.status.in_(["active", "trialing"])
    ).first()
    
    if existing_subscription:
        raise HTTPException(status_code=400, detail="Workspace already has an active subscription")
    
    try:
        # Create Razorpay subscription
        razorpay_subscription = create_razorpay_subscription(
            workspace.id, 
            user.email, 
            subscription_data.plan, 
            subscription_data.billing_cycle
        )
        
        # Get plan details
        plan_limits = get_plan_limits(subscription_data.plan, db)
        
        # Store subscription in database
        db_subscription = WorkspaceSubscription(
            workspace_id=workspace.id,
            razorpay_subscription_id=razorpay_subscription["id"],
            razorpay_plan_id=razorpay_subscription["plan_id"],
            plan=PlanEnum[subscription_data.plan.upper()],
            status=razorpay_subscription["status"],
            billing_cycle=subscription_data.billing_cycle,
            amount=plan_limits["monthly_price"],
            currency="USD",
            current_period_start=datetime.fromtimestamp(razorpay_subscription["current_start"], tz=timezone.utc),
            current_period_end=datetime.fromtimestamp(razorpay_subscription["current_end"], tz=timezone.utc),
            next_billing_date=datetime.fromtimestamp(razorpay_subscription["current_end"], tz=timezone.utc)
        )
        
        db.add(db_subscription)
        db.commit()
        db.refresh(db_subscription)
        
        return {
            "subscription_id": razorpay_subscription["id"],
            "status": razorpay_subscription["status"],
            "short_url": razorpay_subscription.get("short_url"),
            "hosted_page": razorpay_subscription.get("checkout_url", razorpay_subscription.get("short_url")),
            "plan": subscription_data.plan,
            "billing_cycle": subscription_data.billing_cycle,
            "amount": plan_limits["monthly_price"],
            "message": "Subscription created successfully. Please complete payment to activate."
        }
        
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to create subscription: {str(e)}")

@api_router.post("/webhooks/razorpay/subscription")
async def handle_razorpay_subscription_webhook(
    webhook_data: SubscriptionWebhookRequest,
    request: Request,
    db: Session = Depends(get_db)
):
    """Handle Razorpay subscription webhooks"""
    try:
        event = webhook_data.event
        payload = webhook_data.payload
        
        if event == "subscription.activated":
            subscription_id = payload["subscription"]["entity"]["id"]
            
            # Find workspace subscription
            db_subscription = db.query(WorkspaceSubscription).filter(
                WorkspaceSubscription.razorpay_subscription_id == subscription_id
            ).first()
            
            if db_subscription:
                # Update subscription status
                db_subscription.status = "active"
                
                # Update or create workspace plan
                workspace_plan = db.query(WorkspacePlan).filter(
                    WorkspacePlan.workspace_id == db_subscription.workspace_id,
                    WorkspacePlan.status == PlanStatusEnum.ACTIVE
                ).first()
                
                if workspace_plan:
                    workspace_plan.plan = db_subscription.plan
                else:
                    workspace_plan = WorkspacePlan(
                        workspace_id=db_subscription.workspace_id,
                        plan=db_subscription.plan,
                        status=PlanStatusEnum.ACTIVE,
                        owner_user_id=db.query(Workspace).filter(Workspace.id == db_subscription.workspace_id).first().owner_user_id,
                        monthly_price=db_subscription.amount
                    )
                    db.add(workspace_plan)
                
                db.commit()
                
        elif event == "subscription.cancelled":
            subscription_id = payload["subscription"]["entity"]["id"]
            
            db_subscription = db.query(WorkspaceSubscription).filter(
                WorkspaceSubscription.razorpay_subscription_id == subscription_id
            ).first()
            
            if db_subscription:
                db_subscription.status = "cancelled"
                db_subscription.cancelled_at = datetime.now(timezone.utc)
                
                # Downgrade workspace to Free
                workspace_plan = db.query(WorkspacePlan).filter(
                    WorkspacePlan.workspace_id == db_subscription.workspace_id,
                    WorkspacePlan.status == PlanStatusEnum.ACTIVE
                ).first()
                
                if workspace_plan:
                    workspace_plan.plan = PlanEnum.FREE
                    workspace_plan.monthly_price = 0
                
                db.commit()
        
        elif event == "subscription.charged":
            # Handle successful payment
            subscription_id = payload["subscription"]["entity"]["id"]
            
            db_subscription = db.query(WorkspaceSubscription).filter(
                WorkspaceSubscription.razorpay_subscription_id == subscription_id
            ).first()
            
            if db_subscription:
                # Update next billing date
                subscription_entity = payload["subscription"]["entity"]
                db_subscription.current_period_start = datetime.fromtimestamp(subscription_entity["current_start"], tz=timezone.utc)
                db_subscription.current_period_end = datetime.fromtimestamp(subscription_entity["current_end"], tz=timezone.utc)
                db_subscription.next_billing_date = datetime.fromtimestamp(subscription_entity["current_end"], tz=timezone.utc)
                
                db.commit()
        
        return {"status": "success", "message": "Webhook processed successfully"}
        
    except Exception as e:
        print(f"Webhook processing error: {e}")
        raise HTTPException(status_code=500, detail="Webhook processing failed")

@api_router.get("/workspaces/{workspace_slug}/subscription")
async def get_workspace_subscription(
    workspace_slug: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get workspace subscription details"""
    member = get_workspace_member(workspace_slug, user, db)
    
    subscription = db.query(WorkspaceSubscription).filter(
        WorkspaceSubscription.workspace_id == member.workspace_id,
        WorkspaceSubscription.status.in_(["active", "trialing", "past_due"])
    ).first()
    
    if not subscription:
        return {"has_subscription": False, "plan": "Free"}
    
    return {
        "has_subscription": True,
        "subscription_id": subscription.razorpay_subscription_id,
        "plan": subscription.plan.value,
        "status": subscription.status,
        "billing_cycle": subscription.billing_cycle,
        "amount": subscription.amount,
        "currency": subscription.currency,
        "current_period_start": subscription.current_period_start.isoformat(),
        "current_period_end": subscription.current_period_end.isoformat(),
        "next_billing_date": subscription.next_billing_date.isoformat() if subscription.next_billing_date else None,
        "cancelled_at": subscription.cancelled_at.isoformat() if subscription.cancelled_at else None
    }

@api_router.post("/workspaces/{workspace_slug}/cancel-subscription")
async def cancel_workspace_subscription(
    workspace_slug: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Cancel workspace subscription"""
    member = get_workspace_member(workspace_slug, user, db)
    
    # Only admin can cancel subscriptions
    if member.role != RoleEnum.ADMIN:
        raise HTTPException(status_code=403, detail="Only workspace admin can cancel subscriptions")
    
    subscription = db.query(WorkspaceSubscription).filter(
        WorkspaceSubscription.workspace_id == member.workspace_id,
        WorkspaceSubscription.status.in_(["active", "trialing"])
    ).first()
    
    if not subscription:
        raise HTTPException(status_code=404, detail="No active subscription found")
    
    try:
        # Cancel Razorpay subscription
        client = get_razorpay_client()
        client.subscription.cancel(subscription.razorpay_subscription_id, {"cancel_at_cycle_end": 1})
        
        # Update database
        subscription.status = "cancelled"
        subscription.cancelled_at = datetime.now(timezone.utc)
        
        db.commit()
        
        return {"message": "Subscription cancelled successfully. Access will continue until current period ends."}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to cancel subscription: {str(e)}")

@api_router.post("/workspaces/{workspace_slug}/create-payment-order")
async def create_payment_order(
    workspace_slug: str,
    payment_data: PaymentOrderRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create payment order for workspace upgrade (DEPRECATED - Use create-subscription instead)"""
    # This endpoint is now deprecated in favor of subscriptions
    # Redirect to subscription creation for new payments
    raise HTTPException(
        status_code=410, 
        detail="One-time payments are deprecated. Please use subscription-based billing via /create-subscription endpoint."
    )

# Workspace invitation endpoints
class InviteMemberRequest(BaseModel):
    email: str
    role: str = "Member"
    whatsapp: str = ""

@api_router.post("/workspaces/{workspace_slug}/invite")
async def invite_member(
    workspace_slug: str,
    invitation_data: InviteMemberRequest,
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Invite member to workspace"""
    user = get_current_user_unified(request, credentials, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    member = get_workspace_member(workspace_slug, user, db)
    
    # Extract data from request
    email = invitation_data.email
    role = invitation_data.role
    whatsapp = invitation_data.whatsapp
    
    # Only admin and managers can invite
    if member.role not in [RoleEnum.ADMIN, RoleEnum.MANAGER]:
        raise HTTPException(status_code=403, detail="Only admins and managers can invite members")
    
    # Check if user is already a member
    existing_member = db.query(Member).filter(
        Member.workspace_id == member.workspace_id,
        Member.email == email
    ).first()
    
    if existing_member:
        raise HTTPException(status_code=400, detail="User is already a member of this workspace")
    
    # Check member limit before creating invitation
    can_add_member, limit_message = check_member_limit(member.workspace_id, db)
    if not can_add_member:
        raise HTTPException(status_code=400, detail=limit_message)
    
    # Check for existing invitation
    existing_invitation = db.query(WorkspaceInvitation).filter(
        WorkspaceInvitation.workspace_id == member.workspace_id,
        WorkspaceInvitation.email == email,
        WorkspaceInvitation.status == StatusEnum.INVITED,
        WorkspaceInvitation.expires_at > datetime.now(timezone.utc)
    ).first()
    
    if existing_invitation:
        raise HTTPException(status_code=400, detail="User already has a pending invitation")
    
    # Create invitation
    invitation_token = secrets.token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)
    
    # Convert role string to enum
    role_enum = RoleEnum.MEMBER
    if role == "Admin":
        role_enum = RoleEnum.ADMIN
    elif role == "Manager":
        role_enum = RoleEnum.MANAGER
    
    invitation = WorkspaceInvitation(
        workspace_id=member.workspace_id,
        email=email,
        invited_by_user_id=user.id,
        role=role_enum,
        invitation_token=invitation_token,
        expires_at=expires_at,
        status=StatusEnum.INVITED  # Set initial status
    )
    db.add(invitation)
    
    # Note: We don't create a Member record yet because user_id is required
    # The member will be created when they accept the invitation
    db.commit()
    db.refresh(invitation)
    
    # Get workspace and invitation URL for notifications
    workspace = db.query(Workspace).filter(Workspace.id == member.workspace_id).first()
    invitation_url = f"{os.environ.get('FRONTEND_URL', 'https://taskchime.com')}/accept-invitation?token={invitation_token}"
    
    # Create reminder schedules for the invitation
    try:
        ReminderSchedule.create_invitation_reminders(
            db=db,
            invitation_id=invitation.id,
            recipient_email=invitation_data.email,
            invitation_date=datetime.now(timezone.utc)
        )
        db.commit()
        print(f"✅ Created reminder schedules for invitation {invitation.id}")
    except Exception as e:
        print(f"❌ Failed to create reminder schedules: {str(e)}")
    
    # Send initial invitation notification via the notification system
    try:
        await send_notification(
            db=db,
            event_key="MEMBER_INVITED",
            workspace_id=member.workspace_id,
            recipient=invitation_data.email,
            payload={
                "workspace_name": workspace.name,
                "inviter_email": user.email,
                "invitation_link": invitation_url,
                "role": invitation_data.role
            },
            user_id=user.id
        )
    except Exception as e:
        print(f"❌ Failed to send invitation notification: {str(e)}")
    
    # Send invitation email - handle failures gracefully
    email_sent = False
    try:
        send_templated_email(
            template_type="workspace_invitation",
            to_email=email,
            variables={
                "workspace_name": workspace.name,
                "invited_by": user.name,
                "role": role,  # Use the string directly, not .value
                "invitation_url": invitation_url,
                "expires_at": expires_at.strftime("%B %d, %Y")
            },
            db=db
        )
        email_sent = True
    except Exception as e:
        print(f"Failed to send invitation email: {str(e)}")
        # Update invitation status to indicate email wasn't sent
        invitation.status = StatusEnum.INVITED  # Keep as invited but note email issue
        db.commit()
    
    return {
        "message": "Invitation created successfully" + (" and email sent" if email_sent else " but email failed to send"),
        "invitation_id": invitation.id,
        "expires_at": expires_at,
        "email_sent": email_sent
    }

@api_router.get("/workspaces/{workspace_slug}/invitations")
async def get_workspace_invitations(
    workspace_slug: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get workspace invitations"""
    member = get_workspace_member(workspace_slug, user, db)
    
    # Only admin and managers can view invitations
    if member.role not in [RoleEnum.ADMIN, RoleEnum.MANAGER]:
        raise HTTPException(status_code=403, detail="Only admins and managers can view invitations")
    
    invitations = db.query(WorkspaceInvitation).filter(
        WorkspaceInvitation.workspace_id == member.workspace_id
    ).order_by(WorkspaceInvitation.created_at.desc()).all()
    
    return [
        {
            "id": inv.id,
            "email": inv.email,
            "role": inv.role.value,
            "status": inv.status.value,
            "invited_by": inv.invited_by.name,
            "expires_at": inv.expires_at,
            "created_at": inv.created_at
        }
        for inv in invitations
    ]

@api_router.get("/accept-invitation")
async def accept_invitation(
    token: str,
    db: Session = Depends(get_db)
):
    """Accept workspace invitation"""
    invitation = db.query(WorkspaceInvitation).filter(
        WorkspaceInvitation.invitation_token == token,
        WorkspaceInvitation.status == StatusEnum.INVITED,
        WorkspaceInvitation.expires_at > datetime.now(timezone.utc)
    ).first()
    
    if not invitation:
        raise HTTPException(status_code=404, detail="Invalid or expired invitation")
    
    # This endpoint returns invitation details - actual acceptance happens after Google SSO
    workspace = db.query(Workspace).filter(Workspace.id == invitation.workspace_id).first()
    
    return {
        "workspace_name": workspace.name,
        "role": invitation.role.value,
        "invited_by": invitation.invited_by.name,
        "auth_url": f"https://auth.emergentagent.com/?redirect={os.environ.get('FRONTEND_URL', 'https://taskchime.com')}/complete-invitation?token={token}"
    }

@api_router.post("/complete-invitation")
async def complete_invitation(
    token: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Complete workspace invitation after authentication"""
    invitation = db.query(WorkspaceInvitation).filter(
        WorkspaceInvitation.invitation_token == token,
        WorkspaceInvitation.status == StatusEnum.INVITED,
        WorkspaceInvitation.expires_at > datetime.now(timezone.utc)
    ).first()
    
    if not invitation:
        raise HTTPException(status_code=404, detail="Invalid or expired invitation")
    
    if invitation.email != user.email:
        raise HTTPException(status_code=403, detail="Invitation email does not match authenticated user")
    
    # Check if user is already a member
    existing_member = db.query(Member).filter(
        Member.workspace_id == invitation.workspace_id,
        Member.user_id == user.id
    ).first()
    
    if existing_member:
        raise HTTPException(status_code=400, detail="User is already a member of this workspace")
    
    # Create member
    member = Member(
        workspace_id=invitation.workspace_id,
        user_id=user.id,
        email=user.email,
        display_name=user.name,
        role=invitation.role,
        status=StatusEnum.ACTIVE
    )
    db.add(member)
    
    # Increment workspace member counter
    workspace = db.query(Workspace).filter(Workspace.id == invitation.workspace_id).first()
    if workspace:
        workspace.total_members_ever_added = (workspace.total_members_ever_added or 1) + 1
    
    # Update invitation status
    invitation.status = StatusEnum.ACTIVE
    invitation.accepted_at = datetime.now(timezone.utc)
    
    db.commit()
    
    workspace = db.query(Workspace).filter(Workspace.id == invitation.workspace_id).first()
    
    return {
        "message": "Successfully joined workspace",
        "workspace": {
            "id": workspace.id,
            "name": workspace.name,
            "slug": workspace.slug
        },
        "role": invitation.role.value
    }

# User invitation management endpoints
@api_router.get("/invitations")
async def get_user_invitations(
    user: User = Depends(get_current_user_flexible),
    db: Session = Depends(get_db)
):
    """Get current user's pending workspace invitations"""
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    invitations = db.query(WorkspaceInvitation).filter(
        WorkspaceInvitation.email == user.email,
        WorkspaceInvitation.status == StatusEnum.INVITED,
        WorkspaceInvitation.expires_at > datetime.now(timezone.utc)
    ).order_by(WorkspaceInvitation.created_at.desc()).all()
    
    result = []
    for invitation in invitations:
        workspace = db.query(Workspace).filter(Workspace.id == invitation.workspace_id).first()
        invited_by = db.query(User).filter(User.id == invitation.invited_by_user_id).first()
        
        result.append({
            "id": invitation.id,
            "workspace_name": workspace.name if workspace else "Unknown Workspace",
            "workspace_slug": workspace.slug if workspace else None,
            "invited_by_name": invited_by.name if invited_by else "Unknown User",
            "invited_by_email": invited_by.email if invited_by else "",
            "role": invitation.role.value,
            "created_at": invitation.created_at,
            "expires_at": invitation.expires_at
        })
    
    return result

@api_router.get("/invitations/count")
async def get_user_invitations_count(
    user: User = Depends(get_current_user_flexible),
    db: Session = Depends(get_db)
):
    """Get count of current user's pending workspace invitations"""
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    count = db.query(WorkspaceInvitation).filter(
        WorkspaceInvitation.email == user.email,
        WorkspaceInvitation.status == StatusEnum.INVITED,
        WorkspaceInvitation.expires_at > datetime.now(timezone.utc)
    ).count()
    
    return {"count": count}

@api_router.post("/invitations/{invitation_id}/accept")
async def accept_user_invitation(
    invitation_id: str,
    user: User = Depends(get_current_user_flexible),
    db: Session = Depends(get_db)
):
    """Accept a workspace invitation"""
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    invitation = db.query(WorkspaceInvitation).filter(
        WorkspaceInvitation.id == invitation_id,
        WorkspaceInvitation.email == user.email,
        WorkspaceInvitation.status == StatusEnum.INVITED,
        WorkspaceInvitation.expires_at > datetime.now(timezone.utc)
    ).first()
    
    if not invitation:
        raise HTTPException(status_code=404, detail="Invitation not found or expired")
    
    # Check if user is already a member
    existing_member = db.query(Member).filter(
        Member.workspace_id == invitation.workspace_id,
        Member.user_id == user.id
    ).first()
    
    if existing_member:
        raise HTTPException(status_code=400, detail="You are already a member of this workspace")
    
    # Create member
    member = Member(
        workspace_id=invitation.workspace_id,
        user_id=user.id,
        email=user.email,
        display_name=user.name,
        role=invitation.role,
        status=StatusEnum.ACTIVE
    )
    db.add(member)
    
    # Increment workspace member counter
    workspace = db.query(Workspace).filter(Workspace.id == invitation.workspace_id).first()
    if workspace:
        workspace.total_members_ever_added = (workspace.total_members_ever_added or 1) + 1
    
    # Update invitation status
    invitation.status = StatusEnum.ACTIVE
    invitation.accepted_at = datetime.now(timezone.utc)
    
    db.commit()
    
    return {
        "message": "Successfully joined workspace",
        "workspace": {
            "id": workspace.id,
            "name": workspace.name,
            "slug": workspace.slug
        },
        "role": invitation.role.value
    }

@api_router.post("/invitations/{invitation_id}/decline")
async def decline_user_invitation(
    invitation_id: str,
    user: User = Depends(get_current_user_flexible),
    db: Session = Depends(get_db)
):
    """Decline a workspace invitation"""
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    invitation = db.query(WorkspaceInvitation).filter(
        WorkspaceInvitation.id == invitation_id,
        WorkspaceInvitation.email == user.email,
        WorkspaceInvitation.status == StatusEnum.INVITED,
        WorkspaceInvitation.expires_at > datetime.now(timezone.utc)
    ).first()
    
    if not invitation:
        raise HTTPException(status_code=404, detail="Invitation not found or expired")
    
    # Update invitation status to declined
    invitation.status = StatusEnum.REJECTED
    db.commit()
    
    workspace = db.query(Workspace).filter(Workspace.id == invitation.workspace_id).first()
    
    return {
        "message": "Invitation declined",
        "workspace_name": workspace.name if workspace else "Unknown Workspace"
    }

@api_router.get("/workspaces/stats")
async def get_workspaces_stats(
    user: User = Depends(get_current_user_flexible),
    db: Session = Depends(get_db)
):
    """Get statistics for all user workspaces (task counts, member counts)"""
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # Get all workspaces for user
    user_workspaces = db.query(Workspace).join(
        Member, Workspace.id == Member.workspace_id
    ).filter(
        Member.user_id == user.id
    ).all()
    
    stats = {}
    for workspace in user_workspaces:
        # Count active tasks in workspace
        task_count = db.query(Task).filter(
            Task.workspace_id == workspace.id
        ).count()
        
        # Count active members in workspace
        member_count = db.query(Member).filter(
            Member.workspace_id == workspace.id,
            Member.status == StatusEnum.ACTIVE
        ).count()
        
        stats[workspace.id] = {
            "task_count": task_count,
            "member_count": member_count,
            "created_at": workspace.created_at
        }
    
    return stats

@api_router.post("/admin/upload-logo")
async def upload_admin_logo(
    request: Request,
    logo: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """Upload admin logo (PNG only, max 2MB)"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Not authenticated as admin")
    
    # Validate file type
    if not logo.content_type or not logo.content_type.startswith('image/png'):
        raise HTTPException(status_code=400, detail="Only PNG files are allowed")
    
    # Read file content to check size
    file_content = await logo.read()
    file_size = len(file_content)
    
    # Validate file size (max 2MB)
    if file_size > 2 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File size must be less than 2MB")
    
    try:
        import os
        import uuid
        from pathlib import Path
        
        # Create uploads directory if it doesn't exist
        upload_dir = Path(__file__).parent / "uploads" / "logos"
        upload_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate unique filename
        file_extension = ".png"
        unique_filename = f"{uuid.uuid4()}{file_extension}"
        file_path = upload_dir / unique_filename
        
        # Save file
        with open(file_path, "wb") as f:
            f.write(file_content)
        
        # Return the URL (assuming we serve static files from /uploads/)
        logo_url = f"/api/uploads/logos/{unique_filename}"
        
        return {"logo_url": logo_url, "message": "Logo uploaded successfully"}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save logo: {str(e)}")

@api_router.post("/referrals/bulk-create")
async def bulk_create_referrals(
    request: dict,
    user: User = Depends(get_current_user_flexible),
    db: Session = Depends(get_db)
):
    """Create multiple referrals for new user onboarding"""
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    emails = request.get('emails', [])
    if not emails or len(emails) != 3:
        raise HTTPException(status_code=400, detail="Exactly 3 email addresses are required")
    
    # Validate all emails
    for email in emails:
        if not email or '@' not in email:
            raise HTTPException(status_code=400, detail=f"Invalid email address: {email}")
    
    # Check for duplicates
    if len(set(emails)) != len(emails):
        raise HTTPException(status_code=400, detail="Duplicate email addresses are not allowed")
    
    try:
        created_referrals = []
        
        for email in emails:
            # Check if referral already exists
            existing_referral = db.query(Referral).filter(
                Referral.referrer_user_id == user.id,
                Referral.referee_email == email.strip().lower()
            ).first()
            
            if existing_referral:
                continue  # Skip if already exists
            
            # Create new referral
            referral = Referral(
                referrer_user_id=user.id,
                referee_email=email.strip().lower(),
                referee_mobile="",  # Will be filled later
                referral_link="",  # Will be filled later
                status="pending",
                referral_code=str(uuid.uuid4())[:8].upper(),
                created_at=datetime.now(timezone.utc)
            )
            db.add(referral)
            created_referrals.append(referral)
        
        db.commit()
        
        # Send referral emails
        for referral in created_referrals:
            try:
                # Get SendGrid API key
                sendgrid_key = db.query(AdminSetting).filter(AdminSetting.key == "SENDGRID_API_KEY").first()
                
                if sendgrid_key and sendgrid_key.value:
                    # Create referral invitation email
                    subject = f"{user.name} invites you to try TaskChime - Free Task Management Tool"
                    
                    referral_link = f"{os.environ.get('FRONTEND_URL', 'https://taskchime.com')}/?ref={referral.referral_code}"
                    
                    html_content = f"""
                    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
                        <h2 style="color: #4F46E5;">You're invited to try TaskChime!</h2>
                        
                        <p>Hi there!</p>
                        
                        <p><strong>{user.name}</strong> thinks you'd love TaskChime - a powerful task management and productivity tool that helps teams stay organized and get more done.</p>
                        
                        <div style="background: #F3F4F6; padding: 20px; border-radius: 8px; margin: 20px 0;">
                            <h3 style="color: #1F2937; margin-top: 0;">Why TaskChime?</h3>
                            <ul style="color: #4B5563;">
                                <li>✅ Multi-tenant workspaces for teams</li>
                                <li>✅ Smart task reminders via email & SMS</li>
                                <li>✅ Analytics and productivity insights</li>
                                <li>✅ Role-based access control</li>
                                <li>✅ Free plan available</li>
                            </ul>
                        </div>
                        
                        <div style="text-align: center; margin: 30px 0;">
                            <a href="{referral_link}" 
                               style="background: #4F46E5; color: white; padding: 15px 30px; text-decoration: none; border-radius: 8px; font-weight: bold; display: inline-block;">
                                Try TaskChime Free Now
                            </a>
                        </div>
                        
                        <p style="color: #6B7280; font-size: 14px;">
                            This invitation was sent by {user.name} ({user.email}). 
                            If you don't know this person, you can safely ignore this email.
                        </p>
                        
                        <p style="color: #6B7280; font-size: 14px;">
                            TaskChime - Simplifying productivity, one task at a time.
                        </p>
                    </div>
                    """
                    
                    # Send via SendGrid
                    url = "https://api.sendgrid.com/v3/mail/send"
                    headers = {
                        "Authorization": f"Bearer {sendgrid_key.value}",
                        "Content-Type": "application/json"
                    }
                    
                    data = {
                        "personalizations": [{"to": [{"email": referral.referee_email}]}],
                        "from": {"email": "noreply@taskchime.com", "name": "TaskChime"},
                        "subject": subject,
                        "content": [{
                            "type": "text/html",
                            "value": html_content
                        }]
                    }
                    
                    response = requests.post(url, headers=headers, json=data)
                    
                    if response.status_code == 202:
                        print(f"✅ Referral email sent to {referral.referee_email}")
                    else:
                        print(f"❌ SendGrid email failed: {response.text}")
                
            except Exception as email_error:
                print(f"Failed to send referral email to {referral.referee_email}: {email_error}")
                # Don't fail the entire operation if email fails
        
        return {
            "message": f"Successfully created {len(created_referrals)} referral invitations",
            "referrals_created": len(created_referrals),
            "emails_sent": len(created_referrals)
        }
        
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to create referrals: {str(e)}")

@api_router.get("/admin/users")
async def get_all_users(
    request: Request,
    page: int = 1,
    limit: int = 50,
    search: str = None,
    db: Session = Depends(get_db)
):
    """Get all users with workspace counts, referral info, and admin controls"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Admin authentication required")
    
    try:
        # Base query for users
        query = db.query(User)
        
        # Apply search filter if provided
        if search:
            search_term = f"%{search}%"
            query = query.filter(
                User.name.ilike(search_term) | 
                User.email.ilike(search_term) |
                User.phone.ilike(search_term)
            )
        
        # Get total count
        total_users = query.count()
        
        # Apply pagination
        offset = (page - 1) * limit
        users = query.offset(offset).limit(limit).all()
        
        user_data = []
        for user in users:
            # Get workspace count and details
            workspace_count = db.query(Workspace).join(
                Member, Workspace.id == Member.workspace_id
            ).filter(
                Member.user_id == user.id
            ).count()
            
            # Get workspaces user owns
            owned_workspaces = db.query(Workspace).filter(
                Workspace.owner_user_id == user.id
            ).count()
            
            # Get referral information
            referrals_sent = db.query(Referral).filter(
                Referral.referrer_user_id == user.id
            ).count()
            
            referrals_received = db.query(Referral).filter(
                Referral.referee_email == user.email
            ).count()
            
            # Get successful referrals (signed up)
            successful_referrals = db.query(Referral).filter(
                Referral.referrer_user_id == user.id,
                Referral.status == "signed_up"
            ).count()
            
            # Get user's current plan (from their primary workspace)
            primary_workspace = db.query(Workspace).filter(
                Workspace.owner_user_id == user.id
            ).first()
            
            current_plan = "Free"
            if primary_workspace:
                try:
                    latest_plan = db.query(WorkspacePlan).filter(
                        WorkspacePlan.workspace_id == primary_workspace.id
                    ).order_by(WorkspacePlan.started_at.desc()).first()
                    if latest_plan:
                        # Handle both enum values and string values
                        if hasattr(latest_plan.plan, 'value'):
                            current_plan = latest_plan.plan.value
                        else:
                            current_plan = str(latest_plan.plan)
                except Exception as e:
                    # If there's an enum error, default to Free
                    print(f"Plan enum error for user {user.id}: {e}")
                    current_plan = "Free"
            
            # Check if user is active (not suspended) and admin status
            is_active = getattr(user, 'is_active', True)  # Default to True if field doesn't exist
            is_admin = user.email == "admin@taskchime.com"  # Check if user is admin based on email
            
            user_data.append({
                "id": user.id,
                "name": user.name,
                "email": user.email,
                "phone": user.phone,
                "is_active": is_active,
                "is_admin": is_admin,
                "created_at": user.created_at,
                "last_login": getattr(user, 'last_login', None),
                "workspace_count": workspace_count,
                "owned_workspaces": owned_workspaces,
                "current_plan": current_plan,
                "referrals": {
                    "sent": referrals_sent,
                    "received": referrals_received,
                    "successful": successful_referrals
                }
            })
        
        return {
            "users": user_data,
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total_users,
                "pages": (total_users + limit - 1) // limit
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch users: {str(e)}")

@api_router.post("/admin/users/{user_id}/toggle-status")
async def toggle_user_status(
    user_id: str,
    request: Request,
    db: Session = Depends(get_db)
):
    """Toggle user active/inactive status (pause/activate)"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Admin authentication required")
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Don't allow deactivating admin users (basic protection)
    if getattr(user, 'is_admin', False):
        raise HTTPException(status_code=403, detail="Cannot deactivate admin users")
    
    try:
        # Toggle user status
        current_status = getattr(user, 'is_active', True)
        setattr(user, 'is_active', not current_status)
        
        db.commit()
        
        action = "activated" if not current_status else "deactivated"
        return {
            "message": f"User {action} successfully",
            "user_id": user_id,
            "is_active": not current_status
        }
        
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to update user status: {str(e)}")

@api_router.post("/admin/users/bulk-action")
async def bulk_user_action(
    request_data: dict,
    request: Request,
    db: Session = Depends(get_db)
):
    """Perform bulk actions on multiple users"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Admin authentication required")
    
    user_ids = request_data.get('user_ids', [])
    action = request_data.get('action')  # 'activate', 'deactivate'
    
    if not user_ids:
        raise HTTPException(status_code=400, detail="No users selected")
    
    if action not in ['activate', 'deactivate']:
        raise HTTPException(status_code=400, detail="Invalid action")
    
    try:
        users = db.query(User).filter(User.id.in_(user_ids)).all()
        
        updated_count = 0
        for user in users:
            # Skip admin users for deactivation
            if action == 'deactivate' and getattr(user, 'is_admin', False):
                continue
            
            new_status = action == 'activate'
            setattr(user, 'is_active', new_status)
            updated_count += 1
        
        db.commit()
        
        return {
            "message": f"Successfully {action}d {updated_count} users",
            "updated_count": updated_count,
            "total_selected": len(user_ids)
        }
        
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to perform bulk action: {str(e)}")

@api_router.get("/admin/users/{user_id}/referrals")
async def get_user_referrals(
    user_id: str,
    request: Request,
    db: Session = Depends(get_db)
):
    """Get detailed referral information for a specific user"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Admin authentication required")
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    try:
        # Referrals sent by this user
        sent_referrals = db.query(Referral).filter(
            Referral.referrer_user_id == user_id
        ).all()
        
        sent_data = []
        for referral in sent_referrals:
            # Check if referee signed up
            referee_user = db.query(User).filter(User.email == referral.referee_email).first()
            
            sent_data.append({
                "id": referral.id,
                "referee_email": referral.referee_email,
                "status": referral.status.value,
                "referral_code": referral.referral_code,
                "created_at": referral.created_at,
                "signed_up": referee_user is not None,
                "referee_name": referee_user.name if referee_user else None
            })
        
        # Check if this user was referred by someone
        received_referral = db.query(Referral).filter(
            Referral.referee_email == user.email
        ).first()
        
        referred_by = None
        if received_referral:
            referrer = db.query(User).filter(User.id == received_referral.referrer_user_id).first()
            referred_by = {
                "referrer_name": referrer.name if referrer else "Unknown",
                "referrer_email": referrer.email if referrer else "Unknown",
                "referral_code": received_referral.referral_code,
                "created_at": received_referral.created_at
            }
        
        return {
            "user": {
                "id": user.id,
                "name": user.name,
                "email": user.email
            },
            "sent_referrals": sent_data,
            "referred_by": referred_by,
            "stats": {
                "total_sent": len(sent_data),
                "successful_signups": len([r for r in sent_data if r["signed_up"]]),
                "pending": len([r for r in sent_data if not r["signed_up"]])
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch user referrals: {str(e)}")

# Template management endpoints
@api_router.get("/admin/templates")
async def get_email_templates(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get all email templates"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Not authenticated as admin")
    
    templates = db.query(EmailTemplate).order_by(EmailTemplate.template_type, EmailTemplate.created_at).all()
    
    return [
        {
            "id": template.id,
            "template_name": template.template_name,
            "template_type": template.template_type,
            "subject": template.subject,
            "variables": template.variables,
            "is_active": template.is_active,
            "is_default": template.is_default,
            "created_at": template.created_at,
            "updated_at": template.updated_at
        }
        for template in templates
    ]

@api_router.put("/admin/templates/{template_id}")
async def update_email_template(
    template_id: str,
    request: Request,
    template_name: str,
    subject: str,
    html_content: str,
    is_active: bool = True,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update email template"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Not authenticated as admin")
    
    template = db.query(EmailTemplate).filter(EmailTemplate.id == template_id).first()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    
    template.template_name = template_name
    template.subject = subject
    template.html_content = html_content
    template.is_active = is_active
    template.updated_at = datetime.now(timezone.utc)
    
    db.commit()
    
    return {"message": "Template updated successfully"}

@api_router.get("/workspaces/{workspace_slug}/members/search")
async def search_members(
    workspace_slug: str,
    request: Request,
    q: str = "",
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Search workspace members for auto-suggest"""
    user = get_current_user_unified(request, credentials, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    member = get_workspace_member(workspace_slug, user, db)
    
    # Get all active members
    members = db.query(Member).filter(
        Member.workspace_id == member.workspace_id,
        Member.status == StatusEnum.ACTIVE
    )
    
    if q:
        members = members.filter(
            (Member.display_name.ilike(f"%{q}%")) | 
            (Member.email.ilike(f"%{q}%"))
        )
    
    members = members.limit(10).all()
    
    return [
        {
            "id": m.id,
            "user_id": m.user_id,
            "email": m.email,
            "display_name": m.display_name,
            "role": m.role.value
        }
        for m in members
    ]

@api_router.delete("/workspaces/{workspace_slug}/members/{member_id}")
async def remove_member(
    workspace_slug: str,
    member_id: str,
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Remove member from workspace"""
    user = get_current_user_unified(request, credentials, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # Get current user's membership
    current_member = get_workspace_member(workspace_slug, user, db)
    
    # Only admin can remove members
    if current_member.role != RoleEnum.ADMIN:
        raise HTTPException(status_code=403, detail="Only admins can remove members")
    
    # Try to find active member first
    member_to_remove = db.query(Member).filter(
        Member.id == member_id,
        Member.workspace_id == current_member.workspace_id
    ).first()
    
    if member_to_remove:
        # Removing active member
        # Prevent removing the workspace owner
        workspace = db.query(Workspace).filter(Workspace.id == current_member.workspace_id).first()
        if member_to_remove.user_id == workspace.owner_user_id:
            raise HTTPException(status_code=400, detail="Cannot remove workspace owner")
        
        # Delete the member
        db.delete(member_to_remove)
        
        # Also delete related invitation if exists
        db.query(WorkspaceInvitation).filter(
            WorkspaceInvitation.workspace_id == current_member.workspace_id,
            WorkspaceInvitation.email == member_to_remove.email
        ).delete()
    else:
        # Try to find pending invitation
        invitation_to_remove = db.query(WorkspaceInvitation).filter(
            WorkspaceInvitation.id == member_id,
            WorkspaceInvitation.workspace_id == current_member.workspace_id
        ).first()
        
        if not invitation_to_remove:
            raise HTTPException(status_code=404, detail="Member or invitation not found")
        
        # Delete the invitation
        db.delete(invitation_to_remove)
    
    db.commit()
    return {"message": "Member removed successfully"}

class UpdateMemberRequest(BaseModel):
    whatsapp: Optional[str] = None

@api_router.put("/workspaces/{workspace_slug}/members/{member_id}")
async def update_member(
    workspace_slug: str,
    member_id: str,
    member_data: UpdateMemberRequest,
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Update member information"""
    user = get_current_user_unified(request, credentials, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # Get current user's membership
    current_member = get_workspace_member(workspace_slug, user, db)
    
    # Only admin can update member info
    if current_member.role != RoleEnum.ADMIN:
        raise HTTPException(status_code=403, detail="Only admins can update member information")
    
    # Get member to update
    member_to_update = db.query(Member).filter(
        Member.id == member_id,
        Member.workspace_id == current_member.workspace_id
    ).first()
    
    if not member_to_update:
        raise HTTPException(status_code=404, detail="Member not found")
    
    # Update WhatsApp number
    if member_data.whatsapp is not None:
        member_to_update.whatsapp = member_data.whatsapp
    
    db.commit()
    return {"message": "Member updated successfully"}

@api_router.delete("/workspaces/{workspace_slug}/tasks/{task_id}")
async def delete_task(
    workspace_slug: str,
    task_id: str,
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Delete task (admin only) and notify assignee"""
    user = get_current_user_unified(request, credentials, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # Get workspace member
    member = get_workspace_member(workspace_slug, user, db)
    
    # Only admin can delete tasks
    if member.role != RoleEnum.ADMIN:
        raise HTTPException(status_code=403, detail="Only admins can delete tasks")
    
    # Get task to delete
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.workspace_id == member.workspace_id
    ).first()
    
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    # Store task info for notification before deletion
    task_title = task.title
    assignee_email = task.assignee_email
    workspace = db.query(Workspace).filter(Workspace.id == member.workspace_id).first()
    
    # Delete the task
    db.delete(task)
    db.commit()
    
    # Send email notification to assignee if they have an email
    if assignee_email:
        try:
            # Get SendGrid credentials from admin settings
            sendgrid_api_key = await get_admin_setting(db, "SENDGRID_API_KEY")
            sender_email = await get_admin_setting(db, "SENDER_EMAIL")
            
            if sendgrid_api_key and sender_email:
                subject = f"Task Deleted: {task_title}"
                content = f"""
                <html>
                <body>
                    <h2>Task Deleted</h2>
                    <p>Hello,</p>
                    <p>The following task assigned to you has been deleted by an administrator:</p>
                    <div style="background-color: #fee; padding: 15px; border-left: 4px solid #dc2626; margin: 20px 0;">
                        <strong>Task:</strong> {task_title}<br>
                        <strong>Workspace:</strong> {workspace.name}<br>
                        <strong>Deleted by:</strong> {user.name} ({user.email})
                    </div>
                    <p>No further action is required from your end.</p>
                    <p>Best regards,<br>TaskChime Team</p>
                </body>
                </html>
                """
                
                sg = SendGridAPIClient(api_key=sendgrid_api_key)
                message = Mail(
                    from_email=sender_email,
                    to_emails=assignee_email,
                    subject=subject,
                    html_content=content
                )
                sg.send(message)
        except Exception as e:
            print(f"Failed to send task deletion email: {e}")
            # Don't fail the deletion if email fails
    
    return {"message": "Task deleted successfully"}

# Blog System API Endpoints
@api_router.post("/blog/posts", response_model=BlogPostResponse)
async def create_blog_post(
    post_data: BlogPostCreate,
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Create a new blog post"""
    user = get_current_user_unified(request, credentials, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # Generate slug from title
    slug = generate_slug(post_data.title)
    
    # Ensure slug is unique
    existing_post = db.query(BlogPost).filter(BlogPost.slug == slug).first()
    if existing_post:
        slug = f"{slug}-{int(datetime.now(timezone.utc).timestamp())}"
    
    # Calculate reading time
    reading_time = calculate_reading_time(post_data.content)
    
    # Create blog post
    blog_post = BlogPost(
        title=post_data.title,
        slug=slug,
        content=post_data.content,
        excerpt=post_data.excerpt,
        status=post_data.status,
        author_id=user.id,
        featured_image=post_data.featured_image,
        tags=json.dumps(post_data.tags) if post_data.tags else None,
        reading_time=reading_time
    )
    
    # Add SEO fields if provided
    if post_data.seo:
        seo = post_data.seo
        blog_post.meta_title = seo.meta_title or post_data.title
        blog_post.meta_description = seo.meta_description or post_data.excerpt
        blog_post.h1_tag = seo.h1_tag or post_data.title
        blog_post.schema_markup = seo.schema_markup
        blog_post.og_title = seo.og_title or post_data.title
        blog_post.og_description = seo.og_description or post_data.excerpt
        blog_post.og_image = seo.og_image or post_data.featured_image
        blog_post.twitter_title = seo.twitter_title or post_data.title
        blog_post.twitter_description = seo.twitter_description or post_data.excerpt
        blog_post.twitter_image = seo.twitter_image or post_data.featured_image
    
    # Set canonical URL
    blog_post.canonical_url = f"/blog/{slug}"
    
    # Set published date if status is published
    if post_data.status == "published":
        blog_post.published_at = datetime.now(timezone.utc)
    
    db.add(blog_post)
    db.commit()
    db.refresh(blog_post)
    
    # Add categories if provided
    if post_data.category_ids:
        for category_id in post_data.category_ids:
            category = db.query(BlogCategory).filter(BlogCategory.id == category_id).first()
            if category:
                post_category = BlogPostCategory(
                    post_id=blog_post.id,
                    category_id=category_id
                )
                db.add(post_category)
        db.commit()
    
    return BlogPostResponse.from_orm(blog_post)

@api_router.get("/blog/posts", response_model=List[BlogPostResponse])
async def get_blog_posts(
    status: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
    db: Session = Depends(get_db)
):
    """Get blog posts with optional filtering"""
    query = db.query(BlogPost)
    
    if status:
        query = query.filter(BlogPost.status == status)
    
    # Order by published date for published posts, creation date for others
    if status == "published":
        query = query.filter(BlogPost.published_at.isnot(None)).order_by(BlogPost.published_at.desc())
    else:
        query = query.order_by(BlogPost.created_at.desc())
    
    posts = query.offset(offset).limit(limit).all()
    return [BlogPostResponse.from_orm(post) for post in posts]

@api_router.get("/blog/featured", response_model=BlogPostResponse)
async def get_featured_blog(db: Session = Depends(get_db)):
    """Get the featured blog post for homepage display"""
    featured_post = db.query(BlogPost).filter(
        BlogPost.is_featured == True,
        BlogPost.status == "published"
    ).order_by(BlogPost.created_at.desc()).first()
    
    if not featured_post:
        # Fallback to latest published post if no featured post
        featured_post = db.query(BlogPost).filter(
            BlogPost.status == "published"
        ).order_by(BlogPost.created_at.desc()).first()
    
    if not featured_post:
        raise HTTPException(status_code=404, detail="No published blog posts found")
    
    return BlogPostResponse.from_orm(featured_post)

@api_router.get("/blog/posts/{slug}", response_model=BlogPostResponse)
async def get_blog_post_by_slug(
    slug: str,
    db: Session = Depends(get_db)
):
    """Get a single blog post by slug"""
    print(f"🔍 DEBUG: Looking for blog post with slug: {slug}")
    
    post = db.query(BlogPost).filter(BlogPost.slug == slug).first()
    if not post:
        print(f"❌ DEBUG: Blog post not found for slug: {slug}")
        raise HTTPException(status_code=404, detail="Blog post not found")
    
    print(f"✅ DEBUG: Found blog post: {post.title}")
    
    # Increment view count
    post.view_count += 1
    db.commit()
    
    try:
        # Parse tags manually
        tags = []
        if post.tags:
            try:
                tags = json.loads(post.tags)
            except (json.JSONDecodeError, TypeError):
                tags = []
        
        # Create response manually instead of using from_orm
        result = BlogPostResponse(
            id=post.id,
            title=post.title,
            slug=post.slug,
            content=post.content,
            excerpt=post.excerpt,
            status=post.status,
            author_id=post.author_id,
            featured_image=post.featured_image,
            tags=tags,
            meta_title=post.meta_title,
            meta_description=post.meta_description,
            h1_tag=post.h1_tag,
            schema_markup=post.schema_markup,
            canonical_url=post.canonical_url,
            og_title=post.og_title,
            og_description=post.og_description,
            og_image=post.og_image,
            og_type=post.og_type or 'article',
            twitter_title=post.twitter_title,
            twitter_description=post.twitter_description,
            twitter_image=post.twitter_image,
            twitter_card=post.twitter_card or 'summary_large_image',
            view_count=post.view_count or 0,
            reading_time=post.reading_time or 1,
            published_at=post.published_at,
            created_at=post.created_at,
            updated_at=post.updated_at
        )
        
        print(f"✅ DEBUG: Successfully created BlogPostResponse manually")
        return result
    except Exception as e:
        print(f"❌ DEBUG: Error creating BlogPostResponse manually: {str(e)}")
        print(f"❌ DEBUG: Error type: {type(e).__name__}")
        raise HTTPException(status_code=500, detail=f"Error creating response: {str(e)}")

@api_router.put("/blog/posts/{post_id}", response_model=BlogPostResponse)
async def update_blog_post(
    post_id: str,
    post_data: BlogPostUpdate,
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Update a blog post"""
    user = get_current_user_unified(request, credentials, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    post = db.query(BlogPost).filter(BlogPost.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Blog post not found")
    
    # Check if user is the author
    if post.author_id != user.id:
        raise HTTPException(status_code=403, detail="Not authorized to edit this post")
    
    # Update fields
    if post_data.title is not None:
        post.title = post_data.title
        post.slug = generate_slug(post_data.title)
    if post_data.content is not None:
        post.content = post_data.content
        post.reading_time = calculate_reading_time(post_data.content)
    if post_data.excerpt is not None:
        post.excerpt = post_data.excerpt
    if post_data.status is not None:
        old_status = post.status
        post.status = post_data.status
        # Set published date if changing to published
        if post_data.status == "published" and old_status != "published":
            post.published_at = datetime.now(timezone.utc)
    if post_data.featured_image is not None:
        post.featured_image = post_data.featured_image
    if post_data.tags is not None:
        post.tags = json.dumps(post_data.tags) if post_data.tags else None
    
    # Update SEO fields
    if post_data.seo:
        seo = post_data.seo
        post.meta_title = seo.meta_title
        post.meta_description = seo.meta_description
        post.h1_tag = seo.h1_tag
        post.schema_markup = seo.schema_markup
        post.og_title = seo.og_title
        post.og_description = seo.og_description
        post.og_image = seo.og_image
        post.twitter_title = seo.twitter_title
        post.twitter_description = seo.twitter_description
        post.twitter_image = seo.twitter_image
    
    post.updated_at = datetime.now(timezone.utc)
    
    db.commit()
    db.refresh(post)
    
    return BlogPostResponse.from_orm(post)

@api_router.delete("/blog/posts/{post_id}")
async def delete_blog_post(
    post_id: str,
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Delete a blog post"""
    user = get_current_user_unified(request, credentials, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    post = db.query(BlogPost).filter(BlogPost.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Blog post not found")
    
    # Check if user is the author
    if post.author_id != user.id:
        raise HTTPException(status_code=403, detail="Not authorized to delete this post")
    
    # Delete associated categories
    db.query(BlogPostCategory).filter(BlogPostCategory.post_id == post_id).delete()
    
    # Delete the post
    db.delete(post)
    db.commit()
    
    return {"message": "Blog post deleted successfully"}

# Blog Categories API Endpoints
@api_router.post("/blog/categories", response_model=BlogCategoryResponse)
async def create_blog_category(
    category_data: BlogCategoryCreate,
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Create a new blog category"""
    user = get_current_user_unified(request, credentials, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # Generate slug from name
    slug = generate_slug(category_data.name)
    
    # Ensure slug is unique
    existing_category = db.query(BlogCategory).filter(BlogCategory.slug == slug).first()
    if existing_category:
        raise HTTPException(status_code=400, detail="Category with this name already exists")
    
    category = BlogCategory(
        name=category_data.name,
        slug=slug,
        description=category_data.description,
        meta_title=category_data.meta_title or category_data.name,
        meta_description=category_data.meta_description or category_data.description
    )
    
    db.add(category)
    db.commit()
    db.refresh(category)
    
    return BlogCategoryResponse.from_attributes(category)

@api_router.get("/blog/categories", response_model=List[BlogCategoryResponse])
async def get_blog_categories(db: Session = Depends(get_db)):
    """Get all blog categories"""
    categories = db.query(BlogCategory).order_by(BlogCategory.name).all()
    return [BlogCategoryResponse.from_orm(category) for category in categories]

# Feature Images API Endpoints
@api_router.get("/public/feature-images", response_model=List[FeatureImageResponse])
async def get_feature_images(db: Session = Depends(get_db)):
    """Get all active feature images for homepage (public endpoint)"""
    feature_images = db.query(FeatureImage).filter(
        FeatureImage.is_active == True
    ).order_by(FeatureImage.position).all()
    return [FeatureImageResponse.from_orm(img) for img in feature_images]

@api_router.get("/admin/feature-images", response_model=List[FeatureImageResponse])
async def get_admin_feature_images(
    request: Request,
    db: Session = Depends(get_db)
):
    """Get all feature images for admin management"""
    if not verify_admin_auth(request):
        raise HTTPException(status_code=401, detail="Admin authentication required")
    
    feature_images = db.query(FeatureImage).order_by(FeatureImage.position).all()
    return [FeatureImageResponse.from_orm(img) for img in feature_images]

@api_router.post("/admin/feature-images", response_model=FeatureImageResponse)
async def create_feature_image(
    image_data: FeatureImageCreate,
    request: Request,
    db: Session = Depends(get_db)
):
    """Create a new feature image"""
    if not verify_admin_auth(request):
        raise HTTPException(status_code=401, detail="Admin authentication required")
    
    # Check if position is already taken
    existing = db.query(FeatureImage).filter(FeatureImage.position == image_data.position).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"Position {image_data.position} is already taken")
    
    # Create new feature image
    feature_image = FeatureImage(
        position=image_data.position,
        title=image_data.title,
        description=image_data.description,
        image_url=image_data.image_url,
        alt_text=image_data.alt_text,
        is_active=image_data.is_active
    )
    
    db.add(feature_image)
    db.commit()
    db.refresh(feature_image)
    
    return FeatureImageResponse.from_orm(feature_image)

@api_router.put("/admin/feature-images/{image_id}", response_model=FeatureImageResponse)
async def update_feature_image(
    image_id: str,
    image_data: FeatureImageUpdate,
    request: Request,
    db: Session = Depends(get_db)
):
    """Update a feature image"""
    if not verify_admin_auth(request):
        raise HTTPException(status_code=401, detail="Admin authentication required")
    
    # Get existing feature image
    feature_image = db.query(FeatureImage).filter(FeatureImage.id == image_id).first()
    if not feature_image:
        raise HTTPException(status_code=404, detail="Feature image not found")
    
    # Check if new position conflicts with another image
    if image_data.position and image_data.position != feature_image.position:
        existing = db.query(FeatureImage).filter(
            FeatureImage.position == image_data.position,
            FeatureImage.id != image_id
        ).first()
        if existing:
            raise HTTPException(status_code=400, detail=f"Position {image_data.position} is already taken")
    
    # Update fields
    for field, value in image_data.model_dump(exclude_unset=True).items():
        setattr(feature_image, field, value)
    
    feature_image.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(feature_image)
    
    return FeatureImageResponse.from_orm(feature_image)

@api_router.delete("/admin/feature-images/{image_id}")
async def delete_feature_image(
    image_id: str,
    request: Request,
    db: Session = Depends(get_db)
):
    """Delete a feature image"""
    if not verify_admin_auth(request):
        raise HTTPException(status_code=401, detail="Admin authentication required")
    
    # Get existing feature image
    feature_image = db.query(FeatureImage).filter(FeatureImage.id == image_id).first()
    if not feature_image:
        raise HTTPException(status_code=404, detail="Feature image not found")
    
    db.delete(feature_image)
    db.commit()
    
    return {"message": "Feature image deleted successfully"}

@api_router.post("/admin/feature-images/upload")
async def upload_feature_image(
    file: UploadFile = File(...),
    request: Request = None,
    db: Session = Depends(get_db)
):
    """Upload feature image file"""
    if not verify_admin_auth(request):
        raise HTTPException(status_code=401, detail="Admin authentication required")
    
    # Validate file type
    if not file.content_type.startswith('image/'):
        raise HTTPException(status_code=400, detail="File must be an image")
    
    # Validate file size (max 5MB)
    contents = await file.read()
    if len(contents) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File size must be less than 5MB")
    
    # Generate unique filename
    file_extension = file.filename.split('.')[-1] if '.' in file.filename else 'jpg'
    filename = f"{uuid.uuid4()}.{file_extension}"
    
    # Ensure upload directory exists
    upload_dir = Path(__file__).parent / "uploads" / "feature-images"
    upload_dir.mkdir(parents=True, exist_ok=True)
    
    # Save file
    file_path = upload_dir / filename
    with open(file_path, "wb") as f:
        f.write(contents)
    
    # Return the URL that matches our static files mount at /api/uploads
    image_url = f"/api/uploads/feature-images/{filename}"
    return {"image_url": image_url, "filename": filename}

# Admin Blog Management Endpoints
@api_router.post("/admin/blog/posts", response_model=BlogPostResponse)
async def admin_create_blog_post(
    post_data: AdminBlogPostCreate,
    request: Request,
    db: Session = Depends(get_db)
):
    """Create a new blog post (admin only)"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Not authenticated as admin")
    
    # Get or create admin user for blog posts
    admin_user = db.query(User).filter(User.email == "admin@taskchime.com").first()
    if not admin_user:
        admin_user = User(
            email="admin@taskchime.com",
            name="TaskChime Admin",
            phone=None
        )
        db.add(admin_user)
        db.commit()
        db.refresh(admin_user)
    
    # Generate slug from title if not provided
    slug = post_data.slug if post_data.slug else generate_slug(post_data.title)
    
    # Ensure slug is unique
    existing_post = db.query(BlogPost).filter(BlogPost.slug == slug).first()
    if existing_post:
        # Append timestamp to make it unique
        slug = f"{slug}-{int(datetime.now().timestamp())}"
    
    # If this post is being set as featured, unfeature all other posts first
    if post_data.is_featured:
        db.query(BlogPost).update({BlogPost.is_featured: False})
        db.commit()
    
    # Create blog post
    blog_post = BlogPost(
        title=post_data.title,
        content=post_data.content,
        excerpt=post_data.excerpt,
        slug=slug,
        status=post_data.status,
        h1_tag=post_data.h1_tag,
        meta_title=post_data.meta_title,
        meta_description=post_data.meta_description,
        schema_markup=post_data.schema_markup,
        canonical_url=post_data.canonical_url,
        og_title=post_data.og_title,
        og_description=post_data.og_description,
        og_image=post_data.og_image,
        og_type=post_data.og_type,
        twitter_title=post_data.twitter_title,
        twitter_description=post_data.twitter_description,
        twitter_image=post_data.twitter_image,
        twitter_card=post_data.twitter_card,
        author_id=admin_user.id,  # Use admin user ID
        featured_image=post_data.featured_image,
        is_featured=post_data.is_featured,
        tags=json.dumps(post_data.tags) if post_data.tags else None,
        published_at=datetime.now(timezone.utc) if post_data.status == "published" else None
    )
    
    db.add(blog_post)
    db.commit()
    db.refresh(blog_post)
    
    # Handle categories if provided
    if post_data.category_ids:
        for category_id in post_data.category_ids:
            category = db.query(BlogCategory).filter(BlogCategory.id == category_id).first()
            if category:
                post_category = BlogPostCategory(
                    post_id=blog_post.id,
                    category_id=category_id
                )
                db.add(post_category)
        db.commit()
    
    return BlogPostResponse.from_orm(blog_post)

@api_router.get("/admin/blog/posts", response_model=List[BlogPostResponse])
async def admin_get_blog_posts(
    request: Request,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """Get all blog posts (admin only)"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Not authenticated as admin")
    
    posts = db.query(BlogPost).offset(skip).limit(limit).all()
    
    # Use BlogPostResponse.from_orm for proper serialization
    response_posts = []
    for post in posts:
        try:
            response_post = BlogPostResponse.from_orm(post)
            response_posts.append(response_post)
        except Exception as e:
            # Log the error and continue with other posts
            print(f"Error serializing blog post {post.id}: {str(e)}")
            continue
    
    return response_posts

@api_router.put("/admin/blog/posts/{post_id}")
async def admin_update_blog_post(
    post_id: str,
    post_data: AdminBlogPostUpdate,
    request: Request,
    db: Session = Depends(get_db)
):
    """Update a blog post (admin only)"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Not authenticated as admin")
    
    post = db.query(BlogPost).filter(BlogPost.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Blog post not found")
    
    # Update fields
    update_data = post_data.dict(exclude_unset=True)
    
    # If this post is being set as featured, unfeature all other posts first
    if update_data.get('is_featured') is True:
        db.query(BlogPost).filter(BlogPost.id != post_id).update({BlogPost.is_featured: False})
        db.commit()
    
    for field, value in update_data.items():
        if field == 'tags' and value is not None:
            # Convert tags list to JSON string for storage
            setattr(post, field, json.dumps(value))
        else:
            setattr(post, field, value)
    
    # Update slug if title changed
    if 'title' in update_data:
        post.slug = generate_slug(post.title)
    
    # Update published_at if status changed to published
    if 'status' in update_data and update_data['status'] == 'published' and not post.published_at:
        post.published_at = datetime.now(timezone.utc)
    
    post.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(post)
    
    return BlogPostResponse.from_orm(post)

@api_router.delete("/admin/blog/posts/{post_id}")
async def admin_delete_blog_post(
    post_id: str,
    request: Request,
    db: Session = Depends(get_db)
):
    """Delete a blog post (admin only)"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Not authenticated as admin")
    
    post = db.query(BlogPost).filter(BlogPost.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Blog post not found")
    
    db.delete(post)
    db.commit()
    
    return {"message": "Blog post deleted successfully"}

@api_router.get("/admin/blog/categories", response_model=List[BlogCategoryResponse])
async def admin_get_blog_categories(
    request: Request,
    db: Session = Depends(get_db)
):
    """Get all blog categories (admin only)"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Not authenticated as admin")
    
    categories = db.query(BlogCategory).all()
    return categories

# Plan Management Endpoints
@api_router.post("/workspaces/{workspace_slug}/change-plan")
async def change_workspace_plan(
    workspace_slug: str,
    plan_data: dict,
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Change workspace plan (upgrade, downgrade, cancel)"""
    user = get_current_user_unified(request, credentials, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # Get workspace and verify admin access
    member = get_workspace_member(workspace_slug, user, db)
    if member.role != RoleEnum.ADMIN:
        raise HTTPException(status_code=403, detail="Only workspace admins can change plans")
    
    workspace = db.query(Workspace).filter(Workspace.id == member.workspace_id).first()
    target_plan = plan_data.get('target_plan')
    action = plan_data.get('action')
    
    if target_plan not in ['Free', 'Pro', 'Premium']:
        raise HTTPException(status_code=400, detail="Invalid target plan")
    
    if action not in ['upgrade', 'downgrade', 'cancel']:
        raise HTTPException(status_code=400, detail="Invalid action")
    
    try:
        # Get current plan
        current_plan = db.query(WorkspacePlan).filter(
            WorkspacePlan.workspace_id == workspace.id,
            WorkspacePlan.status == PlanStatusEnum.ACTIVE
        ).first()
        
        current_plan_name = current_plan.plan.value if current_plan else "Free"
        
        # For now, just handle database changes - billing integration can be added later
        # Update plan in database
        if current_plan:
            current_plan.status = PlanStatusEnum.CANCELED
            current_plan.ended_at = datetime.now(timezone.utc)
        
        if target_plan != 'Free':
            new_plan = WorkspacePlan(
                workspace_id=workspace.id,
                plan=PlanEnum(target_plan.upper()),
                status=PlanStatusEnum.ACTIVE,
                started_at=datetime.now(timezone.utc),
                owner_user_id=workspace.owner_user_id
            )
            db.add(new_plan)
        
        # Send feedback email to admin for downgrades/cancellations
        if action in ['downgrade', 'cancel']:
            try:
                admin_email = os.environ.get('ADMIN_EMAIL', 'admin@taskchime.com')
                sendgrid_api_key = os.environ.get('SENDGRID_API_KEY')
                sender_email = os.environ.get('SENDER_EMAIL')
                
                if sendgrid_api_key and sender_email:
                    subject = f"Plan {action.title()}: {workspace.name} ({current_plan_name} → {target_plan})"
                    content = f"""
                    <html>
                    <body>
                        <h2>Plan {action.title()} Notification</h2>
                        <p>A workspace has {action}d their subscription:</p>
                        
                        <div style="background-color: #f8f9fa; padding: 20px; border-radius: 8px; margin: 20px 0;">
                            <strong>Workspace:</strong> {workspace.name}<br>
                            <strong>User:</strong> {user.name} ({user.email})<br>
                            <strong>Plan Change:</strong> {current_plan_name} → {target_plan}<br>
                            <strong>Action:</strong> {action.title()}<br>
                            <strong>Date:</strong> {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')} UTC
                        </div>
                        
                        <p>Please consider reaching out for feedback on this plan change.</p>
                        
                        <p>Best regards,<br>TaskChime System</p>
                    </body>
                    </html>
                    """
                    
                    from sendgrid import SendGridAPIClient
                    from sendgrid.helpers.mail import Mail
                    
                    sg = SendGridAPIClient(api_key=sendgrid_api_key)
                    message = Mail(
                        from_email=sender_email,
                        to_emails=admin_email,
                        subject=subject,
                        html_content=content
                    )
                    sg.send(message)
            except Exception as e:
                print(f"Failed to send plan change feedback email: {str(e)}")
        
        # Handle Premium upgrades - auto-upgrade all existing workspaces
        if target_plan == 'Premium':
            # Get or create user preferences
            user_pref = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
            if not user_pref:
                user_pref = UserPreference(
                    user_id=user.id,
                    account_plan=PlanEnum.PREMIUM,
                    auto_upgrade_workspaces=True
                )
                db.add(user_pref)
            else:
                user_pref.account_plan = PlanEnum.PREMIUM
                user_pref.auto_upgrade_workspaces = True
            
            # AUTO-UPGRADE ALL EXISTING WORKSPACES TO PREMIUM
            user_workspaces = db.query(Workspace).filter(Workspace.owner_user_id == user.id).all()
            upgraded_workspaces = []
            
            for user_workspace in user_workspaces:
                # Get current plan for this workspace
                current_workspace_plan = db.query(WorkspacePlan).filter(
                    WorkspacePlan.workspace_id == user_workspace.id,
                    WorkspacePlan.status == PlanStatusEnum.ACTIVE
                ).first()
                
                if current_workspace_plan and current_workspace_plan.plan != PlanEnum.PREMIUM:
                    # Deactivate current plan
                    current_workspace_plan.status = PlanStatusEnum.INACTIVE
                    current_workspace_plan.ended_at = datetime.now(timezone.utc)
                    
                    # Create new Premium plan
                    premium_plan = WorkspacePlan(
                        workspace_id=user_workspace.id,
                        plan=PlanEnum.PREMIUM,
                        status=PlanStatusEnum.ACTIVE,
                        owner_user_id=user.id,
                        monthly_price=5000,  # $50
                        created_at=datetime.now(timezone.utc)
                    )
                    db.add(premium_plan)
                    upgraded_workspaces.append(user_workspace.name)
                elif not current_workspace_plan:
                    # Create Premium plan for workspace without plan
                    premium_plan = WorkspacePlan(
                        workspace_id=user_workspace.id,
                        plan=PlanEnum.PREMIUM,
                        status=PlanStatusEnum.ACTIVE,
                        owner_user_id=user.id,
                        monthly_price=5000,  # $50
                        created_at=datetime.now(timezone.utc)
                    )
                    db.add(premium_plan)
                    upgraded_workspaces.append(user_workspace.name)
            
            if upgraded_workspaces:
                premium_message = f" All your {len(upgraded_workspaces)} workspaces have been automatically upgraded to Premium!"
            else:
                premium_message = " Your Premium account is now active for all workspaces!"
        
        # Handle Premium downgrades - auto-downgrade ALL workspaces to FREE
        elif current_plan_name == 'Premium' and target_plan != 'Premium':
            user_pref = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
            if user_pref:
                # Update account plan
                user_pref.account_plan = PlanEnum.PRO if target_plan == 'Pro' else PlanEnum.FREE
                user_pref.auto_upgrade_workspaces = False
                
                # AUTO-DOWNGRADE ALL WORKSPACES TO FREE
                user_workspaces = db.query(Workspace).filter(Workspace.owner_user_id == user.id).all()
                downgraded_workspaces = []
                
                for user_workspace in user_workspaces:
                    # Get current plan for this workspace
                    current_workspace_plan = db.query(WorkspacePlan).filter(
                        WorkspacePlan.workspace_id == user_workspace.id,
                        WorkspacePlan.status == PlanStatusEnum.ACTIVE
                    ).first()
                    
                    if current_workspace_plan and current_workspace_plan.plan in [PlanEnum.PREMIUM, PlanEnum.PRO]:
                        # Deactivate current plan
                        current_workspace_plan.status = PlanStatusEnum.INACTIVE
                        current_workspace_plan.ended_at = datetime.now(timezone.utc)
                        
                        # Create new FREE plan
                        free_plan = WorkspacePlan(
                            workspace_id=user_workspace.id,
                            plan=PlanEnum.FREE,
                            status=PlanStatusEnum.ACTIVE,
                            owner_user_id=user.id,
                            monthly_price=0,  # Free
                            created_at=datetime.now(timezone.utc)
                        )
                        db.add(free_plan)
                        downgraded_workspaces.append(user_workspace.name)
                
                if downgraded_workspaces:
                    premium_message = f" All your {len(downgraded_workspaces)} workspaces have been downgraded to Free plan."
        
        db.commit()
        
        # Set default premium_message if not already set
        if 'premium_message' not in locals():
            premium_message = ""
        
        return {
            "success": True,
            "message": f"Plan {action} successful! Changed from {current_plan_name} to {target_plan}.{premium_message}",
            "new_plan": target_plan,
            "auto_upgrade_enabled": target_plan == 'Premium'
        }
        
    except Exception as e:
        db.rollback()
        print(f"Plan change error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to change plan: {str(e)}")

@api_router.get("/account/plan-status")
async def get_account_plan_status(
    user: User = Depends(get_current_user_flexible),
    db: Session = Depends(get_db)
):
    """Get user's account-level plan status and auto-upgrade settings"""
    
    # Get user preferences
    user_pref = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    
    if not user_pref:
        return {
            "account_plan": "Free",
            "auto_upgrade_workspaces": False,
            "premium_workspaces_count": 0
        }
    
    # Count Premium workspaces owned by user
    premium_workspaces = db.query(WorkspacePlan).join(
        Member, WorkspacePlan.workspace_id == Member.workspace_id
    ).filter(
        Member.user_id == user.id,
        Member.role == RoleEnum.ADMIN,
        WorkspacePlan.plan == PlanEnum.PREMIUM,
        WorkspacePlan.status == PlanStatusEnum.ACTIVE
    ).count()
    
    return {
        "account_plan": user_pref.account_plan.value if user_pref.account_plan else "Free",
        "auto_upgrade_workspaces": user_pref.auto_upgrade_workspaces or False,
        "premium_workspaces_count": premium_workspaces
    }

@api_router.post("/workspaces/{workspace_slug}/upload-banner", response_model=WorkspaceBannerResponse)
async def upload_workspace_banner(
    workspace_slug: str,
    request: Request,
    banner: UploadFile = File(...),
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Upload workspace banner image (Premium users only)"""
    user = get_current_user_unified(request, credentials, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # Get workspace member and check permissions
    member = get_workspace_member(workspace_slug, user, db)
    if member.role not in [RoleEnum.ADMIN, RoleEnum.MANAGER]:
        raise HTTPException(status_code=403, detail="Only workspace admins and managers can upload banners")
    
    # Check if workspace has Premium plan
    workspace = db.query(Workspace).filter(Workspace.slug == workspace_slug).first()
    if not workspace:
        raise HTTPException(status_code=404, detail="Workspace not found")
    
    # Get active plan
    plan = db.query(WorkspacePlan).filter(
        WorkspacePlan.workspace_id == workspace.id,
        WorkspacePlan.status == PlanStatusEnum.ACTIVE
    ).first()
    
    current_plan = plan.plan.value if plan else "FREE"
    if current_plan != "PREMIUM":
        raise HTTPException(
            status_code=403, 
            detail="Workspace banners are only available for Premium users. Upgrade to Premium to access this feature."
        )
    
    # Validate file type (images only)
    if not banner.content_type or not banner.content_type.startswith('image/'):
        raise HTTPException(status_code=400, detail="Only image files are allowed (PNG, JPG, JPEG, WebP)")
    
    # Read file content to check size
    file_content = await banner.read()
    file_size = len(file_content)
    
    # Validate file size (max 5MB for banners)
    if file_size > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File size must be less than 5MB")
    
    try:
        # Clean up old banner file if it exists (to save space)
        if workspace.banner_image_url:
            old_banner_path = workspace.banner_image_url
            if old_banner_path.startswith("/uploads/banners/"):
                # Remove leading slash and convert to absolute path
                old_file_path = Path("/app" + old_banner_path)  
                if old_file_path.exists():
                    try:
                        old_file_path.unlink()
                        print(f"✅ Deleted old banner file: {old_file_path}")
                    except Exception as e:
                        print(f"⚠️ Failed to delete old banner file {old_file_path}: {e}")
                        # Continue with upload even if deletion fails
        
        # Create uploads directory if it doesn't exist
        upload_dir = Path(__file__).parent / "uploads" / "banners"
        upload_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate unique filename
        file_extension = Path(banner.filename).suffix or ".jpg"
        unique_filename = f"{workspace.slug}_{uuid.uuid4()}{file_extension}"
        file_path = upload_dir / unique_filename
        
        # Save file
        with open(file_path, "wb") as f:
            f.write(file_content)
        
        # Update workspace with banner URL
        banner_url = f"/uploads/banners/{unique_filename}"
        workspace.banner_image_url = banner_url
        workspace.updated_at = datetime.now(timezone.utc)
        db.commit()
        
        return WorkspaceBannerResponse(
            banner_image_url=banner_url,
            message="Banner uploaded successfully"
        )
        
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to save banner: {str(e)}")

@api_router.delete("/workspaces/{workspace_slug}/banner")
async def delete_workspace_banner(
    workspace_slug: str,
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Delete workspace banner image"""
    user = get_current_user_unified(request, credentials, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # Get workspace member and check permissions
    member = get_workspace_member(workspace_slug, user, db)
    if member.role not in [RoleEnum.ADMIN, RoleEnum.MANAGER]:
        raise HTTPException(status_code=403, detail="Only workspace admins and managers can delete banners")
    
    # Get workspace
    workspace = db.query(Workspace).filter(Workspace.slug == workspace_slug).first()
    if not workspace:
        raise HTTPException(status_code=404, detail="Workspace not found")
    
    if not workspace.banner_image_url:
        raise HTTPException(status_code=404, detail="No banner found")
    
    try:
        # Delete file if it exists
        if workspace.banner_image_url.startswith("/uploads/banners/"):
            file_path = Path("/app" + workspace.banner_image_url)  # Convert to absolute path
            if file_path.exists():
                file_path.unlink()
        
        # Remove banner URL from workspace
        workspace.banner_image_url = None
        workspace.updated_at = datetime.now(timezone.utc)
        db.commit()
        
        return {"message": "Banner deleted successfully"}
        
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to delete banner: {str(e)}")

@api_router.put("/workspaces/{workspace_slug}/color")
async def update_workspace_color(
    workspace_slug: str,
    request: Request,
    color_data: WorkspaceColorUpdate,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Update workspace color theme (Pro/Premium users only)"""
    user = get_current_user_unified(request, credentials, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # Get workspace member and check permissions
    member = get_workspace_member(workspace_slug, user, db)
    if member.role not in [RoleEnum.ADMIN, RoleEnum.MANAGER]:
        raise HTTPException(status_code=403, detail="Only workspace admins and managers can update colors")
    
    # Check if workspace has Pro or Premium plan
    workspace = db.query(Workspace).filter(Workspace.slug == workspace_slug).first()
    if not workspace:
        raise HTTPException(status_code=404, detail="Workspace not found")
    
    # Get active plan
    plan = db.query(WorkspacePlan).filter(
        WorkspacePlan.workspace_id == workspace.id,
        WorkspacePlan.status == PlanStatusEnum.ACTIVE
    ).first()
    
    current_plan = plan.plan.value if plan else "Free"
    if current_plan == "Free":
        raise HTTPException(
            status_code=403, 
            detail="Workspace color customization is only available for Pro and Premium users. Upgrade your plan to access this feature."
        )
    
    try:
        # Update workspace colors
        workspace.workspace_color = color_data.workspace_color
        workspace.header_color = color_data.header_color
        workspace.updated_at = datetime.now(timezone.utc)
        db.commit()
        
        return {
            "message": "Workspace colors updated successfully",
            "workspace_color": workspace.workspace_color,
            "header_color": workspace.header_color
        }
        
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to update workspace color: {str(e)}")

@api_router.delete("/workspaces/{workspace_slug}/color")
async def reset_workspace_color(
    workspace_slug: str,
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Reset workspace color to default"""
    user = get_current_user_unified(request, credentials, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # Get workspace member and check permissions
    member = get_workspace_member(workspace_slug, user, db)
    if member.role not in [RoleEnum.ADMIN, RoleEnum.MANAGER]:
        raise HTTPException(status_code=403, detail="Only workspace admins and managers can reset colors")
    
    # Get workspace
    workspace = db.query(Workspace).filter(Workspace.slug == workspace_slug).first()
    if not workspace:
        raise HTTPException(status_code=404, detail="Workspace not found")
    
    try:
        # Reset workspace color
        workspace.workspace_color = None
        workspace.updated_at = datetime.now(timezone.utc)
        db.commit()
        
        return {"message": "Workspace color reset to default"}
        
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to reset workspace color: {str(e)}")

# Analytics Dashboard (Pro/Premium only, workspace-specific)
@api_router.get("/analytics/{workspace_slug}")
async def get_analytics(
    workspace_slug: str,
    user=Depends(get_current_user_unified), 
    db: Session = Depends(get_db)
):
    """Get analytics data for Pro/Premium users - workspace specific"""
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # Get workspace member
    member = get_workspace_member(workspace_slug, user, db)
    workspace = db.query(Workspace).filter(Workspace.id == member.workspace_id).first()
    
    # Check if workspace has Pro or Premium plan
    plan = db.query(WorkspacePlan).filter(
        WorkspacePlan.workspace_id == workspace.id,
        WorkspacePlan.status == PlanStatusEnum.ACTIVE
    ).first()
    
    current_plan = plan.plan.value if plan else "FREE"
    if current_plan not in ["PRO", "PREMIUM"]:
        raise HTTPException(status_code=403, detail="Analytics is a Pro or Premium plan feature")
    
    # Get workspace-specific analytics
    workspace_tasks = db.query(Task).filter(Task.workspace_id == workspace.id).all()
    
    # Calculate advanced stats for this workspace
    total_tasks = len(workspace_tasks)
    completed_tasks = sum(1 for task in workspace_tasks if task.status == TaskStatusEnum.COMPLETED)
    active_tasks = sum(1 for task in workspace_tasks if task.status == TaskStatusEnum.IN_PROGRESS)
    pending_tasks = sum(1 for task in workspace_tasks if task.status == TaskStatusEnum.PENDING)
    
    # Advanced KPI calculations
    current_time = datetime.now(timezone.utc)
    seven_days_ago = current_time - timedelta(days=7)
    thirty_days_ago = current_time - timedelta(days=30)
    
    # Overdue tasks calculation
    overdue_tasks = 0
    for task in workspace_tasks:
        if task.due_at and task.status != TaskStatusEnum.COMPLETED:
            due_at = task.due_at
            if due_at.tzinfo is None:
                due_at = due_at.replace(tzinfo=timezone.utc)
            if due_at < current_time:
                overdue_tasks += 1
    
    # Task completion rate
    completion_rate = round((completed_tasks / total_tasks * 100), 1) if total_tasks > 0 else 0
    
    # Weekly analytics
    weekly_completed = sum(1 for task in workspace_tasks 
                          if task.status == TaskStatusEnum.COMPLETED and 
                          task.status_changed_at and 
                          (task.status_changed_at.replace(tzinfo=timezone.utc) if task.status_changed_at.tzinfo is None else task.status_changed_at) >= seven_days_ago)
    weekly_created = sum(1 for task in workspace_tasks 
                        if (task.created_at.replace(tzinfo=timezone.utc) if task.created_at.tzinfo is None else task.created_at) >= seven_days_ago)
    
    # Monthly analytics
    monthly_completed = sum(1 for task in workspace_tasks 
                           if task.status == TaskStatusEnum.COMPLETED and 
                           task.status_changed_at and 
                           (task.status_changed_at.replace(tzinfo=timezone.utc) if task.status_changed_at.tzinfo is None else task.status_changed_at) >= thirty_days_ago)
    monthly_created = sum(1 for task in workspace_tasks 
                         if (task.created_at.replace(tzinfo=timezone.utc) if task.created_at.tzinfo is None else task.created_at) >= thirty_days_ago)
    
    # Priority distribution
    high_priority = sum(1 for task in workspace_tasks if task.priority == PriorityEnum.HIGH)
    medium_priority = sum(1 for task in workspace_tasks if task.priority == PriorityEnum.MEDIUM)  
    low_priority = sum(1 for task in workspace_tasks if task.priority == PriorityEnum.LOW)
    
    # Average completion time (for completed tasks with due dates)
    completion_times = []
    for task in workspace_tasks:
        if (task.status == TaskStatusEnum.COMPLETED and 
            task.created_at and task.status_changed_at and 
            task.due_at):
            completion_time = (task.status_changed_at - task.created_at).total_seconds() / 3600  # hours
            completion_times.append(completion_time)
    
    avg_completion_time = round(sum(completion_times) / len(completion_times), 1) if completion_times else 0
    
    # Deadline adherence rate
    completed_on_time = 0
    completed_late = 0
    for task in workspace_tasks:
        if (task.status == TaskStatusEnum.COMPLETED and 
            task.due_at and task.status_changed_at):
            due_at = task.due_at
            if due_at.tzinfo is None:
                due_at = due_at.replace(tzinfo=timezone.utc)
            
            status_changed_at = task.status_changed_at
            if status_changed_at.tzinfo is None:
                status_changed_at = status_changed_at.replace(tzinfo=timezone.utc)
            
            if status_changed_at <= due_at:
                completed_on_time += 1
            else:
                completed_late += 1
    
    total_completed_with_dates = completed_on_time + completed_late
    deadline_adherence_rate = round((completed_on_time / total_completed_with_dates * 100), 1) if total_completed_with_dates > 0 else 0
    
    # Tag analytics
    tag_distribution = {}
    for task in workspace_tasks:
        if task.tags:
            try:
                task_tags = json.loads(task.tags) if isinstance(task.tags, str) else task.tags
                for tag in task_tags:
                    tag_distribution[tag] = tag_distribution.get(tag, 0) + 1
            except (json.JSONDecodeError, TypeError):
                pass
    
    # Team productivity metrics
    team_members = db.query(Member).filter(
        Member.workspace_id == workspace.id,
        Member.status == StatusEnum.ACTIVE
    ).count()
    
    # Tasks per member (active members only)
    tasks_per_member = round(total_tasks / team_members, 1) if team_members > 0 else 0
    completed_per_member = round(completed_tasks / team_members, 1) if team_members > 0 else 0
    
    # Team efficiency calculation (based on completion rate, deadline adherence, and task distribution)
    efficiency_factors = []
    if completion_rate > 0:
        efficiency_factors.append(min(completion_rate, 100))
    if deadline_adherence_rate > 0:
        efficiency_factors.append(deadline_adherence_rate)
    if overdue_tasks == 0 and total_tasks > 0:
        efficiency_factors.append(100)
    elif total_tasks > 0:
        efficiency_factors.append(max(0, 100 - (overdue_tasks / total_tasks * 100)))
    
    team_efficiency = round(sum(efficiency_factors) / len(efficiency_factors), 1) if efficiency_factors else 0
    
    analytics_data = {
        "workspace_name": workspace.name,
        "workspace_slug": workspace.slug,
        "plan": current_plan,
        # Basic metrics
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "active_tasks": active_tasks,
        "pending_tasks": pending_tasks,
        "overdue_tasks": overdue_tasks,
        "completion_rate": completion_rate,
        "team_members": team_members,
        
        # Advanced KPIs
        "team_efficiency": team_efficiency,
        "avg_completion_time_hours": avg_completion_time,
        "deadline_adherence_rate": deadline_adherence_rate,
        "tasks_per_member": tasks_per_member,
        "completed_per_member": completed_per_member,
        
        # Time-based analytics
        "weekly_completed": weekly_completed,
        "weekly_created": weekly_created,
        "monthly_completed": monthly_completed,
        "monthly_created": monthly_created,
        
        # Priority distribution
        "priority_distribution": {
            "high": high_priority,
            "medium": medium_priority,
            "low": low_priority
        },
        
        # Tag analytics
        "tag_distribution": dict(sorted(tag_distribution.items(), key=lambda x: x[1], reverse=True)[:10]),
        
        # Performance indicators
        "completed_on_time": completed_on_time,
        "completed_late": completed_late,
        
        # Trends (weekly vs monthly comparison)
        "weekly_completion_rate": round((weekly_completed / weekly_created * 100), 1) if weekly_created > 0 else 0,
        "monthly_completion_rate": round((monthly_completed / monthly_created * 100), 1) if monthly_created > 0 else 0
    }
    
    return {
        "analytics": analytics_data,
        "period": "all_time",
        "last_updated": datetime.now(timezone.utc).isoformat()
    }

# ==================== NOTIFICATION SYSTEM ENDPOINTS ====================

# Notification Events Management
@api_router.get("/admin/notification-events", response_model=List[NotificationEventResponse])
async def get_notification_events(
    request: Request,
    db: Session = Depends(get_db)
):
    """Get all notification events for admin dashboard"""
    # Admin authentication
    admin_token = request.cookies.get('admin_token')
    if not admin_token:
        raise HTTPException(status_code=403, detail="Admin access required")
    
    # For now, using global workspace (can be modified for multi-tenant)
    events = db.query(NotificationEvent).all()
    return events

@api_router.post("/admin/notification-events", response_model=NotificationEventResponse)
async def create_notification_event(
    event_data: NotificationEventCreate,
    request: Request,
    db: Session = Depends(get_db)
):
    """Create a new notification event"""
    # Admin authentication
    admin_token = request.cookies.get('admin_token')
    if not admin_token:
        raise HTTPException(status_code=403, detail="Admin access required")
    
    # Get first workspace for global events
    workspace = db.query(Workspace).first()
    if not workspace:
        raise HTTPException(status_code=400, detail="No workspace found")
    
    # Check if event_key already exists
    existing_event = db.query(NotificationEvent).filter(
        NotificationEvent.workspace_id == workspace.id,
        NotificationEvent.event_key == event_data.event_key
    ).first()
    
    if existing_event:
        raise HTTPException(status_code=400, detail="Event key already exists")
    
    new_event = NotificationEvent(
        workspace_id=workspace.id,
        **event_data.dict()
    )
    
    db.add(new_event)
    db.commit()
    db.refresh(new_event)
    
    return new_event

@api_router.put("/admin/notification-events/{event_id}", response_model=NotificationEventResponse)
async def update_notification_event(
    event_id: str,
    event_data: NotificationEventUpdate,
    request: Request,
    db: Session = Depends(get_db)
):
    """Update a notification event"""
    # Admin authentication
    admin_token = request.cookies.get('admin_token')
    if not admin_token:
        raise HTTPException(status_code=403, detail="Admin access required")
    
    event = db.query(NotificationEvent).filter(NotificationEvent.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    
    # Update only provided fields
    update_data = event_data.dict(exclude_unset=True)
    for key, value in update_data.items():
        setattr(event, key, value)
    
    db.commit()
    db.refresh(event)
    
    return event

@api_router.delete("/admin/notification-events/{event_id}")
async def delete_notification_event(
    event_id: str,
    request: Request,
    db: Session = Depends(get_db)
):
    """Delete a notification event"""
    # Admin authentication
    admin_token = request.cookies.get('admin_token')
    if not admin_token:
        raise HTTPException(status_code=403, detail="Admin access required")
    
    event = db.query(NotificationEvent).filter(NotificationEvent.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    
    # Check if event has active rules
    active_rules = db.query(NotificationRule).filter(
        NotificationRule.event_id == event_id,
        NotificationRule.enabled == True
    ).count()
    
    if active_rules > 0:
        raise HTTPException(status_code=400, detail="Cannot delete event with active rules. Disable rules first.")
    
    db.delete(event)
    db.commit()
    
    return {"message": "Event deleted successfully"}

# Notification Templates Management
@api_router.get("/admin/notification-templates", response_model=List[NotificationTemplateResponse])
async def get_notification_templates(
    request: Request,
    db: Session = Depends(get_db)
):
    """Get all notification templates for admin dashboard"""
    # Admin authentication
    admin_token = request.cookies.get('admin_token')
    if not admin_token:
        raise HTTPException(status_code=403, detail="Admin access required")
    
    templates = db.query(NotificationTemplate).all()
    return templates

@api_router.post("/admin/notification-templates", response_model=NotificationTemplateResponse)
async def create_notification_template(
    template_data: NotificationTemplateCreate,
    request: Request,
    db: Session = Depends(get_db)
):
    """Create a new notification template"""
    # Admin authentication
    admin_token = request.cookies.get('admin_token')
    if not admin_token:
        raise HTTPException(status_code=403, detail="Admin access required")
    
    # Get first workspace
    workspace = db.query(Workspace).first()
    if not workspace:
        raise HTTPException(status_code=400, detail="No workspace found")
    
    new_template = NotificationTemplate(
        workspace_id=workspace.id,
        **template_data.dict()
    )
    
    db.add(new_template)
    db.commit()
    db.refresh(new_template)
    
    return new_template

@api_router.put("/admin/notification-templates/{template_id}", response_model=NotificationTemplateResponse)
async def update_notification_template(
    template_id: str,
    template_data: NotificationTemplateUpdate,
    request: Request,
    db: Session = Depends(get_db)
):
    """Update a notification template"""
    # Admin authentication
    admin_token = request.cookies.get('admin_token')
    if not admin_token:
        raise HTTPException(status_code=403, detail="Admin access required")
    
    template = db.query(NotificationTemplate).filter(NotificationTemplate.id == template_id).first()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    
    # Update only provided fields
    update_data = template_data.dict(exclude_unset=True)
    for key, value in update_data.items():
        setattr(template, key, value)
    
    db.commit()
    db.refresh(template)
    
    return template

@api_router.delete("/admin/notification-templates/{template_id}")
async def delete_notification_template(
    template_id: str,
    request: Request,
    db: Session = Depends(get_db)
):
    """Delete a notification template"""
    # Admin authentication
    admin_token = request.cookies.get('admin_token')
    if not admin_token:
        raise HTTPException(status_code=403, detail="Admin access required")
    
    template = db.query(NotificationTemplate).filter(NotificationTemplate.id == template_id).first()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    
    # Check if template has active rules
    active_rules = db.query(NotificationRule).filter(
        NotificationRule.template_id == template_id,
        NotificationRule.enabled == True
    ).count()
    
    if active_rules > 0:
        raise HTTPException(status_code=400, detail="Cannot delete template being used by active rules")
    
    db.delete(template)
    db.commit()
    
    return {"message": "Template deleted successfully"}

# Notification Rules Management
@api_router.get("/admin/notification-rules", response_model=List[NotificationRuleResponse])
async def get_notification_rules(
    request: Request,
    db: Session = Depends(get_db)
):
    """Get all notification rules for admin dashboard"""
    # Admin authentication
    admin_token = request.cookies.get('admin_token')
    if not admin_token:
        raise HTTPException(status_code=403, detail="Admin access required")
    
    rules = db.query(NotificationRule).options(
        joinedload(NotificationRule.event),
        joinedload(NotificationRule.template)
    ).order_by(NotificationRule.priority).all()
    
    return rules

@api_router.post("/admin/notification-rules", response_model=NotificationRuleResponse)
async def create_notification_rule(
    rule_data: NotificationRuleCreate,
    request: Request,
    db: Session = Depends(get_db)
):
    """Create a new notification rule"""
    # Admin authentication
    admin_token = request.cookies.get('admin_token')
    if not admin_token:
        raise HTTPException(status_code=403, detail="Admin access required")
    
    # Get first workspace
    workspace = db.query(Workspace).first()
    if not workspace:
        raise HTTPException(status_code=400, detail="No workspace found")
    
    # Validate event exists
    event = db.query(NotificationEvent).filter(NotificationEvent.id == rule_data.event_id).first()
    if not event:
        raise HTTPException(status_code=400, detail="Event not found")
    
    # Validate template exists
    template = db.query(NotificationTemplate).filter(NotificationTemplate.id == rule_data.template_id).first()
    if not template:
        raise HTTPException(status_code=400, detail="Template not found")
    
    # Validate channel and provider match
    if template.channel != rule_data.channel or template.provider != rule_data.provider:
        raise HTTPException(status_code=400, detail="Template channel/provider must match rule configuration")
    
    new_rule = NotificationRule(
        workspace_id=workspace.id,
        **rule_data.dict()
    )
    
    db.add(new_rule)
    db.commit()
    db.refresh(new_rule)
    
    return new_rule

@api_router.put("/admin/notification-rules/{rule_id}", response_model=NotificationRuleResponse)
async def update_notification_rule(
    rule_id: str,
    rule_data: NotificationRuleUpdate,
    request: Request,
    db: Session = Depends(get_db)
):
    """Update a notification rule"""
    # Admin authentication
    admin_token = request.cookies.get('admin_token')
    if not admin_token:
        raise HTTPException(status_code=403, detail="Admin access required")
    
    rule = db.query(NotificationRule).filter(NotificationRule.id == rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Rule not found")
    
    # Update only provided fields
    update_data = rule_data.dict(exclude_unset=True)
    for key, value in update_data.items():
        setattr(rule, key, value)
    
    db.commit()
    db.refresh(rule)
    
    return rule

@api_router.delete("/admin/notification-rules/{rule_id}")
async def delete_notification_rule(
    rule_id: str,
    request: Request,
    db: Session = Depends(get_db)
):
    """Delete a notification rule"""
    # Admin authentication
    admin_token = request.cookies.get('admin_token')
    if not admin_token:
        raise HTTPException(status_code=403, detail="Admin access required")
    
    rule = db.query(NotificationRule).filter(NotificationRule.id == rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Rule not found")
    
    db.delete(rule)
    db.commit()
    
    return {"message": "Rule deleted successfully"}

# Notification Messages Log
@api_router.get("/admin/notification-messages", response_model=List[NotificationMessageResponse])
async def get_notification_messages(
    request: Request,
    db: Session = Depends(get_db),
    limit: int = 50,
    offset: int = 0,
    event_key: Optional[str] = None,
    provider: Optional[str] = None,
    status: Optional[str] = None
):
    """Get notification messages log with filters"""
    # Admin authentication
    admin_token = request.cookies.get('admin_token')
    if not admin_token:
        raise HTTPException(status_code=403, detail="Admin access required")
    
    query = db.query(NotificationMessage)
    
    # Apply filters
    if event_key:
        query = query.filter(NotificationMessage.event_key == event_key)
    if provider:
        query = query.filter(NotificationMessage.provider == provider)
    if status:
        query = query.filter(NotificationMessage.status == status)
    
    messages = query.order_by(NotificationMessage.created_at.desc()).limit(limit).offset(offset).all()
    
    return messages

# Core Notification API (This one keeps user authentication as it's for application use)
@api_router.post("/notify", response_model=NotifyResponse)
async def send_notification(
    notify_data: NotifyRequest,
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Send notification based on notification matrix rules"""
    user = get_current_user_unified(request, credentials, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # Get rules for the event ordered by priority
    rules = db.query(NotificationRule).filter(
        NotificationRule.workspace_id == notify_data.workspace_id,
        NotificationRule.enabled == True
    ).join(NotificationEvent).filter(
        NotificationEvent.event_key == notify_data.event_key,
        NotificationEvent.is_active == True
    ).order_by(NotificationRule.priority).all()
    
    if not rules:
        raise HTTPException(status_code=404, detail=f"No active rules found for event: {notify_data.event_key}")
    
    # Pick first enabled rule (highest priority)
    rule = rules[0]
    
    # Get template
    template = db.query(NotificationTemplate).filter(
        NotificationTemplate.id == rule.template_id,
        NotificationTemplate.is_active == True
    ).first()
    
    if not template:
        raise HTTPException(status_code=404, detail="Template not found or inactive")
    
    # Validate required fields
    missing_fields = []
    for field in template.required_fields:
        if field not in notify_data.payload:
            missing_fields.append(field)
    
    if missing_fields:
        raise HTTPException(status_code=400, detail=f"Missing required fields: {missing_fields}")
    
    # Create message record
    message = NotificationMessage(
        workspace_id=notify_data.workspace_id,
        event_key=notify_data.event_key,
        user_id=notify_data.user_id,
        recipient=notify_data.recipient,
        channel=rule.channel,
        provider=rule.provider,
        template_identifier=template.template_identifier,
        payload_json=notify_data.payload,
        status="queued"
    )
    
    db.add(message)
    db.commit()
    db.refresh(message)
    
    # Send notification based on provider
    try:
        success = await send_notification_via_provider(
            provider=rule.provider,
            channel=rule.channel,
            recipient=notify_data.recipient,
            template_id=template.template_identifier,
            payload=notify_data.payload,
            db=db
        )
        
        if success:
            message.status = "sent"
            message.sent_at = datetime.now(timezone.utc)
        else:
            message.status = "failed"
            message.error_message = "Provider sending failed"
            
    except Exception as e:
        message.status = "failed"
        message.error_message = str(e)
    
    db.commit()
    
    return NotifyResponse(
        success=message.status == "sent",
        message=f"Notification {message.status}",
        notification_id=message.id
    )

async def send_notification_via_provider(provider: str, channel: str, recipient: str, template_id: str, payload: Dict[str, Any], db: Session) -> bool:
    """Send notification via specific provider"""
    try:
        if provider == "sendgrid" and channel == "email":
            return await send_sendgrid_notification(recipient, template_id, payload, db)
        elif provider == "twilio_sms" and channel == "sms":
            return await send_twilio_notification(recipient, template_id, payload, db)
        elif provider == "gallabox" and channel == "whatsapp":
            return await send_gallabox_notification(recipient, template_id, payload, db)
        else:
            print(f"❌ Unsupported provider/channel combination: {provider}/{channel}")
            return False
    except Exception as e:
        print(f"❌ Provider sending error: {e}")
        return False

async def send_sendgrid_notification(recipient: str, template_id: str, payload: Dict[str, Any], db: Session) -> bool:
    """Send email notification via SendGrid"""
    try:
        # Get SendGrid API key from admin settings
        sendgrid_key = db.query(AdminSetting).filter(AdminSetting.key == "SENDGRID_API_KEY").first()
        sender_email = db.query(AdminSetting).filter(AdminSetting.key == "SENDER_EMAIL").first()
        
        if not sendgrid_key or not sendgrid_key.value:
            print("❌ SendGrid API key not configured")
            return False
            
        if not sender_email or not sender_email.value:
            sender_email_val = "noreply@taskchime.com"
        else:
            sender_email_val = sender_email.value
        
        # Use template_id if it's not the default "ABCD"
        if template_id != "ABCD":
            # Use SendGrid dynamic template
            sg = SendGridAPIClient(api_key=sendgrid_key.value)
            message = Mail(
                from_email=sender_email_val,
                to_emails=recipient
            )
            message.template_id = template_id
            message.dynamic_template_data = payload
            
            response = sg.send(message)
            return response.status_code in [200, 201, 202]
        else:
            # Use default template with HTML content
            import requests
            
            # Get HTML template from payload or use default
            html_content = payload.get('html_content', f"""
            <h2>{payload.get('subject', 'Notification from TaskChime')}</h2>
            <p>Hello {payload.get('user_name', 'there')},</p>
            <p>{payload.get('message', 'You have a new notification from TaskChime.')}</p>
            <p>Best regards,<br>TaskChime Team</p>
            """)
            
            url = "https://api.sendgrid.com/v3/mail/send"
            headers = {
                "Authorization": f"Bearer {sendgrid_key.value}",
                "Content-Type": "application/json"
            }
            
            data = {
                "personalizations": [{
                    "to": [{"email": recipient}],
                    "subject": payload.get('subject', 'Notification from TaskChime')
                }],
                "from": {"email": sender_email_val, "name": "TaskChime"},
                "content": [{
                    "type": "text/html",
                    "value": html_content
                }]
            }
            
            response = requests.post(url, headers=headers, json=data)
            return response.status_code in [200, 201, 202]
            
    except Exception as e:
        print(f"❌ SendGrid sending error: {e}")
        return False

async def send_twilio_notification(recipient: str, template_id: str, payload: Dict[str, Any], db: Session) -> bool:
    """Send SMS notification via Twilio"""
    try:
        # Get Twilio credentials from admin settings
        account_sid = db.query(AdminSetting).filter(AdminSetting.key == "TWILIO_ACCOUNT_SID").first()
        auth_token = db.query(AdminSetting).filter(AdminSetting.key == "TWILIO_AUTH_TOKEN").first()
        phone_number = db.query(AdminSetting).filter(AdminSetting.key == "TWILIO_PHONE_NUMBER").first()
        
        if not all([account_sid, auth_token, phone_number]) or not all([account_sid.value, auth_token.value, phone_number.value]):
            print("❌ Twilio credentials not fully configured")
            return False
        
        import requests
        from requests.auth import HTTPBasicAuth
        
        # Create message content
        message_body = payload.get('message', f"Hello {payload.get('user_name', 'there')}, you have a notification from TaskChime.")
        
        url = f"https://api.twilio.com/2010-04-01/Accounts/{account_sid.value}/Messages.json"
        
        response = requests.post(
            url,
            auth=HTTPBasicAuth(account_sid.value, auth_token.value),
            data={
                'From': phone_number.value,
                'To': recipient,
                'Body': message_body
            }
        )
        
        return response.status_code == 201
        
    except Exception as e:
        print(f"❌ Twilio sending error: {e}")
        return False

async def send_gallabox_notification(recipient: str, template_id: str, payload: Dict[str, Any], db: Session) -> bool:
    """Send WhatsApp notification via Gallabox"""
    try:
        # Get Gallabox credentials from admin settings
        api_key = db.query(AdminSetting).filter(AdminSetting.key == "GALABOX_API_KEY").first()
        api_url = db.query(AdminSetting).filter(AdminSetting.key == "GALABOX_API_URL").first()
        
        if not api_key or not api_key.value:
            print("❌ Gallabox API key not configured")
            return False
        
        # Format recipient phone number for WhatsApp
        phone_number = recipient.replace('+', '').replace(' ', '').replace('-', '')
        if not phone_number.startswith('91') and len(phone_number) == 10:  # Add India country code if missing
            phone_number = '91' + phone_number
        
        # Build Gallabox API request
        url = api_url.value if api_url and api_url.value else "https://server.gallabox.com/devapi/messages/whatsapp"
        headers = {
            'apikey': api_key.value,
            'Content-Type': 'application/json'
        }
        
        # Use template_id as template name for Gallabox
        data = {
            'channelId': phone_number,
            'channelType': 'whatsapp',
            'templateName': template_id,
            'templateLanguage': 'en',
            'ttl': 30,
            'params': payload.get('template_params', payload)  # Use template_params if available
        }
        
        import requests
        response = requests.post(url, json=data, headers=headers, timeout=30)
        
        if response.status_code == 200:
            print(f"✅ Gallabox WhatsApp sent to {recipient} using template {template_id}")
            return True
        else:
            print(f"❌ Gallabox failed: {response.status_code} - {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Gallabox sending error: {e}")
        return False

# Notification Matrix Dashboard Stats
@api_router.get("/admin/notification-template-variables")
async def get_notification_template_variables(
    request: Request,
    db: Session = Depends(get_db)
):
    """Get available template variables for each event type"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Not authenticated as admin")
    
    template_variables = get_event_template_variables()
    return template_variables

@api_router.get("/admin/notification-stats")
async def get_notification_stats(
    request: Request,
    db: Session = Depends(get_db)
):
    """Get notification system dashboard stats"""
    # Admin authentication
    admin_token = request.cookies.get('admin_token')
    if not admin_token:
        raise HTTPException(status_code=403, detail="Admin access required")
    
    # Get counts
    total_events = db.query(NotificationEvent).count()
    active_events = db.query(NotificationEvent).filter(NotificationEvent.is_active == True).count()
    total_templates = db.query(NotificationTemplate).count()
    active_templates = db.query(NotificationTemplate).filter(NotificationTemplate.is_active == True).count()
    total_rules = db.query(NotificationRule).count()
    active_rules = db.query(NotificationRule).filter(NotificationRule.enabled == True).count()
    
    # Recent messages (last 20)
    recent_messages = db.query(NotificationMessage).order_by(
        NotificationMessage.created_at.desc()
    ).limit(20).all()
    
    # Message stats by status
    message_stats = db.query(
        NotificationMessage.status,
        func.count(NotificationMessage.id).label('count')
    ).group_by(NotificationMessage.status).all()
    
    status_counts = {status: count for status, count in message_stats}
    
    return {
        "events": {"total": total_events, "active": active_events},
        "templates": {"total": total_templates, "active": active_templates},
        "rules": {"total": total_rules, "active": active_rules},
        "recent_messages": [NotificationMessageResponse.from_orm(msg) for msg in recent_messages],
        "message_status_counts": status_counts,
        "last_updated": datetime.now(timezone.utc).isoformat()
    }

# Health check
# Zoho Billing API Endpoints

@api_router.post("/zoho-billing/create-subscription")
async def create_zoho_subscription(
    request: SubscriptionCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create Zoho Billing subscription"""
    try:
        # Get user's active workspace
        member = db.query(Member).filter(
            Member.user_id == user.id,
            Member.role == RoleEnum.ADMIN,
            Member.status == StatusEnum.ACTIVE
        ).first()
        
        if not member:
            raise HTTPException(status_code=403, detail="Only workspace admins can create subscriptions")
        
        workspace = db.query(Workspace).filter(Workspace.id == member.workspace_id).first()
        if not workspace:
            raise HTTPException(status_code=404, detail="Workspace not found")
        
        # Create Zoho subscription
        subscription = create_zoho_billing_subscription(
            workspace_id=workspace.id,
            user_email=user.email,
            plan=request.plan
        )
        
        return {
            "success": True,
            "subscription_id": subscription.get('subscription_id'),
            "hosted_page_url": subscription.get('hosted_page_url'),
            "message": "Zoho Billing subscription created successfully"
        }
        
    except Exception as e:
        print(f"Error creating Zoho subscription: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Test Notification Endpoints (Admin Only)
@api_router.post("/admin/test-notifications")
async def test_notification_sending(
    request: Request,
    db: Session = Depends(get_db)
):
    """Test notification system by sending sample notifications"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Not authenticated as admin")
    
    try:
        # Get first workspace for testing
        workspace = db.query(Workspace).first()
        if not workspace or not workspace.owner:
            raise HTTPException(status_code=404, detail="No workspace found for testing")
        
        # Test different notification types
        test_notifications = [
            {
                "event_key": "PAYMENT_SUCCESS",
                "payload": {
                    "user_name": workspace.owner.name,
                    "workspace_name": workspace.name,
                    "amount": "$20.00",
                    "plan_name": "Pro Plan"
                }
            },
            {
                "event_key": "TRIAL_ENDING",
                "payload": {
                    "user_name": workspace.owner.name,
                    "workspace_name": workspace.name,
                    "days_remaining": "3",
                    "upgrade_url": f"{os.environ.get('FRONTEND_URL', 'https://taskchime.com')}/workspace/{workspace.id}/upgrade"
                }
            },
            {
                "event_key": "SYSTEM_MAINTENANCE",
                "payload": {
                    "user_name": workspace.owner.name,
                    "maintenance_start": "2024-01-15 02:00 UTC",
                    "maintenance_end": "2024-01-15 04:00 UTC",
                    "description": "Scheduled database maintenance",
                    "impact": "2-hour downtime expected"
                }
            }
        ]
        
        results = []
        for test in test_notifications:
            try:
                trigger_notification_async(
                    workspace_id=workspace.id,
                    event_key=test["event_key"],
                    user_id=workspace.owner.id,
                    recipient=workspace.owner.email,
                    payload=test["payload"]
                )
                results.append(f"✅ {test['event_key']}: Triggered successfully")
            except Exception as e:
                results.append(f"❌ {test['event_key']}: {str(e)}")
        
        return {
            "success": True,
            "message": "Test notifications triggered",
            "results": results,
            "test_recipient": workspace.owner.email
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Test failed: {str(e)}")

@api_router.post("/admin/test-providers")
async def test_notification_providers(
    request: Request,
    db: Session = Depends(get_db)
):
    """Test individual notification providers (SendGrid, Gallabox, Twilio)"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Not authenticated as admin")
    
    try:
        results = {}
        test_payload = {
            "user_name": "Test User",
            "message": "This is a test notification from TaskChime notification system.",
            "workspace_name": "Test Workspace"
        }
        
        # Test SendGrid
        try:
            sendgrid_result = await send_sendgrid_notification(
                recipient="admin@taskchime.com",  # Use admin email for testing
                template_id="ABCD",  # Use default template
                payload=test_payload,
                db=db
            )
            results["sendgrid"] = "✅ Success" if sendgrid_result else "❌ Failed - Check API key and configuration"
        except Exception as e:
            results["sendgrid"] = f"❌ Error: {str(e)}"
        
        # Test Twilio SMS
        try:
            twilio_result = await send_twilio_notification(
                recipient="+1234567890",  # Test phone number
                template_id="ABCD",
                payload=test_payload,
                db=db
            )
            results["twilio_sms"] = "✅ Success" if twilio_result else "❌ Failed - Check credentials and phone number"
        except Exception as e:
            results["twilio_sms"] = f"❌ Error: {str(e)}"
        
        # Test Gallabox WhatsApp
        try:
            gallabox_result = await send_gallabox_notification(
                recipient="+1234567890",  # Test WhatsApp number
                template_id="ABCD",
                payload=test_payload,
                db=db
            )
            results["gallabox"] = "✅ Success" if gallabox_result else "❌ Failed - Check API key and configuration"
        except Exception as e:
            results["gallabox"] = f"❌ Error: {str(e)}"
        
        return {
            "success": True,
            "message": "Provider tests completed",
            "results": results,
            "note": "Check provider configurations in Payment Settings if any tests failed"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Provider test failed: {str(e)}")

@api_router.post("/admin/send-maintenance-notification")
async def send_maintenance_notification(
    maintenance_data: dict,
    request: Request,
    db: Session = Depends(get_db)
):
    """Send system maintenance notification to all users"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Not authenticated as admin")
    
    try:
        send_system_maintenance_notification(db, maintenance_data)
        return {
            "success": True,
            "message": "Maintenance notifications sent to all workspace owners"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to send maintenance notifications: {str(e)}")

@api_router.get("/admin/notification-provider-status")
async def get_notification_provider_status(
    request: Request,
    db: Session = Depends(get_db)
):
    """Check configuration status of all notification providers"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Not authenticated as admin")
    
    try:
        status = {}
        
        # Check SendGrid configuration
        sendgrid_key = db.query(AdminSetting).filter(AdminSetting.key == "SENDGRID_API_KEY").first()
        sender_email = db.query(AdminSetting).filter(AdminSetting.key == "SENDER_EMAIL").first()
        status["sendgrid"] = {
            "configured": bool(sendgrid_key and sendgrid_key.value),
            "api_key_set": bool(sendgrid_key and sendgrid_key.value),
            "sender_email_set": bool(sender_email and sender_email.value),
            "sender_email": sender_email.value if sender_email else "noreply@taskchime.com"
        }
        
        # Check Twilio configuration
        twilio_sid = db.query(AdminSetting).filter(AdminSetting.key == "TWILIO_ACCOUNT_SID").first()
        twilio_token = db.query(AdminSetting).filter(AdminSetting.key == "TWILIO_AUTH_TOKEN").first()
        twilio_phone = db.query(AdminSetting).filter(AdminSetting.key == "TWILIO_PHONE_NUMBER").first()
        status["twilio"] = {
            "configured": all([twilio_sid and twilio_sid.value, twilio_token and twilio_token.value, twilio_phone and twilio_phone.value]),
            "account_sid_set": bool(twilio_sid and twilio_sid.value),
            "auth_token_set": bool(twilio_token and twilio_token.value),
            "phone_number_set": bool(twilio_phone and twilio_phone.value)
        }
        
        # Check Gallabox configuration
        gallabox_key = db.query(AdminSetting).filter(AdminSetting.key == "GALABOX_API_KEY").first()
        gallabox_url = db.query(AdminSetting).filter(AdminSetting.key == "GALABOX_API_URL").first()
        status["gallabox"] = {
            "configured": bool(gallabox_key and gallabox_key.value),
            "api_key_set": bool(gallabox_key and gallabox_key.value),
            "api_url_set": bool(gallabox_url and gallabox_url.value),
            "api_url": gallabox_url.value if gallabox_url else "https://api.gallabox.com/v1/messages"
        }
        
        return {
            "success": True,
            "providers": status,
            "overall_status": {
                "total_providers": 3,
                "configured_providers": sum(1 for p in status.values() if p["configured"]),
                "needs_configuration": [k for k, v in status.items() if not v["configured"]]
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to check provider status: {str(e)}")

# Zoho Billing Webhook (Restored)
@api_router.post("/webhook/zoho-billing")
async def zoho_billing_webhook(request: Request, db: Session = Depends(get_db)):
    """Handle Zoho Billing webhook events"""
    try:
        webhook_data = await request.json()
        
        # Process webhook
        handle_zoho_billing_webhook(webhook_data)
        
        return {"status": "success", "message": "Webhook processed successfully"}
        
    except Exception as e:
        print(f"Error processing Zoho webhook: {e}")
        raise HTTPException(status_code=500, detail="Failed to process webhook")

@api_router.get("/zoho-billing/plans")
async def get_zoho_billing_plans(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get available Zoho Billing plans with pricing"""
    try:
        plans = []
        for plan_name in ["FREE", "PRO", "PREMIUM"]:
            plan_info = get_plan_limits(plan_name, db)
            # Convert back to user-friendly names for display
            display_name = {"FREE": "Free", "PRO": "Pro", "PREMIUM": "Premium"}[plan_name]
            plans.append({
                "name": display_name,
                "plan_code": plan_info["zoho_plan_code"],
                "monthly_price": plan_info["monthly_price"],
                "max_members": plan_info["max_members"],
                "max_tasks": plan_info["max_tasks_per_workspace"],
                "analytics": plan_info["analytics"],
                "zoho_billing_enabled": plan_info["zoho_billing_enabled"]
            })
        
        return plans
        
    except Exception as e:
        print(f"Error fetching Zoho plans: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch plans")

# Task Template API Endpoints

@api_router.get("/task-templates/categories", response_model=List[str])
async def get_template_categories(
    workspace_id: Optional[str] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get all task template categories"""
    try:
        # For now, return global categories regardless of workspace preference
        categories = db.query(TaskTemplate.category).filter(
            TaskTemplate.is_global == True,
            TaskTemplate.is_active == True
        ).distinct().all()
        
        return [cat[0] for cat in categories]
    except Exception as e:
        print(f"Error fetching template categories: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch template categories")

@api_router.get("/task-templates/subcategories", response_model=List[str])
async def get_template_subcategories(
    category: str,
    workspace_id: Optional[str] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get subcategories for a specific category"""
    try:
        subcategories = db.query(TaskTemplate.subcategory).filter(
            TaskTemplate.category == category,
            TaskTemplate.is_global == True,
            TaskTemplate.is_active == True
        ).distinct().all()
        
        return [subcat[0] for subcat in subcategories]
    except Exception as e:
        print(f"Error fetching template subcategories: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch template subcategories")

@api_router.get("/task-templates", response_model=List[TaskTemplateResponse])
async def get_task_templates(
    category: Optional[str] = None,
    subcategory: Optional[str] = None,
    workspace_id: Optional[str] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get task templates filtered by category and subcategory"""
    try:
        query = db.query(TaskTemplate).filter(TaskTemplate.is_active == True)
        
        # For now, use global templates regardless of workspace preference
        query = query.filter(TaskTemplate.is_global == True)
        
        if category:
            query = query.filter(TaskTemplate.category == category)
        if subcategory:
            query = query.filter(TaskTemplate.subcategory == subcategory)
        
        templates = query.order_by(TaskTemplate.category, TaskTemplate.subcategory, TaskTemplate.template_name).all()
        return templates
    except Exception as e:
        print(f"Error fetching task templates: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch task templates")

@api_router.get("/task-templates/{template_id}", response_model=TaskTemplateResponse)
async def get_task_template(
    template_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get a specific task template by ID"""
    try:
        template = db.query(TaskTemplate).filter(
            TaskTemplate.id == template_id,
            TaskTemplate.is_active == True
        ).first()
        
        if not template:
            raise HTTPException(status_code=404, detail="Task template not found")
        
        return template
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error fetching task template: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch task template")

@api_router.post("/task-templates", response_model=TaskTemplateResponse)
async def create_task_template(
    template_data: TaskTemplateCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new task template (workspace-specific)"""
    try:
        # Only allow creating workspace-specific templates
        if not template_data.workspace_id:
            raise HTTPException(status_code=400, detail="Workspace ID is required for custom templates")
        
        # Verify user has access to the workspace
        workspace = db.query(Workspace).filter(Workspace.id == template_data.workspace_id).first()
        if not workspace:
            raise HTTPException(status_code=404, detail="Workspace not found")
        
        member = db.query(Member).filter(
            Member.workspace_id == template_data.workspace_id,
            Member.user_id == user.id,
            Member.status == StatusEnum.ACTIVE
        ).first()
        if not member or member.role not in [RoleEnum.ADMIN, RoleEnum.MANAGER]:
            raise HTTPException(status_code=403, detail="Insufficient permissions to create templates")
        
        new_template = TaskTemplate(
            workspace_id=template_data.workspace_id,
            category=template_data.category,
            subcategory=template_data.subcategory,
            template_name=template_data.template_name,
            default_title=template_data.default_title,
            default_description=template_data.default_description,
            default_priority=template_data.default_priority,
            is_global=False,  # Workspace-specific template
            is_active=True
        )
        
        db.add(new_template)
        db.commit()
        db.refresh(new_template)
        
        return new_template
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        print(f"Error creating task template: {e}")
        raise HTTPException(status_code=500, detail="Failed to create task template")

@api_router.put("/task-templates/{template_id}", response_model=TaskTemplateResponse)
async def update_task_template(
    template_id: str,
    template_data: TaskTemplateUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update a task template (only workspace-specific templates)"""
    try:
        template = db.query(TaskTemplate).filter(TaskTemplate.id == template_id).first()
        if not template:
            raise HTTPException(status_code=404, detail="Task template not found")
        
        # Only allow updating workspace-specific templates
        if template.is_global:
            raise HTTPException(status_code=403, detail="Cannot modify global templates")
        
        # Verify user has access to the workspace
        if template.workspace_id:
            member = db.query(Member).filter(
                Member.workspace_id == template.workspace_id,
                Member.user_id == user.id,
                Member.status == StatusEnum.ACTIVE
            ).first()
            if not member or member.role not in [RoleEnum.ADMIN, RoleEnum.MANAGER]:
                raise HTTPException(status_code=403, detail="Insufficient permissions to update templates")
        
        # Update fields
        for field, value in template_data.dict(exclude_unset=True).items():
            setattr(template, field, value)
        
        db.commit()
        db.refresh(template)
        
        return template
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        print(f"Error updating task template: {e}")
        raise HTTPException(status_code=500, detail="Failed to update task template")

@api_router.delete("/task-templates/{template_id}")
async def delete_task_template(
    template_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a task template (only workspace-specific templates)"""
    try:
        template = db.query(TaskTemplate).filter(TaskTemplate.id == template_id).first()
        if not template:
            raise HTTPException(status_code=404, detail="Task template not found")
        
        # Only allow deleting workspace-specific templates
        if template.is_global:
            raise HTTPException(status_code=403, detail="Cannot delete global templates")
        
        # Verify user has access to the workspace
        if template.workspace_id:
            member = db.query(Member).filter(
                Member.workspace_id == template.workspace_id,
                Member.user_id == user.id,
                Member.status == StatusEnum.ACTIVE
            ).first()
            if not member or member.role not in [RoleEnum.ADMIN, RoleEnum.MANAGER]:
                raise HTTPException(status_code=403, detail="Insufficient permissions to delete templates")
        
        db.delete(template)
        db.commit()
        
        return {"message": "Task template deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        print(f"Error deleting task template: {e}")
        raise HTTPException(status_code=500, detail="Failed to delete task template")

# Workspace Template Management Endpoints

@api_router.get("/workspace-templates", response_model=List[TaskTemplateResponse])
async def get_workspace_templates(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get workspace-specific templates for current user's workspaces"""
    try:
        # Get user's workspaces
        memberships = db.query(Member).filter(Member.user_id == user.id).all()
        workspace_ids = [m.workspace_id for m in memberships]
        
        # Get workspace-specific templates
        templates = db.query(TaskTemplate).filter(
            TaskTemplate.workspace_id.in_(workspace_ids),
            TaskTemplate.is_global == False,
            TaskTemplate.is_active == True
        ).all()
        
        return templates
        
    except Exception as e:
        print(f"Error fetching workspace templates: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch workspace templates")

@api_router.post("/workspace-templates", response_model=TaskTemplateResponse)
async def create_workspace_template(
    template_data: TaskTemplateCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a workspace-specific template"""
    try:
        # Validate workspace access
        if not template_data.workspace_id:
            raise HTTPException(status_code=400, detail="Workspace ID is required for workspace templates")
        
        workspace = db.query(Workspace).filter(Workspace.id == template_data.workspace_id).first()
        if not workspace:
            raise HTTPException(status_code=404, detail="Workspace not found")
        
        # Check if user is member of workspace
        membership = db.query(Member).filter(
            Member.workspace_id == template_data.workspace_id,
            Member.user_id == user.id
        ).first()
        
        if not membership:
            raise HTTPException(status_code=403, detail="Access denied to workspace")
        
        # Create template
        new_template = TaskTemplate(
            workspace_id=template_data.workspace_id,
            category=template_data.category,
            subcategory=template_data.subcategory,
            template_name=template_data.template_name,
            default_title=template_data.default_title,
            default_description=template_data.default_description,
            default_priority=template_data.default_priority,
            is_global=False,
            is_active=True
        )
        
        db.add(new_template)
        db.commit()
        db.refresh(new_template)
        
        return new_template
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        print(f"Error creating workspace template: {e}")
        raise HTTPException(status_code=500, detail="Failed to create workspace template")

@api_router.get("/workspace-template-preferences", response_model=List[WorkspaceTemplatePreferenceResponse])
async def get_workspace_template_preferences(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get template preferences for all user's workspaces"""
    try:
        # Get user's workspaces
        memberships = db.query(Member).filter(Member.user_id == user.id).all()
        preferences = []
        
        for membership in memberships:
            workspace = membership.workspace
            preference = db.query(WorkspaceTemplatePreference).filter(
                WorkspaceTemplatePreference.workspace_id == workspace.id
            ).first()
            
            if not preference:
                # Create default preference
                preference = WorkspaceTemplatePreference(
                    workspace_id=workspace.id,
                    use_global_templates=True
                )
                db.add(preference)
                db.commit()
                db.refresh(preference)
            
            preferences.append({
                "id": preference.id,
                "workspace_id": preference.workspace_id,
                "workspace_name": workspace.name,
                "use_global_templates": preference.use_global_templates,
                "created_at": preference.created_at,
                "updated_at": preference.updated_at
            })
        
        return preferences
        
    except Exception as e:
        print(f"Error fetching workspace template preferences: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch template preferences")

@api_router.post("/workspace-template-preferences", response_model=WorkspaceTemplatePreferenceResponse)
async def create_workspace_template_preference(
    preference_data: WorkspaceTemplatePreferenceUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create or update workspace template preference"""
    try:
        # Get user's first workspace if no workspace_id provided
        membership = db.query(Member).filter(Member.user_id == user.id).first()
        if not membership:
            raise HTTPException(status_code=404, detail="No workspace found for user")
        
        workspace_id = membership.workspace_id
        
        # Check if preference exists
        preference = db.query(WorkspaceTemplatePreference).filter(
            WorkspaceTemplatePreference.workspace_id == workspace_id
        ).first()
        
        if preference:
            # Update existing
            preference.use_global_templates = preference_data.use_global_templates
        else:
            # Create new
            preference = WorkspaceTemplatePreference(
                workspace_id=workspace_id,
                use_global_templates=preference_data.use_global_templates
            )
            db.add(preference)
        
        db.commit()
        db.refresh(preference)
        
        return {
            "id": preference.id,
            "workspace_id": preference.workspace_id,
            "use_global_templates": preference.use_global_templates,
            "created_at": preference.created_at,
            "updated_at": preference.updated_at
        }
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        print(f"Error creating/updating workspace template preference: {e}")
        raise HTTPException(status_code=500, detail="Failed to update template preference")

# Workspace Template Preference Endpoints

@api_router.get("/workspaces/{workspace_slug}/template-preference", response_model=WorkspaceTemplatePreferenceResponse)
async def get_workspace_template_preference(
    workspace_slug: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get workspace template preference (global vs custom)"""
    try:
        # Get workspace
        workspace = db.query(Workspace).filter(Workspace.slug == workspace_slug).first()
        if not workspace:
            raise HTTPException(status_code=404, detail="Workspace not found")
        
        # Verify user has access
        member = db.query(Member).filter(
            Member.workspace_id == workspace.id,
            Member.user_id == user.id,
            Member.status == StatusEnum.ACTIVE
        ).first()
        if not member:
            raise HTTPException(status_code=403, detail="Access denied to workspace")
        
        # Get or create preference
        preference = db.query(WorkspaceTemplatePreference).filter(
            WorkspaceTemplatePreference.workspace_id == workspace.id
        ).first()
        
        if not preference:
            # Create default preference
            preference = WorkspaceTemplatePreference(
                workspace_id=workspace.id,
                use_global_templates=True
            )
            db.add(preference)
            db.commit()
            db.refresh(preference)
        
        return preference
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error fetching workspace template preference: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch template preference")

@api_router.put("/workspaces/{workspace_slug}/template-preference", response_model=WorkspaceTemplatePreferenceResponse)
async def update_workspace_template_preference(
    workspace_slug: str,
    preference_data: WorkspaceTemplatePreferenceUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update workspace template preference (admin only)"""
    try:
        # Get workspace
        workspace = db.query(Workspace).filter(Workspace.slug == workspace_slug).first()
        if not workspace:
            raise HTTPException(status_code=404, detail="Workspace not found")
        
        # Verify user is admin
        member = db.query(Member).filter(
            Member.workspace_id == workspace.id,
            Member.user_id == user.id,
            Member.status == StatusEnum.ACTIVE
        ).first()
        if not member or member.role != RoleEnum.ADMIN:
            raise HTTPException(status_code=403, detail="Only workspace admins can change template preferences")
        
        # Get or create preference
        preference = db.query(WorkspaceTemplatePreference).filter(
            WorkspaceTemplatePreference.workspace_id == workspace.id
        ).first()
        
        if not preference:
            preference = WorkspaceTemplatePreference(
                workspace_id=workspace.id,
                use_global_templates=preference_data.use_global_templates
            )
            db.add(preference)
        else:
            preference.use_global_templates = preference_data.use_global_templates
        
        db.commit()
        db.refresh(preference)
        
        return preference
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        print(f"Error updating workspace template preference: {e}")
        raise HTTPException(status_code=500, detail="Failed to update template preference")

@api_router.get("/health")
async def health_check():
    return {"status": "healthy", "service": "taskchime-api"}

# ==================== SPECIAL UPDATES & CONTACT MANAGEMENT ENDPOINTS ====================

# Contact List Management (Premium Feature)
@api_router.get("/user/contacts", response_model=List[ContactResponse])
async def get_user_contacts(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get user's contact list for special updates"""
    contacts = db.query(ContactList).filter(
        ContactList.user_id == user.id,
        ContactList.is_active == True
    ).order_by(ContactList.name).all()
    
    return contacts

@api_router.post("/user/contacts", response_model=ContactResponse)
async def create_contact(
    contact_data: ContactCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new contact for special updates"""
    # Validate that at least email or WhatsApp is provided
    if not contact_data.email and not contact_data.whatsapp:
        raise HTTPException(status_code=400, detail="Either email or WhatsApp number is required")
    
    # Check for duplicate contact name
    existing_contact = db.query(ContactList).filter(
        ContactList.user_id == user.id,
        ContactList.name == contact_data.name,
        ContactList.is_active == True
    ).first()
    
    if existing_contact:
        raise HTTPException(status_code=400, detail="Contact with this name already exists")
    
    contact = ContactList(
        user_id=user.id,
        name=contact_data.name,
        email=contact_data.email,
        whatsapp=contact_data.whatsapp
    )
    
    db.add(contact)
    db.commit()
    db.refresh(contact)
    
    return contact

@api_router.put("/user/contacts/{contact_id}", response_model=ContactResponse)
async def update_contact(
    contact_id: str,
    contact_data: ContactUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update a contact"""
    contact = db.query(ContactList).filter(
        ContactList.id == contact_id,
        ContactList.user_id == user.id
    ).first()
    
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")
    
    # Update fields
    for field, value in contact_data.dict(exclude_unset=True).items():
        setattr(contact, field, value)
    
    # Validate that at least email or WhatsApp is provided
    if not contact.email and not contact.whatsapp:
        raise HTTPException(status_code=400, detail="Either email or WhatsApp number is required")
    
    db.commit()
    db.refresh(contact)
    
    return contact

@api_router.delete("/user/contacts/{contact_id}")
async def delete_contact(
    contact_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a contact"""
    contact = db.query(ContactList).filter(
        ContactList.id == contact_id,
        ContactList.user_id == user.id
    ).first()
    
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")
    
    # Soft delete
    contact.is_active = False
    db.commit()
    
    return {"message": "Contact deleted successfully"}

# Special Update Recipients Management (Premium Feature)
@api_router.get("/tasks/{task_id}/special-recipients", response_model=List[SpecialUpdateRecipient])
async def get_task_special_recipients(
    task_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get special update recipients for a task (Premium feature)"""
    # Get task and verify permissions
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    # Check if user is task creator or assignee
    is_creator = task.created_by_user_id == user.id
    is_assignee = any(assignee.assignee_user_id == user.id for assignee in task.assignees)
    
    if not (is_creator or is_assignee):
        raise HTTPException(status_code=403, detail="Only task creator or assignees can view special recipients")
    
    # Check if workspace has Premium plan
    workspace = db.query(Workspace).filter(Workspace.id == task.workspace_id).first()
    plan = db.query(WorkspacePlan).filter(
        WorkspacePlan.workspace_id == workspace.id,
        WorkspacePlan.status == PlanStatusEnum.ACTIVE
    ).first()
    
    current_plan = plan.plan.value if plan else "Free"
    if current_plan != "Premium":
        raise HTTPException(
            status_code=403, 
            detail="Special Updates is a Premium feature. Upgrade to Premium to access this feature."
        )
    
    # Parse special update recipients
    if task.special_update_recipients:
        try:
            recipients_data = json.loads(task.special_update_recipients)
            return [SpecialUpdateRecipient(**recipient) for recipient in recipients_data]
        except (json.JSONDecodeError, TypeError):
            return []
    
    return []

@api_router.post("/tasks/{task_id}/special-recipients")
async def add_task_special_recipients(
    task_id: str,
    recipients: List[SpecialUpdateRecipient],
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Add special update recipients to a task (Premium feature)"""
    # Get task and verify permissions
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    # Check if user is task creator
    if task.created_by_user_id != user.id:
        raise HTTPException(status_code=403, detail="Only task creator can manage special recipients")
    
    # Check if workspace has Premium plan
    workspace = db.query(Workspace).filter(Workspace.id == task.workspace_id).first()
    plan = db.query(WorkspacePlan).filter(
        WorkspacePlan.workspace_id == workspace.id,
        WorkspacePlan.status == PlanStatusEnum.ACTIVE
    ).first()
    
    current_plan = plan.plan.value if plan else "Free"
    if current_plan != "Premium":
        raise HTTPException(
            status_code=403, 
            detail="Special Updates is a Premium feature. Upgrade to Premium to access this feature."
        )
    
    # Update task with special recipients
    recipients_data = [recipient.dict() for recipient in recipients]
    task.special_update_recipients = json.dumps(recipients_data)
    
    db.commit()
    
    return {"message": "Special update recipients updated successfully", "recipients_count": len(recipients)}

@api_router.delete("/tasks/{task_id}/special-recipients")
async def remove_task_special_recipients(
    task_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Remove all special update recipients from a task"""
    # Get task and verify permissions
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    # Check if user is task creator
    if task.created_by_user_id != user.id:
        raise HTTPException(status_code=403, detail="Only task creator can manage special recipients")
    
    # Clear special recipients
    task.special_update_recipients = None
    db.commit()
    
    return {"message": "Special update recipients removed successfully"}

# Workspace Special Update Settings (Admin Only)
@api_router.get("/workspaces/{workspace_slug}/special-update-settings", response_model=WorkspaceSpecialUpdateSettingResponse)
async def get_workspace_special_update_settings(
    workspace_slug: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get workspace special update settings (Admin only)"""
    # Get workspace member and verify admin access
    member = get_workspace_member(workspace_slug, user, db)
    if member.role != RoleEnum.ADMIN:
        raise HTTPException(status_code=403, detail="Only workspace admins can view special update settings")
    
    # Get or create settings
    settings = db.query(WorkspaceSpecialUpdateSetting).filter(
        WorkspaceSpecialUpdateSetting.workspace_id == member.workspace_id
    ).first()
    
    if not settings:
        # Create default settings
        settings = WorkspaceSpecialUpdateSetting(
            workspace_id=member.workspace_id,
            notify_on_status_change=True,
            notify_on_priority_change=True,
            notify_on_deadline_change=True,
            notify_on_new_comments=True
        )
        db.add(settings)
        db.commit()
        db.refresh(settings)
    
    return settings

@api_router.put("/workspaces/{workspace_slug}/special-update-settings", response_model=WorkspaceSpecialUpdateSettingResponse)
async def update_workspace_special_update_settings(
    workspace_slug: str,
    settings_data: WorkspaceSpecialUpdateSettingUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update workspace special update settings (Admin only)"""
    # Get workspace member and verify admin access
    member = get_workspace_member(workspace_slug, user, db)
    if member.role != RoleEnum.ADMIN:
        raise HTTPException(status_code=403, detail="Only workspace admins can update special update settings")
    
    # Get or create settings
    settings = db.query(WorkspaceSpecialUpdateSetting).filter(
        WorkspaceSpecialUpdateSetting.workspace_id == member.workspace_id
    ).first()
    
    if not settings:
        settings = WorkspaceSpecialUpdateSetting(
            workspace_id=member.workspace_id,
            notify_on_status_change=True,
            notify_on_priority_change=True,
            notify_on_deadline_change=True,
            notify_on_new_comments=True
        )
        db.add(settings)
    
    # Update settings
    for field, value in settings_data.dict(exclude_unset=True).items():
        setattr(settings, field, value)
    
    db.commit()
    db.refresh(settings)
    
    return settings

async def send_notification(
    db: Session,
    event_key: str,
    workspace_id: str,
    recipient: str,
    payload: dict,
    user_id: str = None
):
    """Send notification based on event key and workspace rules"""
    try:
        # Get notification rules for this event
        rules = db.query(NotificationRule).join(NotificationEvent).filter(
            NotificationEvent.event_key == event_key,
            NotificationRule.workspace_id == workspace_id,
            NotificationRule.enabled == True
        ).order_by(NotificationRule.priority).all()
        
        if not rules:
            print(f"No notification rules found for event {event_key} in workspace {workspace_id}")
            return
        
        for rule in rules:
            try:
                # Get template details
                template = rule.template
                if not template or not template.is_active:
                    continue
                
                # Create notification message record
                message = NotificationMessage(
                    workspace_id=workspace_id,
                    event_key=event_key,
                    user_id=user_id,
                    recipient=recipient,
                    channel=rule.channel,
                    provider=rule.provider,
                    template_identifier=template.template_identifier,
                    payload_json=payload,
                    status="queued"
                )
                db.add(message)
                db.flush()
                
                # Send based on provider
                if rule.provider == "sendgrid" and rule.channel == "email":
                    await send_sendgrid_email(template.template_identifier, recipient, payload)
                    message.status = "sent"
                    message.sent_at = datetime.now(timezone.utc)
                    
                elif rule.provider == "gallabox" and rule.channel == "whatsapp":
                    await send_gallabox_whatsapp(template.template_identifier, recipient, payload)
                    message.status = "sent"
                    message.sent_at = datetime.now(timezone.utc)
                    
                elif rule.provider == "twilio_sms" and rule.channel == "sms":
                    await send_twilio_sms(template.template_identifier, recipient, payload)
                    message.status = "sent"
                    message.sent_at = datetime.now(timezone.utc)
                
                print(f"✅ Notification sent via {rule.provider} to {recipient}")
                
            except Exception as e:
                message.status = "failed"
                message.error_message = str(e)
                print(f"❌ Failed to send notification via {rule.provider}: {e}")
        
        db.commit()
        
    except Exception as e:
        db.rollback()
        print(f"❌ Failed to send notification for event {event_key}: {e}")

async def send_sendgrid_email(template_id: str, recipient: str, payload: dict):
    """Send email via SendGrid API with template"""
    try:
        # Get SendGrid API key from environment
        sendgrid_api_key = os.environ.get('SENDGRID_API_KEY')
        if not sendgrid_api_key:
            print("❌ SendGrid API key not found in environment variables")
            raise Exception("SendGrid API key not configured")
        
        # Initialize SendGrid client
        sg = SendGridAPIClient(api_key=sendgrid_api_key)
        
        # Create the email
        message = Mail()
        message.from_email = os.environ.get('SENDGRID_FROM_EMAIL', 'notifications@taskchime.com')
        message.to = recipient
        message.template_id = template_id
        
        # Add dynamic template data
        message.dynamic_template_data = payload
        
        # Send the email
        response = sg.send(message)
        
        if response.status_code in [200, 202]:
            print(f"✅ SendGrid email sent successfully with template {template_id} to {recipient}")
        else:
            print(f"⚠️ SendGrid email sent with status {response.status_code}")
            
    except Exception as e:
        print(f"❌ Failed to send SendGrid email: {e}")
        raise e

async def send_gallabox_whatsapp(template_name: str, recipient: str, payload: dict):
    """Send WhatsApp message via Gallabox API"""
    try:
        # Get Gallabox API key from environment
        gallabox_api_key = os.environ.get('GALABOX_API_KEY')
        gallabox_api_url = os.environ.get('GALABOX_API_URL', 'https://server.gallabox.com/devapi/messages/whatsapp')
        
        if not gallabox_api_key:
            print("❌ Gallabox API key not found in environment variables")
            raise Exception("Gallabox API key not configured")
        
        # Format recipient (ensure proper WhatsApp number format)
        phone_number = recipient.replace('+', '').replace(' ', '')
        if not phone_number.startswith('91'):  # Add country code if missing
            phone_number = '91' + phone_number
        
        # Prepare Gallabox API request
        headers = {
            'apikey': gallabox_api_key,
            'Content-Type': 'application/json'
        }
        
        data = {
            'channelId': phone_number,
            'channelType': 'whatsapp',
            'templateName': template_name,
            'templateLanguage': 'en',
            'ttl': 30,
            'params': payload
        }
        
        # Send request to Gallabox API
        import requests
        response = requests.post(gallabox_api_url, json=data, headers=headers, timeout=30)
        
        if response.status_code == 200:
            print(f"✅ Gallabox WhatsApp sent successfully to {recipient}")
            return True
        else:
            print(f"❌ Gallabox WhatsApp failed: {response.status_code} - {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Failed to send Gallabox WhatsApp: {e}")
        raise e

async def send_twilio_sms(template_id: str, recipient: str, payload: dict):
    """Send SMS via Twilio API"""
    try:
        # Get Twilio credentials from environment
        account_sid = os.environ.get('TWILIO_ACCOUNT_SID')
        auth_token = os.environ.get('TWILIO_AUTH_TOKEN')
        twilio_phone = os.environ.get('TWILIO_PHONE_NUMBER')
        
        if not all([account_sid, auth_token, twilio_phone]):
            print("❌ Twilio credentials not found in environment variables")
            raise Exception("Twilio credentials not configured")
        
        # Initialize Twilio client
        client = Client(account_sid, auth_token)
        
        # Create message body (simple template replacement)
        message_body = f"TaskChime Notification: {payload.get('message', 'You have a new notification')}"
        
        # Format recipient phone number
        to_phone = recipient if recipient.startswith('+') else f'+{recipient}'
        
        # Send SMS
        message = client.messages.create(
            body=message_body,
            from_=twilio_phone,
            to=to_phone
        )
        
        print(f"✅ Twilio SMS sent successfully to {recipient}: {message.sid}")
        return True
        
    except Exception as e:
        print(f"❌ Failed to send Twilio SMS: {e}")
        raise e

def process_reminder_queue(db: Session):
    """Process pending reminders - to be called by CRON job"""
    try:
        # Get reminders due for processing
        now = datetime.now(timezone.utc)
        pending_reminders = db.query(ReminderSchedule).filter(
            ReminderSchedule.scheduled_at <= now,
            ReminderSchedule.is_sent == False
        ).all()
        
        print(f"Processing {len(pending_reminders)} pending reminders")
        
        for reminder in pending_reminders:
            try:
                # Determine event key based on reminder type and stage
                if reminder.event_type == "workspace_invitation":
                    if reminder.reminder_stage == 1:
                        event_key = "INVITATION_REMINDER_1DAY"
                    elif reminder.reminder_stage == 2:
                        event_key = "INVITATION_REMINDER_2DAY"
                    elif reminder.reminder_stage == 3:
                        event_key = "INVITATION_REMINDER_3DAY"
                    
                    # Get invitation details
                    invitation = db.query(WorkspaceInvitation).filter(
                        WorkspaceInvitation.id == reminder.reference_id
                    ).first()
                    
                    if invitation and invitation.status == StatusEnum.INVITED:
                        payload = {
                            "workspace_name": invitation.workspace.name,
                            "inviter_email": invitation.invited_by_user.email,
                            "invitation_link": f"{os.getenv('FRONTEND_URL')}/invite/{invitation.invitation_token}",
                            "reminder_stage": reminder.reminder_stage
                        }
                        
                        # Send notification
                        asyncio.create_task(send_notification(
                            db=db,
                            event_key=event_key,
                            workspace_id=invitation.workspace_id,
                            recipient=reminder.recipient_email,
                            payload=payload
                        ))
                        
                        reminder.is_sent = True
                        reminder.sent_at = now
                        
                elif reminder.event_type == "referral":
                    if reminder.reminder_stage == 1:
                        event_key = "REFERRAL_REMINDER_1DAY"
                    elif reminder.reminder_stage == 2:
                        event_key = "REFERRAL_REMINDER_2DAY"
                    elif reminder.reminder_stage == 3:
                        event_key = "REFERRAL_REMINDER_3DAY"
                    
                    # Get referral details
                    referral = db.query(Referral).filter(
                        Referral.id == reminder.reference_id
                    ).first()
                    
                    if referral and not referral.referee_user_id:  # Still not signed up
                        payload = {
                            "referrer_name": referral.referrer.name or referral.referrer.email,
                            "referral_link": referral.referral_link,
                            "reminder_stage": reminder.reminder_stage
                        }
                        
                        # Send notification
                        asyncio.create_task(send_notification(
                            db=db,
                            event_key=event_key,
                            workspace_id=referral.referrer.memberships[0].workspace_id if referral.referrer.memberships else None,
                            recipient=reminder.recipient_email,
                            payload=payload
                        ))
                        
                        reminder.is_sent = True
                        reminder.sent_at = now
                
                print(f"✅ Processed reminder {reminder.id} for {reminder.event_type}")
                
            except Exception as e:
                print(f"❌ Failed to process reminder {reminder.id}: {e}")
        
        db.commit()
        print(f"✅ Completed processing {len(pending_reminders)} reminders")
        
    except Exception as e:
        db.rollback()
        print(f"❌ Failed to process reminder queue: {e}")

@api_router.post("/admin/process-reminders")
async def process_reminders_endpoint(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Process pending reminders - CRON job endpoint"""
    try:
        # Check if user is admin (you might want to adjust this check)
        admin_member = db.query(Member).filter(
            Member.user_id == user.id,
            Member.role == RoleEnum.ADMIN
        ).first()
        
        if not admin_member:
            raise HTTPException(status_code=403, detail="Admin access required")
        
        process_reminder_queue(db)
        return {"message": "Reminder processing completed successfully"}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to process reminders: {str(e)}")

@api_router.get("/admin/notification-events", response_model=List[dict])
async def get_notification_events(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get all notification events for admin dashboard"""
    try:
        # Get first workspace of admin user for simplicity
        member = db.query(Member).filter(
            Member.user_id == user.id,
            Member.role == RoleEnum.ADMIN
        ).first()
        
        if not member:
            raise HTTPException(status_code=403, detail="Admin access required")
        
        events = db.query(NotificationEvent).filter(
            NotificationEvent.workspace_id == member.workspace_id
        ).all()
        
        return [
            {
                "id": event.id,
                "event_key": event.event_key,
                "description": event.description,
                "category": event.category,
                "is_active": event.is_active
            }
            for event in events
        ]
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get notification events: {str(e)}")

@api_router.get("/admin/notification-templates", response_model=List[dict])
async def get_notification_templates(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get all notification templates for admin dashboard"""
    try:
        member = db.query(Member).filter(
            Member.user_id == user.id,
            Member.role == RoleEnum.ADMIN
        ).first()
        
        if not member:
            raise HTTPException(status_code=403, detail="Admin access required")
        
        templates = db.query(NotificationTemplate).filter(
            NotificationTemplate.workspace_id == member.workspace_id
        ).all()
        
        return [
            {
                "id": template.id,
                "provider": template.provider,
                "channel": template.channel,
                "template_identifier": template.template_identifier,
                "template_name": template.template_name,
                "language": template.language,
                "required_fields": template.required_fields,
                "is_active": template.is_active
            }
            for template in templates
        ]
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get notification templates: {str(e)}")

@api_router.post("/admin/notification-templates")
async def create_notification_template(
    template_data: dict,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new notification template"""
    try:
        member = db.query(Member).filter(
            Member.user_id == user.id,
            Member.role == RoleEnum.ADMIN
        ).first()
        
        if not member:
            raise HTTPException(status_code=403, detail="Admin access required")
        
        # Create new template
        template = NotificationTemplate(
            workspace_id=member.workspace_id,
            provider=template_data["provider"],
            channel=template_data["channel"],
            template_identifier=template_data["template_identifier"],
            template_name=template_data["template_name"],
            language=template_data.get("language", "en"),
            required_fields=template_data.get("required_fields", []),
            is_active=template_data.get("is_active", True)
        )
        
        db.add(template)
        db.commit()
        db.refresh(template)
        
        return {
            "id": template.id,
            "message": "Template created successfully"
        }
        
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to create template: {str(e)}")

@api_router.put("/admin/notification-templates/{template_id}")
async def update_notification_template(
    template_id: str,
    template_data: dict,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update notification template"""
    try:
        member = db.query(Member).filter(
            Member.user_id == user.id,
            Member.role == RoleEnum.ADMIN
        ).first()
        
        if not member:
            raise HTTPException(status_code=403, detail="Admin access required")
        
        template = db.query(NotificationTemplate).filter(
            NotificationTemplate.id == template_id,
            NotificationTemplate.workspace_id == member.workspace_id
        ).first()
        
        if not template:
            raise HTTPException(status_code=404, detail="Template not found")
        
        # Update template fields
        for field, value in template_data.items():
            if hasattr(template, field):
                setattr(template, field, value)
        
        db.commit()
        
        return {"message": "Template updated successfully"}
        
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to update template: {str(e)}")

@api_router.get("/admin/notification-rules", response_model=List[dict])
async def get_notification_rules(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get all notification rules for admin dashboard"""
    try:
        member = db.query(Member).filter(
            Member.user_id == user.id,
            Member.role == RoleEnum.ADMIN
        ).first()
        
        if not member:
            raise HTTPException(status_code=403, detail="Admin access required")
        
        rules = db.query(NotificationRule).join(NotificationEvent).join(NotificationTemplate).filter(
            NotificationRule.workspace_id == member.workspace_id
        ).all()
        
        return [
            {
                "id": rule.id,
                "event_key": rule.event.event_key,
                "event_description": rule.event.description,
                "channel": rule.channel,
                "provider": rule.provider,
                "template_id": rule.template_id,
                "template_name": rule.template.template_name,
                "template_identifier": rule.template.template_identifier,
                "priority": rule.priority,
                "enabled": rule.enabled
            }
            for rule in rules
        ]
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get notification rules: {str(e)}")

@api_router.post("/admin/notification-rules")
async def create_notification_rule(
    rule_data: dict,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new notification rule"""
    try:
        member = db.query(Member).filter(
            Member.user_id == user.id,
            Member.role == RoleEnum.ADMIN
        ).first()
        
        if not member:
            raise HTTPException(status_code=403, detail="Admin access required")
        
        # Create new rule
        rule = NotificationRule(
            workspace_id=member.workspace_id,
            event_id=rule_data["event_id"],
            channel=rule_data["channel"],
            provider=rule_data["provider"],
            template_id=rule_data["template_id"],
            priority=rule_data.get("priority", 1),
            enabled=rule_data.get("enabled", True)
        )
        
        db.add(rule)
        db.commit()
        db.refresh(rule)
        
        return {
            "id": rule.id,
            "message": "Rule created successfully"
        }
        
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to create rule: {str(e)}")

@api_router.put("/admin/notification-rules/{rule_id}")
async def update_notification_rule(
    rule_id: str,
    rule_data: dict,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update notification rule"""
    try:
        member = db.query(Member).filter(
            Member.user_id == user.id,
            Member.role == RoleEnum.ADMIN
        ).first()
        
        if not member:
            raise HTTPException(status_code=403, detail="Admin access required")
        
        rule = db.query(NotificationRule).filter(
            NotificationRule.id == rule_id,
            NotificationRule.workspace_id == member.workspace_id
        ).first()
        
        if not rule:
            raise HTTPException(status_code=404, detail="Rule not found")
        
        # Update rule fields
        for field, value in rule_data.items():
            if hasattr(rule, field):
                setattr(rule, field, value)
        
        db.commit()
        
        return {"message": "Rule updated successfully"}
        
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to update rule: {str(e)}")

# ===== HASHTAG/TAG ANALYTICS FOR PREMIUM USERS =====
@api_router.get("/analytics/{workspace_slug}/hashtags")
async def get_hashtag_analytics(
    workspace_slug: str,
    user=Depends(get_current_user_unified),
    db: Session = Depends(get_db)
):
    """Get hashtag/tag analytics for workspace (Premium feature)"""
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    try:
        # Get workspace and verify membership
        workspace = db.query(Workspace).filter(Workspace.slug == workspace_slug).first()
        if not workspace:
            raise HTTPException(status_code=404, detail="Workspace not found")
        
        # Check if user is member of workspace
        member = db.query(Member).filter(
            Member.workspace_id == workspace.id,
            Member.user_id == user.id,
            Member.status == StatusEnum.ACTIVE
        ).first()
        
        if not member:
            raise HTTPException(status_code=403, detail="Not a member of this workspace")
        
        # Check if workspace has Premium plan for hashtag analytics
        plan = db.query(WorkspacePlan).filter(
            WorkspacePlan.workspace_id == workspace.id,
            WorkspacePlan.status == PlanStatusEnum.ACTIVE
        ).first()
        
        if not plan or plan.plan != PlanEnum.PREMIUM:
            raise HTTPException(status_code=403, detail="Hashtag analytics requires Premium plan")
        
        # Get all tasks in workspace with hashtags
        tasks = db.query(Task).filter(
            Task.workspace_id == workspace.id,
            Task.archived == False
        ).all()
        
        # Extract hashtags from task titles and descriptions
        hashtag_data = {}
        hashtag_tasks = {}
        
        import re
        hashtag_pattern = r'#(\w+)'
        
        for task in tasks:
            # Extract hashtags from title
            title_hashtags = re.findall(hashtag_pattern, task.title, re.IGNORECASE)
            
            # Extract hashtags from description if it exists
            desc_hashtags = []
            if task.description:
                desc_hashtags = re.findall(hashtag_pattern, task.description, re.IGNORECASE)
            
            # Combine all hashtags for this task
            all_hashtags = title_hashtags + desc_hashtags
            
            for hashtag in all_hashtags:
                hashtag_lower = hashtag.lower()
                
                if hashtag_lower not in hashtag_data:
                    hashtag_data[hashtag_lower] = {
                        "hashtag": hashtag_lower,
                        "total_tasks": 0,
                        "completed_tasks": 0,
                        "in_progress_tasks": 0,
                        "overdue_tasks": 0,
                        "completion_rate": 0
                    }
                    hashtag_tasks[hashtag_lower] = []
                
                hashtag_data[hashtag_lower]["total_tasks"] += 1
                hashtag_tasks[hashtag_lower].append(task)
                
                if task.status == TaskStatusEnum.COMPLETED:
                    hashtag_data[hashtag_lower]["completed_tasks"] += 1
                elif task.status == TaskStatusEnum.IN_PROGRESS:
                    hashtag_data[hashtag_lower]["in_progress_tasks"] += 1
                
                # Check if overdue
                if task.due_at and task.due_at < datetime.now(timezone.utc) and task.status != TaskStatusEnum.COMPLETED:
                    hashtag_data[hashtag_lower]["overdue_tasks"] += 1
        
        # Calculate completion rates
        for hashtag in hashtag_data:
            total = hashtag_data[hashtag]["total_tasks"]
            completed = hashtag_data[hashtag]["completed_tasks"]
            hashtag_data[hashtag]["completion_rate"] = round((completed / total * 100), 1) if total > 0 else 0
        
        # Sort hashtags by usage
        sorted_hashtags = sorted(hashtag_data.values(), key=lambda x: x["total_tasks"], reverse=True)
        
        # Get top performing hashtags
        top_hashtags = sorted(sorted_hashtags, key=lambda x: x["completion_rate"], reverse=True)[:10]
        
        # Calculate overall hashtag statistics
        total_unique_hashtags = len(hashtag_data)
        total_tagged_tasks = len([task for task in tasks if re.search(hashtag_pattern, task.title + (task.description or ""), re.IGNORECASE)])
        hashtag_usage_rate = round((total_tagged_tasks / len(tasks) * 100), 1) if tasks else 0
        
        return {
            "workspace_name": workspace.name,
            "workspace_slug": workspace.slug,
            "total_unique_hashtags": total_unique_hashtags,
            "total_tagged_tasks": total_tagged_tasks,
            "hashtag_usage_rate": hashtag_usage_rate,
            "hashtag_analytics": sorted_hashtags[:20],  # Top 20 hashtags
            "top_performing_hashtags": top_hashtags,
            "hashtag_trends": {
                "most_used": sorted_hashtags[0]["hashtag"] if sorted_hashtags else None,
                "highest_completion": top_hashtags[0]["hashtag"] if top_hashtags else None,
                "most_overdue": sorted(sorted_hashtags, key=lambda x: x["overdue_tasks"], reverse=True)[0]["hashtag"] if sorted_hashtags else None
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in hashtag analytics: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to load hashtag analytics: {str(e)}")

# ===== MEMBER PERFORMANCE ANALYTICS FOR PREMIUM =====
@api_router.get("/analytics/{workspace_slug}/member-performance")
async def get_member_performance_analytics(
    workspace_slug: str,
    user=Depends(get_current_user_unified),
    db: Session = Depends(get_db)
):
    """Get member performance analytics for workspace (Premium feature)"""
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    try:
        # Get workspace and verify membership
        workspace = db.query(Workspace).filter(Workspace.slug == workspace_slug).first()
        if not workspace:
            raise HTTPException(status_code=404, detail="Workspace not found")
        
        # Check if user is member of workspace
        member = db.query(Member).filter(
            Member.workspace_id == workspace.id,
            Member.user_id == user.id,
            Member.status == StatusEnum.ACTIVE
        ).first()
        
        if not member:
            raise HTTPException(status_code=403, detail="Not a member of this workspace")
        
        # Check if workspace has Premium plan for member performance analytics
        plan = db.query(WorkspacePlan).filter(
            WorkspacePlan.workspace_id == workspace.id,
            WorkspacePlan.status == PlanStatusEnum.ACTIVE
        ).first()
        
        if not plan or plan.plan != PlanEnum.PREMIUM:
            raise HTTPException(status_code=403, detail="Member performance analytics requires Premium plan")
        
        # Get all active members
        members = db.query(Member, User).join(User).filter(
            Member.workspace_id == workspace.id,
            Member.status == StatusEnum.ACTIVE
        ).all()
        
        member_performance = []
        
        for member, user_info in members:
            # Get tasks assigned to this member (using TaskAssignee table)
            assigned_task_ids = db.query(TaskAssignee.task_id).filter(
                TaskAssignee.assignee_email == user_info.email
            ).subquery()
            
            assigned_tasks = db.query(Task).filter(
                Task.workspace_id == workspace.id,
                Task.id.in_(assigned_task_ids),
                Task.archived == False
            ).all()
            
            # Also check direct assignment via assignee_email field
            direct_assigned_tasks = db.query(Task).filter(
                Task.workspace_id == workspace.id,
                Task.assignee_email == user_info.email,
                Task.archived == False
            ).all()
            
            # Combine both assignment methods and remove duplicates
            all_assigned_tasks = assigned_tasks + direct_assigned_tasks
            assigned_tasks = list({task.id: task for task in all_assigned_tasks}.values())
            
            # Get tasks created by this member
            created_tasks = db.query(Task).filter(
                Task.workspace_id == workspace.id,
                Task.created_by_user_id == user_info.id,
                Task.archived == False
            ).all()
            
            # Calculate performance metrics
            total_assigned = len(assigned_tasks)
            completed_assigned = len([t for t in assigned_tasks if t.status == TaskStatusEnum.COMPLETED])
            current_time = datetime.now(timezone.utc)
            overdue_assigned = 0
            for t in assigned_tasks:
                if t.due_at and t.status != TaskStatusEnum.COMPLETED:
                    due_at = t.due_at
                    if due_at.tzinfo is None:
                        due_at = due_at.replace(tzinfo=timezone.utc)
                    if due_at < current_time:
                        overdue_assigned += 1
            
            total_created = len(created_tasks)
            
            completion_rate = round((completed_assigned / total_assigned * 100), 1) if total_assigned > 0 else 0
            overdue_rate = round((overdue_assigned / total_assigned * 100), 1) if total_assigned > 0 else 0
            
            # Calculate average completion time for completed tasks
            completed_with_times = [t for t in assigned_tasks if t.status == TaskStatusEnum.COMPLETED and t.status_changed_at and t.created_at]
            avg_completion_days = 0
            if completed_with_times:
                total_days = sum((t.status_changed_at - t.created_at).days for t in completed_with_times)
                avg_completion_days = round(total_days / len(completed_with_times), 1)
            
            # Performance score (weighted combination of metrics)
            performance_score = 0
            if total_assigned > 0:
                completion_weight = completion_rate * 0.6
                timeliness_weight = (100 - overdue_rate) * 0.3
                volume_weight = min(total_assigned / 10, 10) * 0.1  # Cap at 10 tasks
                performance_score = round(completion_weight + timeliness_weight + volume_weight, 1)
            
            member_performance.append({
                "member_id": member.id,
                "user_id": user_info.id,
                "email": user_info.email,
                "full_name": user_info.name,
                "role": member.role.value,
                "total_assigned_tasks": total_assigned,
                "completed_tasks": completed_assigned,
                "overdue_tasks": overdue_assigned,
                "total_created_tasks": total_created,
                "completion_rate": completion_rate,
                "overdue_rate": overdue_rate,
                "avg_completion_days": avg_completion_days,
                "performance_score": performance_score,
                "last_activity": member.created_at.isoformat()
            })
        
        # Sort by performance score
        member_performance.sort(key=lambda x: x["performance_score"], reverse=True)
        
        # Calculate team statistics
        total_members = len(member_performance)
        avg_completion_rate = round(sum(m["completion_rate"] for m in member_performance) / total_members, 1) if total_members > 0 else 0
        avg_performance_score = round(sum(m["performance_score"] for m in member_performance) / total_members, 1) if total_members > 0 else 0
        
        # Identify top and bottom performers
        top_performer = member_performance[0] if member_performance else None
        needs_attention = [m for m in member_performance if m["performance_score"] < 50]
        
        return {
            "workspace_name": workspace.name,
            "workspace_slug": workspace.slug,
            "total_members": total_members,
            "avg_completion_rate": avg_completion_rate,
            "avg_performance_score": avg_performance_score,
            "member_performance": member_performance,
            "top_performer": top_performer,
            "members_needing_attention": needs_attention,
            "performance_distribution": {
                "excellent": len([m for m in member_performance if m["performance_score"] >= 80]),
                "good": len([m for m in member_performance if 60 <= m["performance_score"] < 80]),
                "average": len([m for m in member_performance if 40 <= m["performance_score"] < 60]),
                "needs_improvement": len([m for m in member_performance if m["performance_score"] < 40])
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in member performance analytics: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to load member performance analytics: {str(e)}")

# ===== USER SEARCH ANALYTICS FOR SUPER ADMIN =====
@api_router.get("/admin/user-analytics/{user_email}")
async def get_user_analytics_by_email(
    user_email: str,
    request: Request,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Get specific user analytics by email for super admin"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Admin authentication required")
    
    try:
        # Find user by email
        user = db.query(User).filter(User.email == user_email).first()
        if not user:
            raise HTTPException(status_code=404, detail=f"User with email {user_email} not found")
        
        # Parse date range or use defaults
        end_datetime = datetime.now(timezone.utc)
        start_datetime = end_datetime - timedelta(days=30)  # Default 30 days
        
        if start_date:
            start_datetime = datetime.fromisoformat(start_date.replace('Z', '+00:00'))
        if end_date:
            end_datetime = datetime.fromisoformat(end_date.replace('Z', '+00:00'))
        
        # Get user's workspaces
        user_workspaces = db.query(Workspace, Member).join(
            Member, Workspace.id == Member.workspace_id
        ).filter(
            Member.user_id == user.id,
            Member.status == StatusEnum.ACTIVE
        ).all()
        
        total_workspaces = len(user_workspaces)
        workspace_ids = [ws.Workspace.id for ws in user_workspaces] if user_workspaces else []
        
        # Get workspace details with plans
        workspaces_data = []
        for ws, member in user_workspaces:
            plan_info = db.query(WorkspacePlan).filter(
                WorkspacePlan.workspace_id == ws.id,
                WorkspacePlan.status == PlanStatusEnum.ACTIVE
            ).first()
            
            # Get task count for this workspace
            task_count = db.query(Task).filter(
                Task.workspace_id == ws.id,
                Task.archived == False
            ).count() if workspace_ids else 0
            
            # Get member count for this workspace
            member_count = db.query(Member).filter(
                Member.workspace_id == ws.id,
                Member.status == StatusEnum.ACTIVE
            ).count()
            
            workspaces_data.append({
                "name": ws.name,
                "slug": ws.slug,
                "plan": plan_info.plan.value if plan_info else "FREE",
                "role": member.role.value,
                "created_at": ws.created_at.isoformat(),
                "task_count": task_count,
                "member_count": member_count
            })
        
        if not workspace_ids:
            return {
                "user_info": {
                    "email": user.email,
                    "name": user.name,
                    "created_at": user.created_at.isoformat()
                },
                "total_workspaces": 0,
                "workspaces": [],
                "total_tasks": 0,
                "completed_tasks": 0,
                "overdue_tasks": 0,
                "completion_rate": 0,
                "activity_summary": "No workspaces found for this user"
            }
        
        # Get task analytics for user's workspaces
        total_tasks = db.query(Task).filter(
            Task.workspace_id.in_(workspace_ids),
            Task.archived == False
        ).count()
        
        completed_tasks = db.query(Task).filter(
            Task.workspace_id.in_(workspace_ids),
            Task.status == TaskStatusEnum.COMPLETED,
            Task.archived == False
        ).count()
        
        overdue_tasks = db.query(Task).filter(
            Task.workspace_id.in_(workspace_ids),
            Task.due_at < datetime.now(timezone.utc),
            Task.status != TaskStatusEnum.COMPLETED,
            Task.archived == False
        ).count()
        
        # Tasks created in period
        tasks_created_period = db.query(Task).filter(
            Task.workspace_id.in_(workspace_ids),
            Task.created_at >= start_datetime,
            Task.created_at <= end_datetime,
            Task.archived == False
        ).count()
        
        # Tasks completed in period
        tasks_completed_period = db.query(Task).filter(
            Task.workspace_id.in_(workspace_ids),
            Task.status == TaskStatusEnum.COMPLETED,
            Task.status_changed_at >= start_datetime,
            Task.status_changed_at <= end_datetime,
            Task.archived == False
        ).count()
        
        completion_rate = round((completed_tasks / total_tasks * 100), 1) if total_tasks > 0 else 0
        
        # Generate activity summary
        activity_summary = f"Active in {total_workspaces} workspace(s) with {total_tasks} total tasks"
        if completion_rate >= 80:
            activity_summary += f" - High performer ({completion_rate}% completion rate)"
        elif completion_rate >= 60:
            activity_summary += f" - Good performer ({completion_rate}% completion rate)"
        elif completion_rate >= 30:
            activity_summary += f" - Average performer ({completion_rate}% completion rate)"
        else:
            activity_summary += f" - Needs attention ({completion_rate}% completion rate)"
        
        return {
            "user_info": {
                "email": user.email,
                "name": user.name,
                "created_at": user.created_at.isoformat()
            },
            "total_workspaces": total_workspaces,
            "workspaces": workspaces_data,
            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "overdue_tasks": overdue_tasks,
            "tasks_created_period": tasks_created_period,
            "tasks_completed_period": tasks_completed_period,
            "completion_rate": completion_rate,
            "activity_summary": activity_summary,
            "analytics": {
                "tasks_created_period": tasks_created_period,
                "tasks_completed_period": tasks_completed_period,
                "completion_rate": completion_rate,
                "overdue_tasks": overdue_tasks
            },
            "period": {
                "start_date": start_datetime.isoformat(),
                "end_date": end_datetime.isoformat(),
                "days": (end_datetime - start_datetime).days
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in user analytics by email: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to load user analytics: {str(e)}")

# ===== FREE USER BASIC ANALYTICS =====
@api_router.get("/user/basic-analytics")
async def get_free_user_analytics(
    user=Depends(get_current_user_unified), 
    db: Session = Depends(get_db)
):
    """Basic analytics for free users with upgrade nudges"""
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    try:
        # Get user's workspaces
        user_workspaces = db.query(Workspace, Member).join(
            Member, Workspace.id == Member.workspace_id
        ).filter(
            Member.user_id == user.id,
            Member.status == StatusEnum.ACTIVE
        ).all()
        
        total_workspaces = len(user_workspaces)
        
        # Get all tasks from user's workspaces
        workspace_ids = [ws.Workspace.id for ws in user_workspaces]
        
        if not workspace_ids:
            return {
                "total_workspaces": 0,
                "total_tasks": 0,
                "completed_tasks": 0,
                "due_soon_tasks": 0,
                "completion_percentage": 0,
                "due_percentage": 0,
                "upgrade_message": "Create your first workspace to start tracking tasks and analytics!"
            }
        
        # Get tasks in user's workspaces (both created by user and assigned to user)
        total_tasks = db.query(Task).filter(
            Task.workspace_id.in_(workspace_ids),
            Task.archived == False
        ).count()
        
        completed_tasks = db.query(Task).filter(
            Task.workspace_id.in_(workspace_ids),
            Task.status == TaskStatusEnum.COMPLETED,
            Task.archived == False
        ).count()
        
        # Tasks due in next 7 days
        next_week = datetime.now(timezone.utc) + timedelta(days=7)
        due_soon_tasks = db.query(Task).filter(
            Task.workspace_id.in_(workspace_ids),
            Task.due_at.between(datetime.now(timezone.utc), next_week),
            Task.status != TaskStatusEnum.COMPLETED,
            Task.archived == False
        ).count()
        
        # Calculate percentages
        completion_percentage = round((completed_tasks / total_tasks * 100), 1) if total_tasks > 0 else 0
        due_percentage = round((due_soon_tasks / total_tasks * 100), 1) if total_tasks > 0 else 0
        
        # Check if user has any Pro/Premium workspaces
        has_pro_workspace = any(
            db.query(WorkspacePlan).filter(
                WorkspacePlan.workspace_id == ws.Workspace.id,
                WorkspacePlan.plan.in_([PlanEnum.PRO, PlanEnum.PREMIUM]),
                WorkspacePlan.status == PlanStatusEnum.ACTIVE
            ).first() is not None
            for ws in user_workspaces
        )
        
        # Generate appropriate upgrade message
        if has_pro_workspace:
            upgrade_message = "You have Pro access! Check out full analytics for deeper insights."
        elif total_tasks >= 15:
            upgrade_message = f"With {total_tasks} tasks across {total_workspaces} workspaces, unlock advanced analytics with Pro!"
        elif completion_percentage >= 80:
            upgrade_message = f"Great {completion_percentage}% completion rate! See detailed performance trends with Pro analytics."
        else:
            upgrade_message = "Upgrade to Pro for advanced analytics, unlimited tasks, and team insights!"
        
        # Check user's current plan status across all workspaces
        user_plan_status = {
            "has_free_workspaces": False,
            "has_pro_workspaces": False,
            "has_premium_workspaces": False,
            "highest_plan": "FREE"
        }
        
        for ws in user_workspaces:
            plan_info = db.query(WorkspacePlan).filter(
                WorkspacePlan.workspace_id == ws.Workspace.id,
                WorkspacePlan.status == PlanStatusEnum.ACTIVE
            ).first()
            
            if plan_info:
                if plan_info.plan == PlanEnum.PREMIUM:
                    user_plan_status["has_premium_workspaces"] = True
                    user_plan_status["highest_plan"] = "PREMIUM"
                elif plan_info.plan == PlanEnum.PRO and user_plan_status["highest_plan"] != "PREMIUM":
                    user_plan_status["has_pro_workspaces"] = True
                    user_plan_status["highest_plan"] = "PRO"
            else:
                user_plan_status["has_free_workspaces"] = True
        
        # Generate intelligent upgrade message based on user behavior and status
        upgrade_message = ""
        upgrade_priority = "low"
        suggested_plan = "PRO"
        
        if user_plan_status["highest_plan"] == "PREMIUM":
            upgrade_message = "You have Premium access! Explore advanced analytics and member performance insights."
            upgrade_priority = "none"
        elif user_plan_status["highest_plan"] == "PRO":
            if total_workspaces > 1:
                upgrade_message = "You have Pro access! Consider Premium for member performance analytics across multiple workspaces."
                suggested_plan = "PREMIUM"
                upgrade_priority = "medium"
            else:
                upgrade_message = "You have Pro access! Check out workspace analytics and team insights."
                upgrade_priority = "none"
        else:
            # Free user - intelligent nudging based on usage patterns
            if total_tasks >= 25:
                upgrade_message = f"With {total_tasks} tasks managed, unlock Pro analytics to track team performance and productivity trends!"
                upgrade_priority = "high"
            elif completion_percentage >= 80 and total_tasks >= 10:
                upgrade_message = f"Excellent {completion_percentage}% completion rate! Upgrade to Pro to see detailed performance analytics and trends."
                upgrade_priority = "high"
            elif total_workspaces >= 2:
                upgrade_message = f"Managing {total_workspaces} workspaces? Pro analytics help you track cross-workspace performance."
                upgrade_priority = "medium"
            elif due_soon_tasks >= 5:
                upgrade_message = f"With {due_soon_tasks} tasks due soon, Pro analytics help you stay on top of deadlines!"
                upgrade_priority = "medium"
            else:
                upgrade_message = "Upgrade to Pro for advanced analytics, unlimited tasks, and team collaboration insights!"
                upgrade_priority = "low"
        
        # Calculate productivity score for free users
        productivity_score = 0
        if total_tasks > 0:
            base_score = completion_percentage * 0.6  # Completion rate weight
            timeliness_score = max(0, (100 - due_percentage)) * 0.3  # Timeliness weight
            volume_score = min(total_tasks / 20, 5) * 0.1  # Volume weight (capped)
            productivity_score = round(base_score + timeliness_score + volume_score, 1)
        
        return {
            "total_workspaces": total_workspaces,
            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "due_soon_tasks": due_soon_tasks,
            "completion_percentage": completion_percentage,
            "due_percentage": due_percentage,
            "productivity_score": productivity_score,
            "upgrade_message": upgrade_message,
            "upgrade_priority": upgrade_priority,
            "suggested_plan": suggested_plan,
            "plan_status": user_plan_status,
            "features_available": {
                "basic_analytics": True,
                "advanced_charts": user_plan_status["highest_plan"] in ["PRO", "PREMIUM"],
                "member_performance": user_plan_status["highest_plan"] == "PREMIUM",
                "hashtag_analytics": user_plan_status["highest_plan"] == "PREMIUM",
                "unlimited_tasks": user_plan_status["highest_plan"] in ["PRO", "PREMIUM"],
                "team_insights": user_plan_status["highest_plan"] in ["PRO", "PREMIUM"]
            },
            "analytics_summary": f"Managing {total_workspaces} workspace(s) with {completion_percentage}% task completion rate"
        }
        
    except Exception as e:
        print(f"Error in free user analytics: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to load basic analytics: {str(e)}")

# ==================== ENHANCED SUPER ADMIN ANALYTICS ====================

@api_router.get("/admin/enhanced-analytics")
async def get_enhanced_admin_analytics(
    request: Request,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Enhanced super admin analytics with deeper KPIs, API tracking, and revenue data"""
    admin_token = request.cookies.get("admin_token")
    if not admin_token:
        raise HTTPException(status_code=401, detail="Admin authentication required")
    
    try:
        # Parse date range or use defaults
        end_datetime = datetime.now(timezone.utc)
        start_datetime = end_datetime - timedelta(days=30)  # Default 30 days
        
        if start_date:
            try:
                start_datetime = datetime.fromisoformat(start_date.replace('Z', '+00:00'))
            except ValueError:
                raise HTTPException(status_code=400, detail=f"Invalid start_date format: {start_date}")
        if end_date:
            try:
                end_datetime = datetime.fromisoformat(end_date.replace('Z', '+00:00'))
            except ValueError:
                raise HTTPException(status_code=400, detail=f"Invalid end_date format: {end_date}")
        
        # ===== WORKSPACE ANALYTICS =====
        total_workspaces = db.query(Workspace).count()
        active_workspaces = db.query(Workspace).join(
            Member, Workspace.id == Member.workspace_id
        ).filter(
            Member.status == StatusEnum.ACTIVE
        ).distinct().count()
        
        workspaces_created_period = db.query(Workspace).filter(
            Workspace.created_at >= start_datetime,
            Workspace.created_at <= end_datetime
        ).count()
        
        # Workspace growth rate
        prev_period_start = start_datetime - (end_datetime - start_datetime)
        workspaces_prev_period = db.query(Workspace).filter(
            Workspace.created_at >= prev_period_start,
            Workspace.created_at < start_datetime
        ).count()
        
        workspace_growth_rate = 0
        if workspaces_prev_period > 0:
            workspace_growth_rate = round(((workspaces_created_period - workspaces_prev_period) / workspaces_prev_period) * 100, 1)
        
        # ===== USER ANALYTICS =====
        total_users = db.query(User).count()
        active_users = db.query(User).join(
            Member, User.id == Member.user_id
        ).filter(
            Member.status == StatusEnum.ACTIVE
        ).distinct().count()
        
        users_created_period = db.query(User).filter(
            User.created_at >= start_datetime,
            User.created_at <= end_datetime
        ).count()
        
        # ===== TASK ANALYTICS =====
        total_tasks = db.query(Task).count()
        completed_tasks = db.query(Task).filter(Task.status == TaskStatusEnum.COMPLETED).count()
        overdue_tasks = db.query(Task).filter(
            Task.due_at < datetime.now(timezone.utc),
            Task.status != TaskStatusEnum.COMPLETED
        ).count()
        
        tasks_created_period = db.query(Task).filter(
            Task.created_at >= start_datetime,
            Task.created_at <= end_datetime
        ).count()
        
        completion_rate = round((completed_tasks / total_tasks * 100), 1) if total_tasks > 0 else 0
        
        # ===== PLAN DISTRIBUTION =====
        plan_distribution = {}
        for plan_type in ['FREE', 'PRO', 'PREMIUM']:
            count = db.query(WorkspacePlan).filter(
                WorkspacePlan.plan == getattr(PlanEnum, plan_type),
                WorkspacePlan.status == PlanStatusEnum.ACTIVE
            ).count()
            plan_distribution[plan_type.lower()] = count
        
        # ===== API HIT TRACKING (from NotificationMessage) =====
        # Email notifications sent
        emails_sent_period = db.query(NotificationMessage).filter(
            NotificationMessage.channel == 'email',
            NotificationMessage.status == 'sent',
            NotificationMessage.sent_at >= start_datetime,
            NotificationMessage.sent_at <= end_datetime
        ).count()
        
        # WhatsApp messages sent  
        whatsapp_sent_period = db.query(NotificationMessage).filter(
            NotificationMessage.channel == 'whatsapp',
            NotificationMessage.status == 'sent',
            NotificationMessage.sent_at >= start_datetime,
            NotificationMessage.sent_at <= end_datetime
        ).count()
        
        # SMS messages sent
        sms_sent_period = db.query(NotificationMessage).filter(
            NotificationMessage.channel == 'sms',
            NotificationMessage.status == 'sent',
            NotificationMessage.sent_at >= start_datetime,
            NotificationMessage.sent_at <= end_datetime
        ).count()
        
        # ===== REVENUE ANALYTICS (DRR, MRR) - DYNAMIC CALCULATION =====
        # Get actual subscription data from database
        active_plans = db.query(WorkspacePlan).filter(
            WorkspacePlan.status == PlanStatusEnum.ACTIVE
        ).all()
        
        # Calculate actual MRR based on active subscriptions
        total_mrr = 0
        pro_subscriptions = 0
        premium_subscriptions = 0
        
        for plan in active_plans:
            if plan.plan == PlanEnum.PRO:
                pro_subscriptions += 1
                total_mrr += 20  # $20/month for Pro
            elif plan.plan == PlanEnum.PREMIUM:
                premium_subscriptions += 1
                total_mrr += 50  # $50/month for Premium
        
        # Calculate DRR (Daily Recurring Revenue)
        total_drr = round(total_mrr / 30, 2) if total_mrr > 0 else 0
        
        # Get revenue from new subscriptions in period (from payment records if available)
        new_subscriptions_in_period = db.query(WorkspacePlan).filter(
            WorkspacePlan.started_at >= start_datetime,
            WorkspacePlan.started_at <= end_datetime,
            WorkspacePlan.status == PlanStatusEnum.ACTIVE
        ).all()
        
        new_subscriptions_revenue = sum(
            20 if plan.plan == PlanEnum.PRO else 50 if plan.plan == PlanEnum.PREMIUM else 0
            for plan in new_subscriptions_in_period
        )
        
        # ===== WEEKLY PERFORMANCE METRICS =====
        # Get data for the last 7 days for weekly chart
        weekly_data = []
        for i in range(7):
            day_start = end_datetime - timedelta(days=i)
            day_end = day_start + timedelta(days=1)
            
            day_workspaces = db.query(Workspace).filter(
                Workspace.created_at >= day_start,
                Workspace.created_at < day_end
            ).count()
            
            day_tasks = db.query(Task).filter(
                Task.created_at >= day_start,
                Task.created_at < day_end
            ).count()
            
            day_users = db.query(User).filter(
                User.created_at >= day_start,
                User.created_at < day_end
            ).count()
            
            weekly_data.append({
                "date": day_start.strftime("%Y-%m-%d"),
                "workspaces": day_workspaces,
                "tasks": day_tasks,
                "users": day_users
            })
        
        weekly_data.reverse()  # Show chronological order
        
        # ===== TOP PERFORMING WORKSPACES =====
        top_workspaces = db.query(
            Workspace.name,
            Workspace.slug,
            func.count(Task.id).label('task_count'),
            func.count(Member.id).label('member_count')
        ).outerjoin(Task).outerjoin(Member).group_by(
            Workspace.id, Workspace.name, Workspace.slug
        ).order_by(func.count(Task.id).desc()).limit(10).all()
        
        top_workspaces_data = [
            {
                "name": ws.name,
                "slug": ws.slug, 
                "task_count": ws.task_count,
                "member_count": ws.member_count
            }
            for ws in top_workspaces
        ]
        
        # ===== ENGAGEMENT METRICS =====
        # Average tasks per workspace
        avg_tasks_per_workspace = round(total_tasks / max(total_workspaces, 1), 1)
        
        # Average members per workspace  
        total_members = db.query(Member).filter(Member.status == StatusEnum.ACTIVE).count()
        avg_members_per_workspace = round(total_members / max(active_workspaces, 1), 1)
        
        # Task completion rate trend
        completed_period = db.query(Task).filter(
            Task.status == TaskStatusEnum.COMPLETED,
            Task.status_changed_at >= start_datetime,
            Task.status_changed_at <= end_datetime
        ).count()
        
        completion_rate_period = round((completed_period / max(tasks_created_period, 1) * 100), 1)
        
        # ===== RETURN COMPREHENSIVE ANALYTICS =====
        analytics_data = {
            # Workspace metrics
            "total_workspaces": total_workspaces,
            "active_workspaces": active_workspaces,
            "workspaces_created_period": workspaces_created_period,
            "workspace_growth_rate": workspace_growth_rate,
            "avg_tasks_per_workspace": avg_tasks_per_workspace,
            "avg_members_per_workspace": avg_members_per_workspace,
            
            # User metrics
            "total_users": total_users,
            "active_users": active_users,
            "users_created_period": users_created_period,
            
            # Task metrics
            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "overdue_tasks": overdue_tasks,
            "tasks_created_period": tasks_created_period,
            "completion_rate": completion_rate,
            "completion_rate_period": completion_rate_period,
            
            # Plan distribution
            "plan_distribution": plan_distribution,
            
            # API hit tracking
            "api_hits": {
                "emails_sent": emails_sent_period,
                "whatsapp_sent": whatsapp_sent_period,
                "sms_sent": sms_sent_period,
                "total_notifications": emails_sent_period + whatsapp_sent_period + sms_sent_period
            },
            
            # Revenue metrics
            "revenue": {
                "mrr": total_mrr,
                "drr": total_drr,
                "pro_subscriptions": pro_subscriptions,
                "premium_subscriptions": premium_subscriptions,
                "new_revenue_period": new_subscriptions_revenue
            },
            
            # Time series data
            "weekly_data": weekly_data,
            "top_workspaces": top_workspaces_data,
            
            # Metadata
            "period": (end_datetime - start_datetime).days,
            "last_updated": datetime.now(timezone.utc).isoformat()
        }
        
        return analytics_data
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in enhanced admin analytics: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to load analytics: {str(e)}")

def calculate_referral_rewards(db: Session):
    """Calculate and award referral rewards based on new criteria:
    $100 reward when 5 referred users subscribe for 30+ days"""
    
    # Get all referrers who have not been rewarded yet
    referrers = db.query(User.id, func.count(Referral.id).label('successful_referrals')).join(
        Referral, User.id == Referral.referrer_user_id
    ).join(
        WorkspaceSubscription, Referral.referee_user_id == WorkspaceSubscription.user_id
    ).filter(
        WorkspaceSubscription.status == 'active',
        WorkspaceSubscription.created_at <= datetime.now(timezone.utc) - timedelta(days=30),  # 30+ days
        ~Referral.reward_paid
    ).group_by(User.id).having(func.count(Referral.id) >= 5).all()
    
    for referrer_id, count in referrers:
        # Get the referrals for this referrer
        referrals = db.query(Referral).filter(
            Referral.referrer_user_id == referrer_id,
            ~Referral.reward_paid
        ).limit(5).all()  # Only reward for the first 5
        
        # Mark the first 5 referrals as reward due
        for referral in referrals:
            referral.status = "reward_due"
            referral.reward_amount = 100.0
            
        db.commit()
        
        # Send reward notification email
        referrer = db.query(User).filter(User.id == referrer_id).first()
        if referrer:
            # Trigger referral reward email
            print(f"Referral reward earned by {referrer.email} - $100 for 5 successful referrals")
    
    return len(referrers)

# Workaround API endpoint for serving banner images when static mount fails
@api_router.get("/banner-image/{filename}")
async def serve_banner_image(filename: str):
    """Serve banner images directly through API when static mount fails"""
    import mimetypes
    from fastapi.responses import FileResponse
    
    # Validate filename to prevent directory traversal
    if '/' in filename or '..' in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    
    uploads_base = Path(__file__).parent / "uploads"
    file_path = uploads_base / "banners" / filename
    
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Banner image not found")
    
    # Determine content type
    content_type, _ = mimetypes.guess_type(str(file_path))
    if not content_type:
        content_type = "application/octet-stream"
    
    return FileResponse(
        path=str(file_path),
        media_type=content_type,
        filename=filename
    )

# Include router
app.include_router(api_router)

# Serve uploaded files
from pathlib import Path
uploads_dir = Path("uploads")
uploads_dir.mkdir(exist_ok=True)
# Mount static files for serving uploaded content (logos, etc.)
uploads_path = str(Path(__file__).parent / "uploads")
app.mount("/api/uploads", StaticFiles(directory=uploads_path), name="uploads")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)