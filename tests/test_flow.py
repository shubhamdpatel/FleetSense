
import duckdb

from pipeline import scheduled_flow


def test_scheduled_pipeline_logs_row_counts(monkeypatch, tmp_path):
    db_path = tmp_path / "test.duckdb"
    monkeypatch.setattr(scheduled_flow.ingest, "DB_PATH", db_path)

    totals = iter([(100, 80), (150, 120)])
    monkeypatch.setattr(
        scheduled_flow,
        "get_ingestion_totals",
        lambda: next(totals),
    )

    def fake_pipeline():
        con = duckdb.connect(str(db_path))
        con.close()

    monkeypatch.setattr(
        scheduled_flow, "run_pipeline", fake_pipeline
    )

    scheduled_flow.scheduled_pipeline()

    con = duckdb.connect(str(db_path), read_only=True)
    try:
        row = con.execute("""
            SELECT rows_in, rows_out, status
            FROM scheduled_flow_log
        """).fetchone()
    finally:
        con.close()

    assert row == (50, 40, "ok")
