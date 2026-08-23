from flask import Flask, jsonify, render_template
from flask_jwt_extended import JWTManager
from flask_cors import CORS
from config import Config
from database import db
import os

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Make sure uploads folder exists
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    CORS(app)
    app.config['JWT_SECRET_KEY'] = Config.JWT_SECRET_KEY
    jwt = JWTManager(app)

    # Register Blueprints
    from routes.auth import auth_bp
    from routes.jobs import jobs_bp
    from routes.resumes import resumes_bp
    from routes.candidates import candidates_bp
    from routes.applications import applications_bp
    from routes.analytics import analytics_bp
    
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(jobs_bp, url_prefix='/api/jobs')
    app.register_blueprint(resumes_bp, url_prefix='/api/resumes')
    app.register_blueprint(candidates_bp, url_prefix='/api/candidates')
    app.register_blueprint(applications_bp, url_prefix='/api/applications')
    app.register_blueprint(analytics_bp, url_prefix='/api/analytics')

    @app.route('/')
    def index():
        return render_template('index.html')
        
    @app.route('/login')
    def login_page():
        return render_template('login.html')
        
    @app.route('/register')
    def register_page():
        return render_template('register.html')
        
    @app.route('/dashboard')
    def dashboard_page():
        return render_template('dashboard.html')
        
    @app.route('/jobs')
    def jobs_page():
        return render_template('jobs.html')
        
    @app.route('/candidates')
    def candidates_page():
        return render_template('candidates.html')
        
    @app.route('/pipeline')
    def pipeline_page():
        return render_template('pipeline.html')

    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"success": False, "message": "Resource not found"}), 404

    @app.errorhandler(500)
    def server_error(e):
        return jsonify({"success": False, "message": "Internal server error"}), 500

    return app

if __name__ == '__main__':
    app = create_app()
    app.run(host='0.0.0.0', port=Config.PORT, debug=Config.DEBUG)
