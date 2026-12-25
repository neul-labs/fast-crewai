import pytest

from fast_crewai import DatabaseError


def test_bad_query_raises_database_error(tmp_path):
    from fast_crewai.database import AcceleratedSQLiteWrapper

    db = AcceleratedSQLiteWrapper(str(tmp_path / "test.db"), use_rust=False)
    with pytest.raises(DatabaseError) as excinfo:
        db.execute_query("SELECT * FROM missing_table")
    assert isinstance(excinfo.value.__cause__, Exception)
