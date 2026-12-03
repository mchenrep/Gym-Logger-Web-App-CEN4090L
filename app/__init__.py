from flask import Flask, render_template
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, current_user

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = "auth.login"  # where @login_required sends logged-out users

def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object("config.Config")
    if test_config:
        app.config.update(test_config)

    db.init_app(app)
    login_manager.init_app(app)

    # Each feature lives in its own blueprint (its own folder) so teammates
    # can work in parallel without editing the same files.
    from app.auth.routes import auth_bp
    from app.exercises.routes import exercises_bp
    from app.workout_templates.routes import workout_templates_bp
    from app.workouts.routes import workouts_bp
    from app.guest.routes import guest_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(exercises_bp)
    app.register_blueprint(workout_templates_bp)
    app.register_blueprint(workouts_bp)
    app.register_blueprint(guest_bp)

    @app.route("/")
    def index():
        # Dashboard: the logged-in user's 5 most recent workouts (empty for visitors).
        from app.guest import store as guest_store
        from app.models import WorkoutSession
        from app.workouts import analytics

        recent_workouts = []
        quick_stats = None  # stays None until the user logs a workout (card shows empty state)
        if current_user.is_authenticated:
            recent_workouts = (
                WorkoutSession.query.filter_by(user_id=current_user.id)
                .order_by(WorkoutSession.date.desc(), WorkoutSession.id.desc())
                .limit(5)
                .all()
            )
            if recent_workouts:  # empty here means the user has no workouts at all
                quick_stats = {
                    "workouts_this_week": analytics.workouts_per_week(current_user.id, weeks=1)[-1][1],
                    "total_volume": analytics.total_volume(current_user.id),
                }
        # a guest workout that is still in the browser from before the user logged in
        # (the dashboard offers to save it to their account)
        guest_set_count = guest_store.set_count() if current_user.is_authenticated else 0
        return render_template(
            "index.html",
            recent_workouts=recent_workouts,
            quick_stats=quick_stats,
            guest_set_count=guest_set_count,
        )

    # Custom error pages
    def render_error(code, title, message):
        return render_template("errors/error.html", code=code, title=title, message=message), code

    @app.errorhandler(403)
    def forbidden(_error):
        return render_error(403, "Access denied", "You don't have permission to view this page.")

    @app.errorhandler(404)
    def not_found(_error):
        return render_error(404, "Page not found", "That page doesn't exist, or it isn't yours to view.")

    @app.errorhandler(501)
    def not_implemented(_error):
        # Increment 2 stub routes abort(501) until their owner builds them.
        return render_error(501, "Coming soon", "This feature hasn't been built yet.")

    @app.errorhandler(500)
    def server_error(_error):
        db.session.rollback()  # leave the database session clean after a failed request
        return render_error(500, "Something went wrong", "An unexpected error occurred. Please try again.")

    # Create any missing tables on startup (no migrations needed for this project).
    # NOTE: if you change a model's columns, delete workout.db and restart.
    with app.app_context():
        from app import models  # noqa: F401  (registers the models with SQLAlchemy)
        db.create_all()

    return app
