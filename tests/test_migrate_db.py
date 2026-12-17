from datetime import datetime

import pytest
from sqlalchemy import create_engine, select

from app import db
from app.models import (
    Exercise,
    ExerciseNote,
    SetEntry,
    SessionNote,
    TemplateExercise,
    User,
    WorkoutSession,
    WorkoutTemplate,
)
from migrate_db import migrate_sqlite_database


def _make_source_database(path):
    engine = create_engine(f"sqlite:///{path}")
    db.metadata.create_all(engine)

    with engine.begin() as connection:
        connection.execute(
            Exercise.__table__.insert(),
            {"id": 17, "name": "Bench Press", "category": "Barbell", "muscle_group": "Chest"},
        )
        connection.execute(
            User.__table__.insert(),
            {
                "id": 23,
                "username": "lifter",
                "email": "lifter@example.com",
                "password_hash": "hashed-password",
                "created_at": datetime(2026, 1, 2),
            },
        )
        connection.execute(
            WorkoutTemplate.__table__.insert(),
            {"id": 31, "user_id": 23, "name": "Push"},
        )
        connection.execute(
            TemplateExercise.__table__.insert(),
            {"id": 37, "template_id": 31, "exercise_id": 17, "position": 0},
        )
        connection.execute(
            WorkoutSession.__table__.insert(),
            {"id": 41, "user_id": 23, "template_id": 31, "date": datetime(2026, 1, 3)},
        )
        connection.execute(
            SetEntry.__table__.insert(),
            {
                "id": 43,
                "session_id": 41,
                "exercise_id": 17,
                "set_number": 1,
                "weight": 135.0,
                "reps": 8,
            },
        )
        connection.execute(
            SessionNote.__table__.insert(),
            {"id": 47, "session_id": 41, "text": "Good session"},
        )
        connection.execute(
            ExerciseNote.__table__.insert(),
            {"id": 53, "user_id": 23, "exercise_id": 17, "text": "Bench setup"},
        )
    engine.dispose()


def test_migration_preserves_rows_ids_and_relationships(tmp_path):
    source_path = tmp_path / "source.db"
    target_path = tmp_path / "target.db"
    _make_source_database(source_path)

    counts = migrate_sqlite_database(source_path, f"sqlite:///{target_path}")

    assert counts["users"] == 1
    assert counts["workout_sessions"] == 1
    assert counts["set_entries"] == 1
    target_engine = create_engine(f"sqlite:///{target_path}")
    with target_engine.connect() as connection:
        assert connection.execute(select(User.id)).scalar_one() == 23
        copied_set = connection.execute(select(SetEntry)).one()
        assert copied_set.id == 43
        assert copied_set.session_id == 41
        assert copied_set.exercise_id == 17
        assert connection.execute(select(SessionNote.text)).scalar_one() == "Good session"
        assert connection.execute(select(ExerciseNote.text)).scalar_one() == "Bench setup"
    target_engine.dispose()


def test_migration_refuses_a_target_with_existing_application_tables(tmp_path):
    source_path = tmp_path / "source.db"
    target_path = tmp_path / "target.db"
    _make_source_database(source_path)
    target_engine = create_engine(f"sqlite:///{target_path}")
    db.metadata.create_all(target_engine)
    target_engine.dispose()

    with pytest.raises(RuntimeError, match="already contains application tables"):
        migrate_sqlite_database(source_path, f"sqlite:///{target_path}")
