"""Tests for deleting workouts and individual sets."""

from app import db
from app.models import WorkoutSession, SetEntry
from conftest import make_user, login, exercise_id


def create_workout(client):
    """Start an empty workout and return its ID."""
    response = client.post(
        "/workouts/new",
        data={"template_id": ""}
    )

    assert response.status_code == 302

    workout = WorkoutSession.query.order_by(
        WorkoutSession.id.desc()
    ).first()

    return workout.id


def log_set(client, workout_id, exercise, weight, reps):
    """Log a set and return its ID."""
    response = client.post(
        f"/workouts/{workout_id}/sets",
        data={
            "exercise_id": exercise,
            "weight": weight,
            "reps": reps,
        }
    )

    assert response.status_code == 302

    set_entry = (
        SetEntry.query.filter_by(session_id=workout_id)
        .order_by(SetEntry.id.desc())
        .first()
    )

    return set_entry.id


def test_user_can_delete_own_workout(client):
    make_user("alice")
    login(client, "alice")

    workout_id = create_workout(client)
    bench = exercise_id("Barbell Bench Press")

    set_id = log_set(client, workout_id, bench, 135, 5)

    response = client.post(
        f"/workouts/{workout_id}/delete"
    )

    assert response.status_code == 302

    # The workout and its associated set should be deleted.
    assert db.session.get(WorkoutSession, workout_id) is None
    assert db.session.get(SetEntry, set_id) is None

    assert client.get(
        f"/workouts/{workout_id}"
    ).status_code == 404


def test_user_cannot_delete_someone_elses_workout(client):
    make_user("alice")
    make_user("bob")

    login(client, "alice")

    workout_id = create_workout(client)
    bench = exercise_id("Barbell Bench Press")
    set_id = log_set(client, workout_id, bench, 135, 5)

    client.get("/auth/logout")
    login(client, "bob")

    response = client.post(
        f"/workouts/{workout_id}/delete"
    )

    assert response.status_code == 404

    # Alice's workout and set must still exist.
    assert db.session.get(WorkoutSession, workout_id) is not None
    assert db.session.get(SetEntry, set_id) is not None


def test_user_can_delete_own_set_and_renumber(client):
    make_user("alice")
    login(client, "alice")

    workout_id = create_workout(client)

    bench = exercise_id("Barbell Bench Press")
    press = exercise_id("Overhead Press")

    first_id = log_set(client, workout_id, bench, 135, 5)
    second_id = log_set(client, workout_id, bench, 145, 5)
    third_id = log_set(client, workout_id, bench, 155, 5)

    press_id = log_set(client, workout_id, press, 95, 8)

    response = client.post(
        f"/workouts/{workout_id}/sets/{second_id}/delete"
    )

    assert response.status_code == 302
    assert db.session.get(SetEntry, second_id) is None

    remaining_sets = (
        SetEntry.query.filter_by(
            session_id=workout_id,
            exercise_id=bench
        )
        .order_by(SetEntry.set_number)
        .all()
    )

    assert [(s.id, s.set_number) for s in remaining_sets] == [
        (first_id, 1),
        (third_id, 2),
    ]

    # The other exercise must remain unchanged.
    press_set = db.session.get(SetEntry, press_id)

    assert press_set is not None
    assert press_set.set_number == 1
    assert press_set.weight == 95
    assert press_set.reps == 8

    # Deleting a set must not delete the workout.
    assert db.session.get(WorkoutSession, workout_id) is not None

    # A newly logged bench set should receive number 3.
    new_id = log_set(client, workout_id, bench, 165, 5)

    assert db.session.get(SetEntry, new_id).set_number == 3


def test_user_cannot_delete_someone_elses_set(client):
    make_user("alice")
    make_user("bob")

    login(client, "alice")

    workout_id = create_workout(client)
    bench = exercise_id("Barbell Bench Press")

    set_id = log_set(client, workout_id, bench, 135, 5)

    client.get("/auth/logout")
    login(client, "bob")

    response = client.post(
        f"/workouts/{workout_id}/sets/{set_id}/delete"
    )

    assert response.status_code == 404

    # Alice's set must still exist.
    assert db.session.get(SetEntry, set_id) is not None


def test_cannot_delete_set_using_wrong_workout_id(client):
    make_user("alice")
    login(client, "alice")

    first_workout_id = create_workout(client)
    second_workout_id = create_workout(client)

    bench = exercise_id("Barbell Bench Press")

    set_id = log_set(
        client, first_workout_id, bench, 135, 5
    )

    response = client.post(
        f"/workouts/{second_workout_id}/sets/{set_id}/delete"
    )

    assert response.status_code == 404
    assert db.session.get(SetEntry, set_id) is not None


def test_deleting_nonexistent_workout_returns_404(client):
    make_user("alice")
    login(client, "alice")

    response = client.post("/workouts/99999/delete")

    assert response.status_code == 404


def test_deleting_nonexistent_set_returns_404(client):
    make_user("alice")
    login(client, "alice")

    workout_id = create_workout(client)

    response = client.post(
        f"/workouts/{workout_id}/sets/99999/delete"
    )

    assert response.status_code == 404


def test_deletion_routes_require_post(client):
    make_user("alice")
    login(client, "alice")

    workout_id = create_workout(client)
    bench = exercise_id("Barbell Bench Press")
    set_id = log_set(client, workout_id, bench, 135, 5)

    assert client.get(
        f"/workouts/{workout_id}/delete"
    ).status_code == 405

    assert client.get(
        f"/workouts/{workout_id}/sets/{set_id}/delete"
    ).status_code == 405

    assert db.session.get(WorkoutSession, workout_id) is not None
    assert db.session.get(SetEntry, set_id) is not None


def test_deletion_routes_require_login(client):
    make_user("alice")
    login(client, "alice")

    workout_id = create_workout(client)
    bench = exercise_id("Barbell Bench Press")
    set_id = log_set(client, workout_id, bench, 135, 5)

    client.get("/auth/logout")

    workout_response = client.post(
        f"/workouts/{workout_id}/delete"
    )

    set_response = client.post(
        f"/workouts/{workout_id}/sets/{set_id}/delete"
    )

    assert workout_response.status_code == 302
    assert set_response.status_code == 302

    assert "/auth/login" in workout_response.headers["Location"]
    assert "/auth/login" in set_response.headers["Location"]

    assert db.session.get(WorkoutSession, workout_id) is not None
    assert db.session.get(SetEntry, set_id) is not None

def test_workout_page_has_delete_forms(client):
    make_user("alice")
    login(client, "alice")

    workout_id = create_workout(client)
    bench = exercise_id("Barbell Bench Press")
    set_id = log_set(client, workout_id, bench, 135, 5)

    response = client.get(f"/workouts/{workout_id}")

    assert response.status_code == 200

    body = response.get_data(as_text=True)

    assert f'action="/workouts/{workout_id}/delete"' in body

    assert (
        f'action="/workouts/{workout_id}/sets/{set_id}/delete"'
        in body
    )

    assert 'data-confirm="Are you sure you want to delete this set?"' in body

    assert (
        'data-confirm="Are you sure you want to delete this workout and all its sets?"'
        in body
    )


def test_history_page_has_delete_form(client):
    make_user("alice")
    login(client, "alice")

    workout_id = create_workout(client)

    response = client.get("/workouts/")

    assert response.status_code == 200

    body = response.get_data(as_text=True)

    assert f'action="/workouts/{workout_id}/delete"' in body

    assert (
        'data-confirm="Are you sure you want to delete this workout and all its sets?"'
        in body
    )
