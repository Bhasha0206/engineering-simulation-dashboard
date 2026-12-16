from datetime import datetime, timezone
from sqlalchemy import String, Float, Integer, DateTime, ForeignKey, Text, UniqueConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base

def utcnow():
    return datetime.now(timezone.utc)

class Project(Base):
    __tablename__ = "projects"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    components: Mapped[list["Component"]] = relationship(back_populates="project", cascade="all, delete-orphan")

class Component(Base):
    __tablename__ = "components"
    __table_args__ = (UniqueConstraint("project_id", "name", name="uq_component_project_name"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    project: Mapped[Project] = relationship(back_populates="components")
    revisions: Mapped[list["RevisionResult"]] = relationship(back_populates="component", cascade="all, delete-orphan")
    demands: Mapped[list["Demand"]] = relationship(back_populates="component")

class RevisionResult(Base):
    __tablename__ = "revision_results"
    __table_args__ = (UniqueConstraint("component_id", "revision", name="uq_component_revision"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    component_id: Mapped[int] = mapped_column(ForeignKey("components.id"), index=True)
    revision: Mapped[str] = mapped_column(String(100), index=True)
    source_path: Mapped[str] = mapped_column(String(500))
    source_hash: Mapped[str] = mapped_column(String(64))
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    sample_count: Mapped[int] = mapped_column(Integer, default=0)
    peak_frequency_hz: Mapped[float] = mapped_column(Float)
    peak_magnitude_mm: Mapped[float] = mapped_column(Float)
    assessed_peak_frequency_hz: Mapped[float] = mapped_column(Float)
    assessed_peak_magnitude_mm: Mapped[float] = mapped_column(Float)
    assessment_status: Mapped[str] = mapped_column(String(20))
    component: Mapped[Component] = relationship(back_populates="revisions")
    samples: Mapped[list["Sample"]] = relationship(back_populates="result", cascade="all, delete-orphan", order_by="Sample.frequency_hz")

class Sample(Base):
    __tablename__ = "samples"
    __table_args__ = (UniqueConstraint("result_id", "frequency_hz", name="uq_result_frequency"), Index("ix_sample_result_frequency", "result_id", "frequency_hz"))
    id: Mapped[int] = mapped_column(primary_key=True)
    result_id: Mapped[int] = mapped_column(ForeignKey("revision_results.id", ondelete="CASCADE"), index=True)
    frequency_hz: Mapped[float] = mapped_column(Float)
    magnitude_mm: Mapped[float] = mapped_column(Float)
    result: Mapped[RevisionResult] = relationship(back_populates="samples")

class Demand(Base):
    __tablename__ = "demands"
    id: Mapped[int] = mapped_column(primary_key=True)
    component_id: Mapped[int] = mapped_column(ForeignKey("components.id"), index=True)
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="Open", index=True)
    origin_type: Mapped[str] = mapped_column(String(20), default="manual")
    origin_result_id: Mapped[int | None] = mapped_column(ForeignKey("revision_results.id"), nullable=True)
    origin_metric: Mapped[str | None] = mapped_column(String(100), nullable=True)
    origin_value_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    origin_frequency_hz: Mapped[float | None] = mapped_column(Float, nullable=True)
    origin_limit_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    component: Mapped[Component] = relationship(back_populates="demands")
    origin_result: Mapped[RevisionResult | None] = relationship(foreign_keys=[origin_result_id])
