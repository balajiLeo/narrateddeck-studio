"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-07-11
"""
import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "projects",
        sa.Column("project_id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(200)),
        sa.Column("source_path", sa.Text),
        sa.Column("source_fingerprint", sa.String(64)),
        sa.Column("working_copy", sa.Text),
        sa.Column("voice_id", sa.String(100), nullable=True),
        sa.Column("settings", sa.JSON),
        sa.Column("provider_versions", sa.JSON),
        sa.Column("created_at", sa.String(40)),
        sa.Column("updated_at", sa.String(40)))
    op.create_table(
        "slides",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("project_id", sa.String(36), sa.ForeignKey("projects.project_id")),
        sa.Column("slide_id", sa.Integer),
        sa.Column("slide_number", sa.Integer),
        sa.Column("original_script", sa.Text),
        sa.Column("edited_script", sa.Text, nullable=True),
        sa.Column("status", sa.String(30)),
        sa.Column("audio_versions", sa.JSON),
        sa.Column("active_audio", sa.Text, nullable=True),
        sa.Column("duration_s", sa.Float, nullable=True),
        sa.Column("settings_hash", sa.String(40), nullable=True),
        sa.Column("approved", sa.Boolean),
        sa.Column("last_error", sa.JSON, nullable=True),
        sa.Column("slide_settings", sa.JSON))
    op.create_table(
        "exports",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("project_id", sa.String(36), sa.ForeignKey("projects.project_id")),
        sa.Column("mode", sa.String(30)),
        sa.Column("output_path", sa.Text),
        sa.Column("created_at", sa.String(40)),
        sa.Column("validation", sa.JSON))
    op.create_table(
        "errors",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("project_id", sa.String(36), sa.ForeignKey("projects.project_id")),
        sa.Column("slide_number", sa.Integer, nullable=True),
        sa.Column("code", sa.String(20)),
        sa.Column("message", sa.Text),
        sa.Column("diagnostic_id", sa.String(20)),
        sa.Column("created_at", sa.String(40)))


def downgrade() -> None:
    for table in ("errors", "exports", "slides", "projects"):
        op.drop_table(table)
