-- Create isolated schemas for each domain module
-- Mirrors the Java project's 4-schema approach

CREATE SCHEMA IF NOT EXISTS auth_schema;
CREATE SCHEMA IF NOT EXISTS document_schema;
CREATE SCHEMA IF NOT EXISTS email_schema;
CREATE SCHEMA IF NOT EXISTS sync_schema;
