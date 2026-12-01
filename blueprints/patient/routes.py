"""
blueprints/patient/routes.py
-----------------------------
Patient dashboard and medical timeline.
"""
from datetime import datetime
from flask import render_template, redirect, url_for, flash
from flask_login import login_required, current_user

from blueprints.patient import patient_bp
from models import Patient, Record, Medication, Appointment, PatientFile


def patient_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if current_user.user_type != 'patient':
            flash('Access denied.', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated


@patient_bp.route('/dashboard')
@login_required
@patient_required
def dashboard():
    patient = Patient.query.filter_by(user_id=current_user.id).first()
    if not patient:
        flash('Patient profile not found. Please contact your doctor.', 'danger')
        return redirect(url_for('index'))

    records     = Record.query.filter_by(patient_id=patient.id).order_by(Record.date.desc()).all()
    medications = Medication.query.filter_by(patient_id=patient.id).all()
    files       = PatientFile.query.filter_by(patient_id=patient.id).order_by(PatientFile.uploaded_at.desc()).limit(5).all()

    # Upcoming appointments
    now = datetime.utcnow()
    upcoming_appointments = (Appointment.query
                             .filter_by(patient_id=patient.id)
                             .filter(Appointment.status.in_(['pending', 'confirmed']))
                             .filter(Appointment.scheduled_at >= now)
                             .order_by(Appointment.scheduled_at)
                             .all())

    past_appointments = (Appointment.query
                         .filter_by(patient_id=patient.id)
                         .filter(Appointment.scheduled_at < now)
                         .order_by(Appointment.scheduled_at.desc())
                         .limit(5).all())

    return render_template('patient/dashboard.html',
                           patient=patient,
                           records=records,
                           medications=medications,
                           files=files,
                           upcoming_appointments=upcoming_appointments,
                           past_appointments=past_appointments)


@patient_bp.route('/timeline')
@login_required
@patient_required
def timeline():
    """Unified chronological timeline of all patient events."""
    patient = Patient.query.filter_by(user_id=current_user.id).first_or_404()

    events = []

    for r in Record.query.filter_by(patient_id=patient.id).all():
        events.append({
            'date':  r.date,
            'type':  'record',
            'icon':  'bi-file-medical',
            'color': 'primary',
            'title': f'Medical Record — {r.diagnosis or "General Visit"}',
            'body':  r.symptoms or '',
            'obj':   r,
        })

    for m in Medication.query.filter_by(patient_id=patient.id).all():
        events.append({
            'date':  m.start_date,
            'type':  'medication',
            'icon':  'bi-capsule',
            'color': 'success',
            'title': f'Prescription — {m.name} {m.dosage}',
            'body':  f'{m.frequency} | {m.symptoms_targeted or ""}',
            'obj':   m,
        })

    for a in Appointment.query.filter_by(patient_id=patient.id).all():
        events.append({
            'date':  a.scheduled_at,
            'type':  'appointment',
            'icon':  'bi-calendar-check',
            'color': 'info',
            'title': f'Appointment — {a.status.capitalize()}',
            'body':  a.reason or '',
            'obj':   a,
        })

    for f in PatientFile.query.filter_by(patient_id=patient.id).all():
        events.append({
            'date':  f.uploaded_at,
            'type':  'file',
            'icon':  'bi-paperclip',
            'color': 'warning',
            'title': f'Document — {f.original_name}',
            'body':  f.file_type.replace('_', ' ').title(),
            'obj':   f,
        })

    events.sort(key=lambda e: e['date'], reverse=True)

    return render_template('patient/timeline.html', patient=patient, events=events)
