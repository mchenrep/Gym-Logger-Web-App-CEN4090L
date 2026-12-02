from flask import Blueprint, render_template, request, abort
from flask_login import current_user

from app import db
from app.models import Exercise
from app.workouts import analytics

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

    # Only retrieve exercise statistics for authenticated users
    if current_user.is_authenticated:
        best_set = analytics.personal_record(current_user.id, exercise_id)
        recent_sets = analytics.exercise_history(current_user.id, exercise_id)

    return render_template("exercises/details.html", exercise=exercise, best_set=best_set, recent_sets=recent_sets)