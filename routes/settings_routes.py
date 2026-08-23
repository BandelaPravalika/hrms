"""
System Settings API Routes
===========================
Implements GET/PUT for 9 settings categories + company logo upload.
All endpoints are scoped per-company using the authenticated user's company_id.
"""

import os
import uuid
import json
from flask import Blueprint, request, jsonify, g, current_app, send_from_directory
from werkzeug.utils import secure_filename
from models import db
from models.settings_config import SettingsConfig
from models.company import Company
from utils.decorators import token_required, role_required
from utils.role_utils import normalize_role

settings_bp = Blueprint('settings', __name__)

ALLOWED_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'svg', 'webp'}


# ====================================================================== #
#  Helpers                                                                #
# ====================================================================== #

def _get_company_id():
    """
    Return the company_id for the current user.
    SUPER_ADMIN without a company_id gets None (global/system-level settings).
    """
    return g.user.company_id


def _get_settings(category: str) -> dict:
    """Fetch settings for a category, returning defaults if none saved."""
    company_id = _get_company_id()
    row = SettingsConfig.query.filter_by(
        company_id=company_id, category=category
    ).first()
    if row:
        # Merge saved settings with defaults so new keys are included
        defaults = SettingsConfig.get_defaults(category)
        saved = row.get_settings()
        defaults.update(saved)
        return defaults
    return SettingsConfig.get_defaults(category)


def _save_settings(category: str, data: dict) -> tuple:
    """
    Validate and upsert settings for a category.
    Returns (response_dict, status_code).
    """
    # Validate enum fields
    errors = SettingsConfig.validate_settings(category, data)
    if errors:
        return {'message': 'Validation failed', 'errors': errors}, 400

    company_id = _get_company_id()
    row = SettingsConfig.query.filter_by(
        company_id=company_id, category=category
    ).first()

    if not row:
        row = SettingsConfig(
            company_id=company_id,
            category=category,
            updated_by=g.user.id,
        )
        db.session.add(row)

    # Merge with existing settings so partial updates work
    existing = row.get_settings()
    existing.update(data)
    row.set_settings(existing)
    row.updated_by = g.user.id

    db.session.commit()
    return {'message': f'{category.capitalize()} settings updated successfully', **existing}, 200


def _allowed_image(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_IMAGE_EXTENSIONS


# ====================================================================== #
#  1. Company Settings                                                    #
# ====================================================================== #

@settings_bp.route('/company', methods=['GET'])
@token_required
@role_required(['ADMIN', 'HR', 'SUPER_ADMIN'])
def get_company_settings():
    """
    Returns company settings.
    Pulls base data from the companies table and merges any overrides
    stored in settings_config.
    """
    company_id = _get_company_id()
    company = Company.query.get(company_id) if company_id else None

    # Start with defaults
    settings = SettingsConfig.get_defaults('company')

    # Overlay data from the companies table
    if company:
        settings['company_name'] = company.company_name or ''
        settings['email'] = company.email or ''
        settings['phone'] = company.phone or ''
        settings['address'] = company.address or ''
        settings['timezone'] = company.timezone or 'Asia/Kolkata (IST)'

    # Overlay any saved settings_config overrides (logo_url, working_days, etc.)
    row = SettingsConfig.query.filter_by(
        company_id=company_id, category='company'
    ).first()
    if row:
        saved = row.get_settings()
        settings.update(saved)

    return jsonify(settings), 200


@settings_bp.route('/company', methods=['PUT'])
@token_required
@role_required(['ADMIN', 'SUPER_ADMIN'])
def update_company_settings():
    """
    Saves company settings.
    Updates the companies table for core fields and settings_config for extras.
    """
    data = request.get_json(silent=True)
    if not data:
        return jsonify({'message': 'Request body is required'}), 400

    company_id = _get_company_id()
    company = Company.query.get(company_id) if company_id else None

    # Update companies table fields if company exists
    if company:
        if 'company_name' in data:
            company.company_name = data['company_name']
        if 'email' in data:
            company.email = data['email']
        if 'phone' in data:
            company.phone = data['phone']
        if 'address' in data:
            company.address = data['address']
        if 'timezone' in data:
            company.timezone = data['timezone']

    # Save extra fields (working_days, logo_url, etc.) in settings_config
    extra_fields = {k: v for k, v in data.items()}
    row = SettingsConfig.query.filter_by(
        company_id=company_id, category='company'
    ).first()
    if not row:
        row = SettingsConfig(
            company_id=company_id,
            category='company',
            updated_by=g.user.id,
        )
        db.session.add(row)

    existing = row.get_settings()
    existing.update(extra_fields)
    row.set_settings(existing)
    row.updated_by = g.user.id

    db.session.commit()
    return jsonify({'message': 'Company settings updated successfully'}), 200


@settings_bp.route('/company/logo', methods=['POST'])
@token_required
@role_required(['ADMIN', 'SUPER_ADMIN'])
def upload_company_logo():
    """Upload a company logo image."""
    if 'logo' not in request.files:
        return jsonify({'message': 'No logo file provided'}), 400

    file = request.files['logo']
    if file.filename == '':
        return jsonify({'message': 'No selected file'}), 400

    if not _allowed_image(file.filename):
        return jsonify({
            'message': f'Invalid file type. Allowed: {", ".join(ALLOWED_IMAGE_EXTENSIONS)}'
        }), 400

    filename = secure_filename(file.filename)
    file_ext = filename.rsplit('.', 1)[1].lower()
    company_id = _get_company_id()
    new_filename = f"company_{company_id}_{uuid.uuid4().hex[:8]}.{file_ext}"

    upload_folder = os.path.join(current_app.config['UPLOAD_FOLDER'], 'company_logos')
    os.makedirs(upload_folder, exist_ok=True)

    file_path = os.path.join(upload_folder, new_filename)
    file.save(file_path)

    logo_url = f"/api/settings/company/logo/{new_filename}"

    # Save logo_url in settings_config
    row = SettingsConfig.query.filter_by(
        company_id=company_id, category='company'
    ).first()
    if not row:
        row = SettingsConfig(
            company_id=company_id,
            category='company',
            updated_by=g.user.id,
        )
        db.session.add(row)

    existing = row.get_settings()
    existing['logo_url'] = logo_url
    row.set_settings(existing)
    row.updated_by = g.user.id
    db.session.commit()

    return jsonify({'logo_url': logo_url}), 200


@settings_bp.route('/company/logo/<filename>', methods=['GET'])
def serve_company_logo(filename):
    """Serve uploaded company logo files."""
    upload_folder = os.path.join(current_app.config['UPLOAD_FOLDER'], 'company_logos')
    return send_from_directory(upload_folder, filename)


# ====================================================================== #
#  2. User Roles & Permissions Settings                                   #
# ====================================================================== #

@settings_bp.route('/roles', methods=['GET'])
@token_required
@role_required(['ADMIN', 'SUPER_ADMIN'])
def get_role_settings():
    return jsonify(_get_settings('roles')), 200


@settings_bp.route('/roles', methods=['PUT'])
@token_required
@role_required(['ADMIN', 'SUPER_ADMIN'])
def update_role_settings():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({'message': 'Request body is required'}), 400
    result, status = _save_settings('roles', data)
    return jsonify(result), status


# ====================================================================== #
#  3. Attendance Settings                                                 #
# ====================================================================== #

@settings_bp.route('/attendance', methods=['GET'])
@token_required
@role_required(['ADMIN', 'HR', 'SUPER_ADMIN'])
def get_attendance_settings():
    return jsonify(_get_settings('attendance')), 200


@settings_bp.route('/attendance', methods=['PUT'])
@token_required
@role_required(['ADMIN', 'HR', 'SUPER_ADMIN'])
def update_attendance_settings():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({'message': 'Request body is required'}), 400
    result, status = _save_settings('attendance', data)
    return jsonify(result), status


# ====================================================================== #
#  4. Leave Settings                                                      #
# ====================================================================== #

@settings_bp.route('/leave', methods=['GET'])
@token_required
@role_required(['ADMIN', 'HR', 'SUPER_ADMIN'])
def get_leave_settings():
    return jsonify(_get_settings('leave')), 200


@settings_bp.route('/leave', methods=['PUT'])
@token_required
@role_required(['ADMIN', 'HR', 'SUPER_ADMIN'])
def update_leave_settings():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({'message': 'Request body is required'}), 400
    result, status = _save_settings('leave', data)
    return jsonify(result), status


# ====================================================================== #
#  5. Payroll Settings                                                    #
# ====================================================================== #

@settings_bp.route('/payroll', methods=['GET'])
@token_required
@role_required(['ADMIN', 'SUPER_ADMIN'])
def get_payroll_settings():
    return jsonify(_get_settings('payroll')), 200


@settings_bp.route('/payroll', methods=['PUT'])
@token_required
@role_required(['ADMIN', 'SUPER_ADMIN'])
def update_payroll_settings():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({'message': 'Request body is required'}), 400
    result, status = _save_settings('payroll', data)
    return jsonify(result), status


# ====================================================================== #
#  6. Notification Settings                                               #
# ====================================================================== #

@settings_bp.route('/notifications', methods=['GET'])
@token_required
def get_notification_settings():
    return jsonify(_get_settings('notifications')), 200


@settings_bp.route('/notifications', methods=['PUT'])
@token_required
def update_notification_settings():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({'message': 'Request body is required'}), 400
    result, status = _save_settings('notifications', data)
    return jsonify(result), status


# ====================================================================== #
#  7. Security Settings                                                   #
# ====================================================================== #

@settings_bp.route('/security', methods=['GET'])
@token_required
@role_required(['ADMIN', 'SUPER_ADMIN'])
def get_security_settings():
    return jsonify(_get_settings('security')), 200


@settings_bp.route('/security', methods=['PUT'])
@token_required
@role_required(['ADMIN', 'SUPER_ADMIN'])
def update_security_settings():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({'message': 'Request body is required'}), 400
    result, status = _save_settings('security', data)
    return jsonify(result), status


# ====================================================================== #
#  8. Document Template Settings                                          #
# ====================================================================== #

@settings_bp.route('/documents', methods=['GET'])
@token_required
@role_required(['ADMIN', 'HR', 'SUPER_ADMIN'])
def get_document_settings():
    return jsonify(_get_settings('documents')), 200


@settings_bp.route('/documents', methods=['PUT'])
@token_required
@role_required(['ADMIN', 'HR', 'SUPER_ADMIN'])
def update_document_settings():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({'message': 'Request body is required'}), 400
    result, status = _save_settings('documents', data)
    return jsonify(result), status


# ====================================================================== #
#  9. Integration Settings                                                #
# ====================================================================== #

@settings_bp.route('/integrations', methods=['GET'])
@token_required
@role_required(['ADMIN', 'SUPER_ADMIN'])
def get_integration_settings():
    return jsonify(_get_settings('integrations')), 200


@settings_bp.route('/integrations', methods=['PUT'])
@token_required
@role_required(['ADMIN', 'SUPER_ADMIN'])
def update_integration_settings():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({'message': 'Request body is required'}), 400
    result, status = _save_settings('integrations', data)
    return jsonify(result), status
