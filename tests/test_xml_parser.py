from pathlib import Path

from src.app.core.db import Base, get_engine, session_scope
from app.core.models import Parameter, Patient
from src.app.services.xml_parser import load_directory, parse_and_store_xml


def setup_module() -> None:
    engine = get_engine()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def test_parse_single_file(tmp_path: Path) -> None:
    # Use existing sample file from data directory
    project_root = Path(__file__).resolve().parents[1]
    data_dir = project_root / "data"
    sample_file = data_dir / "patient_001.xml"

    stats = parse_and_store_xml(sample_file)

    assert stats.parameters_count > 0
    with session_scope() as session:
        patient = session.query(Patient).filter_by(uuid=stats.patient_uuid).one()
        assert patient.region is not None
        params = session.query(Parameter).filter_by(patient_id=patient.id).all()
        assert len(params) == stats.parameters_count


def test_load_directory_10_files() -> None:
    project_root = Path(__file__).resolve().parents[1]
    data_dir = project_root / "data"
    stats_list = load_directory(data_dir)
    assert len(stats_list) == 10


if __name__ == "__main__":
    setup_module()
    test_load_directory_10_files()