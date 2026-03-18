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

    # Некорректный формат имени (запрещённые символы)
    resp = app_client.post("/api/xml-files/ingest", params={"filename": "invalid?.xml"})
    assert resp.status_code == 400


def test_first_file_persisted_correctly(app_client) -> None:
    from datetime import date

    from src.app.core.db import session_scope
    from src.app.core.models import Diagnosis, Identifier, Parameter, Patient, Therapy

    filename = "patient_001.xml"
    resp = app_client.post("/api/xml-files/ingest", params={"filename": filename})
    assert resp.status_code == 200, resp.text
    payload = resp.json()

    assert payload["file"] == filename
    assert payload["patient_uuid"] == "550e8400-e29b-41d4-a716-446655440001"
    assert payload["parameters_count"] == 10
    assert payload["diagnoses_count"] == 2
    assert payload["therapies_count"] == 1

    # Для надёжности проверяем фактические данные в БД.
    with session_scope() as session:
        patient = (
            session.query(Patient)
            .filter_by(uuid="550e8400-e29b-41d4-a716-446655440001")
            .one()
        )

        # Демографические данные
        assert patient.birth_date == date(1959, 3, 22)
        assert patient.gender == "М"
        assert patient.region == "Московская область"

        # Флаги, извлечённые из текста эпикриза
        assert patient.smoker is True
        assert patient.alcohol_abuse is True
        assert patient.has_cv_events_history is True
        assert patient.has_allergies is True
        assert patient.bmi == 27.8

        # Идентификаторы
        idents = session.query(Identifier).filter_by(patient_id=patient.id).all()
        types_values = {(i.type, i.value) for i in idents}
        assert ("SNILS", "123-456-789 01") in types_values
        assert ("POLIS", "1234567890123456") in types_values

        # Параметры
        params = session.query(Parameter).filter_by(patient_id=patient.id).all()
        assert len(params) == 10
        names = {p.name for p in params}
        assert {"Возраст", "Пол", "Рост", "Вес", "ИМТ"}.issubset(names)

        # Диагнозы
        diagnoses = session.query(Diagnosis).filter_by(patient_id=patient.id).all()
        assert len(diagnoses) == 2
        nosology_ids = {d.nosology_id for d in diagnoses}
        assert nosology_ids == {1, 5}

        # Терапии
        therapies = session.query(Therapy).filter_by(patient_id=patient.id).all()
        assert len(therapies) == 1
        assert therapies[0].drug_name == "Амлодипин"
