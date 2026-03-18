"""Парсинг"""
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional

from loguru import logger
from lxml import etree

from src.app.core.db import session_scope
from src.app.core.models import (
    Diagnosis,
    DocumentHeader,
    Epicrisis,
    Identifier,
    Parameter,
    Patient,
    Therapy,
)


@dataclass
class ParsedFileStats:
    file_path: Path
    patient_uuid: str
    parameters_count: int
    diagnoses_count: int
    therapies_count: int


def _parse_datetime(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        logger.warning("Failed to parse datetime: {}", value)
        return None


def _parse_float(value: Optional[str]) -> Optional[float]:
    if value is None:
        return None
    normalized = value.replace(",", ".")
    try:
        return float(normalized)
    except ValueError:
        return None


def _infer_patient_flags_from_epicrisis(patient: Patient, epicrisis_text: str) -> None:
    text_lower = epicrisis_text.lower()
    if any(word in text_lower for word in ("курит", "курение", "smokes", "smoker")):
        patient.smoker = True
    if any(
        word in text_lower
        for word in ("алкоголь", "alcohol", "злоупотребляет алкоголем")
    ):
        patient.alcohol_abuse = True
    if any(
        word in text_lower
        for word in ("инфаркт", "им ", "инсульт", "stroke", "myocardial infarction")
    ):
        patient.has_cv_events_history = True
    if any(
            word in text_lower
           for word in ("аллергия", "allerg")):
        patient.has_allergies = True


def _maybe_compute_bmi_from_parameters(patient: Patient, parameters: list[Parameter]):
    height_cm = None
    weight_kg = None
    for p in parameters:
        name = p.name.lower()
        if "рост" in name or "height" in name:
            height_cm = p.value_num or _parse_float(p.value_str)
        if "вес" in name or "weight" in name:
            weight_kg = p.value_num or _parse_float(p.value_str)
        if "имт" in name or "bmi" in name:
            patient.bmi = p.value_num or _parse_float(p.value_str)
    if patient.bmi is None and height_cm and weight_kg:
        try:
            h_m = height_cm / 100.0
            if h_m > 0:
                patient.bmi = round(weight_kg / (h_m * h_m), 1)
        except Exception:  # noqa: B902
            logger.exception("Failed to compute BMI for patient {}", patient.uuid)


def update_if_not_none(obj, field, value):
    """Обновление, если не None"""
    if value is not None:
        setattr(obj, field, value)


def parse_and_store_xml(file_path: Path) -> ParsedFileStats:
    """Парсит xml файл"""
    tree = etree.parse(str(file_path))
    root = tree.getroot()

    with session_scope() as session:
        patient_uuid = root.findtext(".//patient/uuid")
        if not patient_uuid:
            raise ValueError(f"No patient UUID in file {file_path}")

        # patient = Patient(uuid=patient_uuid)
        patient = session.query(Patient).filter_by(uuid=str(patient_uuid)).one_or_none()

        if patient is None:
            patient = Patient(uuid=patient_uuid)
            session.add(patient)

        # demographics
        parsed_birth_date = None
        birth_date_text = root.findtext(".//patient/demographics/birthDate")
        if birth_date_text:
            try:
                parsed_birth_date = datetime.strptime(birth_date_text, "%Y-%m-%d").date()
            except ValueError:
                logger.warning("Failed to parse birthDate '{}'", birth_date_text)
        gender = root.findtext(".//patient/demographics/gender")
        region = root.findtext(".//patient/demographics/region")

        update_if_not_none(patient, "birth_date", parsed_birth_date)
        update_if_not_none(patient, "gender", gender)
        update_if_not_none(patient, "region", region)

        session.flush()

        # header
        doc_id = root.findtext(".//header/docId") or ""
        created_at = _parse_datetime(root.findtext(".//header/createdAt"))
        source = root.findtext(".//header/source")
        header = session.query(DocumentHeader).filter_by(
            patient_id=patient.id,
            doc_id=doc_id,
            created_at=created_at,
            source=source
        ).one_or_none()

        if not header:
            session.add(DocumentHeader(
                patient_id=patient.id,
                doc_id=doc_id,
                source=source)
            )

        # identifiers
        for ident_el in root.findall(".//patient/identifiers/identifier"):
            ident_type = ident_el.get("type") or ""
            ident_value = (ident_el.text or "").strip()

            identifier = session.query(Identifier).filter_by(
                patient_id=patient.id,
                type=ident_type,
                value=ident_value
            ).one_or_none()

            if not identifier:
                session.add(Identifier(
                    patient_id=patient.id,
                    type=ident_type,
                    value=ident_value)
                )

        # parameters
        parameters: list[Parameter] = []
        for param_el in root.findall(".//parameters/parameter"):
            value_text = (param_el.text or "").strip()
            field_id = int(param_el.get("fieldId")) if param_el.get("fieldId") else None
            name = param_el.get("name") or ""
            type = param_el.get("type")
            value_str = value_text
            value_num = _parse_float(value_text)

            parameter = session.query(Parameter).filter_by(
                patient_id=patient.id,
                created_at=created_at,
                field_id=field_id,
                value_str=value_str
            ).one_or_none()

            if not parameter:
                parameter = Parameter(
                    patient_id=patient.id,
                    field_id=field_id,
                    name=name,
                    created_at=created_at,
                    type=type,
                    value_str=value_str,
                    value_num=value_num
                )

                session.add(parameter)
            parameters.append(parameter)

        # epicrisis
        examination = root.findtext(".//epicrisis/examination") or ""
        anamnesis = root.findtext(".//epicrisis/anamnesis") or ""
        recommendations = root.findtext(".//epicrisis/recommendations") or ""
        if examination or anamnesis or recommendations:
            epi = session.query(Epicrisis).filter_by(
                patient_id=patient.id,
                created_at=created_at
            ).one_or_none()

            if epi is None:
                epi = Epicrisis(
                    patient_id=patient.id,
                    created_at=created_at,
                )
                session.add(epi)

            # обновляем ТОЛЬКО если есть новые данные
            update_if_not_none(epi, "examination", examination or None)
            update_if_not_none(epi, "anamnesis", anamnesis or None)
            update_if_not_none(epi, "recommendations", recommendations or None)

            session.add(epi)
            _infer_patient_flags_from_epicrisis(
                patient, " ".join([examination, anamnesis, recommendations])
            )

        _maybe_compute_bmi_from_parameters(patient, parameters)

        # diagnoses
        diagnoses_count = 0
        for nosology_el in root.findall(".//diagnosis/nosology"):
            nosology_id = int(nosology_el.get("id")) if nosology_el.get("id") else None
            name = nosology_el.get("name") or ""
            created_at = created_at
            present = (nosology_el.get("present", "true").lower() == "true")
            stage = (
                (nosology_el.findtext("stage") or "").strip()
                if nosology_el.find("stage") is not None
                else None
            )
            risk = (
                (nosology_el.findtext("risk") or "").strip()
                if nosology_el.find("risk") is not None
                else None
            )

            diagnosis = session.query(Diagnosis).filter_by(
                patient_id=patient.id,
                nosology_id=nosology_id,
                created_at=created_at
            ).one_or_none()

            if not diagnosis:
                diagnosis = Diagnosis(
                    patient_id=patient.id,
                    nosology_id=nosology_id,
                    name=name,
                    present=present,
                    created_at=created_at,
                    stage=stage,
                    risk=risk
                )

            update_if_not_none(diagnosis, "name", name)
            update_if_not_none(diagnosis, "present", present)
            update_if_not_none(diagnosis, "stage", stage)
            update_if_not_none(diagnosis, "risk", risk)

            diagnoses_count += 1
            session.add(diagnosis)

        # therapies
        therapies_count = 0
        for drug_el in root.findall(".//therapies/drug"):
            drug_name = drug_el.get("name") or ""
            dose = drug_el.get("dose")
            frequency = drug_el.get("frequency")

            therapy = session.query(Therapy).filter_by(
                patient_id=patient.id,
                drug_name=drug_name,
                dose=dose,
                frequency=frequency,
                created_at=created_at
            ).one_or_none()

            if not therapy:
                therapy = Therapy(
                    patient_id=patient.id,
                    drug_name=drug_name,
                    dose=dose,
                    frequency=frequency,
                    created_at=created_at
                )
                session.add(therapy)

            therapies_count += 1

        logger.info(
            "Parsed file {} (patient uuid={}, parameters={}, diagnoses={}, therapies={})",
            file_path,
            patient_uuid,
            len(parameters),
            diagnoses_count,
            therapies_count,
        )

        return ParsedFileStats(
            file_path=file_path,
            patient_uuid=patient_uuid,
            parameters_count=len(parameters),
            diagnoses_count=diagnoses_count,
            therapies_count=therapies_count,
        )


def load_directory(xml_dir: Path) -> list[ParsedFileStats]:
    xml_files: Iterable[Path] = sorted(xml_dir.glob("*.xml"))
    results: list[ParsedFileStats] = []
    for file_path in xml_files:
        results.append(parse_and_store_xml(file_path))
    return results

