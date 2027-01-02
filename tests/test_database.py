"""Tests for AcceleratedSQLiteWrapper."""

import datetime

import pytest

from fast_crewai.database import _RUST_AVAILABLE, AcceleratedSQLiteWrapper, DatabaseError


def _db(tmp_path):
    db = AcceleratedSQLiteWrapper(str(tmp_path / "memories.db"), use_rust=False)
    db.save_memory("Raised prices by 50% in Q3", {}, "2026-01-01T00:00:00", 1.0)
    db.save_memory("Raised prices by 50 dollars", {}, "2026-01-02T00:00:00", 1.0)
    db.save_memory("Renamed user_id column", {}, "2026-01-03T00:00:00", 1.0)
    db.save_memory("Renamed userXid column", {}, "2026-01-04T00:00:00", 1.0)
    db.save_memory(r"Escaped a\b path", {}, "2026-01-05T00:00:00", 1.0)
    return db


def _descriptions(results):
    return sorted(row["task_description"] for row in results)


def test_python_search_treats_percent_literally(tmp_path):
    results = _db(tmp_path)._python_search_memories("50%")
    assert _descriptions(results) == ["Raised prices by 50% in Q3"]


def test_python_search_treats_underscore_literally(tmp_path):
    results = _db(tmp_path)._python_search_memories("user_id")
    assert _descriptions(results) == ["Renamed user_id column"]


def test_python_search_treats_backslash_literally(tmp_path):
    results = _db(tmp_path)._python_search_memories(r"a\b")
    assert _descriptions(results) == [r"Escaped a\b path"]


def test_python_search_still_matches_substrings(tmp_path):
    results = _db(tmp_path)._python_search_memories("Raised prices")
    assert _descriptions(results) == [
        "Raised prices by 50 dollars",
        "Raised prices by 50% in Q3",
    ]


def test_python_search_matches_whole_tokens(tmp_path):
    db = AcceleratedSQLiteWrapper(str(tmp_path / "tokens.db"), use_rust=False)
    for index, text in enumerate(["aa", "ba", "a", "alpha a beta"]):
        db.save_memory(text, {}, f"2026-01-01T00:00:{index:02d}", 1.0)

    results = db.search_memories_fts("a")

    assert _descriptions(results) == ["a", "alpha a beta"]


@pytest.mark.parametrize(
    ("text", "query"),
    [
        ("auth", "AUTH"),
        ("café", "cafe"),
        ("cafe", "café"),
        ("CAFÉ", "cafe"),
        ("cafe\u0301", "cafe"),
    ],
)
def test_python_search_matches_fts_case_and_diacritics(tmp_path, text, query):
    db = AcceleratedSQLiteWrapper(str(tmp_path / "unicode.db"), use_rust=False)
    db.save_memory(text, {}, "2026-01-01T00:00:00", 1.0)

    results = db.search_memories_fts(query)

    assert _descriptions(results) == [text]


# The type of "id" must not depend on whether the Rust extension is used.
# (The ids avoid the word "rust": conftest.py would otherwise mark these tests
# rust_required and skip them.)
_BACKENDS = [
    pytest.param(False, id="pure-python"),
    pytest.param(
        True,
        id="native-extension",
        marks=pytest.mark.skipif(not _RUST_AVAILABLE, reason="Rust extension not built"),
    ),
]


@pytest.mark.parametrize("use_rust", _BACKENDS)
def test_search_memories_fts_returns_int_ids(tmp_path, use_rust):
    db = AcceleratedSQLiteWrapper(str(tmp_path / "ids.db"), use_rust=use_rust)
    assert db.implementation == ("rust" if use_rust else "python")
    db.save_memory("Deploy the billing service", {}, "2026-01-01T00:00:00", 1.0)

    results = db.search_memories_fts("billing")

    assert results
    assert all(type(row["id"]) is int for row in results), results


@pytest.mark.parametrize("use_rust", _BACKENDS)
def test_get_all_memories_returns_int_ids(tmp_path, use_rust):
    db = AcceleratedSQLiteWrapper(str(tmp_path / "ids.db"), use_rust=use_rust)
    db.save_memory("Deploy the billing service", {}, "2026-01-01T00:00:00", 1.0)
    db.save_memory("Rotate the API keys", {}, "2026-01-02T00:00:00", 1.0)

    results = db.get_all_memories()

    assert len(results) == 2
    assert all(type(row["id"]) is int for row in results), results


# FTS5 must treat the user's text literally. The native path sets "rank" from
# bm25() (non-zero) and the LIKE fallback sets it to 0.0, so a non-zero rank
# shows the FTS5 search ran.
_native_only = pytest.mark.skipif(not _RUST_AVAILABLE, reason="native extension not built")


def _native_db(tmp_path):
    db = AcceleratedSQLiteWrapper(str(tmp_path / "fts.db"), use_rust=True)
    db.save_memory("What's next for the user-id migration?", {}, "2026-01-01T00:00:00", 1.0)
    db.save_memory('Ship the "beta" build to staging', {}, "2026-01-02T00:00:00", 1.0)
    db.save_memory(
        "Ratio a:b is fine AND stable, NOT flaky OR slow", {}, "2026-01-03T00:00:00", 1.0
    )
    db.save_memory("Deploy the billing service", {}, "2026-01-04T00:00:00", 1.0)
    db.save_memory("Billing reports are late", {}, "2026-01-05T00:00:00", 1.0)
    return db


@_native_only
@pytest.mark.parametrize(
    "query, expected",
    [
        ("what's next?", "What's next for the user-id migration?"),
        ("user-id", "What's next for the user-id migration?"),
        ('"beta', 'Ship the "beta" build to staging'),
        ("a:b", "Ratio a:b is fine AND stable, NOT flaky OR slow"),
        ("stable AND", "Ratio a:b is fine AND stable, NOT flaky OR slow"),
        ("NOT flaky", "Ratio a:b is fine AND stable, NOT flaky OR slow"),
        ("flaky OR", "Ratio a:b is fine AND stable, NOT flaky OR slow"),
    ],
    # Explicit ids: conftest.py marks and deselects tests whose id contains
    # words such as "slow".
    ids=["apostrophe", "hyphen", "double-quote", "colon", "and", "not", "or"],
)
def test_fts_search_handles_punctuation_and_operators(tmp_path, query, expected):
    db = _native_db(tmp_path)

    results = db.search_memories_fts(query)

    assert [row["task_description"] for row in results] == [expected]
    assert results[0]["rank"] != 0.0, "fell back to the LIKE search"


@_native_only
def test_fts_search_plain_multi_word_query_requires_every_word(tmp_path):
    db = _native_db(tmp_path)

    results = db.search_memories_fts("billing service")

    assert [row["task_description"] for row in results] == ["Deploy the billing service"]
    assert results[0]["rank"] != 0.0


@_native_only
def test_fts_search_single_word_matches_all_rows_with_it(tmp_path):
    db = _native_db(tmp_path)

    results = db.search_memories_fts("billing")

    assert sorted(row["task_description"] for row in results) == [
        "Billing reports are late",
        "Deploy the billing service",
    ]
    assert all(row["rank"] != 0.0 for row in results)


# A failed native call must not turn the native path off for later calls (#60), and it
# must not be repeated with Python's sqlite3 (#114).
class _FailingWrapper:
    """Stands in for the native wrapper; every call raises the same error."""

    def __init__(self, error):
        self._error = error

    def _fail(self, *args):
        raise self._error

    execute_query = execute_update = execute_batch = _fail
    insert_memory = search_memories = get_all_memories = load_memories = _fail


def _no_python_connection(*args, **kwargs):
    raise AssertionError("opened the database with Python's sqlite3")


_CALLS = [
    pytest.param(lambda db: db.execute_query("SELECT 1 AS one"), id="query"),
    pytest.param(lambda db: db.execute_update("DELETE FROM long_term_memories"), id="update"),
    pytest.param(
        lambda db: db.execute_batch([("DELETE FROM long_term_memories", None)]), id="batch"
    ),
    pytest.param(lambda db: db.save_memory("Deploy", {}, "2026-01-02T00:00:00", 1.0), id="save"),
    pytest.param(lambda db: db.search_memories_fts("billing"), id="search"),
    pytest.param(lambda db: db.get_all_memories(), id="get-all"),
    pytest.param(lambda db: db.load_memories("Deploy"), id="load"),
]


def _db_with_failing_wrapper(tmp_path, error):
    db = AcceleratedSQLiteWrapper(str(tmp_path / "fallback.db"), use_rust=False)
    db._wrapper = _FailingWrapper(error)
    db._use_rust = True
    return db


@pytest.mark.parametrize("call", _CALLS)
@pytest.mark.parametrize(
    "error",
    [
        RuntimeError("Failed to execute update: near NOT: syntax error"),
        RuntimeError("Failed to read row: Invalid column type Text at index: 2"),
        RuntimeError("Failed to get connection: timed out waiting for connection"),
        TypeError("type 'object' is not supported as a SQL parameter"),
        ValueError("Failed to execute query: no value for parameter :id"),
    ],
    ids=["execute", "read", "connection", "type", "value"],
)
def test_native_error_is_raised_and_not_retried_in_python(tmp_path, monkeypatch, call, error):
    db = _db_with_failing_wrapper(tmp_path, error)
    monkeypatch.setattr("fast_crewai.database.sqlite3.connect", _no_python_connection)

    with pytest.raises(DatabaseError) as excinfo:
        call(db)

    assert str(excinfo.value) == str(error)
    assert excinfo.value.__cause__ is error
    assert db._use_rust is True


@pytest.mark.parametrize("use_rust", _BACKENDS)
def test_bad_statement_raises_and_keeps_the_backend(tmp_path, use_rust):
    db = AcceleratedSQLiteWrapper(str(tmp_path / "errors.db"), use_rust=use_rust)

    with pytest.raises(Exception, match="syntax error"):
        db.execute_update("NOT SQL")

    assert db._use_rust is use_rust


@pytest.mark.parametrize("use_rust", _BACKENDS)
@pytest.mark.parametrize("params", [{"id": 1}, {"id": "1"}], ids=["int", "str"])
def test_named_parameters_work_and_keep_the_backend(tmp_path, use_rust, params):
    db = AcceleratedSQLiteWrapper(str(tmp_path / "params.db"), use_rust=use_rust)
    db.save_memory("Deploy the billing service", {}, "2026-01-01T00:00:00", 1.0)

    assert db.execute_query("SELECT id FROM long_term_memories WHERE id = :id", params)
    assert db.execute_update("DELETE FROM long_term_memories WHERE id = :id", params) == 1

    assert db._use_rust is use_rust


@pytest.mark.parametrize("use_rust", _BACKENDS)
def test_load_memories_returns_the_latest_rows_with_their_types(tmp_path, use_rust):
    db = AcceleratedSQLiteWrapper(str(tmp_path / "load.db"), use_rust=use_rust)
    db.save_memory("Deploy", {"run": 1}, "2026-01-01T00:00:00", 1)
    db.save_memory("Deploy", {"run": 2}, "2026-01-02T00:00:00", 0.9)
    db.save_memory("Deploy", {"run": 3}, "2026-01-02T00:00:00", 0.5)
    db.save_memory("Deploy the billing service", {}, "2026-01-03T00:00:00", 1.0)
    db.execute_update("INSERT INTO long_term_memories (task_description) VALUES ('Empty')")

    # The newest first, and the lower score first when the dates are equal.
    assert db.load_memories("Deploy", latest_n=2) == [
        {"metadata": {"run": 3}, "datetime": "2026-01-02T00:00:00", "score": 0.5},
        {"metadata": {"run": 2}, "datetime": "2026-01-02T00:00:00", "score": 0.9},
    ]
    assert len(db.load_memories("Deploy")) == 3
    assert all(type(row["score"]) is float for row in db.load_memories("Deploy"))
    assert db.load_memories("Empty") == [{"metadata": None, "datetime": None, "score": None}]
    assert db.load_memories("Missing") is None


@pytest.fixture(params=[False, pytest.param(True, marks=_native_only)], ids=["python", "native"])
def db(request, tmp_path, monkeypatch):
    """A wrapper on each path. The native one fails if it opens the file with Python.

    Python's sqlite3 is a second copy of SQLite in the process. On POSIX systems the
    two copies do not see each other's file locks, which can corrupt the database.
    """
    db = AcceleratedSQLiteWrapper(str(tmp_path / "both.db"), use_rust=request.param)
    if request.param:
        assert db.implementation == "rust"
        monkeypatch.setattr("fast_crewai.database.sqlite3.connect", _no_python_connection)
    return db


def _typed(value):
    """Pair values with their types, because 1 == 1.0 == True."""
    return [(type(item), item) for item in value]


def test_query_returns_sqlite_types(db):
    [row] = db.execute_query(
        "SELECT 7 AS a, 0.5 AS b, 'text' AS c, NULL AS d, x'00ff' AS e, 1.0 AS f, '8' AS g"
    )

    assert list(row) == list("abcdefg")
    assert _typed(row.values()) == _typed([7, 0.5, "text", None, b"\x00\xff", 1.0, "8"])


@pytest.mark.parametrize(
    "query, params",
    [
        ("SELECT ? AS a, ? AS b, ? AS c, ? AS d, ? AS e", (1, 2.5, "x", None, b"\x01")),
        ("SELECT ? AS a, ? AS b, ? AS c, ? AS d, ? AS e", [1, 2.5, "x", None, b"\x01"]),
        (
            "SELECT :a AS a, @b AS b, $c AS c, :d AS d, :e AS e",
            {"a": 1, "b": 2.5, "c": "x", "d": None, "e": b"\x01", "unused": object()},
        ),
    ],
    ids=["tuple", "list", "dict"],
)
def test_query_parameters_keep_their_types(db, query, params):
    [row] = db.execute_query(query, params)

    assert _typed(row.values()) == _typed([1, 2.5, "x", None, b"\x01"])


@_native_only
def test_named_parameters_may_include_their_prefix(tmp_path):
    db = AcceleratedSQLiteWrapper(str(tmp_path / "prefix.db"), use_rust=True)

    assert db.execute_query("SELECT :id AS id", {":id": 1}) == [{"id": 1}]


@pytest.mark.parametrize(
    "query, params",
    [
        ("SELECT ?", None),
        ("SELECT ?", (1, 2)),
        ("SELECT ?", {"1": 1}),
        ("SELECT :id", {"other": 1}),
        ("SELECT ?", (object(),)),
        ("SELECT ?", (2**63,)),
    ],
    ids=["none", "too-many", "no-name", "missing-name", "type", "overflow"],
)
def test_parameters_that_do_not_fit_raise(db, query, params):
    with pytest.raises(DatabaseError):
        db.execute_query(query, params)


def test_update_and_batch_accept_positional_parameters(db):
    insert = "INSERT INTO long_term_memories (task_description, score) VALUES (?, ?)"

    assert db.execute_update(insert, ("Deploy", 1)) == 1
    assert db.execute_batch([(insert, ("Ship", 2.5)), (insert, ["Test", None])]) == [1, 1]
    rows = db.execute_query("SELECT task_description, score FROM long_term_memories ORDER BY id")
    assert [tuple(row.values()) for row in rows] == [("Deploy", 1.0), ("Ship", 2.5), ("Test", None)]


def test_failed_batch_changes_nothing(db):
    insert = "INSERT INTO long_term_memories (task_description) VALUES (?)"

    with pytest.raises(DatabaseError):
        db.execute_batch([(insert, ("Deploy",)), (insert, ())])

    assert db.get_all_memories() == []


def test_update_accepts_a_statement_that_returns_rows(db):
    assert db.execute_update("PRAGMA journal_mode=WAL") == -1

    assert db.execute_query("PRAGMA journal_mode") == [{"journal_mode": "wal"}]


def test_date_parameters_are_stored_as_text(db):
    day = datetime.date(2026, 1, 1)

    db.save_memory("Deploy", {}, day, 1.0)

    assert db.get_all_memories()[0]["datetime"] == "2026-01-01"
    assert len(db.execute_query("SELECT 1 FROM long_term_memories WHERE datetime = ?", (day,))) == 1


def test_reads_return_null_and_blob_columns(db):
    insert = "INSERT INTO long_term_memories (task_description, metadata, score) VALUES (?, ?, 1)"
    db.execute_update(insert, ("Deploy", b'{"run": 1}'))
    db.save_memory(None, {"run": 2}, None, 1.0)

    rows = sorted(db.get_all_memories(), key=lambda row: row["id"])
    assert [(r["task_description"], r["metadata"], r["datetime"]) for r in rows] == [
        ("Deploy", {"run": 1}, None),
        (None, {"run": 2}, None),
    ]
    assert [row["id"] for row in db.search_memories_fts("deploy")] == [1]
    assert db.load_memories("Deploy") == [
        {"metadata": b'{"run": 1}', "datetime": None, "score": 1.0}
    ]


def test_search_without_terms_and_limits_outside_the_range(db):
    for day in (1, 2, 3):
        db.save_memory(f"Deploy {day}", {}, f"2026-01-0{day}", 1.0)

    assert _descriptions(db.search_memories_fts("")) == ["Deploy 1", "Deploy 2", "Deploy 3"]
    assert db.search_memories_fts("")[0]["task_description"] == "Deploy 3"
    assert db.search_memories_fts("  ") == []
    assert len(db.search_memories_fts("deploy", limit=-1)) == 1
    assert len(db.search_memories_fts("deploy", limit=None)) == 3


@_native_only
def test_fts_search_treats_nul_as_a_separator(tmp_path):
    db = _native_db(tmp_path)

    assert len(db.search_memories_fts("billing\0service")) == 1


@_native_only
def test_no_method_opens_the_file_with_python(tmp_path, monkeypatch):
    db = AcceleratedSQLiteWrapper(str(tmp_path / "calls.db"), use_rust=True)
    monkeypatch.setattr("fast_crewai.database.sqlite3.connect", _no_python_connection)

    for param in _CALLS:
        param.values[0](db)
    db.reset()

    assert db.load_memories("Deploy") is None
