from pathlib import Path

from src.app import Base, get_engine, session_scope
from src.app import Diagnosis, Patient, Therapy
from src.app.services.xml_parser import load_directory


def setup_module() -> None:
    engine = get_engine()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def test_full_import_and_relations() -> None:
    project_root = Path(__file__).resolve().parents[1]
    data_dir = project_root / "data"
    load_directory(data_dir)

    with session_scope() as session:
        patients = session.query(Patient).all()
        assert len(patients) == 10

        for patient in patients:
            # Each patient should have links to diagnoses and therapies where present
            diagnoses = session.query(Diagnosis).filter_by(patient_id=patient.id).all()
            therapies = session.query(Therapy).filter_by(patient_id=patient.id).all()
            assert diagnoses  # at least one diagnosis
            assert therapies  # at least one therapy


