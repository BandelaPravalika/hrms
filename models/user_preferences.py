import json
from datetime import datetime
from models import db


class UserPreference(db.Model):
    """
    Per-user UI preferences (theme skin, sidebar type, feature toggles).
    Persisted so preferences survive across devices/browsers.
    """
    __tablename__ = 'user_preferences'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey('users.id'), nullable=False, unique=True
    )
    skin = db.Column(db.String(20), default='blue')
    sidebar_type = db.Column(db.String(10), default='dark')
    features = db.Column(db.Text, nullable=True)  # JSON string
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # Allowed values for validation
    ALLOWED_SKINS = ['blue', 'purple', 'green', 'orange', 'teal', 'red']
    ALLOWED_SIDEBAR_TYPES = ['light', 'dark']

    DEFAULT_FEATURES = {
        'reportPanel': True,
        'notifications': True,
        'autoUpdates': False,
        'offline': False,
    }

    def get_features(self) -> dict:
        """Parse features JSON and return as dict."""
        try:
            return json.loads(self.features) if self.features else dict(self.DEFAULT_FEATURES)
        except (json.JSONDecodeError, TypeError):
            return dict(self.DEFAULT_FEATURES)

    def set_features(self, data: dict):
        """Serialize features dict to JSON."""
        self.features = json.dumps(data, ensure_ascii=False)

    def to_dict(self) -> dict:
        return {
            'skin': self.skin or 'blue',
            'sidebar_type': self.sidebar_type or 'dark',
            'features': self.get_features(),
        }

    @classmethod
    def validate(cls, data: dict) -> list:
        """Validate skin and sidebar_type values. Returns error messages."""
        errors = []
        if 'skin' in data and data['skin'] not in cls.ALLOWED_SKINS:
            errors.append(
                f"Invalid skin '{data['skin']}'. "
                f"Allowed: {', '.join(cls.ALLOWED_SKINS)}"
            )
        if 'sidebar_type' in data and data['sidebar_type'] not in cls.ALLOWED_SIDEBAR_TYPES:
            errors.append(
                f"Invalid sidebar_type '{data['sidebar_type']}'. "
                f"Allowed: {', '.join(cls.ALLOWED_SIDEBAR_TYPES)}"
            )
        return errors
