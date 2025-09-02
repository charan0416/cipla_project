# app/config.py
import os
from dotenv import load_dotenv

# Load environment variables from a .env file into the environment
load_dotenv()

class Config:
    """Base configuration class with shared settings."""
    # --- Flask Settings ---
    SECRET_KEY = os.getenv('SECRET_KEY')
    DEBUG = False

    # --- Database Settings ---
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL')
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # --- AWS S3 Settings ---
    S3_BUCKET = os.getenv('AWS_S3_BUCKET_NAME')
    S3_REGION = os.getenv('AWS_S3_REGION', 'ap-south-1')
    S3_KEY = os.getenv('AWS_ACCESS_KEY_ID')
    S3_SECRET = os.getenv('AWS_SECRET_ACCESS_KEY')

    # --- Celery & Redis Settings ---
    CELERY_broker_url  = os.getenv('CELERY_BROKER_URL')
    CELERY_result_backend  = os.getenv('CELERY_RESULT_BACKEND')

    # --- Application-Specific Settings ---
    FIXED_HASHTAG = "#Pledge_To_Defeat_Hepatitis"
    REPORT_TARGET = 50

    @staticmethod
    def init_app(app):
        """Perform any post-configuration initialization."""
        # A good place to add checks for critical missing variables
        if not all([app.config['SECRET_KEY'], app.config['SQLALCHEMY_DATABASE_URI'], app.config['S3_BUCKET']]):
            raise ValueError("CRITICAL ERROR: One or more essential environment variables are missing. Check .env file.")

class DevelopmentConfig(Config):
    """Configuration for local development."""
    DEBUG = True
    # In development, you might be running over HTTP, so secure cookies can be off.
    SESSION_COOKIE_SECURE = False

class ProductionConfig(Config):
    """Configuration for production environment."""
    # This is important for generating correct URLs and for session cookie security.
    SERVER_NAME = os.getenv('SERVER_NAME')

    # Enforce secure cookies in production for better security
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'

# Dictionary to easily access configuration classes by name
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}