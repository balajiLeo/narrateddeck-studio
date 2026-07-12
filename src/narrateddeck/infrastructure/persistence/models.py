"""ORM models for project persistence."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ProjectRow(Base):
    __tablename__ = "projects"
    project_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    source_path: Mapped[str] = mapped_column(Text)
    source_fingerprint: Mapped[str] = mapped_column(String(64))
    working_copy: Mapped[str] = mapped_column(Text)
    voice_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    settings: Mapped[dict] = mapped_column(JSON, default=dict)
    provider_versions: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[str] = mapped_column(String(40), default=_now)
    updated_at: Mapped[str] = mapped_column(String(40), default=_now, onupdate=_now)
    slides: Mapped[list[SlideRow]] = relationship(back_populates="project",
                                                    cascade="all, delete-orphan")
    exports: Mapped[list[ExportRow]] = relationship(back_populates="project",
                                                      cascade="all, delete-orphan")
    errors: Mapped[list[ErrorRow]] = relationship(back_populates="project",
                                                    cascade="all, delete-orphan")


class SlideRow(Base):
    __tablename__ = "slides"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.project_id"))
    slide_id: Mapped[int] = mapped_column(Integer)          # stable p:sldId
    slide_number: Mapped[int] = mapped_column(Integer)
    original_script: Mapped[str] = mapped_column(Text, default="")
    edited_script: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="missing_script")
    audio_versions: Mapped[list] = mapped_column(JSON, default=list)
    active_audio: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    settings_hash: Mapped[str | None] = mapped_column(String(40), nullable=True)
    approved: Mapped[bool] = mapped_column(Boolean, default=False)
    last_error: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    slide_settings: Mapped[dict] = mapped_column(JSON, default=dict)
    project: Mapped[ProjectRow] = relationship(back_populates="slides")


class ExportRow(Base):
    __tablename__ = "exports"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.project_id"))
    mode: Mapped[str] = mapped_column(String(30))
    output_path: Mapped[str] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(String(40), default=_now)
    validation: Mapped[dict] = mapped_column(JSON, default=dict)
    project: Mapped[ProjectRow] = relationship(back_populates="exports")


class ErrorRow(Base):
    __tablename__ = "errors"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.project_id"))
    slide_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    code: Mapped[str] = mapped_column(String(20))
    message: Mapped[str] = mapped_column(Text)
    diagnostic_id: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[str] = mapped_column(String(40), default=_now)
    project: Mapped[ProjectRow] = relationship(back_populates="errors")
