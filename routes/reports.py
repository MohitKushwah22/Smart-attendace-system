"""
Report routes — attendance reports and file exports.
"""
import datetime
from flask import Blueprint, render_template, request, send_file
from flask_login import login_required
from services.attendance_service import get_attendance_records
from services.export_service import export_csv, export_excel, export_pdf

reports_bp = Blueprint('reports', __name__)


@reports_bp.route('/reports')
@login_required
def view():
    """Attendance report with date filtering."""
    date_filter = request.args.get('date', datetime.date.today().strftime('%Y-%m-%d'))
    records = get_attendance_records(date_filter=date_filter)
    return render_template('reports/view.html', records=records, current_date=date_filter)


@reports_bp.route('/reports/export/csv')
@login_required
def do_export_csv():
    """Export attendance as CSV download."""
    date_filter = request.args.get('date', None)
    path = export_csv(date_filter=date_filter)
    return send_file(path, as_attachment=True)


@reports_bp.route('/reports/export/excel')
@login_required
def do_export_excel():
    """Export attendance as Excel download."""
    date_filter = request.args.get('date', None)
    path = export_excel(date_filter=date_filter)
    return send_file(path, as_attachment=True)


@reports_bp.route('/reports/export/pdf')
@login_required
def do_export_pdf():
    """Export attendance as PDF download."""
    date_filter = request.args.get('date', None)
    path = export_pdf(date_filter=date_filter)
    return send_file(path, as_attachment=True)
