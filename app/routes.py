# app/routes.py
import os
import io
import random
import hashlib
from datetime import datetime, timezone, timedelta
from functools import wraps
import pandas as pd
from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash, send_file, current_app, jsonify)
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
from botocore.exceptions import NoCredentialsError, ClientError

from .extensions import db, s3_client, IST_TIMEZONE
from .models import User, Video
from .tasks import process_media_task

# A Blueprint is a way to organize a group of related views and other code.
main = Blueprint('main', __name__)


# --- Decorators ---
def role_required(role):
    """Decorator to restrict access to users with a specific role."""

    def wrapper(fn):
        @wraps(fn)
        def decorated_view(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for('main.login'))
            if current_user.role != role and not current_user.is_superadmin:
                flash('You do not have permission to access this page.', 'danger')
                return redirect(url_for('main.dashboard'))
            return fn(*args, **kwargs)

        return decorated_view

    return wrapper


# --- Helper Functions ---
def get_filtered_query(request_args):
    """Builds a base query for videos with filters applied."""
    query = db.session.query(Video).join(User).add_columns(User.username.label("manager_username"),
                                                           User.display_name.label("manager_display_name"))

    if not current_user.is_superadmin:
        query = query.filter(Video.uploaded_by == current_user.id)
    else:
        manager_id = request_args.get('manager_id')
        if manager_id and manager_id.isdigit():
            query = query.filter(Video.uploaded_by == int(manager_id))

    if start_date_str := request_args.get('start_date'):
        try:
            start_dt = datetime.strptime(start_date_str, '%Y-%m-%d').replace(tzinfo=timezone.utc)
            query = query.filter(Video.uploaded_at >= start_dt)
        except ValueError:
            flash("Invalid start date format.", "warning")
    if end_date_str := request_args.get('end_date'):
        try:
            end_dt = datetime.strptime(end_date_str, '%Y-%m-%d').replace(hour=23, minute=59, second=59,
                                                                         tzinfo=timezone.utc)
            query = query.filter(Video.uploaded_at <= end_dt)
        except ValueError:
            flash("Invalid end date format.", "warning")

    return query


# --- Main Routes ---
@main.route('/')
@login_required
def dashboard():
    """Displays the main dashboard with a paginated list of uploads."""
    page = request.args.get('page', 1, type=int)
    per_page = 15
    sort_order = request.args.get('sort_order', 'desc')

    query = get_filtered_query(request.args).with_entities(Video)
    query = query.order_by(Video.uploaded_at.asc() if sort_order == 'asc' else Video.uploaded_at.desc())

    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    all_managers = User.query.filter_by(role='manager').order_by(
        User.username).all() if current_user.is_superadmin else []
    query_params = {k: v for k, v in request.args.items() if k != 'page'}

    return render_template('dashboard.html',
                           pagination=pagination,
                           is_superadmin=current_user.is_superadmin,
                           all_managers=all_managers,
                           selected_manager_id=request.args.get('manager_id', type=int),
                           selected_start_date=request.args.get('start_date'),
                           selected_end_date=request.args.get('end_date'),
                           selected_sort_order=sort_order,
                           query_params=query_params,
                           IST_TIMEZONE=IST_TIMEZONE)


@main.route('/upload', methods=['POST'])
@login_required
@role_required('manager')
def upload_media():
    """Handles the media file upload form and queues a processing task."""
    file = request.files.get('media_file')
    if not file or not file.filename:
        flash('No media file was selected for upload.', 'danger')
        return redirect(url_for('main.dashboard'))


    # === START OF MODIFICATION: CONTENT HASHING IDEMPOTENCY CHECK ===
    # Read the file content to generate a hash
    file_content = file.read()
    file_hash = hashlib.sha256(file_content).hexdigest()

    # CRITICAL: Reset the file's read pointer so it can be read again for the S3 upload
    file.seek(0)

    # Check if a file with the exact same content has already been uploaded by this user
    existing_record = Video.query.filter_by(uploaded_by=current_user.id, file_hash=file_hash).first()

    if existing_record:
        flash('This exact file has already been uploaded. The duplicate submission was blocked.', 'warning')
        return redirect(url_for('main.dashboard'))
    # === END OF MODIFICATION ===


    name = request.form.get('name')
    specialization = request.form.get('specialization')
    if specialization == 'Others':
        specialization = request.form.get('other_specialization', '').strip()

    if not all([name, specialization]):
        flash('Doctor name and specialization are required.', 'danger')
        return redirect(url_for('main.dashboard'))

    # # === START OF MODIFICATION: IDEMPOTENCY CHECK ===
    # # Create a unique signature for this submission
    # city = request.form.get('city', '')
    # contact = request.form.get('contact', '')
    #
    # # We use a consistent string format to create the hash
    # idempotency_str = f"{current_user.id}-{name}-{specialization}-{city}-{contact}"
    # idempotency_key = hashlib.md5(idempotency_str.encode('utf-8')).hexdigest()
    #
    # # Check if a very similar request was made in the last 30 seconds
    # thirty_seconds_ago = datetime.now(timezone.utc) - timedelta(seconds=30)
    #
    # # We don't have the hash in the DB, so we query the components
    # recent_duplicate = Video.query.filter(
    #     Video.uploaded_by == current_user.id,
    #     Video.name == name,
    #     Video.specialization == specialization,
    #     Video.city == city,
    #     Video.contact == contact,
    #     Video.uploaded_at >= thirty_seconds_ago
    # ).first()
    #
    # if recent_duplicate:
    #     flash(
    #         'This looks like a duplicate submission. It has been blocked. If this was intentional, please wait a moment and try again.',
    #         'warning')
    #     return redirect(url_for('main.dashboard'))
    # # === END OF MODIFICATION: IDEMPOTENCY CHECK ===

    media_type = 'image' if file.mimetype.startswith('image/') else 'video'
    original_filename = secure_filename(file.filename)
    timestamp = datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')

    raw_s3_key = f"raw_media/{timestamp}_{original_filename}"
    processed_s3_key = f"processed_media/{timestamp}_{'processed.mp4' if media_type == 'video' else original_filename}"

    try:
        s3_client.upload_fileobj(file, current_app.config['S3_BUCKET'], raw_s3_key,
                                 ExtraArgs={'ContentType': file.content_type})
    except (NoCredentialsError, ClientError) as e:
        current_app.logger.error(f"S3 Upload Failed: {e}")
        flash('Failed to upload file to storage. Please contact support.', 'danger')
        return redirect(url_for('main.dashboard'))

    new_record = Video(
        doctor_id=f"DOC-{timestamp}-{random.randint(1000, 9999)}", name=name, specialization=specialization,
        city=request.form.get('city'), contact=request.form.get('contact'), media_type=media_type,
        hashtag=current_app.config['FIXED_HASHTAG'], input_file_path=raw_s3_key, output_file_path=processed_s3_key,
        uploaded_by=current_user.id
    )
    db.session.add(new_record)
    db.session.commit()

    # Delegate the heavy processing to a Celery worker
    process_media_task.delay(new_record.id)

    flash(f'{media_type.capitalize()} has been queued for processing.', 'info')
    return redirect(url_for('main.dashboard'))


@main.route('/download/<path:s3_key>')
@login_required
def download_media(s3_key):
    """Generates a secure, temporary S3 presigned URL for downloading a file."""
    record = db.session.query(Video).filter_by(output_file_path=s3_key).first_or_404()

    if not current_user.is_superadmin and record.uploaded_by != current_user.id:
        flash('You do not have permission to download this file.', 'danger')
        return redirect(url_for('main.dashboard'))

    if record.status != 'Completed':
        flash('This media file is not yet ready for download.', 'warning')
        return redirect(url_for('main.dashboard'))

    try:
        params = {'Bucket': current_app.config['S3_BUCKET'], 'Key': record.output_file_path}
        if record.media_type == 'image':
            download_filename = os.path.basename(record.output_file_path)
            params['ResponseContentDisposition'] = f'attachment; filename="{download_filename}"'

        url = s3_client.generate_presigned_url('get_object', Params=params, ExpiresIn=300)
        return redirect(url)
    except (NoCredentialsError, ClientError) as e:
        current_app.logger.error(f"Could not generate S3 presigned URL: {e}")
        flash("Could not generate download link. Please contact support.", "danger")
        return redirect(url_for('main.dashboard'))


@main.route('/status/<int:record_id>')
@login_required
def get_media_status(record_id):
    """API endpoint for frontend to poll for processing status."""
    record = db.session.get(Video, record_id)
    if not record:
        return jsonify({'status': 'Not Found'}), 404

    if not current_user.is_superadmin and record.uploaded_by != current_user.id:
        return jsonify({'status': 'Unauthorized'}), 403

    return jsonify({'status': record.status, 'output_file_key': record.output_file_path})


# --- Authentication and Admin Routes ---
@main.route('/login', methods=['GET', 'POST'])
def login():
    """Handles user login."""
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))

    if request.method == 'POST':
        user = User.query.filter_by(username=request.form.get('username')).first()
        if user and user.check_password(request.form.get('password')):
            login_user(user, remember=True)
            next_page = request.args.get('next')
            return redirect(next_page or url_for('main.dashboard'))
        flash('Invalid username or password.', 'danger')
    return render_template('login.html')


@main.route('/logout')
@login_required
def logout():
    """Logs the current user out."""
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('main.login'))


@main.route('/register', methods=['GET', 'POST'])
@login_required
@role_required('superadmin')
def register_manager():
    """Page for superadmin to register new manager accounts."""
    if request.method == 'POST':
        username = request.form['username']
        if User.query.filter_by(username=username).first():
            flash('A user with that username already exists.', 'warning')
        else:
            new_manager = User(
                username=username,
                display_name=request.form.get('display_name', username),
                role='manager'
            )
            new_manager.set_password(request.form['password'])
            db.session.add(new_manager)
            db.session.commit()
            flash(f'Manager account created successfully.', 'success')
            return redirect(url_for('main.dashboard'))
    return render_template('register.html')


@main.route('/download_report')
@login_required
@role_required('superadmin')
def download_report():
    """Generates and downloads an Excel report for superadmins."""
    results = get_filtered_query(request.args).all()
    if not results:
        flash("No data to generate a report for the selected filters.", "warning")
        return redirect(url_for('main.dashboard', **request.args))

    data = [{"Manager Username (Emp Code)": r.manager_username, "Manager Name": r.manager_display_name,
             "Date": r.Video.uploaded_at.astimezone(IST_TIMEZONE).strftime('%Y-%m-%d')} for r in results]

    df = pd.DataFrame(data)
    daily_summary = df.groupby(['Manager Username (Emp Code)', 'Manager Name', 'Date']).size().reset_index(
        name='Daily Uploads')
    total_summary = df.groupby(['Manager Username (Emp Code)', 'Manager Name']).size().reset_index(name='Total Uploads')

    target = current_app.config['REPORT_TARGET']
    total_summary['Target'] = target
    total_summary['Completion %'] = round((total_summary['Total Uploads'] / target) * 100, 2)

    report_df = pd.merge(daily_summary, total_summary, on=['Manager Username (Emp Code)', 'Manager Name'], how='left')
    report_df = report_df[
        ['Manager Username (Emp Code)', 'Manager Name', 'Date', 'Daily Uploads', 'Total Uploads', 'Target',
         'Completion %']].sort_values(by=['Manager Name', 'Date'])

    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        report_df.to_excel(writer, index=False, sheet_name='Manager Report')
        for column_cells in writer.sheets['Manager Report'].columns:
            length = max(len(str(cell.value)) for cell in column_cells)
            writer.sheets['Manager Report'].column_dimensions[column_cells[0].column_letter].width = length + 2
    output.seek(0)

    filename = f'manager_report_{datetime.now(IST_TIMEZONE).strftime("%Y-%m-%d")}.xlsx'
    return send_file(output, download_name=filename, as_attachment=True,
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')