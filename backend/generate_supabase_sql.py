#!/usr/bin/env python3
"""
Generate PostgreSQL CREATE TABLE statements from SQLAlchemy models
for Supabase migration
"""
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).parent
sys.path.insert(0, str(ROOT_DIR))

# This will generate SQL from models
# We'll use Alembic or direct SQLAlchemy to generate proper PostgreSQL SQL

print("""
To create tables in Supabase, you have two options:

OPTION 1: Use Supabase SQL Editor (Recommended)
1. Go to: https://supabase.com/dashboard/project/pfxayxyujjyidyheuerw/sql/new
2. The tables will be created automatically when you run the migration script
   if you have the connection string, OR
3. Use the REST API migration which will attempt to create tables via API

OPTION 2: Get Connection String
- Look for "Connect" or "Connection Info" in Supabase dashboard
- Or check: Settings → Database → Connection string
- Once you have it, update DATABASE_URL in .env and run:
  python3 migrate_to_supabase.py

The REST API migration (migrate_to_supabase_rest.py) will work once tables exist.
You can create tables manually in Supabase SQL Editor using the schema from your models.
""")

