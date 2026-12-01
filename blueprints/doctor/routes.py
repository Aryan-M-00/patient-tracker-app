"""
blueprints/doctor/routes.py
----------------------------
Doctor dashboard, patient management (records, medications),
analytics API, and patient search/filter.
"""
from datetime import datetime, timedelta
from collections import Counter

from flask import (render_template, request, redirect, url_for,
                   flash, jsonify, abort)
from flask_login import login_required, current_user

from blueprints.doctor import doctor_bp
from extensions import db
from models import User, Patient, Record, Medication, Appointment, PatientFile


def doctor_required(f):
    """Decorator: ensures user is a doctor."""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if current_user.user_type != 'doctor':
            flash('Access denied.', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated


# ── Dashboard ────────────────────────────────────────────────────────────────

@doctor_bp.route('/dashboard')
@login_required
@doctor_required
def dashboard():
    patients = Patient.query.filter_by(doctor_id=current_user.id).all()

    # Upcoming appointments (next 7 days)
    now = datetime.utcnow()
    upcoming = (Appointment.query
                .filter_by(doctor_id=current_user.id, status='confirmed')
                .filter(Appointment.scheduled_at >= now)
                .filter(Appointment.scheduled_at <= now + timedelta(days=7))
                .order_by(Appointment.scheduled_at)
                .limit(5).all())

    # Pending appointment requests
    pending = (Appointment.query
               .filter_by(doctor_id=current_user.id, status='pending')
               .order_by(Appointment.created_at.desc())
               .limit(5).all())

    # Quick stats
    total_patients     = len(patients)
    total_records      = Record.query.join(Patient).filter(Patient.doctor_id == current_user.id).count()
    total_medications  = Medication.query.join(Patient).filter(Patient.doctor_id == current_user.id).count()
    total_appointments = Appointment.query.filter_by(doctor_id=current_user.id).count()

    return render_template('doctor/dashboard.html',
                           patients=patients,
                           upcoming=upcoming,
                           pending=pending,
                           total_patients=total_patients,
                           total_records=total_records,
                           total_medications=total_medications,
                           total_appointments=total_appointments)


# ── Patient Detail / Search ───────────────────────────────────────────────────

@doctor_bp.route('/search')
@login_required
@doctor_required
def search():
    q           = request.args.get('q', '').strip()
    filter_gender = request.args.get('gender', '')
    filter_appt_status = request.args.get('appt_status', '')

    patients = Patient.query.filter_by(doctor_id=current_user.id)

    if q:
        # Search by patient name or diagnosis
        patient_ids_by_diagnosis = (
            db.session.query(Record.patient_id)
            .filter(Record.diagnosis.ilike(f'%{q}%'))
            .subquery()
        )
        patient_ids_by_med = (
            db.session.query(Medication.patient_id)
            .filter(Medication.name.ilike(f'%{q}%'))
            .subquery()
        )
        # Join users to filter by name
        patients = patients.join(User, Patient.user_id == User.id, isouter=True).filter(
            db.or_(
                User.name.ilike(f'%{q}%'),
                Patient.id.in_(patient_ids_by_diagnosis),
                Patient.id.in_(patient_ids_by_med),
            )
        )

    if filter_gender:
        patients = patients.filter(Patient.gender == filter_gender)

    patients = patients.all()

    # Filter by appointment status if requested
    if filter_appt_status:
        pat_ids_with_status = {
            a.patient_id for a in
            Appointment.query.filter_by(doctor_id=current_user.id, status=filter_appt_status).all()
        }
        patients = [p for p in patients if p.id in pat_ids_with_status]

    return render_template('doctor/search.html',
                           patients=patients,
                           q=q,
                           filter_gender=filter_gender,
                           filter_appt_status=filter_appt_status)


@doctor_bp.route('/patient/<int:patient_id>')
@login_required
@doctor_required
def patient_detail(patient_id):
    patient = Patient.query.filter_by(id=patient_id, doctor_id=current_user.id).first_or_404()
    records     = Record.query.filter_by(patient_id=patient.id).order_by(Record.date.desc()).all()
    medications = Medication.query.filter_by(patient_id=patient.id).all()
    appointments = Appointment.query.filter_by(patient_id=patient.id).order_by(Appointment.scheduled_at.desc()).all()
    files = PatientFile.query.filter_by(patient_id=patient.id).order_by(PatientFile.uploaded_at.desc()).all()
    return render_template('doctor/patient_detail.html',
                           patient=patient,
                           records=records,
                           medications=medications,
                           appointments=appointments,
                           files=files)


# ── Records ───────────────────────────────────────────────────────────────────

@doctor_bp.route('/patient/<int:patient_id>/records')
@login_required
@doctor_required
def patient_records(patient_id):
    patient = Patient.query.filter_by(id=patient_id, doctor_id=current_user.id).first_or_404()
    records = Record.query.filter_by(patient_id=patient.id).order_by(Record.date.desc()).all()
    return render_template('doctor/patient_records.html', patient=patient, records=records)


@doctor_bp.route('/patient/<int:patient_id>/add_record', methods=['GET', 'POST'])
@login_required
@doctor_required
def add_record(patient_id):
    patient = Patient.query.filter_by(id=patient_id, doctor_id=current_user.id).first_or_404()

    if request.method == 'POST':
        try:
            new_record = Record(
                patient_id      = patient.id,
                blood_pressure  = request.form.get('blood_pressure', ''),
                blood_type      = request.form.get('blood_type', ''),
                sugar_level     = request.form.get('sugar_level', ''),
                symptoms        = request.form.get('symptoms', ''),
                diagnosis       = request.form.get('diagnosis', ''),
                medical_history = request.form.get('medical_history', ''),
                notes           = request.form.get('notes', ''),
            )
            db.session.add(new_record)
            db.session.commit()
            flash('Medical record added successfully.', 'success')
            return redirect(url_for('doctor.patient_records', patient_id=patient.id))
        except Exception as e:
            db.session.rollback()
            flash(f'Error adding record: {e}', 'danger')

    return render_template('doctor/add_record.html', patient=patient)


@doctor_bp.route('/record/<int:record_id>/edit', methods=['GET', 'POST'])
@login_required
@doctor_required
def edit_record(record_id):
    record  = Record.query.get_or_404(record_id)
    patient = Patient.query.filter_by(id=record.patient_id, doctor_id=current_user.id).first_or_404()

    if request.method == 'POST':
        try:
            record.blood_pressure  = request.form.get('blood_pressure', '')
            record.blood_type      = request.form.get('blood_type', '')
            record.sugar_level     = request.form.get('sugar_level', '')
            record.symptoms        = request.form.get('symptoms', '')
            record.diagnosis       = request.form.get('diagnosis', '')
            record.medical_history = request.form.get('medical_history', '')
            record.notes           = request.form.get('notes', '')
            db.session.commit()
            flash('Record updated successfully.', 'success')
            return redirect(url_for('doctor.patient_records', patient_id=patient.id))
        except Exception as e:
            db.session.rollback()
            flash(f'Error updating record: {e}', 'danger')

    return render_template('doctor/edit_record.html', record=record, patient=patient)


@doctor_bp.route('/record/<int:record_id>/delete', methods=['POST'])
@login_required
@doctor_required
def delete_record(record_id):
    record  = Record.query.get_or_404(record_id)
    patient = Patient.query.filter_by(id=record.patient_id, doctor_id=current_user.id).first_or_404()
    patient_id = record.patient_id
    try:
        db.session.delete(record)
        db.session.commit()
        flash('Medical record deleted.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error deleting record: {e}', 'danger')
    return redirect(url_for('doctor.patient_records', patient_id=patient_id))


# ── Medications ───────────────────────────────────────────────────────────────

@doctor_bp.route('/patient/<int:patient_id>/medications')
@login_required
@doctor_required
def patient_medications(patient_id):
    patient = Patient.query.filter_by(id=patient_id, doctor_id=current_user.id).first_or_404()
    medications = Medication.query.filter_by(patient_id=patient.id).all()
    return render_template('doctor/patient_medications.html', patient=patient, medications=medications)


@doctor_bp.route('/patient/<int:patient_id>/add_medication', methods=['GET', 'POST'])
@login_required
@doctor_required
def add_medication(patient_id):
    patient = Patient.query.filter_by(id=patient_id, doctor_id=current_user.id).first_or_404()

    if request.method == 'POST':
        try:
            start_date_str = request.form.get('start_date', '')
            end_date_str   = request.form.get('end_date', '')
            start_date = datetime.strptime(start_date_str, '%Y-%m-%d') if start_date_str else datetime.utcnow()
            end_date   = datetime.strptime(end_date_str, '%Y-%m-%d') if end_date_str else None

            new_med = Medication(
                patient_id        = patient.id,
                name              = request.form.get('name', ''),
                dosage            = request.form.get('dosage', ''),
                frequency         = request.form.get('frequency', ''),
                proportion        = request.form.get('proportion', ''),
                symptoms_targeted = request.form.get('symptoms_targeted', ''),
                precautions       = request.form.get('precautions', ''),
                start_date        = start_date,
                end_date          = end_date,
                notes             = request.form.get('notes', ''),
            )
            db.session.add(new_med)
            db.session.commit()
            flash('Medication added successfully.', 'success')
            return redirect(url_for('doctor.patient_medications', patient_id=patient.id))
        except Exception as e:
            db.session.rollback()
            flash(f'Error adding medication: {e}', 'danger')

    return render_template('doctor/add_medication.html', patient=patient)


@doctor_bp.route('/medication/<int:medication_id>/edit', methods=['GET', 'POST'])
@login_required
@doctor_required
def edit_medication(medication_id):
    medication = Medication.query.get_or_404(medication_id)
    patient    = Patient.query.filter_by(id=medication.patient_id, doctor_id=current_user.id).first_or_404()

    if request.method == 'POST':
        try:
            medication.name              = request.form.get('name', '')
            medication.dosage            = request.form.get('dosage', '')
            medication.frequency         = request.form.get('frequency', '')
            medication.proportion        = request.form.get('proportion', '')
            medication.symptoms_targeted = request.form.get('symptoms_targeted', '')
            medication.precautions       = request.form.get('precautions', '')
            medication.notes             = request.form.get('notes', '')

            start_str = request.form.get('start_date', '')
            end_str   = request.form.get('end_date', '')
            if start_str:
                medication.start_date = datetime.strptime(start_str, '%Y-%m-%d')
            medication.end_date = datetime.strptime(end_str, '%Y-%m-%d') if end_str else None

            db.session.commit()
            flash('Medication updated successfully.', 'success')
            return redirect(url_for('doctor.patient_medications', patient_id=patient.id))
        except Exception as e:
            db.session.rollback()
            flash(f'Error updating medication: {e}', 'danger')

    return render_template('doctor/edit_medication.html', medication=medication, patient=patient)


@doctor_bp.route('/medication/<int:medication_id>/delete', methods=['POST'])
@login_required
@doctor_required
def delete_medication(medication_id):
    medication = Medication.query.get_or_404(medication_id)
    patient    = Patient.query.filter_by(id=medication.patient_id, doctor_id=current_user.id).first_or_404()
    patient_id = medication.patient_id
    try:
        db.session.delete(medication)
        db.session.commit()
        flash('Medication deleted.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error deleting medication: {e}', 'danger')
    return redirect(url_for('doctor.patient_medications', patient_id=patient_id))


# ── Analytics Dashboard ───────────────────────────────────────────────────────

@doctor_bp.route('/analytics')
@login_required
@doctor_required
def analytics():
    return render_template('doctor/analytics.html')


@doctor_bp.route('/api/analytics/stats')
@login_required
@doctor_required
def api_stats():
    """Quick stats for analytics cards."""
    doctor_id = current_user.id
    patients  = Patient.query.filter_by(doctor_id=doctor_id).all()
    ages = [p.age for p in patients if p.age is not None]
    avg_age = round(sum(ages) / len(ages), 1) if ages else 0

    return jsonify({
        'total_patients':     len(patients),
        'total_appointments': Appointment.query.filter_by(doctor_id=doctor_id).count(),
        'total_prescriptions':Medication.query.join(Patient).filter(Patient.doctor_id == doctor_id).count(),
        'total_records':      Record.query.join(Patient).filter(Patient.doctor_id == doctor_id).count(),
        'avg_age':            avg_age,
    })


@doctor_bp.route('/api/analytics/monthly-registrations')
@login_required
@doctor_required
def api_monthly_registrations():
    """Monthly patient registration counts (last 12 months)."""
    from sqlalchemy import extract, func
    now = datetime.utcnow()
    data = {}
    for i in range(11, -1, -1):
        # calculate month/year offset
        month = (now.month - i - 1) % 12 + 1
        year  = now.year - ((now.month - i - 1) // 12 + (1 if (now.month - i - 1) < 0 else 0))
        label = datetime(year, month, 1).strftime('%b %Y')
        data[label] = 0

    patients = (Patient.query
                .join(User, Patient.user_id == User.id, isouter=True)
                .filter(Patient.doctor_id == current_user.id)
                .all())

    for patient in patients:
        user = patient.user
        if user:
            # Use user id as approximate proxy — no created_at on User, so use patient id ordering
            pass

    # Better: use Record date as proxy for "activity month" since we don't have created_at
    records = (Record.query
               .join(Patient)
               .filter(Patient.doctor_id == current_user.id)
               .filter(Record.date >= now - timedelta(days=365))
               .all())

    counts = Counter()
    for r in records:
        label = r.date.strftime('%b %Y')
        counts[label] += 1

    labels = list(data.keys())
    values = [counts.get(l, 0) for l in labels]

    return jsonify({'labels': labels, 'values': values})


@doctor_bp.route('/api/analytics/diagnoses')
@login_required
@doctor_required
def api_diagnoses():
    """Top diagnoses across all patients."""
    records = (Record.query
               .join(Patient)
               .filter(Patient.doctor_id == current_user.id)
               .filter(Record.diagnosis != None)
               .filter(Record.diagnosis != '')
               .all())

    counter = Counter()
    for r in records:
        if r.diagnosis:
            # Take first line / short form
            diag = r.diagnosis.strip().split('\n')[0][:40]
            counter[diag] += 1

    top = counter.most_common(8)
    return jsonify({
        'labels': [t[0] for t in top],
        'values': [t[1] for t in top],
    })


@doctor_bp.route('/api/analytics/gender-distribution')
@login_required
@doctor_required
def api_gender():
    patients = Patient.query.filter_by(doctor_id=current_user.id).all()
    counter = Counter(p.gender or 'Unspecified' for p in patients)
    return jsonify({
        'labels': list(counter.keys()),
        'values': list(counter.values()),
    })


@doctor_bp.route('/api/analytics/appointment-status')
@login_required
@doctor_required
def api_appointment_status():
    appts = Appointment.query.filter_by(doctor_id=current_user.id).all()
    counter = Counter(a.status for a in appts)
    statuses = ['pending', 'confirmed', 'cancelled', 'completed']
    return jsonify({
        'labels': statuses,
        'values': [counter.get(s, 0) for s in statuses],
    })
