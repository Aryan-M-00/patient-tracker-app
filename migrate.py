"""
migrate.py
----------
Database schema migration helper for SQLite.
Safely adds new columns to existing tables and creates new tables without
losing any existing data.
"""
import os
import sqlite3
from app import create_app
from extensions import db

def migrate_database():
    app = create_app()
    with app.app_context():
        # Get path to database file
        db_uri = app.config['SQLALCHEMY_DATABASE_URI']
        if not db_uri.startswith('sqlite:///'):
            print("Migration script is tailored for SQLite. Skipping automatic alter table script.")
            return

        db_path = db_uri.replace('sqlite:///', '')
        if not os.path.isabs(db_path):
            # Resolve relative to instance folder or app folder
            db_path = os.path.join(app.instance_path, db_path)

        print(f"Connecting to SQLite database at: {db_path}")
        if not os.path.exists(db_path):
            print("Database file does not exist yet. Running db.create_all().")
            db.create_all()
            print("Database initialized successfully.")
            return

        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()

        # Helper to check if a column exists
        def column_exists(table_name, col_name):
            cursor.execute(f"PRAGMA table_info({table_name})")
            columns = [row[1] for row in cursor.fetchall()]
            return col_name in columns

        # ── Migrate User table ─────────────────────────────────────────────
        user_migrations = [
            ('phone', 'TEXT'),
            ('specialization', 'TEXT'),
            ('profile_picture', 'TEXT')
        ]
        for col, col_type in user_migrations:
            if not column_exists('user', col):
                print(f"Adding column '{col}' to table 'user'...")
                cursor.execute(f"ALTER TABLE user ADD COLUMN {col} {col_type}")
                conn.commit()

        # ── Migrate Patient table ──────────────────────────────────────────
        patient_migrations = [
            ('date_of_birth', 'DATE'),
            ('gender', 'TEXT'),
            ('phone', 'TEXT'),
            ('address', 'TEXT'),
            ('blood_group', 'TEXT'),
            ('emergency_contact', 'TEXT'),
            ('ai_summary', 'TEXT'),
            ('ai_summary_date', 'DATETIME')
        ]
        for col, col_type in patient_migrations:
            if not column_exists('patient', col):
                print(f"Adding column '{col}' to table 'patient'...")
                cursor.execute(f"ALTER TABLE patient ADD COLUMN {col} {col_type}")
                conn.commit()

        # ── Migrate Medication table ───────────────────────────────────────
        medication_migrations = [
            ('ai_explanation', 'TEXT'),
            ('ai_explanation_date', 'DATETIME')
        ]
        for col, col_type in medication_migrations:
            if not column_exists('medication', col):
                print(f"Adding column '{col}' to table 'medication'...")
                cursor.execute(f"ALTER TABLE medication ADD COLUMN {col} {col_type}")
                conn.commit()

        conn.close()

        # ── Create any new tables (appointment, patient_file) ──────────────
        print("Running db.create_all() to ensure all new tables are created...")
        db.create_all()
        print("Migration complete!")

if __name__ == '__main__':
    migrate_database()
