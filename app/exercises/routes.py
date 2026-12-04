from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import current_user, login_required

from app import db
from app.models import Exercise, ExerciseNote, WorkoutSession
from app.workouts import analytics
from app.workouts.validation import read_note, NOTE_MAX_LENGTH

exercises_bp = Blueprint("exercises", __name__, url_prefix="/exercises")


@exercises_bp.route("/")
def library():  # public: guests can browse the library too
    # get the search query and filters from the URL
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    muscle_group = request.args.get("muscle_group", "").strip()

    # start with all exercises
    exercise_query = Exercise.query
    
    # search by name
    if q:
        exercise_query = exercise_query.filter(Exercise.name.ilike(f"%{q}%"))

    # filter by category
    if category:
        exercise_query = exercise_query.filter(Exercise.category == category)

    # filter by muscle group
    if muscle_group:
        exercise_query = exercise_query.filter(Exercise.muscle_group == muscle_group)

    # order final results alphabetically
    exercises = exercise_query.order_by(Exercise.name).all()

    # get list of categories for the dropdown
    categories = [
        category_name
        for (category_name,) in (
            Exercise.query
            .with_entities(Exercise.category) # only the category column
            .distinct() # remove duplicate values 
            .order_by(Exercise.category)
            .all()
        )
    ]

    # get list of muscle groups for the dropdown
    muscle_groups = [
        muscle_group_name
        for (muscle_group_name,) in (
            Exercise.query
            .with_entities(Exercise.muscle_group)
            .distinct()
            .order_by(Exercise.muscle_group)
            .all()
        )
    ]
    
    return render_template(
        "exercises/library.html", 
        exercises=exercises, 
        q=q,
        categories=categories,
        muscle_groups=muscle_groups,
        selected_category=category,
        selected_muscle_group=muscle_group
    )

@exercises_bp.route("/<int:exercise_id>")
def detail(exercise_id):  # public. NOTE: anything user-specific here must check current_user.is_authenticated
    exercise = db.session.get(Exercise, exercise_id)
    if exercise is None:
        abort(404)

    best_set = None
    recent_sets = []
    note = None

    # Only retrieve exercise statistics for authenticated users
    if current_user.is_authenticated:
        best_set = analytics.personal_record(current_user.id, exercise_id)
        recent_sets = analytics.exercise_history(current_user.id, exercise_id)
        note = ExerciseNote.query.filter_by(user_id=current_user.id, exercise_id=exercise_id).first()
    

    return render_template(
        "exercises/details.html", exercise=exercise, best_set=best_set, recent_sets=recent_sets,
    note=note, note_max_length=NOTE_MAX_LENGTH,
    )


@exercises_bp.route("/<int:exercise_id>/note", methods=["POST"])
@login_required
def save_note(exercise_id):
    """#53: add, change or remove (empty box) my note on an exercise.
    Used by the exercise detail page and by the workout page (which sends its workout_id to come back to)."""
    exercise = db.session.get(Exercise, exercise_id)
    if exercise is None:
        abort(404)

    note = ExerciseNote.query.filter_by(user_id=current_user.id, exercise_id=exercise.id).first()
    text, error = read_note(request.form)

    if error:
        flash(error, "danger")
    elif text:
        if note is None:
            db.session.add(ExerciseNote(user_id=current_user.id, exercise_id=exercise.id, text=text))
        else:
            note.text = text
        flash(f"Note for {exercise.name} saved.", "success")
    elif note is not None:
        db.session.delete(note)
        flash(f"Note for {exercise.name} removed.", "info")

    db.session.commit()

    # go back to the workout page if the note was saved from one of my workouts, else to the exercise page
    workout_id = request.form.get("workout_id", type=int)
    if workout_id is not None and WorkoutSession.query.filter_by(id=workout_id, user_id=current_user.id).first():
        return redirect(url_for("workouts.view_workout", workout_id=workout_id))
    return redirect(url_for("exercises.detail", exercise_id=exercise.id))