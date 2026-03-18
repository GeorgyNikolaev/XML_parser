from datetime import datetime, date
from typing import Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID
import uuid as uuid_pkg

from src.app.core.db import Base


class Patient(Base):
    __tablename__ = "patients"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    uuid: Mapped[uuid_pkg.UUID] = mapped_column(UUID(as_uuid=True), default=uuid_pkg.uuid4, unique=True, index=True)
    birth_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    gender: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)
    region: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    bmi: Mapped[Optional[Float]] = mapped_column(Float, nullable=True)
    has_cv_events_history: Mapped[bool] = mapped_column(Boolean, default=False)
    smoker: Mapped[bool] = mapped_column(Boolean, default=False)
    alcohol_abuse: Mapped[bool] = mapped_column(Boolean, default=False)
    has_allergies: Mapped[bool] = mapped_column(Boolean, default=False)

    documents: Mapped[list["DocumentHeader"]] = relationship(back_populates="patient", cascade="all, delete-orphan")
    identifiers: Mapped[list["Identifier"]] = relationship(back_populates="patient", cascade="all, delete-orphan")
    parameters: Mapped[list["Parameter"]] = relationship(back_populates="patient", cascade="all, delete-orphan")
    diagnoses: Mapped[list["Diagnosis"]] = relationship(back_populates="patient", cascade="all, delete-orphan")
    therapies: Mapped[list["Therapy"]] = relationship(back_populates="patient", cascade="all, delete-orphan")
    epicrises: Mapped[list["Epicrisis"]] = relationship(back_populates="patient", cascade="all, delete-orphan")


class DocumentHeader(Base):
    __tablename__ = "document_headers"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True, nullable=False)
    doc_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    created_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    source: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    patient: Mapped[Patient] = relationship(back_populates="documents")


class Identifier(Base):
    __tablename__ = "identifiers"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True, nullable=False)
    type: Mapped[str] = mapped_column(String(32))
    value: Mapped[str] = mapped_column(String(128), index=True)

    patient: Mapped[Patient] = relationship(back_populates="identifiers")


class Parameter(Base):
    __tablename__ = "parameters"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True, nullable=False)
    created_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    field_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    name: Mapped[str] = mapped_column(String(255))
    type: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    value_str: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    value_num: Mapped[Optional[Float]] = mapped_column(Float, nullable=True)

    patient: Mapped[Patient] = relationship(back_populates="parameters")


class Diagnosis(Base):
    __tablename__ = "diagnoses"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True, nullable=False)
    nosology_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    name: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    present: Mapped[bool] = mapped_column(Boolean, default=True)
    stage: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    risk: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    patient: Mapped[Patient] = relationship(back_populates="diagnoses")


class Therapy(Base):
    __tablename__ = "therapies"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True, nullable=False)
    drug_name: Mapped[str] = mapped_column(String(255))
    dose: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    frequency: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    patient: Mapped[Patient] = relationship(back_populates="therapies")


class Epicrisis(Base):
    __tablename__ = "epicrises"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True, nullable=False)
    created_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    examination: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    anamnesis: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    recommendations: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    patient: Mapped[Patient] = relationship(back_populates="epicrises")

