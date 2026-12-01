"""
models.py
---------
All SQLAlchemy models for the Healthcare Management System.
New fields are added as nullable to preserve backward compatibility with
existing data. Run migrate.py once after upgrading.
"""
import secrets
from datetime import datetime
from extensions import db
from flask_login import UserMixin


# ---------------------------------------------------------------------------
# User
# ---------------------------------------------------------------------------
class User(db.Model, UserMixin):
    __tablename__ = 'user'

    id              = db.Column(db.Integer, primary_key=True)
    email           = db.Column(db.String(100), unique=True, nullable=False)
    password        = db.Column(db.String(200), nullable=False)
    name            = db.Column(db.String(100), nullable=False)
    user_type       = db.Column(db.String(10), nullable=False)   # 'doctor' or 'patient'
    doctor_id       = db.Column(db.String(20), unique=True, nullable=True)   # doctors only
    assigned_doctor_id = db.Column(db.String(20), nullable=True)             # patients only

    # ── New fields (nullable for backward compat) ──────────────────────────
    phone           = db.Column(db.String(20), nullable=True)
    specialization  = db.Column(db.String(100), nullable=True)  # doctors only
    profile_picture = db.Column(db.String(200), nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────
    patients = db.relationship(
        'Patient', backref='doctor', lazy=True,
        foreign_keys='Patient.doctor_id'
    )
    appointments_as_doctor = db.relationship(
        'Appointment', backref='doctor', lazy=True,
        foreign_keys='Appointment.doctor_id'
    )


# ---------------------------------------------------------------------------
# Patient
# ---------------------------------------------------------------------------
class Patient(db.Model):
    __tablename__ = 'patient'

    id        = db.Column(db.Integer, primary_key=True)
    user_id   = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

    # ── New demographic fields ─────────────────────────────────────────────
    date_of_birth     = db.Column(db.Date, nullable=True)
    gender            = db.Column(db.String(10), nullable=True)  # 'Male'|'Female'|'Other'
    phone             = db.Column(db.String(20), nullable=True)
    address           = db.Column(db.Text, nullable=True)
    blood_group       = db.Column(db.String(10), nullable=True)
    emergency_contact = db.Column(db.String(100), nullable=True)

    # ── AI cache fields ────────────────────────────────────────────────────
    ai_summary      = db.Column(db.Text, nullable=True)
    ai_summary_date = db.Column(db.DateTime, nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────
    records      = db.relationship('Record', backref='patient', lazy=True, cascade='all, delete-orphan')
    medications  = db.relationship('Medication', backref='patient', lazy=True, cascade='all, delete-orphan')
    appointments = db.relationship('Appointment', backref='patient', lazy=True, cascade='all, delete-orphan')
    files        = db.relationship('PatientFile', backref='patient', lazy=True, cascade='all, delete-orphan')

    @property
    def user(self):
        """Convenience accessor for the linked User account."""
        return User.query.get(self.user_id) if self.user_id else None

    @property
    def age(self):
        """Calculate age from date_of_birth."""
        if not self.date_of_birth:
            return None
        today = datetime.today()
        dob = self.date_of_birth
        return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))

    @property
    def name(self):
        u = self.user
        return u.name if u else 'Unknown Patient'

    @property
    def email(self):
        u = self.user
        return u.email if u else '-'


# ---------------------------------------------------------------------------
# Record
# ---------------------------------------------------------------------------
class Record(db.Model):
    __tablename__ = 'record'

    id              = db.Column(db.Integer, primary_key=True)
    patient_id      = db.Column(db.Integer, db.ForeignKey('patient.id'), nullable=False)
    date            = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    blood_pressure  = db.Column(db.String(20), nullable=True)
    blood_type      = db.Column(db.String(10), nullable=True)
    sugar_level     = db.Column(db.String(20), nullable=True)
    symptoms        = db.Column(db.Text, nullable=True)
    diagnosis       = db.Column(db.Text, nullable=True)
    medical_history = db.Column(db.Text, nullable=True)
    notes           = db.Column(db.Text, nullable=True)


# ---------------------------------------------------------------------------
# Medication
# ---------------------------------------------------------------------------
class Medication(db.Model):
    __tablename__ = 'medication'

    id                  = db.Column(db.Integer, primary_key=True)
    patient_id          = db.Column(db.Integer, db.ForeignKey('patient.id'), nullable=False)
    name                = db.Column(db.String(100), nullable=False)
    dosage              = db.Column(db.String(50), nullable=False)
    frequency           = db.Column(db.String(50), nullable=False)
    proportion          = db.Column(db.String(50), nullable=True)
    symptoms_targeted   = db.Column(db.Text, nullable=True)
    precautions         = db.Column(db.Text, nullable=True)
    start_date          = db.Column(db.DateTime, nullable=False)
    end_date            = db.Column(db.DateTime, nullable=True)
    notes               = db.Column(db.Text, nullable=True)

    # ── AI cache ───────────────────────────────────────────────────────────
    ai_explanation      = db.Column(db.Text, nullable=True)
    ai_explanation_date = db.Column(db.DateTime, nullable=True)


# ---------------------------------------------------------------------------
# Appointment  (NEW)
# ---------------------------------------------------------------------------
class Appointment(db.Model):
    __tablename__ = 'appointment'

    id           = db.Column(db.Integer, primary_key=True)
    patient_id   = db.Column(db.Integer, db.ForeignKey('patient.id'), nullable=False)
    doctor_id    = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    scheduled_at = db.Column(db.DateTime, nullable=False)
    created_at   = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    # status: pending | confirmed | cancelled | completed
    status       = db.Column(db.String(20), nullable=False, default='pending')
    reason       = db.Column(db.Text, nullable=True)
    notes        = db.Column(db.Text, nullable=True)   # doctor notes post-visit
    location     = db.Column(db.String(100), nullable=True)

    @property
    def status_badge(self):
        """Returns Bootstrap badge class for the appointment status."""
        badges = {
            'pending':   'bg-warning text-dark',
            'confirmed': 'bg-success',
            'cancelled': 'bg-danger',
            'completed': 'bg-secondary',
        }
        return badges.get(self.status, 'bg-light')


# ---------------------------------------------------------------------------
# PatientFile  (NEW)
# ---------------------------------------------------------------------------
class PatientFile(db.Model):
    __tablename__ = 'patient_file'

    id            = db.Column(db.Integer, primary_key=True)
    patient_id    = db.Column(db.Integer, db.ForeignKey('patient.id'), nullable=False)
    uploaded_by   = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    filename      = db.Column(db.String(200), nullable=False)   # UUID-based stored name
    original_name = db.Column(db.String(200), nullable=False)
    # file_type: blood_report | mri | ct_scan | xray | prescription | other
    file_type     = db.Column(db.String(30), nullable=False, default='other')
    mime_type     = db.Column(db.String(100), nullable=True)
    file_size     = db.Column(db.Integer, nullable=True)         # bytes
    uploaded_at   = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    description   = db.Column(db.Text, nullable=True)

    uploader = db.relationship('User', foreign_keys=[uploaded_by])

    @property
    def is_image(self):
        return self.mime_type in ('image/jpeg', 'image/png', 'image/jpg')

    @property
    def size_human(self):
        if not self.file_size:
            return 'Unknown'
        if self.file_size < 1024:
            return f'{self.file_size} B'
        if self.file_size < 1024 * 1024:
            return f'{self.file_size // 1024} KB'
        return f'{self.file_size / (1024*1024):.1f} MB'
