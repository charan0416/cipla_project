# app/__init__.py
import os
import sys
from flask import Flask
from celery import Celery, Task
from werkzeug.middleware.proxy_fix import ProxyFix
from .config import config


# --- MODIFICATION: Rename the 'app' attribute to avoid collision ---

# 1. Define the custom FlaskTask class at the module's top level.
class FlaskTask(Task):
    def __call__(self, *args: object, **kwargs: object) -> object:
        # The 'with' block ensures the Flask app context is available for each task.
        # Use 'self.flask_app' instead of 'self.app'
        with self.flask_app.app_context(): # <--- CHANGE HERE
            return self.run(*args, **kwargs)


# 2. Instantiate the Celery object at the top level.
celery_app = Celery(__name__, task_cls=FlaskTask)


# --- END OF MODIFICATION ---

def create_app(config_name='production'):
    """Creates, configures, and returns the Flask application instance."""
    app = Flask(__name__)

    # 1. Load Configuration
    app.config.from_object(config[config_name])
    config[config_name].init_app(app)

    # Note: I'm removing the monkey_patch import from here as it should only
    # be in the top-level entrypoint scripts (run.py, celery_worker.py)
    # import monkey_patch

    if 'flask' not in sys.argv[0].lower():
        print(f"--- FLASK STARTUP: Running with '{config_name}' config. ---", flush=True)

    # 2. Initialize Extensions
    from .extensions import db, login_manager
    db.init_app(app)
    login_manager.init_app(app)

    # --- MODIFICATION: Configure the existing Celery object ---
    # 3. Update the Celery object with the Flask app's config.
    celery_app.config_from_object(app.config, namespace="CELERY")
    celery_app.set_default()
    # Also, attach the Flask app instance to our custom attribute.
    # Use 'flask_app' instead of 'app'
    celery_app.Task.flask_app = app # <--- CHANGE HERE
    # --- END OF MODIFICATION ---

    # 4. Configure ProxyFix
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

    # 5. Import Blueprints, Models, etc.
    from .routes import main as main_blueprint
    app.register_blueprint(main_blueprint)

    # Import models and tasks so Celery can discover them
    from . import models
    from . import tasks

    # 6. Register CLI Commands
    from .commands import init_db_command, seed_managers_command
    app.cli.add_command(init_db_command)
    app.cli.add_command(seed_managers_command)

    return app