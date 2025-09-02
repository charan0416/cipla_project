# celery_worker.py
import eventlet
eventlet.monkey_patch()


import os
import sys



from app import create_app, celery_app

# --- FIX FOR WINDOWS SPAWN BEHAVIOR ---
# When Celery on Windows spawns a new worker process, the new process
# does not inherit the parent's python path. This block ensures that the
# project's root directory is added to the path of any spawned child process,
# allowing it to correctly find the 'app' module.
if __name__ == '__main__':
    # Add project root to the path
    sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
# --- END OF FIX ---

# The create_app() call is still necessary to initialize the app context
# and link it to the celery_app.Task.app attribute.
app = create_app()

# Now the worker is ready to run with the configured celery_app.
# You will start it from your terminal using the command:
# celery -A celery_worker.celery_app worker -l info -P eventlet