"""
blueprints/appointments/routes.py
----------------------------------
Full appointment lifecycle: create, list, confirm, cancel, complete.
Doctors can create/confirm/complete; patients can request appointments.
"""
from datetime import datetime
from flask import render_template, request, redirect, url_for, flash, abort
from flask_login import login_required, current_user

from blueprints.appointments import appointments_bp
from extensions import db
from models import Appointment, Patient, User


@appointments_bp.route('/')
@login_required
def list_appointments():
    now = datetime.utcnow()
    if current_user.user_type == 'doctor':
        upcoming = (Appointment.query
                    .filter_by(doctor_id=current_user.id)
                    .filter(Appointment.scheduled_at >= now)
                    .order_by(Appointment.scheduled_at).all())
        past = (Appointment.query
                .filter_by(doctor_id=current_user.id)
                .filter(Appointment.scheduled_at < now)
                .order_by(Appointment.scheduled_at.desc()).all())
    else:
        patient = Patient.query.filter_by(user_id=current_user.id).first_or_404()
        upcoming = (Appointment.query
                    .filter_by(patient_id=patient.id)
                    .filter(Appointment.scheduled_at >= now)
                    .order_by(Appointment.scheduled_at).all())
        past = (Appointment.query
                .filter_by(patient_id=patient.id)
                .filter(Appointment.scheduled_at < now)
                .order_by(Appointment.scheduled_at.desc()).all())

    return render_template('appointments/list.html', upcoming=upcoming, past=past, now=now)


@appointments_bp.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    """
    Doctors create appointments for a specific patient.
    Patients request an appointment (status=pending).
    """
    if current_user.user_type == 'doctor':
        patient_id = request.args.get('patient_id', type=int)
        patients   = Patient.query.filter_by(doctor_id=current_user.id).all()
        selected_patient = Patient.query.filter_by(id=patient_id, doctor_id=current_user.id).first() if patient_id else None
    else:
        patient    = Patient.query.filter_by(user_id=current_user.id).first_or_404()
        patients   = [patient]
        selected_patient = patient

    if request.method == 'POST':
        p_id = int(request.form.get('patient_id', 0))

        # Authorization
        if current_user.user_type == 'doctor':
            patient = Patient.query.filter_by(id=p_id, doctor_id=current_user.id).first_or_404()
            doctor_id = current_user.id
            status = 'confirmed'
        else:
            patient = Patient.query.filter_by(user_id=current_user.id).first_or_404()
            if patient.id != p_id:
                abort(403)
            doctor_id = patient.doctor_id
            status = 'pending'

        # Parse & validate datetime
        dt_str = request.form.get('scheduled_at', '')
        try:
            scheduled_at = datetime.strptime(dt_str, '%Y-%m-%dT%H:%M')
        except ValueError:
            flash('Invalid date/time format.', 'danger')
            return redirect(request.url)

        if scheduled_at <= datetime.utcnow():
            flash('Appointment date and time must be in the future.', 'danger')
            return redirect(request.url)

        appt = Appointment(
            patient_id   = patient.id,
            doctor_id    = doctor_id,
            scheduled_at = scheduled_at,
            status       = status,
            reason       = request.form.get('reason', ''),
            location     = request.form.get('location', ''),
        )
        db.session.add(appt)
        db.session.commit()

        msg = 'Appointment confirmed.' if status == 'confirmed' else 'Appointment request sent — awaiting doctor confirmation.'
        flash(msg, 'success')

        if current_user.user_type == 'doctor':
            return redirect(url_for('doctor.dashboard'))
        return redirect(url_for('patient.dashboard'))

    return render_template('appointments/create.html',
                           patients=patients,
                           selected_patient=selected_patient)


@appointments_bp.route('/<int:appt_id>/confirm', methods=['POST'])
@login_required
def confirm(appt_id):
    appt = Appointment.query.get_or_404(appt_id)
    if current_user.user_type != 'doctor' or appt.doctor_id != current_user.id:
        abort(403)
    appt.status = 'confirmed'
    db.session.commit()
    flash('Appointment confirmed.', 'success')
    return redirect(url_for('appointments.list_appointments'))


@appointments_bp.route('/<int:appt_id>/cancel', methods=['POST'])
@login_required
def cancel(appt_id):
    appt = Appointment.query.get_or_404(appt_id)
    # Doctor or the patient themselves can cancel
    if current_user.user_type == 'doctor':
        if appt.doctor_id != current_user.id:
            abort(403)
    else:
        patient = Patient.query.filter_by(user_id=current_user.id).first_or_404()
        if appt.patient_id != patient.id:
            abort(403)
    appt.status = 'cancelled'
    db.session.commit()
    flash('Appointment cancelled.', 'info')
    return redirect(url_for('appointments.list_appointments'))


@appointments_bp.route('/<int:appt_id>/complete', methods=['POST'])
@login_required
def complete(appt_id):
    appt = Appointment.query.get_or_404(appt_id)
    if current_user.user_type != 'doctor' or appt.doctor_id != current_user.id:
        abort(403)
    appt.status = 'completed'
    appt.notes  = request.form.get('notes', appt.notes)
    db.session.commit()
    flash('Appointment marked as completed.', 'success')
    return redirect(url_for('appointments.list_appointments'))
