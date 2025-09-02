# app/extensions.py
import os
import boto3
from zoneinfo import ZoneInfo
from botocore.client import Config
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager

# --- Database ---
# Instantiate SQLAlchemy without a specific app. It will be linked in the app factory.
db = SQLAlchemy()

# --- Login Manager ---
login_manager = LoginManager()
# When a user needs to log in, they'll be redirected to the 'main.login' route.
login_manager.login_view = 'main.login'
login_manager.login_message_category = "info"
login_manager.login_message = "Please log in to access this page."

# --- S3 Client ---
# Create the S3 client instance using credentials from the environment.
s3_client = boto3.client(
    's3',
    aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID'),
    aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY'),
    region_name=os.getenv('AWS_S3_REGION', 'ap-south-1'),
    config=Config(signature_version='s3v4') # s3v4 is often required for presigned URLs
)

# --- Timezone Information ---
# Central place to define the display timezone for consistency.
IST_TIMEZONE = ZoneInfo('Asia/Kolkata')