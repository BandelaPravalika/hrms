import json
from datetime import datetime
from models import db


class SettingsConfig(db.Model):
    """
    Stores system-level settings per company, grouped by category.
    Each row holds one category's full JSON settings blob.
    Categories: company, roles, attendance, leave, payroll,
                notifications, security, documents, integrations.
    """
    __tablename__ = 'settings_config'

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(
        db.Integer, db.ForeignKey('companies.id'), nullable=True
    )
    category = db.Column(db.String(50), nullable=False)
    settings_json = db.Column(db.Text, nullable=False, default='{}')
    updated_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    __table_args__ = (
        db.UniqueConstraint('company_id', 'category', name='uq_company_category'),
    )

    # ------------------------------------------------------------------ #
    #  Default settings per category (returned when no DB row exists yet) #
    # ------------------------------------------------------------------ #
    DEFAULTS = {
        'company': {
            'company_name': '',
            'logo_url': '',
            'email': '',
            'phone': '',
            'address': '',
            'timezone': 'Asia/Kolkata (IST)',
            'working_days': '5 Days (Mon-Fri)',
        },
        'roles': {
            'admin_access': True,
            'hr_access': True,
            'manager_permission_level': 'Moderate',
        },
        'attendance': {
            'office_start_time': '09:00',
            'office_end_time': '18:00',
            'grace_time_minutes': 15,
            'late_mark_deduction': True,
            'half_day_after_minutes': 120,
        },
        'leave': {
            'annual_casual_leaves': 12,
            'annual_sick_leaves': 12,
            'carry_forward_max_days': 5,
            'require_manager_approval': True,
            'require_hr_approval': False,
        },
        'payroll': {
            'payroll_generation_day': 28,
            'salary_credit_day': 1,
            'enable_provident_fund': True,
            'enable_professional_tax': True,
        },
        'notifications': {
            'leave_request_alerts': True,
            'attendance_anomaly_alerts': True,
            'payroll_processing_alerts': True,
        },
        'security': {
            'require_2fa': False,
            'password_expiry_days': 90,
            'session_timeout_minutes': 30,
        },
        'documents': {
            'offer_letter_template': 'Standard',
            'payslip_template': 'Detailed',
        },
        'integrations': {
            'biometric_integration_sync': True,
            'email_smtp_server': 'smtp.office365.com',
        },
    }

    # ------------------------------------------------------------------ #
    #  Validation rules for enum-like fields                              #
    # ------------------------------------------------------------------ #
    VALIDATIONS = {
        'roles': {
            'manager_permission_level': ['Strict', 'Moderate', 'Lenient'],
        },
        'documents': {
            'offer_letter_template': ['Standard', 'Executive', 'Contractor'],
            'payslip_template': ['Minimal', 'Detailed', 'Modern'],
        },
    }

    # -- helpers -------------------------------------------------------- #

    def get_settings(self) -> dict:
        """Parse settings_json and return as dict."""
        try:
            return json.loads(self.settings_json) if self.settings_json else {}
        except (json.JSONDecodeError, TypeError):
            return {}

    def set_settings(self, data: dict):
        """Serialize dict to JSON and store."""
        self.settings_json = json.dumps(data, ensure_ascii=False)

    @classmethod
    def get_defaults(cls, category: str) -> dict:
        """Return a copy of default settings for a given category."""
        return dict(cls.DEFAULTS.get(category, {}))

    @classmethod
    def validate_settings(cls, category: str, data: dict) -> list:
        """
        Validate enum-constrained fields.
        Returns a list of error messages (empty list = valid).
        """
        errors = []
        rules = cls.VALIDATIONS.get(category, {})
        for field, allowed in rules.items():
            if field in data and data[field] not in allowed:
                errors.append(
                    f"Invalid value for '{field}': '{data[field]}'. "
                    f"Allowed: {', '.join(allowed)}"
                )
        return errors
