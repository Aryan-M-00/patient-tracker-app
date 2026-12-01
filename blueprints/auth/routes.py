"""
blueprints/auth/routes.py
--------------------------
Authentication routes: signup, login, logout.
Preserved exactly from original app.py with minor refactoring.
"""
import secrets
from flask import render_template, request, redirect, url_for, flash
from flask_login import login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash

from blueprints.auth import auth_bp
from extensions import db
from models import User, Patient


def generate_doctor_id():
    """Generate a unique random doctor ID."""
    return f"DOC-{secrets.token_hex(4).upper()}"


@auth_bp.route('/signup', methods=['GET', 'POST'])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for('index'))

    if request.method == 'POST':
        email     = request.form.get('email', '').strip()
        password  = request.form.get('password', '')
        name      = request.form.get('name', '').strip()
        user_type = request.form.get('user_type', 'patient')
        gender    = request.form.get('gender', '')
        dob       = request.form.get('date_of_birth', '')
        phone     = request.form.get('phone', '').strip()
        specialization = request.form.get('specialization', '').strip()

        # ── Validation ──────────────────────────────────────────────────
        if not email or not password or not name:
            flash('All required fields must be filled.', 'danger')
            return render_template('auth/signup.html')

        if len(password) < 6:
            flash('Password must be at least 6 characters.', 'danger')
            return render_template('auth/signup.html')

        if User.query.filter_by(email=email).first():
            flash('An account with this email already exists.', 'danger')
            return redirect(url_for('auth.signup'))

        hashed_password = generate_password_hash(password, method='pbkdf2:sha256')

        if user_type == 'doctor':
            doctor_id = generate_doctor_id()
            new_user = User(
                email=email, password=hashed_password, name=name,
                user_type='doctor', doctor_id=doctor_id,
                phone=phone, specialization=specialization
            )
            db.session.add(new_user)
            db.session.commit()
            flash(f'Account created! Your Doctor ID is: <strong>{doctor_id}</strong>. Share this with your patients.', 'success')

        else:
            doctor_id_input = request.form.get('doctor_id', '').strip()
            doctor = User.query.filter_by(doctor_id=doctor_id_input, user_type='doctor').first()
            if not doctor:
                flash('Invalid Doctor ID. Please check with your doctor.', 'danger')
                return render_template('auth/signup.html')

            new_user = User(
                email=email, password=hashed_password, name=name,
                user_type='patient', assigned_doctor_id=doctor_id_input, phone=phone
            )
            db.session.add(new_user)
            db.session.commit()

            # Parse optional fields
            from datetime import date
            dob_parsed = None
            if dob:
                try:
                    dob_parsed = date.fromisoformat(dob)
                except ValueError:
                    pass

            new_patient = Patient(
                user_id=new_user.id,
                doctor_id=doctor.id,
                gender=gender,
                date_of_birth=dob_parsed,
                phone=phone,
            )
            db.session.add(new_patient)
            db.session.commit()
            flash('Account created successfully! Please log in.', 'success')

        return redirect(url_for('auth.login'))

    return render_template('auth/signup.html')


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        if current_user.user_type == 'doctor':
            return redirect(url_for('doctor.dashboard'))
        return redirect(url_for('patient.dashboard'))

    if request.method == 'POST':
        email     = request.form.get('email', '').strip()
        password  = request.form.get('password', '')
        user_type = request.form.get('user_type', 'doctor')
        doctor_id = request.form.get('doctor_id', '').strip()

        if user_type == 'doctor':
            user = User.query.filter_by(email=email, user_type='doctor').first()
        else:
            if not doctor_id:
                flash('Doctor ID is required for patient login.', 'warning')
                return redirect(url_for('auth.login'))
            doctor = User.query.filter_by(doctor_id=doctor_id, user_type='doctor').first()
            if not doctor:
                flash('Invalid Doctor ID.', 'danger')
                return redirect(url_for('auth.login'))
            user = User.query.filter_by(
                email=email, user_type='patient', assigned_doctor_id=doctor_id
            ).first()

        if not user or not check_password_hash(user.password, password):
            flash('Invalid email or password. Please try again.', 'danger')
            return redirect(url_for('auth.login'))

        login_user(user)
        flash(f'Welcome back, {user.name}!', 'success')

        next_page = request.args.get('next')
        if next_page:
            return redirect(next_page)
        if user.user_type == 'doctor':
            return redirect(url_for('doctor.dashboard'))
        return redirect(url_for('patient.dashboard'))

    return render_template('auth/login.html')


@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))
