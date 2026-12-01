from flask import Blueprint
files_bp = Blueprint('files', __name__, url_prefix='/files')
from blueprints.files import routes  # noqa
