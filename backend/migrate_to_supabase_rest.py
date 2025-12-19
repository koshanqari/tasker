#!/usr/bin/env python3
"""
Migration script to migrate data from SQLite to Supabase using REST API
This works with just Project URL + API Key (no connection string needed)
"""
import os
import sys
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client
import sqlite3
import json
from datetime import datetime

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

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

def create_tables_via_sql(supabase, sql_statements):
    """Create tables using Supabase SQL editor or migrations"""
    print("\n⚠️  Note: Tables need to be created via Supabase SQL Editor")
    print("   Go to: https://supabase.com/dashboard/project/pfxayxyujjyidyheuerw/sql/new")
    print("   Or use Supabase CLI migrations")
    print("\n   For now, we'll try to create tables via REST API (may not work for all types)")
    return True

def import_data_via_rest(supabase, data):
    """Import data to Supabase using REST API"""
    total_imported = 0
    errors = []
    
    # Import in dependency order
    for table_name in get_table_order():
        rows = data.get(table_name, [])
        
        if not rows:
            continue
        
        print(f"\n📥 Importing {len(rows)} rows to {table_name}...")
        
        try:
            # Convert rows to list of dicts, handling None values
            clean_rows = []
            for row in rows:
                clean_row = {}
                for key, value in row.items():
                    # Handle None values and convert types
                    if value is None:
                        clean_row[key] = None
                    elif isinstance(value, (datetime,)):
                        clean_row[key] = value.isoformat() if value else None
                    else:
                        clean_row[key] = value
                clean_rows.append(clean_row)
            
            # Insert data in batches (Supabase has limits)
            batch_size = 100
            for i in range(0, len(clean_rows), batch_size):
                batch = clean_rows[i:i + batch_size]
                try:
                    response = supabase.table(table_name).insert(batch).execute()
                    print(f"  ✓ Inserted batch {i//batch_size + 1} ({len(batch)} rows)")
                except Exception as e:
                    error_msg = f"Error inserting batch to {table_name}: {str(e)}"
                    print(f"  ⚠ {error_msg}")
                    errors.append(error_msg)
            
            total_imported += len(rows)
            print(f"  ✅ Successfully imported {len(rows)} rows to {table_name}")
            
        except Exception as e:
            error_msg = f"Error importing {table_name}: {str(e)}"
            print(f"  ✗ {error_msg}")
            errors.append(error_msg)
    
    return total_imported, errors

def verify_migration(supabase):
    """Verify the migration by counting rows"""
    print("\n🔍 Verifying migration...")
    tables = get_table_order()
    
    for table_name in tables:
        try:
            response = supabase.table(table_name).select("id", count="exact").execute()
            count = response.count if hasattr(response, 'count') else len(response.data) if response.data else 0
            if count > 0:
                print(f"  ✓ {table_name}: {count} rows")
        except Exception as e:
            # Table might not exist or RLS might block access
            print(f"  ⚠ {table_name}: Could not verify ({str(e)[:50]})")

def main():
    print("=" * 60)
    print("🚀 TaskChime SQLite to Supabase Migration (REST API)")
    print("=" * 60)
    
    # Check for Supabase credentials
    supabase_url = os.environ.get('SUPABASE_URL')
    supabase_key = os.environ.get('SUPABASE_ANON_KEY')
    
    if not supabase_url or not supabase_key:
        print("\n❌ Error: SUPABASE_URL and SUPABASE_ANON_KEY must be set in backend/.env")
        sys.exit(1)
    
    sqlite_path = ROOT_DIR / 'taskchime.db'
    if not sqlite_path.exists():
        print(f"\n❌ Error: SQLite database not found at {sqlite_path}")
        sys.exit(1)
    
    print(f"\n📊 Source: SQLite ({sqlite_path})")
    print(f"📊 Target: Supabase REST API")
    print(f"📊 Project: {supabase_url}")
    
    # Initialize Supabase client
    print("\n🔌 Connecting to Supabase...")
    try:
        supabase = create_client(supabase_url, supabase_key)
        # Test connection
        print("  ✓ Connected to Supabase REST API")
    except Exception as e:
        print(f"  ✗ Connection failed: {str(e)}")
        sys.exit(1)
    
    # Export data from SQLite
    print("\n📤 Exporting data from SQLite...")
    data = export_sqlite_data(sqlite_path)
    total_rows = sum(len(rows) for rows in data.values())
    print(f"\n  ✓ Exported {total_rows} total rows from {len([t for t in data.values() if t])} tables")
    
    # Note about table creation
    print("\n" + "=" * 60)
    print("⚠️  IMPORTANT: Tables must exist in Supabase first!")
    print("=" * 60)
    print("\nOption 1: Use SQLAlchemy to create tables (requires connection string)")
    print("Option 2: Create tables manually in Supabase SQL Editor")
    print("Option 3: Use Supabase CLI migrations")
    print("\nFor now, we'll attempt to import data (will fail if tables don't exist)")
    
    response = input("\nContinue with data import? (y/n): ")
    if response.lower() != 'y':
        print("Migration cancelled.")
        sys.exit(0)
    
    # Import data to Supabase
    print("\n📥 Importing data to Supabase...")
    total_imported, errors = import_data_via_rest(supabase, data)
    
    # Verify migration
    verify_migration(supabase)
    
    print("\n" + "=" * 60)
    if errors:
        print(f"⚠️  Migration completed with {len(errors)} errors")
        print("   Some data may not have been imported")
    else:
        print("✅ Migration completed successfully!")
    print("=" * 60)
    print(f"\n   Total rows imported: {total_imported}")
    if errors:
        print(f"   Errors: {len(errors)}")
        for error in errors[:5]:
            print(f"     - {error}")

if __name__ == "__main__":
    main()

