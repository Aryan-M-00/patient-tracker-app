"""
blueprints/files/routes.py
---------------------------
Feature 6: Secure file upload, download, preview.
Files are stored outside /static with UUID names.
Access is always authorization-checked.
"""
import os
import uuid
import mimetypes
from werkzeug.utils import secure_filename
from flask import (current_app, render_template, request, redirect,
                   url_for, flash, send_file, abort, jsonify)
from flask_login import login_required, current_user

from blueprints.files import files_bp
from extensions import db
from models import Patient, PatientFile


ALLOWED_MIME = {
    'image/jpeg', 'image/jpg', 'image/png', 'application/pdf'
}

FILE_TYPES = [
    ('blood_report', 'Blood Report'),
    ('mri',          'MRI Scan'),
    ('ct_scan',      'CT Scan'),
    ('xray',         'X-Ray'),
    ('prescription', 'Prescription'),
    ('other',        'Other'),
]


def allowed_file(filename):
    ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
    return ext in current_app.config['ALLOWED_EXTENSIONS']


def get_patient_or_403(patient_id):
    """Return Patient only if current_user is the assigned doctor or the patient."""
    patient = Patient.query.get_or_404(patient_id)
    if current_user.user_type == 'doctor':
        if patient.doctor_id != current_user.id:
            abort(403)
    else:
        if patient.user_id != current_user.id:
            abort(403)
    return patient


@files_bp.route('/patient/<int:patient_id>')
@login_required
def patient_files(patient_id):
    patient = get_patient_or_403(patient_id)
    files   = PatientFile.query.filter_by(patient_id=patient.id).order_by(PatientFile.uploaded_at.desc()).all()
    return render_template('files/list.html', patient=patient, files=files, file_types=FILE_TYPES)


@files_bp.route('/upload/<int:patient_id>', methods=['POST'])
@login_required
def upload(patient_id):
    patient = get_patient_or_403(patient_id)

    if 'file' not in request.files:
        flash('No file selected.', 'warning')
        return redirect(url_for('files.patient_files', patient_id=patient_id))

    f = request.files['file']
    if f.filename == '':
        flash('No file selected.', 'warning')
        return redirect(url_for('files.patient_files', patient_id=patient_id))

    if not allowed_file(f.filename):
        flash('File type not allowed. Only PDF, JPG, PNG are permitted.', 'danger')
        return redirect(url_for('files.patient_files', patient_id=patient_id))

    original_name = secure_filename(f.filename)
    ext      = original_name.rsplit('.', 1)[-1].lower()
    stored   = f'{uuid.uuid4().hex}.{ext}'
    filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], stored)

    try:
        f.save(filepath)
        size      = os.path.getsize(filepath)
        mime_type = mimetypes.guess_type(filepath)[0] or 'application/octet-stream'

        pf = PatientFile(
            patient_id    = patient.id,
            uploaded_by   = current_user.id,
            filename      = stored,
            original_name = original_name,
            file_type     = request.form.get('file_type', 'other'),
            mime_type     = mime_type,
            file_size     = size,
            description   = request.form.get('description', ''),
        )
        db.session.add(pf)
        db.session.commit()
        flash(f'File "{original_name}" uploaded successfully.', 'success')
    except Exception as e:
        flash(f'Upload failed: {e}', 'danger')

    return redirect(url_for('files.patient_files', patient_id=patient_id))


@files_bp.route('/download/<int:file_id>')
@login_required
def download(file_id):
    pf      = PatientFile.query.get_or_404(file_id)
    patient = get_patient_or_403(pf.patient_id)

    filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], pf.filename)
    if not os.path.exists(filepath):
        abort(404)

    return send_file(filepath, as_attachment=True, download_name=pf.original_name)


@files_bp.route('/preview/<int:file_id>')
@login_required
def preview(file_id):
    pf      = PatientFile.query.get_or_404(file_id)
    patient = get_patient_or_403(pf.patient_id)

    if not pf.is_image:
        abort(400)

    filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], pf.filename)
    if not os.path.exists(filepath):
        abort(404)

    return send_file(filepath, mimetype=pf.mime_type)


@files_bp.route('/delete/<int:file_id>', methods=['POST'])
@login_required
def delete(file_id):
    pf      = PatientFile.query.get_or_404(file_id)
    patient = get_patient_or_403(pf.patient_id)

    filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], pf.filename)
    try:
        if os.path.exists(filepath):
            os.remove(filepath)
        db.session.delete(pf)
        db.session.commit()
        flash('File deleted.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Delete failed: {e}', 'danger')

    return redirect(url_for('files.patient_files', patient_id=patient.id))
