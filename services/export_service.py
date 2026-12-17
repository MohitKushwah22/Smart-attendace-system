"""
Export service — generates attendance reports in CSV, Excel, and PDF formats.
"""
import os
import logging
import datetime
import pandas as pd
from fpdf import FPDF
from services.attendance_service import get_attendance_records

logger = logging.getLogger(__name__)


def _get_dataframe(lecture_id=None, date_filter=None, teacher_id=None):
    """Get attendance records as a pandas DataFrame."""
    records = get_attendance_records(
        date_filter=date_filter,
        lecture_id=lecture_id,
        teacher_id=teacher_id,
    )
    return pd.DataFrame(records)


def export_csv(lecture_id=None, date_filter=None, teacher_id=None):
    """Export attendance as CSV. Returns file path."""
    df = _get_dataframe(lecture_id, date_filter, teacher_id)
    path = "attendance_export.csv"
    df.to_csv(path, index=False)
    logger.info(f'CSV exported: {path}')
    return path


def export_excel(lecture_id=None, date_filter=None, teacher_id=None):
    """Export attendance as Excel. Returns file path."""
    df = _get_dataframe(lecture_id, date_filter, teacher_id)
    path = "attendance_export.xlsx"
    df.to_excel(path, index=False, engine='openpyxl')
    logger.info(f'Excel exported: {path}')
    return path


def export_pdf(lecture_id=None, date_filter=None, teacher_id=None):
    """Export attendance as branded PDF. Returns file path."""
    df = _get_dataframe(lecture_id, date_filter, teacher_id)
    path = "attendance_export.pdf"

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", size=12)

    # Header
    pdf.cell(200, 10, txt="Smart Attendance Report", ln=True, align="C")
    if date_filter:
        pdf.cell(200, 10, txt=f"Date: {date_filter}", ln=True, align="C")
    pdf.ln(10)

    # Column headers
    pdf.set_font("Arial", 'B', 10)
    cols = ['Name', 'Roll Number', 'Date', 'Time', 'Status', 'Conf']
    col_widths = [45, 35, 25, 45, 20, 15]

    for i, col in enumerate(cols):
        pdf.cell(col_widths[i], 10, str(col), border=1)
    pdf.ln()

    # Data rows
    pdf.set_font("Arial", '', 10)
    for _, row in df.iterrows():
        pdf.cell(col_widths[0], 10, str(row.get('name', ''))[:20], border=1)
        pdf.cell(col_widths[1], 10, str(row.get('roll_number', '')), border=1)
        pdf.cell(col_widths[2], 10, str(row.get('date', '')), border=1)
        pdf.cell(col_widths[3], 10, str(row.get('time', ''))[:19], border=1)
        pdf.cell(col_widths[4], 10, str(row.get('status', '')), border=1)

        conf = row.get('confidence')
        conf_str = f"{conf:.1f}%" if pd.notnull(conf) else "N/A"
        pdf.cell(col_widths[5], 10, conf_str, border=1)
        pdf.ln()

    pdf.output(path)
    logger.info(f'PDF exported: {path}')
    return path
