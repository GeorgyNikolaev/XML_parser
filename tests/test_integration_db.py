from pathlib import Path


def test_full_import_relations_and_idempotency(app_client, patient_filenames) -> None:
    from src.app.core.db import session_scope
    from src.app.core.models import Diagnosis, Parameter, Patient, Therapy

    # Первый тест
    unique_patient_uuids: set[str] = set()
    for filename in patient_filenames:
        resp = app_client.post("/api/xml-files/ingest", params={"filename": filename})
        assert resp.status_code == 200, resp.text
        unique_patient_uuids.add(resp.json()["patient_uuid"])

    # Второй тест (повторное выполнение) — должен быть безопасным/идемпотентным
    for filename in patient_filenames:
        resp = app_client.post("/api/xml-files/ingest", params={"filename": filename})
        assert resp.status_code == 200, resp.text

    with session_scope() as session:
        patients = session.query(Patient).all()
        assert len(patients) == len(unique_patient_uuids)

        for patient in patients:
            diagnoses = session.query(Diagnosis).filter_by(patient_id=patient.id).all()
            therapies = session.query(Therapy).filter_by(patient_id=patient.id).all()
            parameters = session.query(Parameter).filter_by(patient_id=patient.id).all()
            assert diagnoses or therapies or parameters


def test_ingest_errors(app_client) -> None:
    # Несуществующий файл
    resp = app_client.post("/api/xml-files/ingest", params={"filename": "no_such_file.xml"})
    assert resp.status_code == 404

    # Попытка обхода файловой системы
    resp = app_client.post("/api/xml-files/ingest", params={"filename": "../secrets.xml"})
    assert resp.status_code == 400

    # Пустой filename
    resp = app_client.post("/api/xml-files/ingest", params={"filename": ""})
    assert resp.status_code == 400

    # Некорректный формат имени
    resp = app_client.post("/api/xml-files/ingest", params={"filename": "invalid?.xml"})
    assert resp.status_code == 400
