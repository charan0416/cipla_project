# run.py
import os

import eventlet
eventlet.monkey_patch()

from app import create_app

# 1. Get the configuration name from the environment variable 'FLASK_CONFIG'.
#    If it's not set, it defaults to 'production' for safety.
config_name = os.getenv('FLASK_CONFIG', 'production')

# 2. Call the application factory `create_app` to build and configure
#    the Flask application instance with the chosen configuration.
app = create_app(config_name)

# 3. This block is for local debugging only.
#    When you run `python run.py` directly, it will start Flask's built-in
#    development server. This is NOT used in production. Gunicorn will
#    directly access the `app` object defined above.
if __name__ == '__main__':
    # The host and port are pulled from the app's config for consistency.
    app.run(
        host=app.config.get('HOST', '0.0.0.0'),
        port=app.config.get('PORT', 8000), # Use a non-privileged port like 8000
        debug=app.config.get('DEBUG', False)
    )