"""Tests for the Quick Analytics card on the dashboard."""

import re
from datetime import datetime, timedelta, timezone

from app import db
from app.models import WorkoutSession, SetEntry
from conftest import make_user, login, exercise_id


def add_session(user, days_ago=0, sets=()):
    """Create a workout session with optional sets."""
    when = (
        datetime.now(timezone.utc).replace(tzinfo=None)
        - timedelta(days=days_ago)
    )

    session = WorkoutSession(
        user_id=user.id,
        date=when
    )

    db.session.add(session)
    db.session.flush()

    for number, (name, weight, reps) in enumerate(sets, start=1):
        db.session.add(
            SetEntry(
                session_id=session.id,
                exercise_id=exercise_id(name),
                set_number=number,
                weight=weight,
                reps=reps,
            )
        )

    db.session.commit()
    return session


def card_value(body, element_id):
    """Extract the displayed value of an analytics element."""
    match = re.search(
        rf'id="{element_id}"[^>]*>([^<]*)<',
        body
    )

    assert match is not None, f"Missing element: {element_id}"

    return match.group(1).strip()


def test_dashboard_for_visitor_has_no_analytics_card(client):
    response = client.get("/")

    assert response.status_code == 200
    assert "Quick Analytics" not in response.get_data(as_text=True)


def test_quick_analytics_empty_state_for_new_user(client, app):
    with app.app_context():
        make_user("alice")

    login(client, "alice")

    response = client.get("/")
    assert response.status_code == 200

    body = response.get_data(as_text=True)

    assert "Quick Analytics" in body
    assert "No stats yet" in body
    assert 'id="quick-workouts-week"' not in body
    assert 'id="quick-total-volume"' not in body


def test_quick_analytics_shows_correct_numbers(client, app):
    with app.app_context():
        alice = make_user("alice")

        # Two workouts this week.
        add_session(alice, 0, [
            ("Barbell Bench Press", 100, 5),
            ("Overhead Press", 50, 10),
        ])

        add_session(alice, 0, [
            ("Barbell Bench Press", 135, 5),
        ])

        # Older workout contributes to total volume,
        # but not to this week's workout count.
        add_session(alice, 30, [
            ("Barbell Bench Press", 200, 5),
        ])

    login(client, "alice")

    response = client.get("/")
    assert response.status_code == 200

    body = response.get_data(as_text=True)

    assert "No stats yet" not in body
    assert card_value(body, "quick-workouts-week") == "2"
    assert card_value(body, "quick-total-volume") == "2,675 lbs"


def test_quick_analytics_with_workout_but_no_sets_shows_zero(client, app):
    with app.app_context():
        alice = make_user("alice")
        add_session(alice, 0)

    login(client, "alice")

    response = client.get("/")
    assert response.status_code == 200

    body = response.get_data(as_text=True)

    assert "No stats yet" not in body
    assert card_value(body, "quick-workouts-week") == "1"
    assert card_value(body, "quick-total-volume") == "0 lbs"


def test_quick_analytics_only_counts_my_own_workouts(client, app):
    with app.app_context():
        alice = make_user("alice")
        bob = make_user("bob")

        add_session(alice, 0, [
            ("Barbell Bench Press", 100, 5),
        ])

        add_session(bob, 0, [
            ("Barbell Bench Press", 300, 10),
        ])

        add_session(bob, 0)

    login(client, "alice")

    response = client.get("/")
    assert response.status_code == 200

    body = response.get_data(as_text=True)

    assert card_value(body, "quick-workouts-week") == "1"
    assert card_value(body, "quick-total-volume") == "500 lbs"


def test_quick_analytics_no_workouts_this_week(client, app):
    with app.app_context():
        alice = make_user("alice")

        add_session(alice, 30, [
            ("Barbell Bench Press", 100, 5),
        ])

    login(client, "alice")

    response = client.get("/")
    assert response.status_code == 200

    body = response.get_data(as_text=True)

    assert "No stats yet" not in body
    assert card_value(body, "quick-workouts-week") == "0"
    assert card_value(body, "quick-total-volume") == "500 lbs"
