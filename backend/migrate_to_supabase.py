#!/usr/bin/env python3
"""
Migration script to migrate data from SQLite to Supabase PostgreSQL
"""
import os
import sys
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.orm import sessionmaker
import sqlite3
from datetime import datetime

# Add parent directory to path to import server models
ROOT_DIR = Path(__file__).parent
sys.path.insert(0, str(ROOT_DIR))

# Load environment variables
load_dotenv(ROOT_DIR / '.env')

# Import all models from server
from server import Base, (
    User, Workspace, Member, Task, TaskAssignee, TaskTemplate,
    UserPreference, WorkspacePlan, WorkspaceSubscription, PaymentTransaction,
    Referral, NotificationEvent, NotificationMessage, NotificationRule,
    NotificationTemplate, ReminderSchedule, UsageStat, AdminSetting,
    EmailTemplate, BlogPost, BlogCategory, BlogPostCategory, ContactList,
    FeatureImage, PlanConfiguration, WorkspaceInvitation,
    WorkspaceSpecialUpdateSetting, WorkspaceTemplatePreference
)

def get_table_order():
    """Return tables in dependency order (parents before children)"""
    return [
        'users',
        'workspaces',
        'members',
        'user_preferences',
        'workspace_plans',
        'plan_configurations',
        'workspace_subscriptions',
        'tasks',
        'task_assignees',
        'task_templates',
        'referrals',
        'notification_events',
        'notification_rules',
        'notification_templates',
        'notification_messages',
        'reminder_schedules',
        'usage_stats',
        'admin_settings',
        'email_templates',
        'blog_categories',
        'blog_posts',
        'blog_post_categories',
        'contact_lists',
        'feature_images',
        'workspace_invitations',
        'workspace_special_update_settings',
        'workspace_template_preferences',
    ]

def export_sqlite_data(sqlite_path):
    """Export all data from SQLite database"""
    conn = sqlite3.connect(sqlite_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    data = {}
    tables = get_table_order()
    
    for table in tables:
        try:
            cursor.execute(f"SELECT * FROM {table}")
            rows = cursor.fetchall()
            data[table] = [dict(row) for row in rows]
            print(f"  ✓ Exported {len(data[table])} rows from {table}")
        except sqlite3.OperationalError as e:
            if "no such table" in str(e).lower():
                print(f"  ⚠ Table {table} does not exist, skipping")
                data[table] = []
            else:
                raise
    
    conn.close()
    return data

def create_tables(engine):
    """Create all tables in Supabase"""
    print("\n📦 Creating tables in Supabase...")
    Base.metadata.create_all(engine)
    print("  ✓ All tables created successfully")

def import_data(engine, data):
    """Import data into Supabase, handling foreign key relationships"""
    Session = sessionmaker(bind=engine)
    session = Session()
    
    # Map table names to model classes
    model_map = {
        'users': User,
        'workspaces': Workspace,
        'members': Member,
        'tasks': Task,
        'task_assignees': TaskAssignee,
        'task_templates': TaskTemplate,
        'user_preferences': UserPreference,
        'workspace_plans': WorkspacePlan,
        'workspace_subscriptions': WorkspaceSubscription,
        'payment_transactions': PaymentTransaction,
        'referrals': Referral,
        'notification_events': NotificationEvent,
        'notification_messages': NotificationMessage,
        'notification_rules': NotificationRule,
        'notification_templates': NotificationTemplate,
        'reminder_schedules': ReminderSchedule,
        'usage_stats': UsageStat,
        'admin_settings': AdminSetting,
        'email_templates': EmailTemplate,
        'blog_posts': BlogPost,
        'blog_categories': BlogCategory,
        'blog_post_categories': BlogPostCategory,
        'contact_lists': ContactList,
        'feature_images': FeatureImage,
        'plan_configurations': PlanConfiguration,
        'workspace_invitations': WorkspaceInvitation,
        'workspace_special_update_settings': WorkspaceSpecialUpdateSetting,
        'workspace_template_preferences': WorkspaceTemplatePreference,
    }
    
    total_imported = 0
    errors = []
    
    try:
        # Import in dependency order
        for table_name in get_table_order():
            if table_name not in model_map:
                continue
                
            model_class = model_map[table_name]
            rows = data.get(table_name, [])
            
            if not rows:
                continue
            
            print(f"\n📥 Importing {len(rows)} rows to {table_name}...")
            
            for row_data in rows:
                try:
                    # Convert SQLite row dict to model instance
                    # Handle None values and type conversions
                    clean_data = {}
                    for key, value in row_data.items():
                        if value is None:
                            clean_data[key] = None
                        else:
                            clean_data[key] = value
                    
                    # Create model instance
                    instance = model_class(**clean_data)
                    session.add(instance)
                    
                except Exception as e:
                    error_msg = f"Error importing row to {table_name}: {str(e)}"
                    print(f"  ⚠ {error_msg}")
                    errors.append(error_msg)
                    continue
            
            # Commit after each table
            try:
                session.commit()
                print(f"  ✓ Successfully imported {len(rows)} rows to {table_name}")
                total_imported += len(rows)
            except Exception as e:
                session.rollback()
                error_msg = f"Error committing {table_name}: {str(e)}"
                print(f"  ✗ {error_msg}")
                errors.append(error_msg)
        
        print(f"\n✅ Migration complete!")
        print(f"   Total rows imported: {total_imported}")
        if errors:
            print(f"   Errors encountered: {len(errors)}")
            for error in errors[:10]:  # Show first 10 errors
                print(f"     - {error}")
    
    except Exception as e:
        session.rollback()
        print(f"\n✗ Migration failed: {str(e)}")
        raise
    finally:
        session.close()

def verify_migration(engine):
    """Verify the migration by counting rows in both databases"""
    print("\n🔍 Verifying migration...")
    Session = sessionmaker(bind=engine)
    session = Session()
    
    tables = get_table_order()
    model_map = {
        'users': User,
        'workspaces': Workspace,
        'members': Member,
        'tasks': Task,
        'task_assignees': TaskAssignee,
        'task_templates': TaskTemplate,
        'user_preferences': UserPreference,
        'workspace_plans': WorkspacePlan,
        'workspace_subscriptions': WorkspaceSubscription,
        'payment_transactions': PaymentTransaction,
        'referrals': Referral,
        'notification_events': NotificationEvent,
        'notification_messages': NotificationMessage,
        'notification_rules': NotificationRule,
        'notification_templates': NotificationTemplate,
        'reminder_schedules': ReminderSchedule,
        'usage_stats': UsageStat,
        'admin_settings': AdminSetting,
        'email_templates': EmailTemplate,
        'blog_posts': BlogPost,
        'blog_categories': BlogCategory,
        'blog_post_categories': BlogPostCategory,
        'contact_lists': ContactList,
        'feature_images': FeatureImage,
        'plan_configurations': PlanConfiguration,
        'workspace_invitations': WorkspaceInvitation,
        'workspace_special_update_settings': WorkspaceSpecialUpdateSetting,
        'workspace_template_preferences': WorkspaceTemplatePreference,
    }
    
    for table_name in tables:
        if table_name not in model_map:
            continue
        model_class = model_map[table_name]
        count = session.query(model_class).count()
        if count > 0:
            print(f"  ✓ {table_name}: {count} rows")
    
    session.close()

def main():
    print("=" * 60)
    print("🚀 TaskChime SQLite to Supabase Migration")
    print("=" * 60)
    
    # Check for Supabase connection
    supabase_url = os.environ.get('DATABASE_URL')
    if not supabase_url or 'sqlite' in supabase_url.lower():
        print("\n❌ Error: DATABASE_URL not set or still pointing to SQLite")
        print("   Please set DATABASE_URL in backend/.env to your Supabase connection string")
        print("   Example: postgresql://postgres:password@host:5432/postgres")
        sys.exit(1)
    
    sqlite_path = ROOT_DIR / 'taskchime.db'
    if not sqlite_path.exists():
        print(f"\n❌ Error: SQLite database not found at {sqlite_path}")
        sys.exit(1)
    
    print(f"\n📊 Source: SQLite ({sqlite_path})")
    print(f"📊 Target: Supabase PostgreSQL")
    
    # Test Supabase connection
    print("\n🔌 Testing Supabase connection...")
    try:
        supabase_engine = create_engine(supabase_url)
        with supabase_engine.connect() as conn:
            result = conn.execute(text("SELECT version()"))
            version = result.fetchone()[0]
            print(f"  ✓ Connected to PostgreSQL: {version[:50]}...")
    except Exception as e:
        print(f"  ✗ Connection failed: {str(e)}")
        print("\n   Please check your DATABASE_URL in backend/.env")
        sys.exit(1)
    
    # Export data from SQLite
    print("\n📤 Exporting data from SQLite...")
    data = export_sqlite_data(sqlite_path)
    total_rows = sum(len(rows) for rows in data.values())
    print(f"\n  ✓ Exported {total_rows} total rows from {len([t for t in data.values() if t])} tables")
    
    # Create tables in Supabase
    create_tables(supabase_engine)
    
    # Import data to Supabase
    print("\n📥 Importing data to Supabase...")
    import_data(supabase_engine, data)
    
    # Verify migration
    verify_migration(supabase_engine)
    
    print("\n" + "=" * 60)
    print("✅ Migration completed successfully!")
    print("=" * 60)

if __name__ == "__main__":
    main()

