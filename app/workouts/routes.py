"""
INCREMENT 2 (owner: John) - richer statistics ("EDA"):
  - Put the number crunching in app/workouts/analytics.py (function stubs are there), keep
    stats() below thin: call the helpers and pass the results to workouts/stats.html.
  - The same helpers get reused by the dashboard (Matthew) and exercise detail page (Mawi),
    so keep their signatures stable and make them take a user_id.
  UNASSIGNED (stretch): delete a workout / delete a set. See GITHUB_ISSUES.md.
"""

import math
from datetime import datetime, timedelta, timezone

from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user

from app import db
from app.models import Exercise, WorkoutSession, WorkoutTemplate, SetEntry, SessionNote, ExerciseNote
from app.workouts import analytics
from app.workouts.validation import read_note, NOTE_MAX_LENGTH

workouts_bp = Blueprint("workouts", __name__, url_prefix="/workouts")

# #52: workouts have no "finish" button, so one counts as in progress (and shows the workout + rest
# timers) for this long after it was started. Older workouts are just history, so no timers.
ACTIVE_WORKOUT_WINDOW = timedelta(hours=6)

@workouts_bp.route("/")
@login_required
def history():
    sessions = (
        WorkoutSession.query.filter_by(user_id=current_user.id)
        .order_by(WorkoutSession.date.desc(), WorkoutSession.id.desc())
        .all()
    )
    return render_template("workouts/history.html", sessions=sessions)

@workouts_bp.route("/new", methods=["GET", "POST"])
@login_required
def new_workout():
    # 27: get the exercise id if the workout was started from the exercise detail page
    if request.method == "POST":
        exercise_id = request.form.get("exercise_id", type=int)
    else:
        exercise_id = request.args.get("exercise_id", type=int)

    templates = (
        WorkoutTemplate.query.filter_by(user_id=current_user.id)
        .order_by(WorkoutTemplate.name)
        .all()
    )

    # if starting a workout:
    if request.method == "POST":
        template_id = request.form.get("template_id", type=int)  # blank = no template

        # a template is optional, but if one was picked it must be one of mine
        if template_id is not None:
            template = WorkoutTemplate.query.filter_by(id=template_id, user_id=current_user.id).first()
            if template is None:
                flash("That template doesn't exist.", "danger")
                return render_template("workouts/new.html", templates=templates, exercise_id=exercise_id) # 27: add exercise id to render

        workout = WorkoutSession(user_id=current_user.id, template_id=template_id)
        db.session.add(workout)
        db.session.commit()

        flash("Workout started. Log your sets below.", "success")

        # 27: pass the exercise id to the workout page if one was selected from the exercise detail page
        if exercise_id is not None:
            return redirect(url_for("workouts.view_workout", workout_id=workout.id, exercise_id=exercise_id))
        
        return redirect(url_for("workouts.view_workout", workout_id=workout.id))
    
    return render_template("workouts/new.html", templates=templates, exercise_id=exercise_id) # 27: add exercise id to render

@workouts_bp.route("/<int:workout_id>")
@login_required
def view_workout(workout_id):
    # 404 if the workout doesn't exist OR belongs to someone else
    workout = WorkoutSession.query.filter_by(id=workout_id, user_id=current_user.id).first_or_404()
    exercises = Exercise.query.order_by(Exercise.name).all()

    # group the sets by exercise, in the order each exercise was first logged
    sets_by_exercise = {}
    for set_entry in workout.sets:
        sets_by_exercise.setdefault(set_entry.exercise, []).append(set_entry)

    # #53: the user's own notes for the exercises in this workout, shown under each exercise's sets
    exercise_notes = {
        note.exercise_id: note
        for note in ExerciseNote.query.filter(
            ExerciseNote.user_id == current_user.id,
            ExerciseNote.exercise_id.in_([exercise.id for exercise in sets_by_exercise]),
        )
    }

    # template checklist: an exercise counts as done once it has at least one set
    template_exercises = workout.template.exercises if workout.template else []
    done_ids = {set_entry.exercise_id for set_entry in workout.sets}
    
    # 27: use the exercise id from the detail page as the default exercise
    requested_exercise_id = request.args.get("exercise_id", type=int)
    
    # pre-fill the "add a set" form: repeat the last set, or start on the first unfinished template exercise
    last_set = workout.sets[-1] if workout.sets else None

    if (requested_exercise_id is not None and db.session.get(Exercise, requested_exercise_id) is not None):
        default_exercise_id = requested_exercise_id
    elif last_set:
        default_exercise_id = last_set.exercise_id
    else:
        default_exercise_id = template_exercises[0].exercise_id if template_exercises else None

    # #52: workout.date is stored in UTC without a timezone, so compare it to "now" in UTC
    timers_active = datetime.now(timezone.utc).replace(tzinfo=None) - workout.date < ACTIVE_WORKOUT_WINDOW

    return render_template(
        "workouts/view.html",
        workout=workout,
        exercise_notes=exercise_notes,
        note_max_length=NOTE_MAX_LENGTH,
        exercises=exercises,
        sets_by_exercise=sets_by_exercise,
        template_exercises=template_exercises,
        done_ids=done_ids,
        last_set=last_set,
        default_exercise_id=default_exercise_id,
        timers_active=timers_active,
    )

@workouts_bp.route("/<int:workout_id>/sets", methods=["POST"])
@login_required
def add_set(workout_id):
    workout = WorkoutSession.query.filter_by(id=workout_id, user_id=current_user.id).first_or_404()

    exercise_id = request.form.get("exercise_id", type=int)
    weight = request.form.get("weight", type=float)  # None if it isn't a number
    reps = request.form.get("reps", type=int)

    # input validation
    error = None
    if exercise_id is None or db.session.get(Exercise, exercise_id) is None:
        error = "Please pick an exercise."
    elif weight is None or not math.isfinite(weight) or weight < 0:
        error = "Weight must be a number (0 or more)."
    elif reps is None or reps < 1:
        error = "Reps must be a whole number (1 or more)."

    if error:
        flash(error, "danger")
        return redirect(url_for("workouts.view_workout", workout_id=workout.id))

    # set_number = number of sets of this exercise already in the workout + 1
    set_number = SetEntry.query.filter_by(session_id=workout.id, exercise_id=exercise_id).count() + 1

    set_entry = SetEntry(
        session_id=workout.id, exercise_id=exercise_id, set_number=set_number, weight=weight, reps=reps
    )
    db.session.add(set_entry)
    db.session.commit()

    return redirect(url_for("workouts.view_workout", workout_id=workout.id))

@workouts_bp.route("/<int:workout_id>/note", methods=["POST"])
@login_required
def save_note(workout_id):
    # #53: add, change or remove (empty box) the note on one of my workouts
    workout = WorkoutSession.query.filter_by(id=workout_id, user_id=current_user.id).first_or_404()

    text, error = read_note(request.form)
    if error:
        flash(error, "danger")
    elif text:
        if workout.note is None:
            workout.note = SessionNote(text=text)
        else:
            workout.note.text = text
        flash("Workout note saved.", "success")
    elif workout.note is not None:
        workout.note = None  # delete-orphan removes the old note
        flash("Workout note removed.", "info")

    db.session.commit()
    return redirect(url_for("workouts.view_workout", workout_id=workout.id))

@workouts_bp.route('/stats')
@login_required
def stats():
    user_id = current_user.id
    return render_template(
        'workouts/stats.html',
        total_workouts=WorkoutSession.query.filter_by(user_id=user_id).count(),
        total_volume=analytics.total_volume(user_id),
        weekly_workouts=analytics.workouts_per_week(user_id),
        muscle_group_sets=analytics.sets_by_muscle_group(user_id),
        personal_records=analytics.personal_records(user_id),
    )
