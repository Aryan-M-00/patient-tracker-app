"""
config.py
---------
Configuration classes for different environments.
"""
import os
import secrets
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

class Config:
    SECRET_KEY = os.getenv('SECRET_KEY', secrets.token_hex(16))
    SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(BASE_DIR, 'instance', 'patient_tracker.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # File uploads
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
    MAX_CONTENT_LENGTH = int(os.getenv('MAX_UPLOAD_SIZE_MB', 16)) * 1024 * 1024
    ALLOWED_EXTENSIONS = {'pdf', 'jpg', 'jpeg', 'png'}

    # AI / Gemini
    GEMINI_API_KEY = os.getenv('GEMINI_API_KEY', '')
    GEMINI_MODEL = os.getenv('GEMINI_MODEL', 'gemini-1.5-flash')

    # Clinic info for PDFs
    CLINIC_NAME = os.getenv('CLINIC_NAME', 'MediCare Health Clinic')
    CLINIC_ADDRESS = os.getenv('CLINIC_ADDRESS', '123 Health Avenue, Medical District')
    CLINIC_PHONE = os.getenv('CLINIC_PHONE', '+1 (555) 000-0000')
    CLINIC_EMAIL = os.getenv('CLINIC_EMAIL', 'contact@medicare-clinic.com')
