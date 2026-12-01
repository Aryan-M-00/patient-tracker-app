"""
blueprints/ai_features/routes.py
---------------------------------
Feature 4: AI Medical Record Summarization (Gemini)
Feature 5: AI Prescription Explanation (Gemini)
Both features cache results in the database to avoid repeated API calls.
Gracefully handles missing API key or API failures.
"""
from datetime import datetime, timedelta
from flask import current_app, jsonify, abort
from flask_login import login_required, current_user

from blueprints.ai_features import ai_bp
from extensions import db
from models import Patient, Record, Medication


def _get_gemini_model():
    """Return a Gemini GenerativeModel instance, or None if not configured."""
    api_key = current_app.config.get('GEMINI_API_KEY', '')
    if not api_key:
        return None
    try:
        import google.generativeai as genai
        genai.configure(api_key=api_key)
        return genai.GenerativeModel(current_app.config.get('GEMINI_MODEL', 'gemini-1.5-flash'))
    except Exception:
        return None


# ── Feature 4: Medical Record Summarization ──────────────────────────────────

@ai_bp.route('/summarize/<int:patient_id>', methods=['POST'])
@login_required
def summarize(patient_id):
    """
    Generate or return cached AI summary for a patient's full medical history.
    Only the patient's assigned doctor (or the patient themselves) can trigger this.
    Summary cached for 24 hours.
    """
    patient = Patient.query.get_or_404(patient_id)

    # Authorization
    if current_user.user_type == 'doctor':
        if patient.doctor_id != current_user.id:
            abort(403)
    else:
        if patient.user_id != current_user.id:
            abort(403)

    # Check cache (24-hour TTL)
    if (patient.ai_summary and patient.ai_summary_date and
            datetime.utcnow() - patient.ai_summary_date < timedelta(hours=24)):
        return jsonify({'summary': patient.ai_summary, 'cached': True})

    model = _get_gemini_model()
    if not model:
        return jsonify({
            'error': True,
            'message': 'AI features are not configured. Please add GEMINI_API_KEY to your .env file.'
        }), 503

    # Build medical history context
    records = Record.query.filter_by(patient_id=patient.id).order_by(Record.date).all()
    medications = Medication.query.filter_by(patient_id=patient.id).all()

    records_text = '\n'.join([
        f"Date: {r.date.strftime('%Y-%m-%d')}\n"
        f"  Symptoms: {r.symptoms or 'N/A'}\n"
        f"  Diagnosis: {r.diagnosis or 'N/A'}\n"
        f"  BP: {r.blood_pressure or 'N/A'} | Sugar: {r.sugar_level or 'N/A'}\n"
        f"  Notes: {r.notes or 'N/A'}"
        for r in records
    ]) or 'No records available.'

    meds_text = '\n'.join([
        f"- {m.name} {m.dosage} ({m.frequency}) from {m.start_date.strftime('%Y-%m-%d')} "
        f"to {m.end_date.strftime('%Y-%m-%d') if m.end_date else 'ongoing'}"
        for m in medications
    ]) or 'No medications prescribed.'

    prompt = f"""You are a clinical medical assistant helping a doctor review a patient's records.
Patient: {patient.name}, Age: {patient.age or 'Unknown'}, Gender: {patient.gender or 'Unknown'}

MEDICAL RECORDS:
{records_text}

CURRENT MEDICATIONS:
{meds_text}

Please provide a structured clinical summary with EXACTLY these sections, using HTML formatting:
<h6>📋 Brief Summary</h6>
<p>2-3 sentence overview of the patient's health status.</p>

<h6>🩺 Current Diagnosis</h6>
<p>The active/primary diagnosis.</p>

<h6>💊 Treatment History</h6>
<p>Key treatments and medications prescribed.</p>

<h6>⚠️ Important Observations</h6>
<p>Any concerning trends or abnormal findings.</p>

<h6>📅 Suggested Follow-up</h6>
<p>Recommended next steps for the doctor.</p>

Keep the language clinical but clear. Do not diagnose beyond what is in the records."""

    try:
        response = model.generate_content(prompt)
        summary_text = response.text

        # Cache the result
        patient.ai_summary      = summary_text
        patient.ai_summary_date = datetime.utcnow()
        db.session.commit()

        return jsonify({'summary': summary_text, 'cached': False})

    except Exception as e:
        return jsonify({
            'error': True,
            'message': f'AI service temporarily unavailable: {str(e)}'
        }), 503


# ── Feature 5: Prescription Explanation ──────────────────────────────────────

@ai_bp.route('/explain-medication/<int:medication_id>', methods=['POST'])
@login_required
def explain_medication(medication_id):
    """
    Generate patient-friendly explanation for a medication.
    Cached indefinitely (medication details don't change).
    Both the patient and their doctor can trigger this.
    """
    medication = Medication.query.get_or_404(medication_id)
    patient    = Patient.query.get_or_404(medication.patient_id)

    # Authorization
    if current_user.user_type == 'doctor':
        if patient.doctor_id != current_user.id:
            abort(403)
    else:
        if patient.user_id != current_user.id:
            abort(403)

    # Return cached explanation
    if medication.ai_explanation:
        return jsonify({'explanation': medication.ai_explanation, 'cached': True})

    model = _get_gemini_model()
    if not model:
        return jsonify({
            'error': True,
            'message': 'AI features require GEMINI_API_KEY in .env'
        }), 503

    prompt = f"""You are a friendly pharmacist explaining a prescription to a patient in simple, reassuring language.

Medication: {medication.name}
Dosage: {medication.dosage}
Frequency: {medication.frequency}
Duration: {medication.start_date.strftime('%Y-%m-%d')} to {medication.end_date.strftime('%Y-%m-%d') if medication.end_date else 'as directed'}
Symptoms Targeted: {medication.symptoms_targeted or 'Not specified'}
Precautions: {medication.precautions or 'None listed'}

Write a patient-friendly explanation using this HTML structure:
<p><strong>What this medicine does:</strong> [simple explanation of purpose]</p>
<p><strong>How to take it:</strong> [clear instructions on timing, with/without food, etc.]</p>
<p><strong>Important to know:</strong> [key precautions in simple language]</p>
<p><strong>Remember:</strong> [one encouraging reminder, e.g. complete the course]</p>

Use simple, non-technical language. Be reassuring and clear. Maximum 120 words."""

    try:
        response = model.generate_content(prompt)
        explanation = response.text

        medication.ai_explanation      = explanation
        medication.ai_explanation_date = datetime.utcnow()
        db.session.commit()

        return jsonify({'explanation': explanation, 'cached': False})

    except Exception as e:
        return jsonify({
            'error': True,
            'message': f'AI service unavailable: {str(e)}'
        }), 503
