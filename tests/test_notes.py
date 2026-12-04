"""Tests for exercise and workout (session) notes (#53)."""
from app import db
from app.models import User, WorkoutSession, SessionNote, ExerciseNote
from app.workouts.validation import NOTE_MAX_LENGTH
from conftest import make_user, login, exercise_id


def start_workout_with_a_set(client, exercise_name="Barbell Bench Press"):
    client.post("/workouts/new", data={"template_id": ""})
    workout = WorkoutSession.query.order_by(WorkoutSession.id.desc()).first()
    client.post(f"/workouts/{workout.id}/sets", data={
        "exercise_id": exercise_id(exercise_name), "weight": "135", "reps": "5",
    })
    return workout


# ---------- workout (session) notes ----------

def test_add_edit_and_remove_workout_note(client):
    make_user("alice")
    login(client, "alice")
    workout = start_workout_with_a_set(client)

    page = client.post(f"/workouts/{workout.id}/note", data={"note": "Felt strong today"},
                       follow_redirects=True).get_data(as_text=True)
    assert "Workout note saved." in page
    assert "Felt strong today" in page
    assert db.session.get(WorkoutSession, workout.id).note.text == "Felt strong today"

    client.post(f"/workouts/{workout.id}/note", data={"note": "Short on sleep"})
    assert SessionNote.query.count() == 1  # edited, not a second note
    assert db.session.get(WorkoutSession, workout.id).note.text == "Short on sleep"

    # an empty box removes the note
    page = client.post(f"/workouts/{workout.id}/note", data={"note": "   "},
                       follow_redirects=True).get_data(as_text=True)
    assert "Workout note removed." in page
    assert SessionNote.query.count() == 0


def test_workout_note_too_long(client):
    make_user("alice")
    login(client, "alice")
    workout = start_workout_with_a_set(client)

    page = client.post(f"/workouts/{workout.id}/note", data={"note": "x" * (NOTE_MAX_LENGTH + 1)},
                       follow_redirects=True).get_data(as_text=True)
    assert f"Notes must be {NOTE_MAX_LENGTH} characters or less." in page
    assert SessionNote.query.count() == 0


def test_cannot_note_someone_elses_workout(client):
    make_user("alice")
    make_user("bob")
    login(client, "alice")
    workout = start_workout_with_a_set(client)
    client.get("/auth/logout")

    login(client, "bob")
    assert client.post(f"/workouts/{workout.id}/note", data={"note": "hi"}).status_code == 404
    assert SessionNote.query.count() == 0


# ---------- exercise notes ----------

def test_exercise_note_on_detail_page(client):
    make_user("alice")
    login(client, "alice")
    bench = exercise_id("Barbell Bench Press")

    page = client.post(f"/exercises/{bench}/note", data={"note": "Keep elbows tucked"},
                       follow_redirects=True).get_data(as_text=True)
    assert "Note for Barbell Bench Press saved." in page
    assert "Keep elbows tucked" in page  # back on the exercise detail page, shown in the box

    client.post(f"/exercises/{bench}/note", data={"note": "Pause on the chest"})
    assert ExerciseNote.query.count() == 1
    assert ExerciseNote.query.first().text == "Pause on the chest"

    client.post(f"/exercises/{bench}/note", data={"note": ""})
    assert ExerciseNote.query.count() == 0


def test_exercise_note_shows_on_workout_page_and_returns_there(client):
    make_user("alice")
    login(client, "alice")
    workout = start_workout_with_a_set(client)
    bench = exercise_id("Barbell Bench Press")

    # saved from the workout page: comes back to that workout
    response = client.post(f"/exercises/{bench}/note", data={"note": "Seat on notch 4", "workout_id": workout.id})
    assert response.headers["Location"].endswith(f"/workouts/{workout.id}")

    page = client.get(f"/workouts/{workout.id}").get_data(as_text=True)
    assert '<p class="note-text">Seat on notch 4</p>' in page

    # the same note shows up in a later workout too
    later = start_workout_with_a_set(client)
    assert "Seat on notch 4" in client.get(f"/workouts/{later.id}").get_data(as_text=True)


def test_exercise_notes_are_private(client):
    make_user("alice")
    make_user("bob")
    bench = exercise_id("Barbell Bench Press")
    login(client, "alice")
    client.post(f"/exercises/{bench}/note", data={"note": "Alice's secret"})
    client.get("/auth/logout")

    login(client, "bob")
    assert "Alice's secret" not in client.get(f"/exercises/{bench}").get_data(as_text=True)

    # bob can't use alice's workout to redirect: his note saves, he goes to the exercise page instead
    client.get("/auth/logout")
    login(client, "alice")
    alices_workout = start_workout_with_a_set(client)
    client.get("/auth/logout")
    login(client, "bob")
    response = client.post(f"/exercises/{bench}/note", data={"note": "Bob's note", "workout_id": alices_workout.id})
    assert response.headers["Location"].endswith(f"/exercises/{bench}")
    assert ExerciseNote.query.count() == 2


def test_guests_cannot_save_exercise_notes(client):
    bench = exercise_id("Barbell Bench Press")
    response = client.post(f"/exercises/{bench}/note", data={"note": "hi"})
    assert response.status_code == 302
    assert "/auth/login" in response.headers["Location"]
    assert ExerciseNote.query.count() == 0

    # the public exercise page doesn't show the notes form to guests
    assert "My Notes" not in client.get(f"/exercises/{bench}").get_data(as_text=True)


# ---------- clean-up ----------

def test_deleting_account_deletes_notes(client):
    make_user("alice")
    login(client, "alice")
    workout = start_workout_with_a_set(client)
    client.post(f"/workouts/{workout.id}/note", data={"note": "Good session"})
    client.post(f"/exercises/{exercise_id('Barbell Bench Press')}/note", data={"note": "Seat on notch 4"})

    client.post("/auth/profile/delete", data={"password": "password123"})
    assert User.query.count() == 0
    assert SessionNote.query.count() == 0
    assert ExerciseNote.query.count() == 0