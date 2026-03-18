def test_ingest_single_file_via_api(app_client, patient_filenames) -> None:
    from src.app.core.db import session_scope
    from src.app.core.models import Parameter, Patient

    filename = patient_filenames[0]
    resp = app_client.post("/api/xml-files/ingest", params={"filename": filename})
    assert resp.status_code == 200, resp.text
    payload = resp.json()

    assert payload["file"] == filename
    assert payload["patient_uuid"]
    assert payload["parameters_count"] >= 0
    assert payload["diagnoses_count"] >= 0
    assert payload["therapies_count"] >= 0

    with session_scope() as session:
        patient = session.query(Patient).filter_by(uuid=payload["patient_uuid"]).one()
        assert patient.id is not None
        params = session.query(Parameter).filter_by(patient_id=patient.id).all()
        assert len(params) >= payload["parameters_count"]


def test_ingest_all_10_files_via_api(app_client, patient_filenames) -> None:
    results = []
    for filename in patient_filenames:
        resp = app_client.post("/api/xml-files/ingest", params={"filename": filename})
        assert resp.status_code == 200, resp.text
        results.append(resp.json())

    assert len(results) == len(patient_filenames)
    assert {r["file"] for r in results} == set(patient_filenames)
    assert all(r["patient_uuid"] for r in results)
