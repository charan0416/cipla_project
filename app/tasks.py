# app/tasks.py
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from moviepy.editor import (VideoFileClip, CompositeVideoClip, ImageClip,
                            concatenate_videoclips)
import moviepy.video.fx.all as vfx
from moviepy.audio.fx.all import audio_normalize
from celery import shared_task
from flask import current_app

from .extensions import db, s3_client
from .models import Video

# --- Asset and Temp Paths ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# Note: The intro/outro path is relative to where the worker is run (project root)
INTRO_VIDEO_PATH = os.path.join(os.getcwd(), 'your_existing_intro_outro_videos', 'intro.mp4')
OUTRO_VIDEO_PATH = os.path.join(os.getcwd(), 'your_existing_intro_outro_videos', 'part_3.mp4')
LOGO_PATH = os.path.join(BASE_DIR, 'static', 'images', 'asia_book_of_records.png')

# --- Pillow 10+ Compatibility Fix ---
if hasattr(Image, "Resampling") and not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = Image.Resampling.LANCZOS


# --- Main Celery Task ---
@shared_task(bind=True, ignore_result=True)
def process_media_task(self, record_id):
    """A single Celery task to handle both image and video processing."""
    record = db.session.get(Video, record_id)
    if not record:
        print(f"Task failed: Record {record_id} not found.")
        return

    record.status = 'Processing'
    db.session.commit()

    try:
        if record.media_type == 'video':
            _process_video(record)
        elif record.media_type == 'image':
            _process_image(record)
        else:
            raise ValueError(f"Unknown media type: {record.media_type}")

        record.status = 'Completed'
        print(f"Task for record {record_id} completed successfully.")
    except Exception as e:
        print(f"Task for record {record_id} failed: {e}")
        record.status = 'Failed'
    finally:
        db.session.commit()


# --- Internal Helper Functions ---
def _process_image(record):
    """Copies the image in S3 from raw/ to processed/."""
    s3_bucket = current_app.config['S3_BUCKET']
    copy_source = {'Bucket': s3_bucket, 'Key': record.input_file_path}
    s3_client.copy_object(
        CopySource=copy_source, Bucket=s3_bucket, Key=record.output_file_path,
        MetadataDirective='REPLACE'
    )
    s3_client.delete_object(Bucket=s3_bucket, Key=record.input_file_path)


def _process_video(record):
    """Processes a video file with moviepy."""
    s3_bucket = current_app.config['S3_BUCKET']
    UPLOAD_FOLDER = os.path.join(os.getcwd(), 'uploads')
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    temp_input_path = os.path.join(UPLOAD_FOLDER, os.path.basename(record.input_file_path))
    temp_output_path = os.path.join(UPLOAD_FOLDER, os.path.basename(record.output_file_path))

    try:
        print(f"Downloading {record.input_file_path}...")
        s3_client.download_file(s3_bucket, record.input_file_path, temp_input_path)

        # Load clips
        customer_clip = VideoFileClip(temp_input_path)
        intro_clip = VideoFileClip(INTRO_VIDEO_PATH) if os.path.exists(INTRO_VIDEO_PATH) else None
        outro_clip = VideoFileClip(OUTRO_VIDEO_PATH) if os.path.exists(OUTRO_VIDEO_PATH) else None

        target_fps = 30
        target_size = (intro_clip.w, intro_clip.h) if intro_clip else (1080, 1920)

        # Standardize and fix user video
        if customer_clip.rotation in (90, 270):
            customer_clip = customer_clip.rotate(-customer_clip.rotation, expand=True)
        if customer_clip.w / customer_clip.h > target_size[0] / target_size[1]:
            new_width = target_size[0] * customer_clip.h / target_size[1]
            customer_clip = vfx.crop(customer_clip, width=new_width, x_center=customer_clip.w / 2)
        else:
            new_height = target_size[1] * customer_clip.w / target_size[0]
            customer_clip = vfx.crop(customer_clip, height=new_height, y_center=customer_clip.h / 2)
        customer_clip = customer_clip.resize(target_size).set_fps(target_fps)

        if customer_clip.audio:
            customer_clip.audio = audio_normalize(customer_clip.audio).volumex(1.5)
        if customer_clip.duration > 15:
            customer_clip = customer_clip.subclip(0, 15)

        customer_composite = create_animated_lower_third(customer_clip, record.name, record.specialization,
                                                         record.hashtag)

        clips_to_join = [c for c in [intro_clip, customer_composite, outro_clip] if c is not None]
        final_clip = concatenate_videoclips(clips_to_join, method="compose")

        print("Writing final video file...")
        final_clip.write_videofile(temp_output_path, codec="libx264", audio_codec="aac", fps=target_fps, logger='bar')

        print(f"Uploading {record.output_file_path}...")
        s3_client.upload_file(temp_output_path, s3_bucket, record.output_file_path)
        s3_client.delete_object(Bucket=s3_bucket, Key=record.input_file_path)
    finally:
        if os.path.exists(temp_input_path): os.remove(temp_input_path)
        if os.path.exists(temp_output_path): os.remove(temp_output_path)


# --- Graphics Helper Functions ---
# (The helper functions like get_font_paths, create_bar_graphic, etc., are identical to the original file and placed here)
def get_font_paths(is_bold=False):
    """Returns a prioritized list of font paths."""
    font_dir = os.path.join(BASE_DIR, 'static', 'fonts')
    if is_bold:
        return [
            os.path.join(font_dir, 'Roboto-Bold.ttf'),  # Bundled font
            "C:/Windows/Fonts/arialbd.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
    else:
        return [
            os.path.join(font_dir, 'Roboto-Regular.ttf'),  # Bundled font
            "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ]


def load_font_safe(size, is_bold=False):
    for path in get_font_paths(is_bold):
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    print("Warning: Custom font not found. Using default.")
    return ImageFont.load_default()


# ... [The rest of your video processing helper functions go here, unchanged] ...
def calculate_layout_dimensions(name, designation, hashtag, video_width, video_height):
    graphic_height = int(max(80, min(video_height * 0.12, 160)))
    font_size_name = int(graphic_height * 0.22)
    font_size_desig_hash = int(graphic_height * 0.18)
    font_name = load_font_safe(font_size_name, is_bold=True)
    font_desig_hash = load_font_safe(font_size_desig_hash, is_bold=False)
    dummy_img = Image.new('RGBA', (1, 1));
    draw_measure = ImageDraw.Draw(dummy_img)
    name_bbox = draw_measure.textbbox((0, 0), name, font=font_name)
    desig_bbox = draw_measure.textbbox((0, 0), designation, font=font_desig_hash)
    hashtag_bbox = draw_measure.textbbox((0, 0), hashtag, font=font_desig_hash)
    max_text_line_width = max(name_bbox[2], desig_bbox[2], hashtag_bbox[2])
    logo_height = int(graphic_height * 1.05);
    logo_width = logo_height
    corner_radius = graphic_height // 2;
    bar_padding_from_logo = 5
    text_bar_width = int(max(video_width * 0.45, max_text_line_width + corner_radius * 2))
    total_graphic_width = logo_width + bar_padding_from_logo + text_bar_width
    line_spacing = int(graphic_height * 0.05)
    total_text_height = (name_bbox[3] - name_bbox[1]) + (desig_bbox[3] - desig_bbox[1]) + (
            hashtag_bbox[3] - hashtag_bbox[1]) + (2 * line_spacing)
    text_start_y = (graphic_height - total_text_height) / 2
    return {
        "graphic_height": graphic_height, "text_bar_width": text_bar_width, "total_graphic_width": total_graphic_width,
        "logo_width": logo_width, "logo_height": logo_height, "bar_padding_from_logo": bar_padding_from_logo,
        "corner_radius": corner_radius, "font_name": font_name, "font_desig_hash": font_desig_hash,
        "text_start_y": text_start_y, "text_start_x": corner_radius, "line_spacing": line_spacing,
        "name_height": name_bbox[3] - name_bbox[1], "desig_height": desig_bbox[3] - desig_bbox[1],
    }


def create_bar_graphic(dims):
    img = Image.new('RGBA', (dims['text_bar_width'], dims['graphic_height']), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    bg_color = (247, 228, 196, 255);
    border_color = (221, 136, 68, 255)
    border_width = int(dims['graphic_height'] * 0.05)
    rect_coords = (0, 0, dims['text_bar_width'], dims['graphic_height'])
    draw.rounded_rectangle(rect_coords, radius=dims['corner_radius'], fill=bg_color)
    draw.rounded_rectangle(rect_coords, radius=dims['corner_radius'], outline=border_color, width=border_width)
    return np.array(img)


def create_text_graphic(name, designation, hashtag, dims):
    img = Image.new('RGBA', (dims['text_bar_width'], dims['graphic_height']), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    text_color = (108, 61, 43, 255);
    current_y = dims['text_start_y']
    draw.text((dims['text_start_x'], current_y), name, fill=text_color, font=dims['font_name'])
    current_y += dims['name_height'] + dims['line_spacing']
    draw.text((dims['text_start_x'], current_y), designation, fill=text_color, font=dims['font_desig_hash'])
    current_y += dims['desig_height'] + dims['line_spacing']
    draw.text((dims['text_start_x'], current_y), hashtag, fill=text_color, font=dims['font_desig_hash'])
    return np.array(img)


def create_animated_lower_third(customer_clip, name, designation, hashtag):
    ANIM_START_TIME = 0.5;
    BAR_EXPAND_DUR = 0.7;
    TEXT_FADE_IN_DUR = 0.5
    dims = calculate_layout_dimensions(name, designation, hashtag, customer_clip.w, customer_clip.h)

    if not os.path.exists(LOGO_PATH):
        raise FileNotFoundError(f"Logo file not found at '{LOGO_PATH}'. Ensure it is in the static/images folder.")
    logo_clip = (ImageClip(LOGO_PATH).set_duration(customer_clip.duration).resize(height=dims['logo_height']))
    bar_clip = ImageClip(create_bar_graphic(dims)).set_duration(customer_clip.duration)
    text_clip = ImageClip(create_text_graphic(name, designation, hashtag, dims)).set_duration(customer_clip.duration)

    def bar_wipe_filter(get_frame, t):
        frame = get_frame(t);
        full_width = frame.shape[1]
        progress = t / BAR_EXPAND_DUR
        if progress >= 1.0:
            return frame
        else:
            current_width = int(full_width * progress)
            canvas = np.zeros_like(frame)
            canvas[:, 0:current_width] = frame[:, 0:current_width]
            return canvas

    animated_bar_clip = bar_clip.fl(bar_wipe_filter)
    animated_text_clip = text_clip.set_start(BAR_EXPAND_DUR).fx(vfx.fadein, TEXT_FADE_IN_DUR)

    bar_pos_x = logo_clip.w + dims['bar_padding_from_logo']
    lower_third_composite = CompositeVideoClip([
        logo_clip.set_position(('left', 'center')),
        animated_bar_clip.set_position((bar_pos_x, 'center')),
        animated_text_clip.set_position((bar_pos_x, 'center'))
    ], size=(dims['total_graphic_width'], dims['logo_height'])).set_duration(customer_clip.duration)

    final_animated_lower_third = lower_third_composite.set_start(ANIM_START_TIME)
    bottom_padding_from_screen_edge = int(customer_clip.h * 0.08)
    final_clip_with_overlay = final_animated_lower_third.set_position(
        (int(customer_clip.w * 0.20),
         customer_clip.h - final_animated_lower_third.h - bottom_padding_from_screen_edge)
    )
    return CompositeVideoClip([customer_clip, final_clip_with_overlay])