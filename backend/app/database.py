import logging

from sqlalchemy import text
from sqlmodel import SQLModel, Session, create_engine

from backend.app.config import settings

logger = logging.getLogger(__name__)

connect_args = {"check_same_thread": False}
engine = create_engine(settings.DATABASE_URL, connect_args=connect_args)


def _migrate_eval_question_results():
    """Add judge metadata columns to existing eval_question_results table.

    SQLite doesn't support IF NOT EXISTS for ALTER TABLE, so we use try/except.
    """
    new_columns = [
        ("scoring_method", "VARCHAR"),
        ("judge_reason", "TEXT"),
        ("judge_details_json", "TEXT"),
        ("judge_confidence", "FLOAT"),
        ("policy_category", "VARCHAR"),
        ("golden_quality_flag", "VARCHAR"),
    ]
    with engine.connect() as conn:
        for col_name, col_type in new_columns:
            try:
                conn.execute(text(
                    f"ALTER TABLE eval_question_results ADD COLUMN {col_name} {col_type}"
                ))
                logger.info("Added column %s to eval_question_results", col_name)
            except Exception:
                pass  # Column already exists
        conn.commit()


def _migrate_incidents():
    """Add timeline column to existing incidents table."""
    new_columns = [("timeline", "TEXT")]
    with engine.connect() as conn:
        for col_name, col_type in new_columns:
            try:
                conn.execute(text(
                    f"ALTER TABLE incidents ADD COLUMN {col_name} {col_type}"
                ))
                logger.info("Added column %s to incidents", col_name)
            except Exception:
                pass  # Column already exists
        conn.commit()


def create_db_and_tables():
    SQLModel.metadata.create_all(engine)
    _migrate_eval_question_results()
    _migrate_incidents()


def get_session():
    with Session(engine) as session:
        yield session
