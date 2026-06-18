-- SimplifyedOps initial database setup

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";  -- for fast text search

-- Create indexes hint for migrations
-- All table creation is handled by Alembic migrations
