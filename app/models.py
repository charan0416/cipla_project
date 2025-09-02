# app/models.py
from datetime import datetime, timezone  # <--- CORRECTED IMPORT
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from .extensions import db, login_manager


class User(db.Model, UserMixin):
    # ... (User class is unchanged) ...
    __tablename__ = 'user'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    display_name = db.Column(db.String(120), nullable=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='manager')
    videos = db.relationship('Video', backref='uploader', lazy='dynamic')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def is_superadmin(self):
        return self.role == 'superadmin'


@login_manager.user_loader
def load_user(user_id):
    """Flask-Login hook to load a user from the database by their ID."""
    return User.query.get(int(user_id))


class Video(db.Model):
    """Video/Image upload record model."""
    __tablename__ = 'video'
    id = db.Column(db.Integer, primary_key=True)
    doctor_id = db.Column(db.String(50), nullable=False, unique=True)
    name = db.Column(db.String(100), nullable=False)
    specialization = db.Column(db.String(100), nullable=False)
    city = db.Column(db.String(100), nullable=True)
    contact = db.Column(db.String(100), nullable=True)
    media_type = db.Column(db.String(10), nullable=False, default='video')
    hashtag = db.Column(db.String(100), nullable=False)
    input_file_path = db.Column(db.String(255), nullable=False)
    output_file_path = db.Column(db.String(255), nullable=True)
    status = db.Column(db.String(20), nullable=False, default='Pending')

    # MODIFICATION: Add a column for the file hash
    file_hash = db.Column(db.String(64), nullable=True, index=True)  # SHA-256 hash

    # This line is now correct because the import is fixed.
    uploaded_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    uploaded_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)