"""Tests for the workout + rest timers (#52).

The counting itself happens in the browser (workoutTimers() in static/js/main.js). These tests check
the server side: the timer card shows up only while a workout is in progress, with the right start time.
"""
from datetime import timedelta

from app import db
from app.models import WorkoutSession
from app.workouts.routes import ACTIVE_WORKOUT_WINDOW
from conftest import make_user, login, exercise_id


def start_workout(client):
    client.post("/workouts/new", data={"template_id": ""})
    return WorkoutSession.query.order_by(WorkoutSession.id.desc()).first()


def test_new_workout_shows_timers_with_its_start_time(client):
    make_user("alice")
    login(client, "alice")
    workout = start_workout(client)

    page = client.get(f"/workouts/{workout.id}").get_data(as_text=True)
    assert 'class="card workout-timers"' in page
    # UTC start time with a "Z" so the browser reads it as UTC
    assert f'data-started-at="{workout.date.strftime("%Y-%m-%dT%H:%M:%SZ")}"' in page
    assert f'data-timer-key="workout-{workout.id}"' in page
    assert 'id="rest-length"' in page


def test_timers_still_show_after_logging_a_set(client):
    make_user("alice")
    login(client, "alice")
    workout = start_workout(client)

    page = client.post(f"/workouts/{workout.id}/sets", data={
        "exercise_id": exercise_id("Barbell Bench Press"), "weight": "135", "reps": "5",
    }, follow_redirects=True).get_data(as_text=True)
    assert 'class="card workout-timers"' in page


def test_old_workout_has_no_timers(client):
    make_user("alice")
    login(client, "alice")
    workout = start_workout(client)

    # pretend the workout was started just over the "in progress" window ago
    workout.date -= ACTIVE_WORKOUT_WINDOW + timedelta(minutes=1)
    db.session.commit()

    page = client.get(f"/workouts/{workout.id}").get_data(as_text=True)
    assert "workout-timers" not in page
    assert "Log a set" in page  # the rest of the page still works


def test_guest_timers_only_while_in_progress(client):
    # no guest workout yet: just the start page
    assert "workout-timers" not in client.get("/guest/workout").get_data(as_text=True)

    client.post("/guest/start")
    page = client.get("/guest/workout").get_data(as_text=True)
    assert 'class="card workout-timers"' in page
    assert 'data-timer-key="guest-' in page

    client.post("/guest/workout/sets", data={
        "exercise_id": exercise_id("Barbell Bench Press"), "weight": "135", "reps": "5",
    })
    client.post("/guest/workout/finish")
    page = client.get("/guest/workout").get_data(as_text=True)
    assert "Workout summary" in page
    assert "workout-timers" not in page


def test_main_js_has_timers(client):
    js = client.get("/static/js/main.js").get_data(as_text=True)
    assert "function workoutTimers()" in js
    assert "workoutTimers();" in js