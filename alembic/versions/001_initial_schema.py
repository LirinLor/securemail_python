"""Initial schema — all 4 domain schemas with tables.

Revision ID: 001
Revises:
Create Date: 2025-01-01 00:00:00.000000
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── auth_schema ──────────────────────────────────────────────────
    op.execute("CREATE SCHEMA IF NOT EXISTS auth_schema")

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("username", sa.String(50), unique=True, nullable=False),
        sa.Column("email", sa.String(255), unique=True, nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        schema="auth_schema",
    )

    op.create_table(
        "roles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(20), unique=True, nullable=False),
        schema="auth_schema",
    )

    op.create_table(
        "user_roles",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("auth_schema.users.id"), primary_key=True),
        sa.Column("role_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("auth_schema.roles.id"), primary_key=True),
        schema="auth_schema",
    )

    # Seed default roles
    op.execute("INSERT INTO auth_schema.roles (id, name) VALUES (gen_random_uuid(), 'ADMIN')")
    op.execute("INSERT INTO auth_schema.roles (id, name) VALUES (gen_random_uuid(), 'USER')")
    op.execute("INSERT INTO auth_schema.roles (id, name) VALUES (gen_random_uuid(), 'AUDITOR')")

    # ── document_schema ──────────────────────────────────────────────
    op.execute("CREATE SCHEMA IF NOT EXISTS document_schema")

    op.create_table(
        "documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("file_path", sa.String(500), nullable=False),
        sa.Column("encrypted_file_path", sa.String(500), nullable=True),
        sa.Column("decrypted_file_path", sa.String(500), nullable=True),
        sa.Column("status", sa.String(20), server_default="CREATED", nullable=False),
        sa.Column("signature", sa.Text(), nullable=True),
        sa.Column("sender_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("recipient_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        schema="document_schema",
    )
    op.create_index("ix_documents_owner_id", "documents", ["owner_id"], schema="document_schema")
    op.create_index("ix_documents_status", "documents", ["status"], schema="document_schema")

    op.create_table(
        "user_keys",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), unique=True, nullable=False),
        sa.Column("public_key_pem", sa.Text(), nullable=False),
        sa.Column("encrypted_private_key", sa.Text(), nullable=False),
        sa.Column("algorithm", sa.String(10), server_default="RSA", nullable=False),
        sa.Column("key_size", sa.Integer(), server_default="2048", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        schema="document_schema",
    )

    op.create_table(
        "audit_log",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("operation", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        schema="document_schema",
    )
    op.create_index("ix_audit_log_created_at", "audit_log", ["created_at"], schema="document_schema")
    op.create_index("ix_audit_log_document_id", "audit_log", ["document_id"], schema="document_schema")

    # ── email_schema ─────────────────────────────────────────────────
    op.execute("CREATE SCHEMA IF NOT EXISTS email_schema")

    op.create_table(
        "email_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sender_email", sa.String(255), nullable=False),
        sa.Column("recipient_email", sa.String(255), nullable=False),
        sa.Column("subject", sa.String(500), nullable=False),
        sa.Column("status", sa.String(20), server_default="PENDING", nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("max_retries", sa.Integer(), server_default="3", nullable=False),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        schema="email_schema",
    )
    op.create_index("ix_email_tasks_status", "email_tasks", ["status"], schema="email_schema")
    op.create_index("ix_email_tasks_document_id", "email_tasks", ["document_id"], schema="email_schema")

    op.create_table(
        "incoming_emails",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("message_id", sa.String(500), unique=True, nullable=False),
        sa.Column("from_address", sa.String(255), nullable=False),
        sa.Column("subject", sa.String(500), nullable=True),
        sa.Column("has_attachment", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("processed", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        schema="email_schema",
    )

    # ── sync_schema ──────────────────────────────────────────────────
    op.execute("CREATE SCHEMA IF NOT EXISTS sync_schema")

    op.create_table(
        "sync_log",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("sync_type", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("found_count", sa.Integer(), nullable=True),
        sa.Column("new_count", sa.Integer(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("period_from", sa.Date(), nullable=True),
        sa.Column("period_to", sa.Date(), nullable=True),
        schema="sync_schema",
    )


def downgrade() -> None:
    op.drop_table("sync_log", schema="sync_schema")
    op.drop_table("incoming_emails", schema="email_schema")
    op.drop_table("email_tasks", schema="email_schema")
    op.drop_table("audit_log", schema="document_schema")
    op.drop_table("user_keys", schema="document_schema")
    op.drop_table("documents", schema="document_schema")
    op.drop_table("user_roles", schema="auth_schema")
    op.drop_table("roles", schema="auth_schema")
    op.drop_table("users", schema="auth_schema")
