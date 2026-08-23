"""
User Preferences API Routes
=============================
Per-user UI preferences (theme skin, sidebar type, feature toggles).
"""

from flask import Blueprint, request, jsonify, g
from models import db
from models.user_preferences import UserPreference
from utils.decorators import token_required

preferences_bp = Blueprint('preferences', __name__)


@preferences_bp.route('/preferences', methods=['GET'])
@token_required
def get_preferences():
    """Load user UI preferences."""
    pref = UserPreference.query.filter_by(user_id=g.user.id).first()
    if pref:
        return jsonify(pref.to_dict()), 200

    # Return defaults if no preferences saved yet
    return jsonify({
        'skin': 'blue',
        'sidebar_type': 'dark',
        'features': dict(UserPreference.DEFAULT_FEATURES),
    }), 200


@preferences_bp.route('/preferences', methods=['PUT'])
@token_required
def update_preferences():
    """Save user UI preferences."""
    data = request.get_json(silent=True)
    if not data:
        return jsonify({'message': 'Request body is required'}), 400

    # Validate
    errors = UserPreference.validate(data)
    if errors:
        return jsonify({'message': 'Validation failed', 'errors': errors}), 400

    pref = UserPreference.query.filter_by(user_id=g.user.id).first()
    if not pref:
        pref = UserPreference(user_id=g.user.id)
        db.session.add(pref)

    if 'skin' in data:
        pref.skin = data['skin']
    if 'sidebar_type' in data:
        pref.sidebar_type = data['sidebar_type']
    if 'features' in data:
        pref.set_features(data['features'])

    db.session.commit()
    return jsonify({'message': 'Preferences updated successfully', **pref.to_dict()}), 200
