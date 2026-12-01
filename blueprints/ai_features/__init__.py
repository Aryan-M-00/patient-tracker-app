from flask import Blueprint
ai_bp = Blueprint('ai', __name__, url_prefix='/ai')
from blueprints.ai_features import routes  # noqa
