"""
blueprints/pdf/routes.py
-------------------------
Feature 3: PDF Prescription & Medical Report Generator using ReportLab.
Pure Python — no binary/system dependencies required.
"""
import io
from datetime import datetime
from flask import current_app, send_file, abort, redirect, url_for, flash
from flask_login import login_required, current_user
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer,
                                 Table, TableStyle, HRFlowable)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

from blueprints.pdf import pdf_bp
from models import Patient, Record, Medication


# ── Colour palette ────────────────────────────────────────────────────────────
PRIMARY   = colors.HexColor('#0d6e6e')
SECONDARY = colors.HexColor('#3b82f6')
LIGHT_BG  = colors.HexColor('#f0f9f9')
TEXT_DARK = colors.HexColor('#1e293b')
GREY      = colors.HexColor('#64748b')


def _build_header(story, styles, clinic_name, clinic_address, clinic_phone, doc_name, patient):
    """Add clinic letterhead + patient info block."""
    # Clinic name
    story.append(Paragraph(clinic_name, styles['ClinicTitle']))
    story.append(Paragraph(f'{clinic_address}  |  {clinic_phone}', styles['ClinicSub']))
    story.append(HRFlowable(width='100%', thickness=2, color=PRIMARY, spaceAfter=8))

    # Patient + Doctor row
    data = [
        ['PATIENT INFORMATION', 'DOCTOR INFORMATION'],
        [f'Name:  {patient.name}', f'Dr. {doc_name}'],
        [f'Age:   {patient.age or "N/A"}', f'Specialization: {current_user.specialization or "General Physician"}'],
        [f'Gender: {patient.gender or "N/A"}', f'Date: {datetime.now().strftime("%d %B %Y")}'],
        [f'Blood Group: {patient.blood_group or "N/A"}', ''],
    ]
    tbl = Table(data, colWidths=[9 * cm, 9 * cm])
    tbl.setStyle(TableStyle([
        ('BACKGROUND',   (0, 0), (-1, 0), PRIMARY),
        ('TEXTCOLOR',    (0, 0), (-1, 0), colors.white),
        ('FONTNAME',     (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE',     (0, 0), (-1, 0), 10),
        ('BACKGROUND',   (0, 1), (-1, -1), LIGHT_BG),
        ('FONTNAME',     (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE',     (0, 1), (-1, -1), 9),
        ('TEXTCOLOR',    (0, 1), (-1, -1), TEXT_DARK),
        ('GRID',         (0, 0), (-1, -1), 0.3, colors.grey),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ('PADDING',      (0, 0), (-1, -1), 6),
    ]))
    story.append(tbl)
    story.append(Spacer(1, 0.4 * cm))


def _make_styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle('ClinicTitle', fontSize=18, fontName='Helvetica-Bold',
                               textColor=PRIMARY, alignment=TA_CENTER, spaceAfter=2))
    styles.add(ParagraphStyle('ClinicSub', fontSize=9, fontName='Helvetica',
                               textColor=GREY, alignment=TA_CENTER, spaceAfter=6))
    styles.add(ParagraphStyle('SectionHead', fontSize=11, fontName='Helvetica-Bold',
                               textColor=PRIMARY, spaceBefore=10, spaceAfter=4))
    styles.add(ParagraphStyle('Body9', fontSize=9, fontName='Helvetica',
                               textColor=TEXT_DARK, spaceAfter=3))
    styles.add(ParagraphStyle('Bold9', fontSize=9, fontName='Helvetica-Bold',
                               textColor=TEXT_DARK))
    styles.add(ParagraphStyle('Sig', fontSize=10, fontName='Helvetica',
                               textColor=GREY, alignment=TA_RIGHT))
    return styles


# ── Prescription PDF ──────────────────────────────────────────────────────────

@pdf_bp.route('/prescription/<int:patient_id>')
@login_required
def prescription(patient_id):
    # Authorization
    patient = Patient.query.get_or_404(patient_id)
    if current_user.user_type == 'doctor':
        if patient.doctor_id != current_user.id:
            abort(403)
    else:
        if patient.user_id != current_user.id:
            abort(403)

    medications = Medication.query.filter_by(patient_id=patient.id).all()
    latest_record = (Record.query.filter_by(patient_id=patient.id)
                     .order_by(Record.date.desc()).first())

    clinic_name    = current_app.config['CLINIC_NAME']
    clinic_address = current_app.config['CLINIC_ADDRESS']
    clinic_phone   = current_app.config['CLINIC_PHONE']

    doctor = current_user if current_user.user_type == 'doctor' else patient.doctor
    styles = _make_styles()

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4,
                            leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=2 * cm, bottomMargin=2 * cm)
    story = []

    _build_header(story, styles, clinic_name, clinic_address, clinic_phone, doctor.name, patient)

    # Diagnosis / Symptoms
    if latest_record:
        story.append(Paragraph('DIAGNOSIS & SYMPTOMS', styles['SectionHead']))
        if latest_record.diagnosis:
            story.append(Paragraph(f'<b>Diagnosis:</b> {latest_record.diagnosis}', styles['Body9']))
        if latest_record.symptoms:
            story.append(Paragraph(f'<b>Symptoms:</b> {latest_record.symptoms}', styles['Body9']))
        story.append(Spacer(1, 0.3 * cm))

    # Medications table
    story.append(Paragraph('PRESCRIBED MEDICATIONS', styles['SectionHead']))
    if medications:
        data = [['Medicine', 'Dosage', 'Frequency', 'Duration', 'Notes']]
        for m in medications:
            duration = (f'{m.start_date.strftime("%d/%m/%y")} – '
                        f'{m.end_date.strftime("%d/%m/%y") if m.end_date else "Ongoing"}')
            data.append([m.name, m.dosage, m.frequency, duration, m.notes or '-'])

        tbl = Table(data, colWidths=[4.5*cm, 2.5*cm, 3*cm, 3.5*cm, 4.5*cm])
        tbl.setStyle(TableStyle([
            ('BACKGROUND',  (0, 0), (-1, 0), PRIMARY),
            ('TEXTCOLOR',   (0, 0), (-1, 0), colors.white),
            ('FONTNAME',    (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE',    (0, 0), (-1, -1), 8),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
            ('GRID',        (0, 0), (-1, -1), 0.3, colors.grey),
            ('PADDING',     (0, 0), (-1, -1), 5),
        ]))
        story.append(tbl)
    else:
        story.append(Paragraph('No medications prescribed.', styles['Body9']))

    # Notes
    if latest_record and latest_record.notes:
        story.append(Spacer(1, 0.4 * cm))
        story.append(Paragraph('ADDITIONAL NOTES', styles['SectionHead']))
        story.append(Paragraph(latest_record.notes, styles['Body9']))

    # Signature
    story.append(Spacer(1, 1.5 * cm))
    story.append(HRFlowable(width='40%', thickness=1, color=GREY, hAlign='RIGHT'))
    story.append(Paragraph(f'Dr. {doctor.name}', styles['Sig']))
    story.append(Paragraph(f'{doctor.specialization or "Physician"}', styles['Sig']))
    story.append(Paragraph(f'Date: {datetime.now().strftime("%d %B %Y")}', styles['Sig']))

    doc.build(story)
    buf.seek(0)
    fname = f'prescription_{patient.name.replace(" ", "_")}_{datetime.now().strftime("%Y%m%d")}.pdf'
    return send_file(buf, mimetype='application/pdf',
                     as_attachment=True, download_name=fname)


# ── Full Medical Report PDF ───────────────────────────────────────────────────

@pdf_bp.route('/report/<int:patient_id>')
@login_required
def report(patient_id):
    patient = Patient.query.get_or_404(patient_id)
    if current_user.user_type == 'doctor':
        if patient.doctor_id != current_user.id:
            abort(403)
    else:
        if patient.user_id != current_user.id:
            abort(403)

    records     = Record.query.filter_by(patient_id=patient.id).order_by(Record.date.desc()).all()
    medications = Medication.query.filter_by(patient_id=patient.id).all()

    clinic_name    = current_app.config['CLINIC_NAME']
    clinic_address = current_app.config['CLINIC_ADDRESS']
    clinic_phone   = current_app.config['CLINIC_PHONE']

    doctor = current_user if current_user.user_type == 'doctor' else patient.doctor
    styles = _make_styles()

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4,
                            leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=2 * cm, bottomMargin=2 * cm)
    story = []

    _build_header(story, styles, clinic_name, clinic_address, clinic_phone, doctor.name, patient)

    # Medical Records
    story.append(Paragraph('MEDICAL HISTORY', styles['SectionHead']))
    if records:
        for r in records:
            story.append(Paragraph(
                f'<b>{r.date.strftime("%d %B %Y")}</b> — {r.diagnosis or "General Visit"}',
                styles['Bold9']))
            if r.symptoms:
                story.append(Paragraph(f'Symptoms: {r.symptoms}', styles['Body9']))
            row_data = [
                [f'BP: {r.blood_pressure or "N/A"}',
                 f'Sugar: {r.sugar_level or "N/A"}',
                 f'Blood Type: {r.blood_type or "N/A"}']
            ]
            vitals_tbl = Table(row_data, colWidths=[5.5*cm, 5.5*cm, 5.5*cm])
            vitals_tbl.setStyle(TableStyle([
                ('FONTSIZE', (0, 0), (-1, -1), 8),
                ('BACKGROUND', (0, 0), (-1, -1), LIGHT_BG),
                ('GRID', (0, 0), (-1, -1), 0.3, colors.grey),
                ('PADDING', (0, 0), (-1, -1), 4),
            ]))
            story.append(vitals_tbl)
            if r.notes:
                story.append(Paragraph(f'Notes: {r.notes}', styles['Body9']))
            story.append(Spacer(1, 0.25 * cm))
    else:
        story.append(Paragraph('No medical records.', styles['Body9']))

    # Medications
    story.append(Paragraph('MEDICATIONS', styles['SectionHead']))
    if medications:
        data = [['Medicine', 'Dosage', 'Frequency', 'From', 'To']]
        for m in medications:
            data.append([
                m.name, m.dosage, m.frequency,
                m.start_date.strftime('%d/%m/%y'),
                m.end_date.strftime('%d/%m/%y') if m.end_date else 'Ongoing'
            ])
        tbl = Table(data, colWidths=[5*cm, 3*cm, 3*cm, 2.5*cm, 2.5*cm])
        tbl.setStyle(TableStyle([
            ('BACKGROUND',  (0, 0), (-1, 0), PRIMARY),
            ('TEXTCOLOR',   (0, 0), (-1, 0), colors.white),
            ('FONTNAME',    (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE',    (0, 0), (-1, -1), 8),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
            ('GRID',        (0, 0), (-1, -1), 0.3, colors.grey),
            ('PADDING',     (0, 0), (-1, -1), 5),
        ]))
        story.append(tbl)

    # Signature block
    story.append(Spacer(1, 1.5 * cm))
    story.append(HRFlowable(width='40%', thickness=1, color=GREY, hAlign='RIGHT'))
    story.append(Paragraph(f'Dr. {doctor.name}', styles['Sig']))
    story.append(Paragraph(f'{doctor.specialization or "Physician"}', styles['Sig']))
    story.append(Paragraph(f'Report generated: {datetime.now().strftime("%d %B %Y %H:%M")}', styles['Sig']))

    doc.build(story)
    buf.seek(0)
    fname = f'medical_report_{patient.name.replace(" ", "_")}_{datetime.now().strftime("%Y%m%d")}.pdf'
    return send_file(buf, mimetype='application/pdf',
                     as_attachment=True, download_name=fname)
