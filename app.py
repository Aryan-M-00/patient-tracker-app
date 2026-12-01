"""
app.py  —  Application factory
-------------------------------
Registers all blueprints and extensions, then creates the database tables.
"""
import os
from flask import Flask, redirect, url_for
from flask_login import current_user
from config import Config
from extensions import db, login_manager, migrate


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Ensure upload folder exists
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    # ── Init extensions ──────────────────────────────────────────────────
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message_category = 'warning'

    # ── User loader ──────────────────────────────────────────────────────
    from models import User

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # ── Register blueprints ──────────────────────────────────────────────
    from blueprints.auth.routes     import auth_bp
    from blueprints.doctor.routes   import doctor_bp
    from blueprints.patient.routes  import patient_bp
    from blueprints.appointments.routes import appointments_bp
    from blueprints.ai_features.routes  import ai_bp
    from blueprints.files.routes    import files_bp
    from blueprints.pdf.routes      import pdf_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(doctor_bp)
    app.register_blueprint(patient_bp)
    app.register_blueprint(appointments_bp)
    app.register_blueprint(ai_bp)
    app.register_blueprint(files_bp)
    app.register_blueprint(pdf_bp)

    # ── Root redirect ────────────────────────────────────────────────────
    @app.route('/')
    def index():
        if current_user.is_authenticated:
            if current_user.user_type == 'doctor':
                return redirect(url_for('doctor.dashboard'))
            return redirect(url_for('patient.dashboard'))
        from flask import render_template
        return render_template('index.html')

    # ── Create DB tables ─────────────────────────────────────────────────
    with app.app_context():
        db.create_all()

    return app


app = create_app()

if __name__ == '__main__':
    app.run(debug=True)
