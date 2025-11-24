"""
Single-file Flask app (hr_allocation_flask_app.py)
Run:
  1. python -m venv venv
  2. venv\Scripts\activate (Windows) or source venv/bin/activate (mac/linux)
  3. pip install Flask SQLAlchemy
  4. python hr_allocation_flask_app.py

Then open http://127.0.0.1:5000/

Complete HR Allocation System with:
- Multi-page navigation (Dashboard, Projects, Resources, Reports, Allocations)
- Enhanced Features: Skills Matching, Predictive Scheduling, Workload Balancing, Performance Optimization
- Fully responsive design for all devices
- Complete CRUD operations for all entities
- Modal forms for creating/editing resources, projects, allocations
- Team member task view with progress tracking
- Export functionality for reports
"""

from flask import Flask, request, jsonify, session, redirect, url_for, render_template_string, send_file
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
import os
import json
import csv
import io
from sqlalchemy import func, inspect

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key')

# Database configuration for production
database_url = os.environ.get('DATABASE_URL', 'sqlite:///hr_alloc.db')
if database_url and database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)
app.config['SQLALCHEMY_DATABASE_URI'] = database_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# --- Enhanced Models ---
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    position = db.Column(db.String(120), default='Developer')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_admin = db.Column(db.Boolean, default=False)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'email': self.email,
            'position': self.position,
            'createdAt': self.created_at.isoformat(),
            'isAdmin': self.is_admin
        }

class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    manager = db.Column(db.String(120), nullable=True)
    start_date = db.Column(db.Date, nullable=True)
    end_date = db.Column(db.Date, nullable=True)
    status = db.Column(db.String(50), default='active')
    updated_at = db.Column(db.DateTime, default=datetime.utcnow)
    required_skills = db.Column(db.Text, default='[]')  # JSON string of required skills
    priority = db.Column(db.Integer, default=1)  # 1-5 scale
    complexity = db.Column(db.Integer, default=3)  # 1-5 scale
    description = db.Column(db.Text, nullable=True)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'manager': self.manager,
            'startDate': self.start_date.isoformat() if self.start_date else None,
            'endDate': self.end_date.isoformat() if self.end_date else None,
            'status': self.status,
            'updatedAt': self.updated_at.isoformat(),
            'requiredSkills': json.loads(self.required_skills) if self.required_skills else [],
            'priority': self.priority,
            'complexity': self.complexity,
            'description': self.description
        }

class Resource(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    position = db.Column(db.String(120), nullable=False)
    availability = db.Column(db.Integer, default=100)  # percentage
    current_project = db.Column(db.String(200), nullable=True)
    skills = db.Column(db.Text, default='[]')  # JSON string of skills
    performance_score = db.Column(db.Integer, default=80)  # 0-100 scale
    hourly_rate = db.Column(db.Float, default=50.0)
    max_hours_per_week = db.Column(db.Integer, default=40)
    email = db.Column(db.String(120), nullable=True)
    phone = db.Column(db.String(20), nullable=True)
    department = db.Column(db.String(100), nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    
    user = db.relationship('User', backref='resource_profile')

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'position': self.position,
            'availability': self.availability,
            'currentProject': self.current_project,
            'skills': json.loads(self.skills) if self.skills else [],
            'performanceScore': self.performance_score,
            'hourlyRate': self.hourly_rate,
            'maxHoursPerWeek': self.max_hours_per_week,
            'email': self.email,
            'phone': self.phone,
            'department': self.department,
            'userId': self.user_id
        }

class Allocation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    resource_id = db.Column(db.Integer, db.ForeignKey('resource.id'), nullable=False)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=False)
    hours_per_week = db.Column(db.Integer, default=0)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    role = db.Column(db.String(100), nullable=False)
    status = db.Column(db.String(50), default='active')
    # Add these new fields for task tracking
    task_description = db.Column(db.Text, nullable=True)
    task_status = db.Column(db.String(50), default='assigned')  # assigned, in_progress, completed
    completion_percentage = db.Column(db.Integer, default=0)
    completed_at = db.Column(db.DateTime, nullable=True)
    
    resource = db.relationship('Resource', backref='allocations')
    project = db.relationship('Project', backref='allocations')

    def to_dict(self):
        return {
            'id': self.id,
            'resourceId': self.resource_id,
            'projectId': self.project_id,
            'hoursPerWeek': self.hours_per_week,
            'startDate': self.start_date.isoformat(),
            'endDate': self.end_date.isoformat(),
            'role': self.role,
            'status': self.status,
            'resourceName': self.resource.name if self.resource else None,
            'projectName': self.project.name if self.project else None,
            'resourcePosition': self.resource.position if self.resource else None,
            # Add the new fields
            'taskDescription': self.task_description,
            'taskStatus': self.task_status,
            'completionPercentage': self.completion_percentage,
            'completedAt': self.completed_at.isoformat() if self.completed_at else None
        }

class Skill(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    category = db.Column(db.String(100), nullable=False)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'category': self.category
        }

# --- Database Initialization with Migration Support ---
def init_db():
    """Initialize the database and seed with sample data."""
    with app.app_context():
        # Drop all tables and recreate them (for development)
        db.drop_all()
        db.create_all()
        
        # Create default skills
        skills = [
            Skill(name='Python', category='Programming'),
            Skill(name='JavaScript', category='Programming'),
            Skill(name='React', category='Frontend'),
            Skill(name='Vue.js', category='Frontend'),
            Skill(name='Node.js', category='Backend'),
            Skill(name='Django', category='Backend'),
            Skill(name='PostgreSQL', category='Database'),
            Skill(name='MongoDB', category='Database'),
            Skill(name='AWS', category='DevOps'),
            Skill(name='Docker', category='DevOps'),
            Skill(name='UI/UX Design', category='Design'),
            Skill(name='Project Management', category='Management'),
            Skill(name='Agile Methodology', category='Methodology'),
            Skill(name='Machine Learning', category='AI/ML'),
            Skill(name='Data Analysis', category='Analytics')
        ]
        db.session.add_all(skills)
        
        # Create admin user
        admin_user = User(
            name='Babafemi Oyindamola', 
            email='admin@example.com', 
            password_hash=generate_password_hash('admin123'), 
            position='Administrator',
            is_admin=True
        )
        db.session.add(admin_user)
        
        # Create regular user
        regular_user = User(
            name='Benjamin Godswill',
            email='benjamin@company.com',
            password_hash=generate_password_hash('password'),
            position='Project Manager'
        )
        db.session.add(regular_user)
        
        # Create sample projects with skills
        p1 = Project(
            name='E-commerce Platform', 
            manager='Babafemi Oyindamola', 
            start_date=datetime(2023,3,15).date(), 
            end_date=datetime(2023,9,30).date(), 
            status='active',
            required_skills=json.dumps(['Python', 'React', 'PostgreSQL', 'AWS']),
            priority=4,
            complexity=4,
            description='Build a modern e-commerce platform with React frontend and Python backend'
        )
        p2 = Project(
            name='Mobile Banking App', 
            manager='Akinleye Tolu', 
            start_date=datetime(2023,5,1).date(), 
            end_date=datetime(2023,11,15).date(), 
            status='active',
            required_skills=json.dumps(['JavaScript', 'React Native', 'Node.js', 'MongoDB']),
            priority=5,
            complexity=5,
            description='Develop a secure mobile banking application for iOS and Android'
        )
        p3 = Project(
            name='CRM System', 
            manager='Oluleye Philip', 
            start_date=datetime(2023,1,10).date(), 
            end_date=datetime(2023,7,31).date(), 
            status='completed',
            required_skills=json.dumps(['Python', 'Django', 'PostgreSQL', 'UI/UX Design']),
            priority=3,
            complexity=3,
            description='Customer relationship management system for sales teams'
        )
        db.session.add_all([p1,p2,p3])
        
        # Create sample resources with skills
        r1 = Resource(
            name='Benjamin Godswill', 
            position='Project Manager', 
            availability=0, 
            current_project='E-commerce Platform',
            skills=json.dumps(['Project Management', 'Agile Methodology', 'Python', 'AWS']),
            performance_score=85,
            hourly_rate=75.0,
            email='benjamin@company.com',
            phone='+1234567890',
            department='Management',
            user_id=2
        )
        r2 = Resource(
            name='Akinleye Tolu', 
            position='Senior Developer', 
            availability=20, 
            current_project='Mobile Banking App',
            skills=json.dumps(['JavaScript', 'React', 'Node.js', 'MongoDB', 'AWS']),
            performance_score=92,
            hourly_rate=65.0,
            email='tolu@company.com',
            phone='+1234567891',
            department='Development'
        )
        r3 = Resource(
            name='Oluleye Philip', 
            position='UX Designer', 
            availability=0, 
            current_project='CRM System',
            skills=json.dumps(['UI/UX Design', 'React', 'JavaScript', 'Agile Methodology']),
            performance_score=78,
            hourly_rate=55.0,
            email='philip@company.com',
            phone='+1234567892',
            department='Design'
        )
        r4 = Resource(
            name='Chinedu Okoro',
            position='Data Scientist',
            availability=100,
            current_project=None,
            skills=json.dumps(['Python', 'Machine Learning', 'Data Analysis', 'PostgreSQL']),
            performance_score=88,
            hourly_rate=70.0,
            email='chinedu@company.com',
            phone='+1234567893',
            department='Data Science'
        )
        db.session.add_all([r1,r2,r3,r4])
        
        # Create sample allocations with task descriptions
        a1 = Allocation(
            resource_id=1,
            project_id=1,
            hours_per_week=40,
            start_date=datetime(2023,3,15).date(),
            end_date=datetime(2023,9,30).date(),
            role='Project Manager',
            task_description='Oversee project timeline, coordinate team, and manage client communications'
        )
        a2 = Allocation(
            resource_id=2,
            project_id=2,
            hours_per_week=32,
            start_date=datetime(2023,5,1).date(),
            end_date=datetime(2023,11,15).date(),
            role='Lead Developer',
            task_description='Develop core banking features and lead technical implementation'
        )
        a3 = Allocation(
            resource_id=3,
            project_id=3,
            hours_per_week=40,
            start_date=datetime(2023,1,10).date(),
            end_date=datetime(2023,7,31).date(),
            role='UX Designer',
            task_description='Create user interface designs and conduct user testing',
            task_status='completed',
            completion_percentage=100,
            completed_at=datetime.utcnow()
        )
        db.session.add_all([a1,a2,a3])
        
        db.session.commit()
        print("Database initialized successfully!")

def check_and_migrate_db():
    """Check if database needs migration and handle it properly."""
    with app.app_context():
        inspector = inspect(db.engine)
        tables = inspector.get_table_names()
        
        # If no tables exist, initialize fresh
        if not tables:
            init_db()
            return
        
        # Check if new columns exist, if not recreate database
        try:
            # Test if new columns exist by trying to query
            if 'resource' in tables:
                test_resource = db.session.query(Resource).first()
            if 'project' in tables:
                test_project = db.session.query(Project).first()
            if 'user' in tables:
                test_user = db.session.query(User).first()
            if 'allocation' in tables:
                test_allocation = db.session.query(Allocation).first()
            print("Database schema is up to date.")
        except Exception as e:
            print(f"Database needs migration: {e}")
            print("Recreating database with new schema...")
            init_db()

# --- Authentication Decorator ---
def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect('/')
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect('/')
        user = User.query.get(session['user_id'])
        if not user or not user.is_admin:
            return jsonify(success=False, message='Admin access required'), 403
        return f(*args, **kwargs)
    return decorated_function

# --- Enhanced Routes / API ---
@app.route('/')
def home():
    return render_template_string(HOME_HTML)

@app.route('/dashboard')
@login_required
def dashboard_page():
    return render_template_string(DASH_HTML)

@app.route('/projects')
@login_required
def projects_page():
    return render_template_string(PROJECTS_HTML)

@app.route('/resources')
@login_required
def resources_page():
    return render_template_string(RESOURCES_HTML)

@app.route('/allocations')
@login_required
def allocations_page():
    return render_template_string(ALLOCATIONS_HTML)

@app.route('/reports')
@login_required
def reports_page():
    return render_template_string(REPORTS_HTML)

@app.route('/my-tasks')
@login_required
def my_tasks_page():
    return render_template_string(MY_TASKS_HTML)

# Auth API (session-based)
@app.route('/api/auth/register', methods=['POST'])
def api_register():
    data = request.get_json() or {}
    name = data.get('name')
    email = data.get('email')
    password = data.get('password')
    position = data.get('position') or 'Developer'

    if not (name and email and password):
        return jsonify(success=False, message='Name, email and password are required'), 400

    if User.query.filter_by(email=email).first():
        return jsonify(success=False, message='Email already registered'), 400

    user = User(name=name, email=email, password_hash=generate_password_hash(password), position=position)
    db.session.add(user)
    db.session.commit()
    
    # Create a resource profile for the user
    resource = Resource(
        name=name,
        position=position,
        email=email,
        user_id=user.id
    )
    db.session.add(resource)
    db.session.commit()
    
    return jsonify(success=True, data=user.to_dict())

@app.route('/api/auth/login', methods=['POST'])
def api_login():
    data = request.get_json() or {}
    email = data.get('email')
    password = data.get('password')
    if not (email and password):
        return jsonify(success=False, message='Email and password required'), 400
    user = User.query.filter_by(email=email).first()
    if not user or not check_password_hash(user.password_hash, password):
        return jsonify(success=False, message='Invalid credentials'), 401
    session['user_id'] = user.id
    session['is_admin'] = user.is_admin
    return jsonify(success=True, data=user.to_dict())

@app.route('/api/auth/me')
def api_me():
    uid = session.get('user_id')
    if not uid:
        return jsonify(success=False, message='Not authenticated'), 401
    user = User.query.get(uid)
    if not user:
        return jsonify(success=False, message='User not found'), 404
    return jsonify(success=True, data=user.to_dict())

@app.route('/api/auth/logout', methods=['POST'])
def api_logout():
    session.pop('user_id', None)
    session.pop('is_admin', None)
    return jsonify(success=True)

# Projects API
@app.route('/api/projects')
@login_required
def api_get_projects():
    projects = Project.query.order_by(Project.updated_at.desc()).all()
    data = [p.to_dict() for p in projects]
    return jsonify(success=True, data=data)

@app.route('/api/projects/<int:project_id>')
@login_required
def api_get_project(project_id):
    project = Project.query.get_or_404(project_id)
    return jsonify(success=True, data=project.to_dict())

@app.route('/api/projects', methods=['POST'])
@login_required
@admin_required
def api_create_project():
    data = request.get_json() or {}
    
    # Validate required fields
    if not data.get('name'):
        return jsonify(success=False, message='Project name is required'), 400
    
    project = Project(
        name=data['name'],
        manager=data.get('manager'),
        start_date=datetime.fromisoformat(data['startDate'].replace('Z', '+00:00')) if data.get('startDate') else None,
        end_date=datetime.fromisoformat(data['endDate'].replace('Z', '+00:00')) if data.get('endDate') else None,
        status=data.get('status', 'active'),
        required_skills=json.dumps(data.get('requiredSkills', [])),
        priority=data.get('priority', 1),
        complexity=data.get('complexity', 3),
        description=data.get('description', '')
    )
    
    db.session.add(project)
    db.session.commit()
    return jsonify(success=True, data=project.to_dict())

@app.route('/api/projects/<int:project_id>', methods=['PUT'])
@login_required
@admin_required
def api_update_project(project_id):
    project = Project.query.get_or_404(project_id)
    data = request.get_json() or {}
    
    if 'name' in data:
        project.name = data['name']
    if 'manager' in data:
        project.manager = data['manager']
    if 'startDate' in data:
        project.start_date = datetime.fromisoformat(data['startDate'].replace('Z', '+00:00')) if data['startDate'] else None
    if 'endDate' in data:
        project.end_date = datetime.fromisoformat(data['endDate'].replace('Z', '+00:00')) if data['endDate'] else None
    if 'status' in data:
        project.status = data['status']
    if 'requiredSkills' in data:
        project.required_skills = json.dumps(data['requiredSkills'])
    if 'priority' in data:
        project.priority = data['priority']
    if 'complexity' in data:
        project.complexity = data['complexity']
    if 'description' in data:
        project.description = data['description']
    
    project.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify(success=True, data=project.to_dict())

@app.route('/api/projects/<int:project_id>', methods=['DELETE'])
@login_required
@admin_required
def api_delete_project(project_id):
    project = Project.query.get_or_404(project_id)
    db.session.delete(project)
    db.session.commit()
    return jsonify(success=True)

# Resources API
@app.route('/api/resources')
@login_required
def api_get_resources():
    resources = Resource.query.all()
    data = [r.to_dict() for r in resources]
    return jsonify(success=True, data=data)

@app.route('/api/resources/<int:resource_id>')
@login_required
def api_get_resource(resource_id):
    resource = Resource.query.get_or_404(resource_id)
    return jsonify(success=True, data=resource.to_dict())

@app.route('/api/resources', methods=['POST'])
@login_required
@admin_required
def api_create_resource():
    data = request.get_json() or {}
    
    if not data.get('name') or not data.get('position'):
        return jsonify(success=False, message='Name and position are required'), 400
    
    resource = Resource(
        name=data['name'],
        position=data['position'],
        availability=data.get('availability', 100),
        current_project=data.get('currentProject'),
        skills=json.dumps(data.get('skills', [])),
        performance_score=data.get('performanceScore', 80),
        hourly_rate=data.get('hourlyRate', 50.0),
        max_hours_per_week=data.get('maxHoursPerWeek', 40),
        email=data.get('email'),
        phone=data.get('phone'),
        department=data.get('department')
    )
    
    db.session.add(resource)
    db.session.commit()
    return jsonify(success=True, data=resource.to_dict())

@app.route('/api/resources/<int:resource_id>', methods=['PUT'])
@login_required
@admin_required
def api_update_resource(resource_id):
    resource = Resource.query.get_or_404(resource_id)
    data = request.get_json() or {}
    
    if 'name' in data:
        resource.name = data['name']
    if 'position' in data:
        resource.position = data['position']
    if 'availability' in data:
        resource.availability = data['availability']
    if 'currentProject' in data:
        resource.current_project = data['currentProject']
    if 'skills' in data:
        resource.skills = json.dumps(data['skills'])
    if 'performanceScore' in data:
        resource.performance_score = data['performanceScore']
    if 'hourlyRate' in data:
        resource.hourly_rate = data['hourlyRate']
    if 'maxHoursPerWeek' in data:
        resource.max_hours_per_week = data['maxHoursPerWeek']
    if 'email' in data:
        resource.email = data['email']
    if 'phone' in data:
        resource.phone = data['phone']
    if 'department' in data:
        resource.department = data['department']
    
    db.session.commit()
    return jsonify(success=True, data=resource.to_dict())

@app.route('/api/resources/<int:resource_id>', methods=['DELETE'])
@login_required
@admin_required
def api_delete_resource(resource_id):
    resource = Resource.query.get_or_404(resource_id)
    db.session.delete(resource)
    db.session.commit()
    return jsonify(success=True)

# Skills API
@app.route('/api/skills')
@login_required
def api_get_skills():
    skills = Skill.query.order_by(Skill.category, Skill.name).all()
    data = [s.to_dict() for s in skills]
    return jsonify(success=True, data=data)

# Allocations API
@app.route('/api/allocations')
@login_required
def api_get_allocations():
    user_id = session.get('user_id')
    is_admin = session.get('is_admin', False)
    
    if is_admin:
        allocations = Allocation.query.all()
    else:
        # Get allocations for the current user only
        resource = Resource.query.filter_by(user_id=user_id).first()
        if resource:
            allocations = Allocation.query.filter_by(resource_id=resource.id).all()
        else:
            allocations = []
    
    data = [a.to_dict() for a in allocations]
    return jsonify(success=True, data=data)

@app.route('/api/allocations', methods=['POST'])
@login_required
@admin_required
def api_create_allocation():
    data = request.get_json() or {}
    
    # Validate required fields
    required_fields = ['resourceId', 'projectId', 'hoursPerWeek', 'startDate', 'endDate', 'role']
    for field in required_fields:
        if not data.get(field):
            return jsonify(success=False, message=f'{field} is required'), 400
    
    allocation = Allocation(
        resource_id=data['resourceId'],
        project_id=data['projectId'],
        hours_per_week=data['hoursPerWeek'],
        start_date=datetime.fromisoformat(data['startDate'].replace('Z', '+00:00')),
        end_date=datetime.fromisoformat(data['endDate'].replace('Z', '+00:00')),
        role=data['role'],
        status=data.get('status', 'active'),
        task_description=data.get('taskDescription', ''),
        task_status=data.get('taskStatus', 'assigned')
    )
    
    db.session.add(allocation)
    db.session.commit()
    return jsonify(success=True, data=allocation.to_dict())

@app.route('/api/allocations/<int:allocation_id>', methods=['PUT'])
@login_required
@admin_required
def api_update_allocation(allocation_id):
    allocation = Allocation.query.get_or_404(allocation_id)
    data = request.get_json() or {}
    
    if 'resourceId' in data:
        allocation.resource_id = data['resourceId']
    if 'projectId' in data:
        allocation.project_id = data['projectId']
    if 'hoursPerWeek' in data:
        allocation.hours_per_week = data['hoursPerWeek']
    if 'startDate' in data:
        allocation.start_date = datetime.fromisoformat(data['startDate'].replace('Z', '+00:00'))
    if 'endDate' in data:
        allocation.end_date = datetime.fromisoformat(data['endDate'].replace('Z', '+00:00'))
    if 'role' in data:
        allocation.role = data['role']
    if 'status' in data:
        allocation.status = data['status']
    if 'taskDescription' in data:
        allocation.task_description = data['taskDescription']
    if 'taskStatus' in data:
        allocation.task_status = data['taskStatus']
    if 'completionPercentage' in data:
        allocation.completion_percentage = data['completionPercentage']
    
    db.session.commit()
    return jsonify(success=True, data=allocation.to_dict())

@app.route('/api/allocations/<int:allocation_id>', methods=['DELETE'])
@login_required
@admin_required
def api_delete_allocation(allocation_id):
    allocation = Allocation.query.get_or_404(allocation_id)
    db.session.delete(allocation)
    db.session.commit()
    return jsonify(success=True)

# Task Management API
@app.route('/api/tasks/<int:task_id>/update-status', methods=['PUT'])
@login_required
def api_update_task_status(task_id):
    allocation = Allocation.query.get_or_404(task_id)
    
    # Check if the current user owns this task
    user_id = session.get('user_id')
    resource = Resource.query.filter_by(user_id=user_id).first()
    
    if not resource or allocation.resource_id != resource.id:
        return jsonify(success=False, message='Not authorized to update this task'), 403
    
    data = request.get_json() or {}
    
    if 'taskStatus' in data:
        allocation.task_status = data['taskStatus']
    
    if 'completionPercentage' in data:
        allocation.completion_percentage = data['completionPercentage']
        if data['completionPercentage'] == 100:
            allocation.task_status = 'completed'
            allocation.completed_at = datetime.utcnow()
    
    db.session.commit()
    return jsonify(success=True, data=allocation.to_dict())

@app.route('/api/tasks/<int:task_id>/complete', methods=['POST'])
@login_required
def api_complete_task(task_id):
    allocation = Allocation.query.get_or_404(task_id)
    
    # Check if the current user owns this task
    user_id = session.get('user_id')
    resource = Resource.query.filter_by(user_id=user_id).first()
    
    if not resource or allocation.resource_id != resource.id:
        return jsonify(success=False, message='Not authorized to update this task'), 403
    
    allocation.task_status = 'completed'
    allocation.completion_percentage = 100
    allocation.completed_at = datetime.utcnow()
    
    db.session.commit()
    return jsonify(success=True, data=allocation.to_dict())

# My Tasks API
@app.route('/api/my-tasks')
@login_required
def api_get_my_tasks():
    user_id = session.get('user_id')
    resource = Resource.query.filter_by(user_id=user_id).first()
    
    if not resource:
        return jsonify(success=True, data=[])
    
    allocations = Allocation.query.filter_by(resource_id=resource.id).all()
    data = [a.to_dict() for a in allocations]
    return jsonify(success=True, data=data)

# --- Enhanced Features ---

# 1. Skills Matching
@app.route('/api/skills/matching')
@login_required
def api_skills_matching():
    """Find resources that match project skill requirements"""
    project_id = request.args.get('project_id', type=int)
    
    if not project_id:
        return jsonify(success=False, message='Project ID is required'), 400
    
    project = Project.query.get_or_404(project_id)
    required_skills = json.loads(project.required_skills) if project.required_skills else []
    
    if not required_skills:
        return jsonify(success=False, message='Project has no defined skill requirements'), 400
    
    resources = Resource.query.all()
    matches = []
    
    for resource in resources:
        resource_skills = json.loads(resource.skills) if resource.skills else []
        matching_skills = set(required_skills) & set(resource_skills)
        match_percentage = len(matching_skills) / len(required_skills) * 100 if required_skills else 0
        
        matches.append({
            'resource': resource.to_dict(),
            'matchingSkills': list(matching_skills),
            'matchPercentage': round(match_percentage, 2),
            'missingSkills': list(set(required_skills) - set(resource_skills))
        })
    
    # Sort by match percentage (descending)
    matches.sort(key=lambda x: x['matchPercentage'], reverse=True)
    
    return jsonify(success=True, data={
        'project': project.to_dict(),
        'matches': matches
    })

# 2. Predictive Scheduling
@app.route('/api/scheduling/predictive')
@login_required
def api_predictive_scheduling():
    """Generate predictive scheduling recommendations"""
    # Get upcoming projects that need resources
    upcoming_projects = Project.query.filter(
        Project.status.in_(['active', 'planning']),
        Project.start_date >= datetime.now().date()
    ).all()
    
    available_resources = Resource.query.filter(Resource.availability > 0).all()
    
    recommendations = []
    
    for project in upcoming_projects:
        required_skills = json.loads(project.required_skills) if project.required_skills else []
        
        for resource in available_resources:
            resource_skills = json.loads(resource.skills) if resource.skills else []
            matching_skills = set(required_skills) & set(resource_skills)
            match_percentage = len(matching_skills) / len(required_skills) * 100 if required_skills else 0
            
            if match_percentage >= 60:  # Only recommend if good match
                # Calculate workload score (lower is better)
                current_allocations = Allocation.query.filter_by(resource_id=resource.id).all()
                current_hours = sum(alloc.hours_per_week for alloc in current_allocations)
                workload_percentage = (current_hours / resource.max_hours_per_week) * 100
                
                # Calculate cost efficiency (higher is better)
                cost_efficiency = resource.performance_score / resource.hourly_rate if resource.hourly_rate > 0 else 0
                
                recommendations.append({
                    'project': project.to_dict(),
                    'resource': resource.to_dict(),
                    'matchPercentage': round(match_percentage, 2),
                    'workloadPercentage': round(workload_percentage, 2),
                    'costEfficiency': round(cost_efficiency, 2),
                    'recommendationScore': round(
                        (match_percentage * 0.4) + 
                        ((100 - workload_percentage) * 0.3) + 
                        (cost_efficiency * 10 * 0.3), 2
                    )
                })
    
    # Sort by recommendation score (descending)
    recommendations.sort(key=lambda x: x['recommendationScore'], reverse=True)
    
    return jsonify(success=True, data=recommendations[:10])  # Return top 10 recommendations

# 3. Workload Balancing
@app.route('/api/workload/balance')
@login_required
def api_workload_balance():
    """Analyze and suggest workload balancing"""
    resources = Resource.query.all()
    workload_data = []
    
    for resource in resources:
        allocations = Allocation.query.filter_by(resource_id=resource.id).all()
        total_hours = sum(alloc.hours_per_week for alloc in allocations)
        workload_percentage = (total_hours / resource.max_hours_per_week) * 100
        
        workload_status = 'optimal'
        if workload_percentage > 100:
            workload_status = 'overloaded'
        elif workload_percentage < 60:
            workload_status = 'underutilized'
        
        workload_data.append({
            'resource': resource.to_dict(),
            'totalHours': total_hours,
            'workloadPercentage': round(workload_percentage, 2),
            'status': workload_status,
            'allocations': [alloc.to_dict() for alloc in allocations]
        })
    
    # Calculate team workload statistics
    total_resources = len(workload_data)
    overloaded = len([w for w in workload_data if w['status'] == 'overloaded'])
    underutilized = len([w for w in workload_data if w['status'] == 'underutilized'])
    optimal = len([w for w in workload_data if w['status'] == 'optimal'])
    
    avg_workload = sum(w['workloadPercentage'] for w in workload_data) / total_resources if total_resources else 0
    
    return jsonify(success=True, data={
        'workloadData': workload_data,
        'statistics': {
            'totalResources': total_resources,
            'overloaded': overloaded,
            'underutilized': underutilized,
            'optimal': optimal,
            'averageWorkload': round(avg_workload, 2)
        }
    })

# 4. Team Performance Optimization
@app.route('/api/performance/optimization')
@login_required
def api_performance_optimization():
    """Analyze team performance and provide optimization suggestions"""
    resources = Resource.query.all()
    projects = Project.query.filter(Project.status == 'active').all()
    
    performance_data = []
    suggestions = []
    
    # Analyze individual performance
    for resource in resources:
        allocations = Allocation.query.filter_by(resource_id=resource.id).all()
        total_hours = sum(alloc.hours_per_week for alloc in allocations)
        
        performance_data.append({
            'resource': resource.to_dict(),
            'allocatedHours': total_hours,
            'utilizationRate': (total_hours / resource.max_hours_per_week) * 100,
            'performanceScore': resource.performance_score,
            'costEffectiveness': resource.performance_score / resource.hourly_rate if resource.hourly_rate > 0 else 0
        })
    
    # Generate optimization suggestions
    avg_performance = sum(p['performanceScore'] for p in performance_data) / len(performance_data) if performance_data else 0
    low_performers = [p for p in performance_data if p['performanceScore'] < avg_performance * 0.8]
    
    for performer in low_performers:
        suggestions.append({
            'type': 'performance_improvement',
            'priority': 'medium',
            'message': f"{performer['resource']['name']} has below-average performance. Consider training or mentoring.",
            'resourceId': performer['resource']['id'],
            'currentScore': performer['performanceScore'],
            'targetScore': round(avg_performance * 0.9)
        })
    
    # Check for skill gaps in active projects
    for project in projects:
        required_skills = json.loads(project.required_skills) if project.required_skills else []
        allocations = Allocation.query.filter_by(project_id=project.id).all()
        
        if allocations:
            allocated_resource_ids = [alloc.resource_id for alloc in allocations]
            allocated_resources = Resource.query.filter(Resource.id.in_(allocated_resource_ids)).all()
            
            # Check if project has all required skills covered
            covered_skills = set()
            for resource in allocated_resources:
                resource_skills = json.loads(resource.skills) if resource.skills else []
                covered_skills.update(resource_skills)
            
            missing_skills = set(required_skills) - covered_skills
            if missing_skills:
                suggestions.append({
                    'type': 'skill_gap',
                    'priority': 'high',
                    'message': f"Project '{project.name}' is missing skills: {', '.join(missing_skills)}",
                    'projectId': project.id,
                    'missingSkills': list(missing_skills)
                })
    
    return jsonify(success=True, data={
        'performanceData': performance_data,
        'suggestions': suggestions,
        'averagePerformance': round(avg_performance, 2)
    })

# Enhanced reports endpoint
@app.route('/api/reports', methods=['GET'])
@login_required
def api_get_reports():
    # Generate dynamic reports based on current data
    total_projects = Project.query.count()
    total_resources = Resource.query.count()
    active_projects = Project.query.filter_by(status='active').count()
    
    reports = [
        {
            'id': 1,
            'name': 'Q2 Resource Utilization',
            'generatedBy': 'System',
            'createdAt': datetime.utcnow().isoformat(),
            'type': 'Resource Utilization',
            'description': f'Analysis of {total_resources} resources across {active_projects} active projects'
        },
        {
            'id': 2,
            'name': 'Project Progress - Current',
            'generatedBy': 'Benjamin Godswill',
            'createdAt': datetime.utcnow().isoformat(),
            'type': 'Project Progress',
            'description': f'Progress report for {total_projects} total projects'
        },
        {
            'id': 3,
            'name': 'Skills Gap Analysis',
            'generatedBy': 'System',
            'createdAt': datetime.utcnow().isoformat(),
            'type': 'Skills Analysis',
            'description': 'Identification of skill gaps and training needs'
        },
        {
            'id': 4,
            'name': 'Workload Balance Report',
            'generatedBy': 'System',
            'createdAt': datetime.utcnow().isoformat(),
            'type': 'Workload Analysis',
            'description': 'Analysis of resource utilization and workload distribution'
        }
    ]
    return jsonify(success=True, data=reports)

# Export Reports
@app.route('/api/reports/export/<int:report_id>')
@login_required
def api_export_report(report_id):
    """Export report as CSV"""
    if report_id == 1:
        # Resource Utilization Report
        resources = Resource.query.all()
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow(['Resource Name', 'Position', 'Department', 'Availability %', 'Performance Score', 'Current Project', 'Hourly Rate'])
        
        # Write data
        for resource in resources:
            writer.writerow([
                resource.name,
                resource.position,
                resource.department or 'N/A',
                resource.availability,
                resource.performance_score,
                resource.current_project or 'Not assigned',
                resource.hourly_rate
            ])
        
        output.seek(0)
        return send_file(
            io.BytesIO(output.getvalue().encode('utf-8')),
            mimetype='text/csv',
            as_attachment=True,
            download_name=f'resource_utilization_{datetime.now().strftime("%Y%m%d")}.csv'
        )
    
    elif report_id == 2:
        # Project Progress Report
        projects = Project.query.all()
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow(['Project Name', 'Manager', 'Status', 'Priority', 'Complexity', 'Start Date', 'End Date', 'Description'])
        
        # Write data
        for project in projects:
            writer.writerow([
                project.name,
                project.manager or 'N/A',
                project.status,
                project.priority,
                project.complexity,
                project.start_date.isoformat() if project.start_date else 'N/A',
                project.end_date.isoformat() if project.end_date else 'N/A',
                project.description or 'No description'
            ])
        
        output.seek(0)
        return send_file(
            io.BytesIO(output.getvalue().encode('utf-8')),
            mimetype='text/csv',
            as_attachment=True,
            download_name=f'project_progress_{datetime.now().strftime("%Y%m%d")}.csv'
        )
    
    elif report_id == 3:
        # Skills Gap Analysis
        projects = Project.query.all()
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow(['Project Name', 'Required Skills', 'Missing Skills', 'Skill Gap Percentage'])
        
        # Write data
        for project in projects:
            required_skills = json.loads(project.required_skills) if project.required_skills else []
            if not required_skills:
                writer.writerow([project.name, 'No skills defined', 'N/A', 'N/A'])
                continue
                
            # Find allocated resources and their skills
            allocations = Allocation.query.filter_by(project_id=project.id).all()
            allocated_resource_ids = [alloc.resource_id for alloc in allocations]
            allocated_resources = Resource.query.filter(Resource.id.in_(allocated_resource_ids)).all()
            
            # Get covered skills
            covered_skills = set()
            for resource in allocated_resources:
                resource_skills = json.loads(resource.skills) if resource.skills else []
                covered_skills.update(resource_skills)
            
            missing_skills = set(required_skills) - covered_skills
            gap_percentage = len(missing_skills) / len(required_skills) * 100 if required_skills else 0
            
            writer.writerow([
                project.name,
                ', '.join(required_skills),
                ', '.join(missing_skills) if missing_skills else 'None',
                f"{gap_percentage:.1f}%"
            ])
        
        output.seek(0)
        return send_file(
            io.BytesIO(output.getvalue().encode('utf-8')),
            mimetype='text/csv',
            as_attachment=True,
            download_name=f'skills_gap_analysis_{datetime.now().strftime("%Y%m%d")}.csv'
        )
    
    elif report_id == 4:
        # Workload Balance Report
        resources = Resource.query.all()
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow(['Resource Name', 'Position', 'Total Hours/Week', 'Max Hours/Week', 'Utilization %', 'Status', 'Current Projects'])
        
        # Write data
        for resource in resources:
            allocations = Allocation.query.filter_by(resource_id=resource.id).all()
            total_hours = sum(alloc.hours_per_week for alloc in allocations)
            utilization = (total_hours / resource.max_hours_per_week) * 100 if resource.max_hours_per_week > 0 else 0
            
            status = 'Optimal'
            if utilization > 100:
                status = 'Overloaded'
            elif utilization < 60:
                status = 'Underutilized'
            
            current_projects = ', '.join([alloc.project.name for alloc in allocations if alloc.project])
            
            writer.writerow([
                resource.name,
                resource.position,
                total_hours,
                resource.max_hours_per_week,
                f"{utilization:.1f}%",
                status,
                current_projects or 'No projects'
            ])
        
        output.seek(0)
        return send_file(
            io.BytesIO(output.getvalue().encode('utf-8')),
            mimetype='text/csv',
            as_attachment=True,
            download_name=f'workload_balance_{datetime.now().strftime("%Y%m%d")}.csv'
        )
    
    return jsonify(success=False, message='Report not found'), 404

# Utility endpoints for dashboard stats
@app.route('/api/resources/stats/utilization')
@login_required
def api_resource_stats():
    total = Resource.query.count()
    allocated = Resource.query.filter(Resource.availability<100).count()
    available = Resource.query.filter(Resource.availability>0).count()
    avg_util = 0
    resources = Resource.query.all()
    if resources:
        avg_util = round(sum((100 - r.availability) for r in resources) / len(resources))
    overallocated = Resource.query.filter(Resource.availability<=0).count()
    
    # Enhanced stats
    active_projects = Project.query.filter_by(status='active').count()
    completed_projects = Project.query.filter_by(status='completed').count()
    avg_performance = db.session.query(func.avg(Resource.performance_score)).scalar() or 0
    
    return jsonify(success=True, data={
        'totalResources': total,
        'allocatedResources': allocated,
        'availableResources': available,
        'averageUtilization': avg_util,
        'overallocated': overallocated,
        'totalProjects': Project.query.count(),
        'activeProjects': active_projects,
        'completedProjects': completed_projects,
        'averagePerformance': round(avg_performance, 2)
    })

# --- HTML Templates (embedded) ---

HOME_HTML = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>DevResource — HR Allocation</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600;700&display=swap" rel="stylesheet">
  <style>
    :root{--bg:#f4f6fb;--card:#ffffff;--muted:#7b8a97;--accent:#6c63ff;--accent-2:#4dd0e1;--glass: rgba(255,255,255,0.6)}
    *{box-sizing:border-box;font-family:Inter,system-ui,-apple-system,Segoe UI,Roboto,"Helvetica Neue",Arial}
    body{margin:0;background:linear-gradient(180deg,#f8fbff 0%,var(--bg)100%);color:#102a43}
    .wrap{min-height:100vh;display:flex;align-items:center;justify-content:center;padding:40px}
    .card{width:100%;max-width:1100px;background:transparent;display:flex;border-radius:14px;overflow:hidden;box-shadow:0 10px 30px rgba(16,42,67,0.08)}
    .left{flex:1;min-height:480px;background-image:linear-gradient(135deg, rgba(108,99,255,0.85), rgba(77,208,225,0.85)), url('https://images.unsplash.com/photo-1528247228-1e8d3a780f9f?q=80&w=1400&auto=format&fit=crop&ixlib=rb-4.0.3&s=1');background-size:cover;background-position:center;padding:40px;color:white;display:flex;flex-direction:column;justify-content:center}
    .brand{display:flex;align-items:center;gap:12px;font-weight:700}
    .brand .logo{width:48px;height:48px;border-radius:10px;background:rgba(255,255,255,0.18);display:grid;place-items:center;font-size:20px}
    .left h1{font-size:34px;line-height:1.05;margin-top:18px;margin-bottom:8px}
    .left p{opacity:0.95;color:rgba(255,255,255,0.9);max-width:420px}
    .left ul{margin-top:18px;list-style:none;padding:0}
    .left li{display:flex;align-items:center;gap:10px;margin-top:10px;font-weight:600}
    .badge{background:rgba(255,255,255,0.12);padding:6px 10px;border-radius:999px;font-size:13px}

    .right{width:420px;background:var(--card);padding:32px;border-top-right-radius:14px;border-bottom-right-radius:14px}
    .auth-title{font-size:20px;font-weight:700;margin-bottom:6px}
    .auth-sub{font-size:13px;color:var(--muted);margin-bottom:18px}
    .form-group{margin-bottom:14px}
    .input{width:100%;padding:12px 14px;border-radius:10px;border:1px solid #e6eef6;background:#fbfdff}
    .btn{display:inline-block;width:100%;padding:12px 14px;border-radius:10px;border:none;background:linear-gradient(90deg,var(--accent),#5b45f6);color:white;font-weight:700;cursor:pointer}
    .ghost{width:100%;text-align:center;padding:10px;border-radius:10px;border:1px solid #eef3ff;margin-top:12px;cursor:pointer;background:transparent}
    .switch{display:flex;gap:8px;align-items:center;justify-content:center;margin-top:12px}
    .small{font-size:13px;color:var(--muted)}

    .or{display:flex;align-items:center;gap:12px;margin:18px 0}
    .or span{flex:1;height:1px;background:#eef4fb}
    .or b{font-size:13px;color:var(--muted)}

    footer{margin-top:16px;font-size:13px;color:var(--muted);text-align:center}

    @media (max-width:900px){.card{flex-direction:column}.left{display:none}.right{border-radius:14px;width:100%;max-width:520px}}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="card" role="main">
      <div class="left" aria-hidden="true">
        <div class="brand"><div class="logo">DR</div><div>DevResource</div></div>
        <h1> Human Resources Allocation for Software Developers </h1>
        <p>Assign the right people to the right projects, track utilization and spot bottlenecks before they affect delivery.</p>
        <ul>
          <li><span class="badge">Skills Matching</span> Intelligent resource-to-project matching</li>
          <li><span class="badge">Predictive Scheduling</span> AI-powered allocation recommendations</li>
          <li><span class="badge">Workload Balancing</span> Optimize team utilization</li>
          <li><span class="badge">Performance</span> Track and improve team performance</li>
        </ul>
      </div>

      <div class="right" aria-live="polite">
        <div id="auth-root">
          <div id="login-view">
            <div class="auth-title">Welcome back</div>
            <div class="auth-sub">Sign in to your DevResource account</div>
            <div id="login-message"></div>
            <form id="loginForm">
              <div class="form-group">
                <input class="input" id="email" type="email" placeholder="Email address" required>
              </div>
              <div class="form-group">
                <input class="input" id="password" type="password" placeholder="Password" required>
              </div>
              <button id="login-btn" class="btn" type="submit">Sign in</button>
            </form>

            <div class="or"><span></span><b>or</b><span></span></div>
            <button id="showRegister" class="ghost">Create an account</button>
            <footer>By continuing, you agree to our <a href="#">Terms</a> and <a href="#">Privacy</a>.</footer>
          </div>

          <div id="register-view" style="display:none">
            <div class="auth-title">Create account</div>
            <div class="auth-sub">Start using DevResource for free</div>
            <div id="register-message"></div>
            <form id="registerForm">
              <div class="form-group"><input class="input" id="fullName" placeholder="Full name" required></div>
              <div class="form-group"><input class="input" id="regEmail" type="email" placeholder="Email address" required></div>
              <div class="form-group"><input class="input" id="regPassword" type="password" placeholder="Password" required></div>
              <div class="form-group"><input class="input" id="position" placeholder="Position (e.g., Project Manager)"></div>
              <button id="register-btn" class="btn" type="submit">Create account</button>
            </form>
            <div class="switch">
              <span class="small">Already have an account?</span>
              <button id="showLogin" class="ghost" style="width:auto;padding:4px 12px">Sign in</button>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>

  <script>
    // Auth UI Toggle
    document.getElementById('showRegister').addEventListener('click', () => {
      document.getElementById('login-view').style.display = 'none';
      document.getElementById('register-view').style.display = 'block';
    });
    document.getElementById('showLogin').addEventListener('click', () => {
      document.getElementById('register-view').style.display = 'none';
      document.getElementById('login-view').style.display = 'block';
    });

    // Auth API Calls
    document.getElementById('loginForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const btn = document.getElementById('login-btn');
      btn.disabled = true;
      btn.textContent = 'Signing in...';

      const email = document.getElementById('email').value;
      const password = document.getElementById('password').value;

      try {
        const res = await fetch('/api/auth/login', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email, password })
        });
        const data = await res.json();
        if (data.success) {
          window.location.href = '/dashboard';
        } else {
          document.getElementById('login-message').innerHTML = `<div style="color:red;font-size:14px;margin-bottom:12px">${data.message}</div>`;
        }
      } catch (err) {
        document.getElementById('login-message').innerHTML = `<div style="color:red;font-size:14px;margin-bottom:12px">Network error</div>`;
      } finally {
        btn.disabled = false;
        btn.textContent = 'Sign in';
      }
    });

    document.getElementById('registerForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const btn = document.getElementById('register-btn');
      btn.disabled = true;
      btn.textContent = 'Creating account...';

      const name = document.getElementById('fullName').value;
      const email = document.getElementById('regEmail').value;
      const password = document.getElementById('regPassword').value;
      const position = document.getElementById('position').value;

      try {
        const res = await fetch('/api/auth/register', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name, email, password, position })
        });
        const data = await res.json();
        if (data.success) {
          document.getElementById('register-message').innerHTML = `<div style="color:green;font-size:14px;margin-bottom:12px">Account created! Please sign in.</div>`;
          setTimeout(() => {
            document.getElementById('register-view').style.display = 'none';
            document.getElementById('login-view').style.display = 'block';
          }, 1500);
        } else {
          document.getElementById('register-message').innerHTML = `<div style="color:red;font-size:14px;margin-bottom:12px">${data.message}</div>`;
        }
      } catch (err) {
        document.getElementById('register-message').innerHTML = `<div style="color:red;font-size:14px;margin-bottom:12px">Network error</div>`;
      } finally {
        btn.disabled = false;
        btn.textContent = 'Create account';
      }
    });
  </script>
</body>
</html>
"""

# Base template with navigation and responsive design
BASE_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{% block title %}DevResource{% endblock %}</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap" rel="stylesheet">
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css" rel="stylesheet">
    <style>
        :root {
            --primary: #6c63ff;
            --primary-dark: #5b45f6;
            --secondary: #4dd0e1;
            --success: #10b981;
            --warning: #f59e0b;
            --danger: #ef4444;
            --dark: #102a43;
            --muted: #7b8a97;
            --light: #f8fbff;
            --border: #e6eef6;
            --card-bg: #ffffff;
            --sidebar-bg: #1e293b;
            --sidebar-text: #f1f5f9;
        }
        
        * {
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }
        
        body {
            font-family: 'Inter', system-ui, -apple-system, sans-serif;
            background: var(--light);
            color: var(--dark);
            line-height: 1.6;
        }
        
        /* Layout */
        .dashboard-container {
            display: flex;
            min-height: 100vh;
        }
        
        /* Sidebar */
        .sidebar {
            width: 260px;
            background: var(--sidebar-bg);
            color: var(--sidebar-text);
            padding: 24px 0;
            transition: all 0.3s ease;
            position: fixed;
            height: 100vh;
            overflow-y: auto;
            z-index: 1000;
        }
        
        .brand {
            display: flex;
            align-items: center;
            gap: 12px;
            padding: 0 24px 24px;
            border-bottom: 1px solid rgba(255,255,255,0.1);
            margin-bottom: 24px;
        }
        
        .logo {
            width: 40px;
            height: 40px;
            border-radius: 10px;
            background: var(--primary);
            display: flex;
            align-items: center;
            justify-content: center;
            font-weight: 700;
            font-size: 18px;
        }
        
        .brand-text {
            font-weight: 700;
            font-size: 20px;
        }
        
        .nav-links {
            list-style: none;
            padding: 0;
        }
        
        .nav-item {
            margin-bottom: 8px;
        }
        
        .nav-link {
            display: flex;
            align-items: center;
            gap: 12px;
            padding: 12px 24px;
            color: var(--sidebar-text);
            text-decoration: none;
            transition: all 0.2s;
            border-left: 3px solid transparent;
        }
        
        .nav-link:hover, .nav-link.active {
            background: rgba(255,255,255,0.1);
            border-left-color: var(--primary);
        }
        
        .nav-link i {
            width: 20px;
            text-align: center;
        }
        
        /* Main Content */
        .main-content {
            flex: 1;
            display: flex;
            flex-direction: column;
            margin-left: 260px;
        }
        
        /* Top Bar */
        .top-bar {
            background: var(--card-bg);
            padding: 16px 32px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            box-shadow: 0 2px 10px rgba(16,42,67,0.08);
            z-index: 10;
            position: sticky;
            top: 0;
        }
        
        .user-info {
            display: flex;
            align-items: center;
            gap: 12px;
        }
        
        .avatar {
            width: 40px;
            height: 40px;
            border-radius: 50%;
            background: var(--primary);
            display: flex;
            align-items: center;
            justify-content: center;
            color: white;
            font-weight: 600;
        }
        
        .user-details {
            display: flex;
            flex-direction: column;
        }
        
        .user-name {
            font-weight: 600;
        }
        
        .user-role {
            font-size: 13px;
            color: var(--muted);
        }
        
        .logout-btn {
            background: transparent;
            border: 1px solid var(--border);
            padding: 8px 16px;
            border-radius: 8px;
            color: var(--dark);
            cursor: pointer;
            display: flex;
            align-items: center;
            gap: 8px;
            transition: all 0.2s;
        }
        
        .logout-btn:hover {
            background: #f8fafc;
        }
        
        /* Content Area */
        .content {
            padding: 32px;
            flex: 1;
        }
        
        .page-title {
            font-size: 28px;
            font-weight: 700;
            margin-bottom: 8px;
        }
        
        .page-subtitle {
            color: var(--muted);
            margin-bottom: 24px;
        }
        
        /* Common Components */
        .card {
            background: var(--card-bg);
            border-radius: 12px;
            padding: 24px;
            box-shadow: 0 4px 12px rgba(16,42,67,0.05);
            margin-bottom: 24px;
        }
        
        .btn {
            padding: 10px 20px;
            border-radius: 8px;
            border: none;
            cursor: pointer;
            font-weight: 500;
            display: inline-flex;
            align-items: center;
            gap: 8px;
            transition: all 0.2s;
            text-decoration: none;
            font-size: 14px;
        }
        
        .btn-primary {
            background: var(--primary);
            color: white;
        }
        
        .btn-secondary {
            background: transparent;
            border: 1px solid var(--border);
            color: var(--dark);
        }
        
        .btn-success {
            background: var(--success);
            color: white;
        }
        
        .btn-danger {
            background: var(--danger);
            color: white;
        }
        
        .btn-sm {
            padding: 6px 12px;
            font-size: 12px;
        }
        
        .table {
            width: 100%;
            border-collapse: collapse;
        }
        
        .table th {
            text-align: left;
            padding: 12px 16px;
            border-bottom: 1px solid var(--border);
            color: var(--muted);
            font-weight: 500;
            font-size: 14px;
        }
        
        .table td {
            padding: 12px 16px;
            border-bottom: 1px solid var(--border);
        }
        
        .status-badge {
            display: inline-block;
            padding: 4px 12px;
            border-radius: 20px;
            font-size: 12px;
            font-weight: 500;
        }
        
        .status-active {
            background: rgba(16, 185, 129, 0.1);
            color: var(--success);
        }
        
        .status-completed {
            background: rgba(107, 114, 128, 0.1);
            color: #6b7280;
        }
        
        .status-planning {
            background: rgba(59, 130, 246, 0.1);
            color: #3b82f6;
        }
        
        .form-group {
            margin-bottom: 20px;
        }
        
        .form-group label {
            display: block;
            margin-bottom: 8px;
            font-weight: 500;
            color: var(--dark);
        }
        
        .form-group .input, .form-group .select {
            width: 100%;
            padding: 12px;
            border: 1px solid var(--border);
            border-radius: 8px;
            font-size: 14px;
            background: var(--card-bg);
        }
        
        .form-group .input:focus, .form-group .select:focus {
            outline: none;
            border-color: var(--primary);
        }
        
        /* Modal */
        .modal {
            display: none;
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0,0,0,0.5);
            z-index: 1000;
            align-items: center;
            justify-content: center;
        }
        
        .modal-content {
            background: white;
            border-radius: 12px;
            width: 90%;
            max-width: 600px;
            max-height: 90vh;
            overflow-y: auto;
        }
        
        .modal-header {
            padding: 20px 24px;
            border-bottom: 1px solid var(--border);
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        
        .modal-body {
            padding: 24px;
        }
        
        .modal-footer {
            padding: 20px 24px;
            border-top: 1px solid var(--border);
            display: flex;
            gap: 12px;
            justify-content: flex-end;
        }
        
        .close-modal {
            background: none;
            border: none;
            font-size: 24px;
            cursor: pointer;
            color: var(--muted);
        }
        
        /* Mobile Menu */
        .mobile-menu-toggle {
            display: none;
            position: fixed;
            top: 15px;
            left: 15px;
            z-index: 1001;
            background: var(--primary);
            color: white;
            border: none;
            border-radius: 8px;
            width: 40px;
            height: 40px;
            align-items: center;
            justify-content: center;
            font-size: 18px;
            cursor: pointer;
        }
        
        .close-sidebar {
            display: none;
            position: absolute;
            top: 15px;
            right: 15px;
            background: none;
            border: none;
            color: var(--sidebar-text);
            font-size: 24px;
            cursor: pointer;
            z-index: 1002;
        }
        
        /* Responsive Design */
        @media (max-width: 768px) {
            .dashboard-container {
                flex-direction: column;
            }
            
            .sidebar {
                width: 100%;
                padding: 16px;
                position: fixed;
                top: 0;
                left: -100%;
                height: 100vh;
                z-index: 1000;
                transition: left 0.3s ease;
            }
            
            .sidebar.active {
                left: 0;
            }
            
            .main-content {
                margin-left: 0;
            }
            
            .content {
                padding: 20px 15px;
            }
            
            .top-bar {
                padding: 15px;
                flex-direction: column;
                gap: 15px;
                align-items: flex-start;
            }
            
            .user-info {
                width: 100%;
                justify-content: space-between;
            }
            
            .mobile-menu-toggle {
                display: flex;
            }
            
            .close-sidebar {
                display: block;
            }
            
            .table-wrapper {
                overflow-x: auto;
                margin: 0 -15px;
                padding: 0 15px;
            }
            
            .table {
                min-width: 600px;
            }
            
            .modal-content {
                width: 95%;
                margin: 20px;
            }
        }
        
        @media (max-width: 480px) {
            .content {
                padding: 15px 10px;
            }
            
            .page-title {
                font-size: 24px;
            }
            
            .card {
                padding: 20px 15px;
            }
            
            .btn {
                width: 100%;
                justify-content: center;
            }
            
            .modal-footer {
                flex-direction: column;
            }
        }
    </style>
</head>
<body>
    <!-- Mobile Menu Toggle -->
    <button class="mobile-menu-toggle">
        <i class="fas fa-bars"></i>
    </button>

    <div class="dashboard-container">
        <!-- Sidebar Navigation -->
        <nav class="sidebar">
            <button class="close-sidebar">
                <i class="fas fa-times"></i>
            </button>
            <div class="brand">
                <div class="logo">DR</div>
                <div class="brand-text">DevResource</div>
            </div>
            <ul class="nav-links">
                <li class="nav-item">
                    <a href="/dashboard" class="nav-link {% if request.path == '/dashboard' %}active{% endif %}">
                        <i class="fas fa-chart-pie"></i>
                        <span>Dashboard</span>
                    </a>
                </li>
                <li class="nav-item">
                    <a href="/projects" class="nav-link {% if request.path == '/projects' %}active{% endif %}">
                        <i class="fas fa-project-diagram"></i>
                        <span>Projects</span>
                    </a>
                </li>
                <li class="nav-item">
                    <a href="/resources" class="nav-link {% if request.path == '/resources' %}active{% endif %}">
                        <i class="fas fa-users"></i>
                        <span>Resources</span>
                    </a>
                </li>
                <li class="nav-item">
                    <a href="/allocations" class="nav-link {% if request.path == '/allocations' %}active{% endif %}">
                        <i class="fas fa-tasks"></i>
                        <span>Allocations</span>
                    </a>
                </li>
                <li class="nav-item">
                    <a href="/reports" class="nav-link {% if request.path == '/reports' %}active{% endif %}">
                        <i class="fas fa-chart-bar"></i>
                        <span>Reports</span>
                    </a>
                </li>
                <li class="nav-item">
                    <a href="/my-tasks" class="nav-link {% if request.path == '/my-tasks' %}active{% endif %}">
                        <i class="fas fa-clipboard-list"></i>
                        <span>My Tasks</span>
                    </a>
                </li>
            </ul>
        </nav>

        <!-- Main Content -->
        <div class="main-content">
            <!-- Top Bar -->
            <header class="top-bar">
                <div id="breadcrumb">
                    <span class="breadcrumb-item">{% block breadcrumb %}Dashboard{% endblock %}</span>
                </div>
                <div class="user-info">
                    <div class="user-details">
                        <div class="user-name" id="user-name">Loading...</div>
                        <div class="user-role" id="user-role">Loading...</div>
                    </div>
                    <div class="avatar" id="user-avatar">JD</div>
                    <button class="logout-btn" id="logoutBtn">
                        <i class="fas fa-sign-out-alt"></i>
                        <span>Logout</span>
                    </button>
                </div>
            </header>

            <!-- Content Area -->
            <div class="content">
                {% block content %}{% endblock %}
            </div>
        </div>
    </div>

    <!-- Modal Structure -->
    <div id="modal" class="modal">
        <div class="modal-content">
            <div class="modal-header">
                <h3 id="modal-title">Modal Title</h3>
                <button class="close-modal">&times;</button>
            </div>
            <div class="modal-body" id="modal-body">
                <!-- Modal content will be inserted here -->
            </div>
            <div class="modal-footer" id="modal-footer">
                <!-- Modal footer buttons will be inserted here -->
            </div>
        </div>
    </div>

    <script>
        // Mobile menu functionality
        const mobileMenuToggle = document.querySelector('.mobile-menu-toggle');
        const sidebar = document.querySelector('.sidebar');
        const closeSidebar = document.querySelector('.close-sidebar');

        if (mobileMenuToggle) {
            mobileMenuToggle.addEventListener('click', () => {
                sidebar.classList.add('active');
            });
        }

        if (closeSidebar) {
            closeSidebar.addEventListener('click', () => {
                sidebar.classList.remove('active');
            });
        }

        // Close sidebar when clicking on a link
        document.querySelectorAll('.nav-link').forEach(link => {
            link.addEventListener('click', () => {
                if (window.innerWidth <= 768) {
                    sidebar.classList.remove('active');
                }
            });
        });

        // Close sidebar when clicking outside
        document.addEventListener('click', (e) => {
            if (window.innerWidth <= 768 && 
                sidebar.classList.contains('active') &&
                !sidebar.contains(e.target) &&
                !mobileMenuToggle.contains(e.target)) {
                sidebar.classList.remove('active');
            }
        });

        // Modal functionality
        const modal = document.getElementById('modal');
        const closeModal = document.querySelector('.close-modal');

        function showModal(title, body, footer = '') {
            document.getElementById('modal-title').textContent = title;
            document.getElementById('modal-body').innerHTML = body;
            document.getElementById('modal-footer').innerHTML = footer;
            modal.style.display = 'flex';
        }

        function hideModal() {
            modal.style.display = 'none';
        }

        if (closeModal) {
            closeModal.addEventListener('click', hideModal);
        }

        modal.addEventListener('click', (e) => {
            if (e.target === modal) {
                hideModal();
            }
        });

        // Load user data
        async function loadUserData() {
            try {
                const response = await fetch('/api/auth/me');
                if (response.ok) {
                    const data = await response.json();
                    if (data.success) {
                        const user = data.data;
                        document.getElementById('user-name').textContent = user.name;
                        document.getElementById('user-role').textContent = user.position + (user.isAdmin ? ' (Admin)' : '');
                        document.getElementById('user-avatar').textContent = 
                            user.name.split(' ').map(n => n[0]).join('').toUpperCase();
                        
                        // Show admin-only features for admin users
                        if (user.isAdmin) {
                            // Show all admin-only elements
                            document.querySelectorAll('.admin-only').forEach(el => {
                                el.style.display = 'block';
                            });
                            document.querySelectorAll('th.admin-only, td.admin-only').forEach(el => {
                                el.style.display = 'table-cell';
                            });
                        } else {
                            // Hide admin-only elements for regular users
                            document.querySelectorAll('.admin-only').forEach(el => {
                                el.style.display = 'none';
                            });
                            document.querySelectorAll('th.admin-only, td.admin-only').forEach(el => {
                                el.style.display = 'none';
                            });
                        }
                    } else {
                        window.location.href = '/';
                    }
                } else {
                    window.location.href = '/';
                }
            } catch (error) {
                console.error('Error loading user data:', error);
                window.location.href = '/';
            }
        }

        // Logout functionality
        document.getElementById('logoutBtn').addEventListener('click', async () => {
            await fetch('/api/auth/logout', { method: 'POST' });
            window.location.href = '/';
        });

        // Initialize when DOM is loaded
        document.addEventListener('DOMContentLoaded', loadUserData);
    </script>
    
    {% block scripts %}{% endblock %}
</body>
</html>
"""

# Individual page templates
DASH_HTML = BASE_TEMPLATE.replace('{% block content %}{% endblock %}', '''
<div class="page-header">
    <h1 class="page-title">Dashboard</h1>
    <p class="page-subtitle">Welcome back! Here's what's happening with your team today.</p>
</div>

<div class="stats-grid">
    <div class="card">
        <div class="stat-card">
            <div class="stat-icon projects-icon">
                <i class="fas fa-project-diagram"></i>
            </div>
            <div class="stat-value" id="total-projects">0</div>
            <div class="stat-label">Total Projects</div>
        </div>
    </div>
    <div class="card">
        <div class="stat-card">
            <div class="stat-icon team-icon">
                <i class="fas fa-users"></i>
            </div>
            <div class="stat-value" id="total-resources">0</div>
            <div class="stat-label">Team Members</div>
        </div>
    </div>
    <div class="card">
        <div class="stat-card">
            <div class="stat-icon utilization-icon">
                <i class="fas fa-chart-line"></i>
            </div>
            <div class="stat-value" id="avg-utilization">0%</div>
            <div class="stat-label">Avg Utilization</div>
        </div>
    </div>
    <div class="card">
        <div class="stat-card">
            <div class="stat-icon performance-icon">
                <i class="fas fa-star"></i>
            </div>
            <div class="stat-value" id="avg-performance">0%</div>
            <div class="stat-label">Avg Performance</div>
        </div>
    </div>
</div>

<div class="card">
    <div class="card-header">
        <h3>Potential Bottlenecks</h3>
    </div>
    <div id="bottlenecks-list">
        <!-- Bottlenecks will be populated by JavaScript -->
    </div>
</div>

<div class="content-grid">
    <div class="card">
        <div class="card-header">
            <h3>Recent Projects</h3>
            <a href="/projects" class="btn btn-sm btn-secondary">View All</a>
        </div>
        <div class="table-wrapper">
            <table class="table">
                <thead>
                    <tr>
                        <th>Project Name</th>
                        <th>Manager</th>
                        <th>Status</th>
                    </tr>
                </thead>
                <tbody id="recent-projects">
                    <!-- Projects will be populated by JavaScript -->
                </tbody>
            </table>
        </div>
    </div>
    
    <div class="card">
        <div class="card-header">
            <h3>Team Resources</h3>
            <a href="/resources" class="btn btn-sm btn-secondary">View All</a>
        </div>
        <div class="table-wrapper">
            <table class="table">
                <thead>
                    <tr>
                        <th>Name</th>
                        <th>Position</th>
                        <th>Availability</th>
                    </tr>
                </thead>
                <tbody id="team-resources">
                    <!-- Resources will be populated by JavaScript -->
                </tbody>
            </table>
        </div>
    </div>
</div>

<style>
.stats-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
    gap: 20px;
    margin-bottom: 32px;
}

.stat-card {
    text-align: center;
    padding: 20px;
}

.stat-icon {
    width: 60px;
    height: 60px;
    border-radius: 12px;
    display: flex;
    align-items: center;
    justify-content: center;
    margin: 0 auto 16px;
    font-size: 24px;
}

.projects-icon { background: rgba(108, 99, 255, 0.1); color: var(--primary); }
.team-icon { background: rgba(77, 208, 225, 0.1); color: var(--secondary); }
.utilization-icon { background: rgba(16, 185, 129, 0.1); color: var(--success); }
.performance-icon { background: rgba(245, 158, 11, 0.1); color: var(--warning); }

.stat-value {
    font-size: 32px;
    font-weight: 700;
    margin-bottom: 4px;
}

.stat-label {
    color: var(--muted);
    font-size: 14px;
}

.content-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 24px;
}

.card-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 20px;
}

.card-header h3 {
    margin: 0;
    font-size: 18px;
    font-weight: 600;
}

@media (max-width: 768px) {
    .stats-grid {
        grid-template-columns: 1fr;
    }
    
    .content-grid {
        grid-template-columns: 1fr;
    }
    
    .card-header {
        flex-direction: column;
        gap: 15px;
        align-items: flex-start;
    }
}
</style>

<script>
// Dashboard specific JavaScript
async function loadDashboardData() {
    try {
        // Load stats
        const statsResponse = await fetch('/api/resources/stats/utilization');
        if (statsResponse.ok) {
            const statsData = await statsResponse.json();
            if (statsData.success) {
                const stats = statsData.data;
                document.getElementById('total-projects').textContent = stats.totalProjects;
                document.getElementById('total-resources').textContent = stats.totalResources;
                document.getElementById('avg-utilization').textContent = stats.averageUtilization + '%';
                document.getElementById('avg-performance').textContent = stats.averagePerformance + '%';
            }
        }
        
        // Load recent projects
        const projectsResponse = await fetch('/api/projects');
        if (projectsResponse.ok) {
            const projectsData = await projectsResponse.json();
            if (projectsData.success) {
                const projects = projectsData.data.slice(0, 5);
                const projectsHtml = projects.map(project => `
                    <tr>
                        <td>${project.name}</td>
                        <td>${project.manager || 'N/A'}</td>
                        <td>
                            <span class="status-badge ${project.status === 'active' ? 'status-active' : 
                                                     project.status === 'completed' ? 'status-completed' : 'status-planning'}">
                                ${project.status.charAt(0).toUpperCase() + project.status.slice(1)}
                            </span>
                        </td>
                    </tr>
                `).join('');
                document.getElementById('recent-projects').innerHTML = projectsHtml;
            }
        }
        
        // Load team resources
        const resourcesResponse = await fetch('/api/resources');
        if (resourcesResponse.ok) {
            const resourcesData = await resourcesResponse.json();
            if (resourcesData.success) {
                const resources = resourcesData.data.slice(0, 5);
                const resourcesHtml = resources.map(resource => {
                    let availabilityClass = 'status-active';
                    if (resource.availability <= 20) availabilityClass = 'status-completed';
                    else if (resource.availability <= 50) availabilityClass = 'status-planning';
                    
                    return `
                        <tr>
                            <td>${resource.name}</td>
                            <td>${resource.position}</td>
                            <td>
                                <span class="status-badge ${availabilityClass}">
                                    ${resource.availability}%
                                </span>
                            </td>
                        </tr>
                    `;
                }).join('');
                document.getElementById('team-resources').innerHTML = resourcesHtml;
            }
        }
        
        // Load bottlenecks
        await loadBottlenecks();
    } catch (error) {
        console.error('Error loading dashboard data:', error);
    }
}

async function loadBottlenecks() {
    try {
        const [workloadResponse, skillsResponse] = await Promise.all([
            fetch('/api/workload/balance'),
            fetch('/api/performance/optimization')
        ]);
        
        let bottlenecks = [];
        
        if (workloadResponse.ok) {
            const workloadData = await workloadResponse.json();
            if (workloadData.success) {
                const overloaded = workloadData.data.workloadData.filter(w => w.status === 'overloaded');
                if (overloaded.length > 0) {
                    bottlenecks.push({
                        type: 'workload',
                        message: `${overloaded.length} team members are overloaded`,
                        severity: 'high'
                    });
                }
                
                const underutilized = workloadData.data.workloadData.filter(w => w.status === 'underutilized');
                if (underutilized.length > 0) {
                    bottlenecks.push({
                        type: 'utilization',
                        message: `${underutilized.length} team members are underutilized`,
                        severity: 'medium'
                    });
                }
            }
        }
        
        if (skillsResponse.ok) {
            const skillsData = await skillsResponse.json();
            if (skillsData.success && skillsData.data.suggestions.length > 0) {
                const skillGaps = skillsData.data.suggestions.filter(s => s.type === 'skill_gap');
                if (skillGaps.length > 0) {
                    bottlenecks.push({
                        type: 'skills',
                        message: `${skillGaps.length} projects have skill gaps`,
                        severity: 'high'
                    });
                }
            }
        }
        
        renderBottlenecks(bottlenecks);
    } catch (error) {
        console.error('Error loading bottlenecks:', error);
    }
}

function renderBottlenecks(bottlenecks) {
    const container = document.getElementById('bottlenecks-list');
    
    if (bottlenecks.length === 0) {
        container.innerHTML = `
            <div style="text-align: center; padding: 20px; color: var(--muted);">
                <i class="fas fa-check-circle" style="font-size: 24px; margin-bottom: 8px;"></i>
                <p>No major bottlenecks detected</p>
            </div>
        `;
        return;
    }
    
    container.innerHTML = bottlenecks.map(bottleneck => {
        let icon = 'fa-exclamation-triangle';
        let color = 'var(--warning)';
        
        if (bottleneck.severity === 'high') {
            icon = 'fa-exclamation-circle';
            color = 'var(--danger)';
        }
        
        return `
            <div style="display: flex; align-items: center; gap: 12px; padding: 12px; border-left: 4px solid ${color}; background: rgba(239, 68, 68, 0.05); margin-bottom: 8px; border-radius: 4px;">
                <i class="fas ${icon}" style="color: ${color};"></i>
                <div>
                    <div style="font-weight: 500;">${bottleneck.message}</div>
                    <div style="font-size: 12px; color: var(--muted); text-transform: capitalize;">${bottleneck.type} issue</div>
                </div>
            </div>
        `;
    }).join('');
}

document.addEventListener('DOMContentLoaded', loadDashboardData);
</script>
''').replace('{% block title %}DevResource{% endblock %}', 'Dashboard — DevResource')

# Projects page with full CRUD
PROJECTS_HTML = BASE_TEMPLATE.replace('{% block content %}{% endblock %}', '''
<div class="page-header">
    <div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 24px;">
        <div>
            <h1 class="page-title">Projects</h1>
            <p class="page-subtitle">Manage and track all your projects in one place</p>
        </div>
        <button class="btn btn-primary admin-only" id="new-project-btn" style="display: none;">
            <i class="fas fa-plus"></i>
            New Project
        </button>
    </div>
</div>

<div class="card">
    <div class="search-filter-bar">
        <div class="search-box">
            <i class="fas fa-search"></i>
            <input type="text" id="project-search" placeholder="Search projects...">
        </div>
        <select class="select" id="status-filter">
            <option value="">All Status</option>
            <option value="active">Active</option>
            <option value="completed">Completed</option>
            <option value="planning">Planning</option>
        </select>
    </div>
    
    <div class="table-wrapper">
        <table class="table">
            <thead>
                <tr>
                    <th>Project Name</th>
                    <th>Manager</th>
                    <th>Start Date</th>
                    <th>End Date</th>
                    <th>Status</th>
                    <th>Priority</th>
                    <th class="admin-only" style="display: none;">Actions</th>
                </tr>
            </thead>
            <tbody id="projects-table">
                <!-- Projects will be populated by JavaScript -->
            </tbody>
        </table>
    </div>
</div>

<style>
.search-filter-bar {
    display: flex;
    gap: 16px;
    margin-bottom: 24px;
    align-items: center;
}

.search-box {
    flex: 1;
    position: relative;
}

.search-box input {
    width: 100%;
    padding: 12px 16px 12px 40px;
    border: 1px solid var(--border);
    border-radius: 8px;
    background: var(--card-bg);
}

.search-box i {
    position: absolute;
    left: 16px;
    top: 50%;
    transform: translateY(-50%);
    color: var(--muted);
}

@media (max-width: 768px) {
    .search-filter-bar {
        flex-direction: column;
        gap: 12px;
    }
    
    .search-box {
        width: 100%;
    }
}
</style>

<script>
// Projects page JavaScript
let projects = [];
let skills = [];

async function loadSkills() {
    try {
        const response = await fetch('/api/skills');
        if (response.ok) {
            const data = await response.json();
            if (data.success) {
                skills = data.data;
            }
        }
    } catch (error) {
        console.error('Error loading skills:', error);
    }
}

async function loadProjects() {
    try {
        const response = await fetch('/api/projects');
        if (response.ok) {
            const data = await response.json();
            if (data.success) {
                projects = data.data;
                renderProjectsTable();
            }
        }
    } catch (error) {
        console.error('Error loading projects:', error);
    }
}

function renderProjectsTable() {
    const searchTerm = document.getElementById('project-search').value.toLowerCase();
    const statusFilter = document.getElementById('status-filter').value;
    
    let filteredProjects = projects.filter(project => {
        const matchesSearch = project.name.toLowerCase().includes(searchTerm) ||
                            (project.manager && project.manager.toLowerCase().includes(searchTerm));
        const matchesStatus = !statusFilter || project.status === statusFilter;
        return matchesSearch && matchesStatus;
    });
    
    const tableBody = document.getElementById('projects-table');
    tableBody.innerHTML = filteredProjects.map(project => `
        <tr>
            <td>
                <div style="font-weight: 600;">${project.name}</div>
                <div style="font-size: 12px; color: var(--muted);">${project.description || 'No description'}</div>
            </td>
            <td>${project.manager || 'N/A'}</td>
            <td>${project.startDate ? new Date(project.startDate).toLocaleDateString() : 'N/A'}</td>
            <td>${project.endDate ? new Date(project.endDate).toLocaleDateString() : 'N/A'}</td>
            <td>
                <span class="status-badge ${project.status === 'active' ? 'status-active' : 
                                         project.status === 'completed' ? 'status-completed' : 'status-planning'}">
                    ${project.status.charAt(0).toUpperCase() + project.status.slice(1)}
                </span>
            </td>
            <td>
                <span style="display: inline-block; width: 20px; height: 20px; border-radius: 50%; 
                            background: ${project.priority >= 4 ? '#ef4444' : project.priority >= 3 ? '#f59e0b' : '#10b981'}; 
                            color: white; text-align: center; line-height: 20px; font-size: 12px;">
                    ${project.priority}
                </span>
            </td>
            <td class="admin-only" style="display: none;">
                <div style="display: flex; gap: 8px;">
                    <button class="btn btn-sm btn-secondary" onclick="editProject(${project.id})">
                        <i class="fas fa-edit"></i>
                    </button>
                    <button class="btn btn-sm btn-primary" onclick="viewProject(${project.id})">
                        <i class="fas fa-eye"></i>
                    </button>
                    <button class="btn btn-sm btn-danger" onclick="deleteProject(${project.id})">
                        <i class="fas fa-trash"></i>
                    </button>
                </div>
            </td>
        </tr>
    `).join('');
}

// Event listeners for search and filter
document.getElementById('project-search').addEventListener('input', renderProjectsTable);
document.getElementById('status-filter').addEventListener('change', renderProjectsTable);

// New project button
document.getElementById('new-project-btn').addEventListener('click', () => {
    showProjectForm();
});

function showProjectForm(project = null) {
    const isEdit = !!project;
    const title = isEdit ? 'Edit Project' : 'Create New Project';
    
    const skillsOptions = skills.map(skill => 
        `<option value="${skill.name}" ${project && project.requiredSkills.includes(skill.name) ? 'selected' : ''}>${skill.name} (${skill.category})</option>`
    ).join('');
    
    const body = `
        <form id="projectForm">
            <div class="form-group">
                <label for="projectName">Project Name *</label>
                <input type="text" id="projectName" class="input" value="${project ? project.name : ''}" required>
            </div>
            <div class="form-group">
                <label for="projectManager">Manager</label>
                <input type="text" id="projectManager" class="input" value="${project ? project.manager : ''}">
            </div>
            <div class="form-group">
                <label for="projectDescription">Description</label>
                <textarea id="projectDescription" class="input" rows="3">${project ? project.description : ''}</textarea>
            </div>
            <div class="form-group">
                <label for="projectStartDate">Start Date</label>
                <input type="date" id="projectStartDate" class="input" value="${project && project.startDate ? project.startDate.split('T')[0] : ''}">
            </div>
            <div class="form-group">
                <label for="projectEndDate">End Date</label>
                <input type="date" id="projectEndDate" class="input" value="${project && project.endDate ? project.endDate.split('T')[0] : ''}">
            </div>
            <div class="form-group">
                <label for="projectStatus">Status</label>
                <select id="projectStatus" class="select">
                    <option value="planning" ${project && project.status === 'planning' ? 'selected' : ''}>Planning</option>
                    <option value="active" ${(!project || project.status === 'active') ? 'selected' : ''}>Active</option>
                    <option value="completed" ${project && project.status === 'completed' ? 'selected' : ''}>Completed</option>
                </select>
            </div>
            <div class="form-group">
                <label for="projectPriority">Priority (1-5)</label>
                <select id="projectPriority" class="select">
                    <option value="1" ${project && project.priority === 1 ? 'selected' : ''}>1 - Low</option>
                    <option value="2" ${project && project.priority === 2 ? 'selected' : ''}>2 - Medium</option>
                    <option value="3" ${(!project || project.priority === 3) ? 'selected' : ''}>3 - High</option>
                    <option value="4" ${project && project.priority === 4 ? 'selected' : ''}>4 - Urgent</option>
                    <option value="5" ${project && project.priority === 5 ? 'selected' : ''}>5 - Critical</option>
                </select>
            </div>
            <div class="form-group">
                <label for="projectComplexity">Complexity (1-5)</label>
                <select id="projectComplexity" class="select">
                    <option value="1" ${project && project.complexity === 1 ? 'selected' : ''}>1 - Very Simple</option>
                    <option value="2" ${project && project.complexity === 2 ? 'selected' : ''}>2 - Simple</option>
                    <option value="3" ${(!project || project.complexity === 3) ? 'selected' : ''}>3 - Moderate</option>
                    <option value="4" ${project && project.complexity === 4 ? 'selected' : ''}>4 - Complex</option>
                    <option value="5" ${project && project.complexity === 5 ? 'selected' : ''}>5 - Very Complex</option>
                </select>
            </div>
            <div class="form-group">
                <label for="projectSkills">Required Skills</label>
                <select id="projectSkills" class="select" multiple style="height: 120px;">
                    ${skillsOptions}
                </select>
                <div style="font-size: 12px; color: var(--muted); margin-top: 4px;">Hold Ctrl/Cmd to select multiple skills</div>
            </div>
        </form>
    `;
    
    const footer = `
        <button type="button" class="btn btn-secondary" onclick="hideModal()">Cancel</button>
        <button type="button" class="btn btn-primary" onclick="saveProject(${project ? project.id : 'null'})">
            ${isEdit ? 'Update' : 'Create'} Project
        </button>
    `;
    
    showModal(title, body, footer);
}

async function saveProject(projectId) {
    const form = document.getElementById('projectForm');
    if (!form.checkValidity()) {
        form.reportValidity();
        return;
    }
    
    const projectData = {
        name: document.getElementById('projectName').value,
        manager: document.getElementById('projectManager').value,
        description: document.getElementById('projectDescription').value,
        startDate: document.getElementById('projectStartDate').value,
        endDate: document.getElementById('projectEndDate').value,
        status: document.getElementById('projectStatus').value,
        priority: parseInt(document.getElementById('projectPriority').value),
        complexity: parseInt(document.getElementById('projectComplexity').value),
        requiredSkills: Array.from(document.getElementById('projectSkills').selectedOptions).map(opt => opt.value)
    };
    
    try {
        const url = projectId ? `/api/projects/${projectId}` : '/api/projects';
        const method = projectId ? 'PUT' : 'POST';
        
        const response = await fetch(url, {
            method: method,
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(projectData)
        });
        
        const data = await response.json();
        
        if (data.success) {
            hideModal();
            loadProjects(); // Reload the projects
        } else {
            alert('Error: ' + data.message);
        }
    } catch (error) {
        console.error('Error saving project:', error);
        alert('Error saving project');
    }
}

// Project actions
function editProject(projectId) {
    const project = projects.find(p => p.id === projectId);
    if (project) {
        showProjectForm(project);
    }
}

function viewProject(projectId) {
    const project = projects.find(p => p.id === projectId);
    if (project) {
        const skillsList = project.requiredSkills.map(skill => `<li>${skill}</li>`).join('');
        const body = `
            <div>
                <h4>${project.name}</h4>
                <p><strong>Manager:</strong> ${project.manager || 'N/A'}</p>
                <p><strong>Description:</strong> ${project.description || 'No description'}</p>
                <p><strong>Status:</strong> <span class="status-badge ${project.status === 'active' ? 'status-active' : 'status-completed'}">${project.status}</span></p>
                <p><strong>Priority:</strong> ${project.priority}/5</p>
                <p><strong>Complexity:</strong> ${project.complexity}/5</p>
                <p><strong>Start Date:</strong> ${project.startDate ? new Date(project.startDate).toLocaleDateString() : 'N/A'}</p>
                <p><strong>End Date:</strong> ${project.endDate ? new Date(project.endDate).toLocaleDateString() : 'N/A'}</p>
                <p><strong>Required Skills:</strong></p>
                <ul>${skillsList || '<li>No skills specified</li>'}</ul>
            </div>
        `;
        
        const footer = `
            <button type="button" class="btn btn-primary" onclick="hideModal()">Close</button>
        `;
        
        showModal('Project Details', body, footer);
    }
}

async function deleteProject(projectId) {
    if (confirm('Are you sure you want to delete this project?')) {
        try {
            const response = await fetch(`/api/projects/${projectId}`, {
                method: 'DELETE'
            });
            
            const data = await response.json();
            
            if (data.success) {
                loadProjects(); // Reload the projects
            } else {
                alert('Error: ' + data.message);
            }
        } catch (error) {
            console.error('Error deleting project:', error);
            alert('Error deleting project');
        }
    }
}

document.addEventListener('DOMContentLoaded', () => {
    loadSkills();
    loadProjects();
});
</script>
''').replace('{% block title %}DevResource{% endblock %}', 'Projects — DevResource')

# Resources page with full CRUD
RESOURCES_HTML = BASE_TEMPLATE.replace('{% block content %}{% endblock %}', '''
<div class="page-header">
    <div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 24px;">
        <div>
            <h1 class="page-title">Team Resources</h1>
            <p class="page-subtitle">Manage your team members and their allocations</p>
        </div>
        <button class="btn btn-primary admin-only" id="new-resource-btn" style="display: none;">
            <i class="fas fa-user-plus"></i>
            Add Resource
        </button>
    </div>
</div>

<div class="stats-grid">
    <div class="card">
        <div class="stat-card">
            <div class="stat-icon team-icon">
                <i class="fas fa-users"></i>
            </div>
            <div class="stat-value" id="total-resources">0</div>
            <div class="stat-label">Total Resources</div>
        </div>
    </div>
    <div class="card">
        <div class="stat-card">
            <div class="stat-icon utilization-icon">
                <i class="fas fa-chart-line"></i>
            </div>
            <div class="stat-value" id="avg-utilization">0%</div>
            <div class="stat-label">Avg Utilization</div>
        </div>
    </div>
    <div class="card">
        <div class="stat-card">
            <div class="stat-icon projects-icon">
                <i class="fas fa-check-circle"></i>
            </div>
            <div class="stat-value" id="available-resources">0</div>
            <div class="stat-label">Available</div>
        </div>
    </div>
    <div class="card">
        <div class="stat-card">
            <div class="stat-icon issues-icon">
                <i class="fas fa-exclamation-triangle"></i>
            </div>
            <div class="stat-value" id="overallocated-resources">0</div>
            <div class="stat-label">Overallocated</div>
        </div>
    </div>
</div>

<div class="card">
    <div class="search-filter-bar">
        <div class="search-box">
            <i class="fas fa-search"></i>
            <input type="text" id="resource-search" placeholder="Search resources...">
        </div>
        <select class="select" id="department-filter">
            <option value="">All Departments</option>
            <option value="Development">Development</option>
            <option value="Design">Design</option>
            <option value="Management">Management</option>
            <option value="Data Science">Data Science</option>
        </select>
    </div>
    
    <div class="table-wrapper">
        <table class="table">
            <thead>
                <tr>
                    <th>Name</th>
                    <th>Position</th>
                    <th>Department</th>
                    <th>Availability</th>
                    <th>Performance</th>
                    <th>Current Project</th>
                    <th class="admin-only" style="display: none;">Actions</th>
                </tr>
            </thead>
            <tbody id="resources-table">
                <!-- Resources will be populated by JavaScript -->
            </tbody>
        </table>
    </div>
</div>

<style>
.stats-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
    gap: 20px;
    margin-bottom: 32px;
}

.issues-icon {
    background: rgba(239, 68, 68, 0.1);
    color: var(--danger);
}

@media (max-width: 768px) {
    .stats-grid {
        grid-template-columns: 1fr 1fr;
    }
}

@media (max-width: 480px) {
    .stats-grid {
        grid-template-columns: 1fr;
    }
}
</style>

<script>
// Resources page JavaScript
let resources = [];
let skills = [];

async function loadSkills() {
    try {
        const response = await fetch('/api/skills');
        if (response.ok) {
            const data = await response.json();
            if (data.success) {
                skills = data.data;
            }
        }
    } catch (error) {
        console.error('Error loading skills:', error);
    }
}

async function loadResources() {
    try {
        const [resourcesResponse, statsResponse] = await Promise.all([
            fetch('/api/resources'),
            fetch('/api/resources/stats/utilization')
        ]);
        
        if (resourcesResponse.ok) {
            const data = await resourcesResponse.json();
            if (data.success) {
                resources = data.data;
                renderResourcesTable();
            }
        }
        
        if (statsResponse.ok) {
            const statsData = await statsResponse.json();
            if (statsData.success) {
                const stats = statsData.data;
                document.getElementById('total-resources').textContent = stats.totalResources;
                document.getElementById('avg-utilization').textContent = stats.averageUtilization + '%';
                document.getElementById('available-resources').textContent = stats.availableResources;
                document.getElementById('overallocated-resources').textContent = stats.overallocated;
            }
        }
    } catch (error) {
        console.error('Error loading resources:', error);
    }
}

function renderResourcesTable() {
    const searchTerm = document.getElementById('resource-search').value.toLowerCase();
    const departmentFilter = document.getElementById('department-filter').value;
    
    let filteredResources = resources.filter(resource => {
        const matchesSearch = resource.name.toLowerCase().includes(searchTerm) ||
                            resource.position.toLowerCase().includes(searchTerm) ||
                            (resource.email && resource.email.toLowerCase().includes(searchTerm));
        const matchesDepartment = !departmentFilter || resource.department === departmentFilter;
        return matchesSearch && matchesDepartment;
    });
    
    const tableBody = document.getElementById('resources-table');
    tableBody.innerHTML = filteredResources.map(resource => {
        let availabilityClass = 'status-active';
        if (resource.availability <= 20) availabilityClass = 'status-completed';
        else if (resource.availability <= 50) availabilityClass = 'status-planning';
        
        let performanceClass = 'status-active';
        if (resource.performanceScore >= 90) performanceClass = 'status-active';
        else if (resource.performanceScore >= 70) performanceClass = 'status-planning';
        else performanceClass = 'status-completed';
        
        return `
            <tr>
                <td>
                    <div style="font-weight: 600;">${resource.name}</div>
                    <div style="font-size: 12px; color: var(--muted);">${resource.email || 'No email'}</div>
                </td>
                <td>${resource.position}</td>
                <td>${resource.department || 'N/A'}</td>
                <td>
                    <span class="status-badge ${availabilityClass}">
                        ${resource.availability}%
                    </span>
                </td>
                <td>
                    <span class="status-badge ${performanceClass}">
                        ${resource.performanceScore}%
                    </span>
                </td>
                <td>${resource.currentProject || 'Not assigned'}</td>
                <td class="admin-only" style="display: none;">
                    <div style="display: flex; gap: 8px;">
                        <button class="btn btn-sm btn-secondary" onclick="editResource(${resource.id})">
                            <i class="fas fa-edit"></i>
                        </button>
                        <button class="btn btn-sm btn-primary" onclick="viewResource(${resource.id})">
                            <i class="fas fa-eye"></i>
                        </button>
                        <button class="btn btn-sm btn-danger" onclick="deleteResource(${resource.id})">
                            <i class="fas fa-trash"></i>
                        </button>
                    </div>
                </td>
            </tr>
        `;
    }).join('');
}

// Event listeners
document.getElementById('resource-search').addEventListener('input', renderResourcesTable);
document.getElementById('department-filter').addEventListener('change', renderResourcesTable);

document.getElementById('new-resource-btn').addEventListener('click', () => {
    showResourceForm();
});

function showResourceForm(resource = null) {
    const isEdit = !!resource;
    const title = isEdit ? 'Edit Resource' : 'Add New Resource';
    
    const skillsOptions = skills.map(skill => 
        `<option value="${skill.name}" ${resource && resource.skills.includes(skill.name) ? 'selected' : ''}>${skill.name} (${skill.category})</option>`
    ).join('');
    
    const body = `
        <form id="resourceForm">
            <div class="form-group">
                <label for="resourceName">Name *</label>
                <input type="text" id="resourceName" class="input" value="${resource ? resource.name : ''}" required>
            </div>
            <div class="form-group">
                <label for="resourcePosition">Position *</label>
                <input type="text" id="resourcePosition" class="input" value="${resource ? resource.position : ''}" required>
            </div>
            <div class="form-group">
                <label for="resourceDepartment">Department</label>
                <select id="resourceDepartment" class="select">
                    <option value="">Select Department</option>
                    <option value="Development" ${resource && resource.department === 'Development' ? 'selected' : ''}>Development</option>
                    <option value="Design" ${resource && resource.department === 'Design' ? 'selected' : ''}>Design</option>
                    <option value="Management" ${resource && resource.department === 'Management' ? 'selected' : ''}>Management</option>
                    <option value="Data Science" ${resource && resource.department === 'Data Science' ? 'selected' : ''}>Data Science</option>
                    <option value="QA" ${resource && resource.department === 'QA' ? 'selected' : ''}>QA</option>
                    <option value="DevOps" ${resource && resource.department === 'DevOps' ? 'selected' : ''}>DevOps</option>
                </select>
            </div>
            <div class="form-group">
                <label for="resourceEmail">Email</label>
                <input type="email" id="resourceEmail" class="input" value="${resource ? resource.email : ''}">
            </div>
            <div class="form-group">
                <label for="resourcePhone">Phone</label>
                <input type="tel" id="resourcePhone" class="input" value="${resource ? resource.phone : ''}">
            </div>
            <div class="form-group">
                <label for="resourceAvailability">Availability (%)</label>
                <input type="number" id="resourceAvailability" class="input" min="0" max="100" value="${resource ? resource.availability : 100}">
            </div>
            <div class="form-group">
                <label for="resourcePerformance">Performance Score (0-100)</label>
                <input type="number" id="resourcePerformance" class="input" min="0" max="100" value="${resource ? resource.performanceScore : 80}">
            </div>
            <div class="form-group">
                <label for="resourceHourlyRate">Hourly Rate ($)</label>
                <input type="number" id="resourceHourlyRate" class="input" step="0.01" min="0" value="${resource ? resource.hourlyRate : 50}">
            </div>
            <div class="form-group">
                <label for="resourceMaxHours">Max Hours Per Week</label>
                <input type="number" id="resourceMaxHours" class="input" min="1" max="168" value="${resource ? resource.maxHoursPerWeek : 40}">
            </div>
            <div class="form-group">
                <label for="resourceSkills">Skills</label>
                <select id="resourceSkills" class="select" multiple style="height: 120px;">
                    ${skillsOptions}
                </select>
                <div style="font-size: 12px; color: var(--muted); margin-top: 4px;">Hold Ctrl/Cmd to select multiple skills</div>
            </div>
        </form>
    `;
    
    const footer = `
        <button type="button" class="btn btn-secondary" onclick="hideModal()">Cancel</button>
        <button type="button" class="btn btn-primary" onclick="saveResource(${resource ? resource.id : 'null'})">
            ${isEdit ? 'Update' : 'Create'} Resource
        </button>
    `;
    
    showModal(title, body, footer);
}

async function saveResource(resourceId) {
    const form = document.getElementById('resourceForm');
    if (!form.checkValidity()) {
        form.reportValidity();
        return;
    }
    
    const resourceData = {
        name: document.getElementById('resourceName').value,
        position: document.getElementById('resourcePosition').value,
        department: document.getElementById('resourceDepartment').value,
        email: document.getElementById('resourceEmail').value,
        phone: document.getElementById('resourcePhone').value,
        availability: parseInt(document.getElementById('resourceAvailability').value),
        performanceScore: parseInt(document.getElementById('resourcePerformance').value),
        hourlyRate: parseFloat(document.getElementById('resourceHourlyRate').value),
        maxHoursPerWeek: parseInt(document.getElementById('resourceMaxHours').value),
        skills: Array.from(document.getElementById('resourceSkills').selectedOptions).map(opt => opt.value)
    };
    
    try {
        const url = resourceId ? `/api/resources/${resourceId}` : '/api/resources';
        const method = resourceId ? 'PUT' : 'POST';
        
        const response = await fetch(url, {
            method: method,
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(resourceData)
        });
        
        const data = await response.json();
        
        if (data.success) {
            hideModal();
            loadResources(); // Reload the resources
        } else {
            alert('Error: ' + data.message);
        }
    } catch (error) {
        console.error('Error saving resource:', error);
        alert('Error saving resource');
    }
}

function viewResource(resourceId) {
    const resource = resources.find(r => r.id === resourceId);
    if (resource) {
        const skillsList = resource.skills.map(skill => `<li>${skill}</li>`).join('');
        const body = `
            <div>
                <h4>${resource.name}</h4>
                <p><strong>Position:</strong> ${resource.position}</p>
                <p><strong>Department:</strong> ${resource.department || 'N/A'}</p>
                <p><strong>Email:</strong> ${resource.email || 'N/A'}</p>
                <p><strong>Phone:</strong> ${resource.phone || 'N/A'}</p>
                <p><strong>Availability:</strong> ${resource.availability}%</p>
                <p><strong>Performance Score:</strong> ${resource.performanceScore}%</p>
                <p><strong>Hourly Rate:</strong> $${resource.hourlyRate}</p>
                <p><strong>Max Hours/Week:</strong> ${resource.maxHoursPerWeek}</p>
                <p><strong>Current Project:</strong> ${resource.currentProject || 'Not assigned'}</p>
                <p><strong>Skills:</strong></p>
                <ul>${skillsList || '<li>No skills specified</li>'}</ul>
            </div>
        `;
        
        const footer = `
            <button type="button" class="btn btn-primary" onclick="hideModal()">Close</button>
        `;
        
        showModal('Resource Details', body, footer);
    }
}

function editResource(resourceId) {
    const resource = resources.find(r => r.id === resourceId);
    if (resource) {
        showResourceForm(resource);
    }
}

async function deleteResource(resourceId) {
    if (confirm('Are you sure you want to delete this resource?')) {
        try {
            const response = await fetch(`/api/resources/${resourceId}`, {
                method: 'DELETE'
            });
            
            const data = await response.json();
            
            if (data.success) {
                loadResources(); // Reload the resources
            } else {
                alert('Error: ' + data.message);
            }
        } catch (error) {
            console.error('Error deleting resource:', error);
            alert('Error deleting resource');
        }
    }
}

document.addEventListener('DOMContentLoaded', () => {
    loadSkills();
    loadResources();
});
</script>
''').replace('{% block title %}DevResource{% endblock %}', 'Resources — DevResource')

# Allocations page with full CRUD
ALLOCATIONS_HTML = BASE_TEMPLATE.replace('{% block content %}{% endblock %}', '''
<div class="page-header">
    <div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 24px;">
        <div>
            <h1 class="page-title">Resource Allocations</h1>
            <p class="page-subtitle">Manage resource assignments to projects</p>
        </div>
        <button class="btn btn-primary admin-only" id="new-allocation-btn" style="display: none;">
            <i class="fas fa-link"></i>
            New Allocation
        </button>
    </div>
</div>

<div class="card">
    <div class="table-wrapper">
        <table class="table">
            <thead>
                <tr>
                    <th>Resource</th>
                    <th>Project</th>
                    <th>Role</th>
                    <th>Hours/Week</th>
                    <th>Start Date</th>
                    <th>End Date</th>
                    <th>Status</th>
                    <th class="admin-only" style="display: none;">Actions</th>
                </tr>
            </thead>
            <tbody id="allocations-table">
                <!-- Allocations will be populated by JavaScript -->
            </tbody>
        </table>
    </div>
</div>

<script>
// Allocations page JavaScript
let allocations = [];
let resources = [];
let projects = [];

async function loadResourcesAndProjects() {
    try {
        const [resourcesResponse, projectsResponse] = await Promise.all([
            fetch('/api/resources'),
            fetch('/api/projects')
        ]);
        
        if (resourcesResponse.ok) {
            const data = await resourcesResponse.json();
            if (data.success) {
                resources = data.data;
            }
        }
        
        if (projectsResponse.ok) {
            const data = await projectsResponse.json();
            if (data.success) {
                projects = data.data;
            }
        }
    } catch (error) {
        console.error('Error loading data:', error);
    }
}

async function loadAllocations() {
    try {
        const response = await fetch('/api/allocations');
        if (response.ok) {
            const data = await response.json();
            if (data.success) {
                allocations = data.data;
                renderAllocationsTable();
            }
        }
    } catch (error) {
        console.error('Error loading allocations:', error);
    }
}

function renderAllocationsTable() {
    const tableBody = document.getElementById('allocations-table');
    tableBody.innerHTML = allocations.map(allocation => `
        <tr>
            <td>
                <div style="font-weight: 600;">${allocation.resourceName}</div>
                <div style="font-size: 12px; color: var(--muted);">${allocation.resourcePosition}</div>
            </td>
            <td>${allocation.projectName}</td>
            <td>${allocation.role}</td>
            <td>${allocation.hoursPerWeek}h</td>
            <td>${new Date(allocation.startDate).toLocaleDateString()}</td>
            <td>${new Date(allocation.endDate).toLocaleDateString()}</td>
            <td>
                <span class="status-badge ${allocation.status === 'active' ? 'status-active' : 'status-completed'}">
                    ${allocation.status.charAt(0).toUpperCase() + allocation.status.slice(1)}
                </span>
            </td>
            <td class="admin-only" style="display: none;">
                <div style="display: flex; gap: 8px;">
                    <button class="btn btn-sm btn-secondary" onclick="editAllocation(${allocation.id})">
                        <i class="fas fa-edit"></i>
                    </button>
                    <button class="btn btn-sm btn-danger" onclick="deleteAllocation(${allocation.id})">
                        <i class="fas fa-trash"></i>
                    </button>
                </div>
            </td>
        </tr>
    `).join('');
}

document.getElementById('new-allocation-btn').addEventListener('click', () => {
    showAllocationForm();
});

function showAllocationForm(allocation = null) {
    const isEdit = !!allocation;
    const title = isEdit ? 'Edit Allocation' : 'Create New Allocation';
    
    const resourcesOptions = resources.map(resource => 
        `<option value="${resource.id}" ${allocation && allocation.resourceId === resource.id ? 'selected' : ''}>${resource.name} - ${resource.position}</option>`
    ).join('');
    
    const projectsOptions = projects.map(project => 
        `<option value="${project.id}" ${allocation && allocation.projectId === project.id ? 'selected' : ''}>${project.name}</option>`
    ).join('');
    
    const body = `
        <form id="allocationForm">
            <div class="form-group">
                <label for="allocationResource">Resource *</label>
                <select id="allocationResource" class="select" required>
                    <option value="">Select Resource</option>
                    ${resourcesOptions}
                </select>
            </div>
            <div class="form-group">
                <label for="allocationProject">Project *</label>
                <select id="allocationProject" class="select" required>
                    <option value="">Select Project</option>
                    ${projectsOptions}
                </select>
            </div>
            <div class="form-group">
                <label for="allocationRole">Role *</label>
                <input type="text" id="allocationRole" class="input" value="${allocation ? allocation.role : ''}" required>
            </div>
            <div class="form-group">
                <label for="allocationTaskDescription">Task Description</label>
                <textarea id="allocationTaskDescription" class="input" rows="3" placeholder="Describe the specific tasks for this allocation">${allocation ? allocation.taskDescription || '' : ''}</textarea>
            </div>
            <div class="form-group">
                <label for="allocationHours">Hours Per Week *</label>
                <input type="number" id="allocationHours" class="input" min="1" max="168" value="${allocation ? allocation.hoursPerWeek : ''}" required>
            </div>
            <div class="form-group">
                <label for="allocationStartDate">Start Date *</label>
                <input type="date" id="allocationStartDate" class="input" value="${allocation ? allocation.startDate.split('T')[0] : ''}" required>
            </div>
            <div class="form-group">
                <label for="allocationEndDate">End Date *</label>
                <input type="date" id="allocationEndDate" class="input" value="${allocation ? allocation.endDate.split('T')[0] : ''}" required>
            </div>
            <div class="form-group">
                <label for="allocationStatus">Status</label>
                <select id="allocationStatus" class="select">
                    <option value="active" ${(!allocation || allocation.status === 'active') ? 'selected' : ''}>Active</option>
                    <option value="completed" ${allocation && allocation.status === 'completed' ? 'selected' : ''}>Completed</option>
                </select>
            </div>
        </form>
    `;
    
    const footer = `
        <button type="button" class="btn btn-secondary" onclick="hideModal()">Cancel</button>
        <button type="button" class="btn btn-primary" onclick="saveAllocation(${allocation ? allocation.id : 'null'})">
            ${isEdit ? 'Update' : 'Create'} Allocation
        </button>
    `;
    
    showModal(title, body, footer);
}

async function saveAllocation(allocationId) {
    const form = document.getElementById('allocationForm');
    if (!form.checkValidity()) {
        form.reportValidity();
        return;
    }
    
    const allocationData = {
        resourceId: parseInt(document.getElementById('allocationResource').value),
        projectId: parseInt(document.getElementById('allocationProject').value),
        role: document.getElementById('allocationRole').value,
        taskDescription: document.getElementById('allocationTaskDescription').value,
        hoursPerWeek: parseInt(document.getElementById('allocationHours').value),
        startDate: document.getElementById('allocationStartDate').value,
        endDate: document.getElementById('allocationEndDate').value,
        status: document.getElementById('allocationStatus').value
    };
    
    try {
        const url = allocationId ? `/api/allocations/${allocationId}` : '/api/allocations';
        const method = allocationId ? 'PUT' : 'POST';
        
        const response = await fetch(url, {
            method: method,
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(allocationData)
        });
        
        const data = await response.json();
        
        if (data.success) {
            hideModal();
            loadAllocations(); // Reload the allocations
        } else {
            alert('Error: ' + data.message);
        }
    } catch (error) {
        console.error('Error saving allocation:', error);
        alert('Error saving allocation');
    }
}

function editAllocation(allocationId) {
    const allocation = allocations.find(a => a.id === allocationId);
    if (allocation) {
        showAllocationForm(allocation);
    }
}

async function deleteAllocation(allocationId) {
    if (confirm('Are you sure you want to delete this allocation?')) {
        try {
            const response = await fetch(`/api/allocations/${allocationId}`, {
                method: 'DELETE'
            });
            
            const data = await response.json();
            
            if (data.success) {
                loadAllocations(); // Reload the allocations
            } else {
                alert('Error: ' + data.message);
            }
        } catch (error) {
            console.error('Error deleting allocation:', error);
            alert('Error deleting allocation');
        }
    }
}

document.addEventListener('DOMContentLoaded', () => {
    loadResourcesAndProjects();
    loadAllocations();
});
</script>
''').replace('{% block title %}DevResource{% endblock %}', 'Allocations — DevResource')

# My Tasks page for team members with progress tracking
MY_TASKS_HTML = BASE_TEMPLATE.replace('{% block content %}{% endblock %}', '''
<div class="page-header">
    <h1 class="page-title">My Tasks</h1>
    <p class="page-subtitle">View your current project assignments and update your progress</p>
</div>

<div class="card">
    <div class="table-wrapper">
        <table class="table">
            <thead>
                <tr>
                    <th>Project</th>
                    <th>Role & Task</th>
                    <th>Hours/Week</th>
                    <th>Timeframe</th>
                    <th>Progress</th>
                    <th>Status</th>
                    <th>Actions</th>
                </tr>
            </thead>
            <tbody id="tasks-table">
                <!-- Tasks will be populated by JavaScript -->
            </tbody>
        </table>
    </div>
</div>

<div id="no-tasks-message" style="display: none;" class="card">
    <div style="text-align: center; padding: 40px;">
        <i class="fas fa-clipboard-list" style="font-size: 48px; color: var(--muted); margin-bottom: 16px;"></i>
        <h3 style="color: var(--muted); margin-bottom: 8px;">No Tasks Assigned</h3>
        <p style="color: var(--muted);">You don't have any project assignments at the moment.</p>
    </div>
</div>

<style>
.progress-bar {
    width: 100%;
    height: 8px;
    background: #e5e7eb;
    border-radius: 4px;
    overflow: hidden;
    margin: 8px 0;
}

.progress-fill {
    height: 100%;
    background: var(--success);
    border-radius: 4px;
    transition: width 0.3s ease;
}

.progress-text {
    font-size: 12px;
    color: var(--muted);
    text-align: center;
}

.task-actions {
    display: flex;
    gap: 4px;
    flex-wrap: wrap;
}

@media (max-width: 768px) {
    .task-actions {
        flex-direction: column;
    }
    
    .task-actions .btn {
        width: 100%;
        justify-content: center;
    }
}
</style>

<script>
// My Tasks page JavaScript
async function loadMyTasks() {
    try {
        const response = await fetch('/api/my-tasks');
        if (response.ok) {
            const data = await response.json();
            if (data.success) {
                const tasks = data.data;
                renderTasksTable(tasks);
            }
        }
    } catch (error) {
        console.error('Error loading tasks:', error);
    }
}

function renderTasksTable(tasks) {
    const tableBody = document.getElementById('tasks-table');
    const noTasksMessage = document.getElementById('no-tasks-message');
    
    if (tasks.length === 0) {
        tableBody.innerHTML = '';
        noTasksMessage.style.display = 'block';
        return;
    }
    
    noTasksMessage.style.display = 'none';
    tableBody.innerHTML = tasks.map(task => {
        const progress = task.completionPercentage || 0;
        let statusClass = 'status-planning';
        let statusText = 'Assigned';
        
        if (task.taskStatus === 'in_progress') {
            statusClass = 'status-active';
            statusText = 'In Progress';
        } else if (task.taskStatus === 'completed') {
            statusClass = 'status-completed';
            statusText = 'Completed';
        }
        
        return `
            <tr>
                <td>
                    <div style="font-weight: 600;">${task.projectName}</div>
                </td>
                <td>
                    <div style="font-weight: 500;">${task.role}</div>
                    <div style="font-size: 12px; color: var(--muted); margin-top: 4px;">
                        ${task.taskDescription || 'No specific task description provided'}
                    </div>
                </td>
                <td>${task.hoursPerWeek}h</td>
                <td>
                    <div style="font-size: 12px;">
                        ${new Date(task.startDate).toLocaleDateString()}
                    </div>
                    <div style="font-size: 12px; color: var(--muted);">
                        to ${new Date(task.endDate).toLocaleDateString()}
                    </div>
                </td>
                <td style="min-width: 100px;">
                    <div class="progress-bar">
                        <div class="progress-fill" style="width: ${progress}%;"></div>
                    </div>
                    <div class="progress-text">${progress}% Complete</div>
                </td>
                <td>
                    <span class="status-badge ${statusClass}">
                        ${statusText}
                    </span>
                </td>
                <td>
                    <div class="task-actions">
                        ${task.taskStatus !== 'completed' ? `
                            <button class="btn btn-sm btn-success" onclick="updateTaskProgress(${task.id}, 25)">
                                25%
                            </button>
                            <button class="btn btn-sm btn-success" onclick="updateTaskProgress(${task.id}, 50)">
                                50%
                            </button>
                            <button class="btn btn-sm btn-success" onclick="updateTaskProgress(${task.id}, 75)">
                                75%
                            </button>
                            <button class="btn btn-sm btn-primary" onclick="completeTask(${task.id})">
                                Complete
                            </button>
                        ` : `
                            <span style="font-size: 12px; color: var(--success);">
                                <i class="fas fa-check"></i> Done
                            </span>
                        `}
                    </div>
                </td>
            </tr>
        `;
    }).join('');
}

async function updateTaskProgress(taskId, progress) {
    try {
        const response = await fetch(`/api/tasks/${taskId}/update-status`, {
            method: 'PUT',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                completionPercentage: progress,
                taskStatus: progress === 100 ? 'completed' : 'in_progress'
            })
        });
        
        const data = await response.json();
        
        if (data.success) {
            loadMyTasks(); // Reload tasks
        } else {
            alert('Error: ' + data.message);
        }
    } catch (error) {
        console.error('Error updating task:', error);
        alert('Error updating task progress');
    }
}

async function completeTask(taskId) {
    try {
        const response = await fetch(`/api/tasks/${taskId}/complete`, {
            method: 'POST'
        });
        
        const data = await response.json();
        
        if (data.success) {
            loadMyTasks(); // Reload tasks
        } else {
            alert('Error: ' + data.message);
        }
    } catch (error) {
        console.error('Error completing task:', error);
        alert('Error completing task');
    }
}

document.addEventListener('DOMContentLoaded', loadMyTasks);
</script>
''').replace('{% block title %}DevResource{% endblock %}', 'My Tasks — DevResource')

# Reports page with export functionality
REPORTS_HTML = BASE_TEMPLATE.replace('{% block content %}{% endblock %}', '''
<div class="page-header">
    <div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 24px;">
        <div>
            <h1 class="page-title">Reports & Analytics</h1>
            <p class="page-subtitle">Generate and view detailed reports</p>
        </div>
        <div style="display: flex; gap: 12px;">
            <button class="btn btn-success" id="export-all-btn">
                <i class="fas fa-download"></i>
                Export All Reports
            </button>
            <button class="btn btn-primary admin-only" id="generate-report-btn" style="display: none;">
                <i class="fas fa-plus"></i>
                Generate Report
            </button>
        </div>
    </div>
</div>

<div class="content-grid">
    <div class="card">
        <h3>Resource Utilization</h3>
        <div class="chart-container">
            <canvas id="utilizationChart"></canvas>
        </div>
    </div>
    
    <div class="card">
        <h3>Project Status Distribution</h3>
        <div class="chart-container">
            <canvas id="projectChart"></canvas>
        </div>
    </div>
</div>

<div class="card">
    <h3>Available Reports</h3>
    <div class="report-grid" id="reports-grid">
        <!-- Reports will be populated by JavaScript -->
    </div>
</div>

<style>
.content-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 24px;
    margin-bottom: 32px;
}

.chart-container {
    height: 300px;
    position: relative;
    margin: 20px 0;
}

.report-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(350px, 1fr));
    gap: 20px;
}

.report-card {
    background: var(--card-bg);
    border-radius: 12px;
    padding: 24px;
    box-shadow: 0 4px 12px rgba(16,42,67,0.05);
    border-left: 4px solid var(--primary);
}

.report-card.success {
    border-left-color: var(--success);
}

.report-card.warning {
    border-left-color: var(--warning);
}

.report-actions {
    display: flex;
    gap: 8px;
    margin-top: 16px;
}

@media (max-width: 768px) {
    .content-grid {
        grid-template-columns: 1fr;
    }
    
    .report-grid {
        grid-template-columns: 1fr;
    }
    
    .chart-container {
        height: 250px;
    }
    
    .report-actions {
        flex-direction: column;
    }
}
</style>

<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
<script>
// Reports page JavaScript
let reports = [];

async function loadReports() {
    try {
        const response = await fetch('/api/reports');
        if (response.ok) {
            const data = await response.json();
            if (data.success) {
                reports = data.data;
                renderReports();
            }
        }
    } catch (error) {
        console.error('Error loading reports:', error);
    }
}

function renderReports() {
    const reportsGrid = document.getElementById('reports-grid');
    reportsGrid.innerHTML = reports.map(report => `
        <div class="report-card ${report.type.includes('Utilization') ? 'success' : 'warning'}">
            <div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 16px;">
                <h4 style="flex: 1; margin: 0;">${report.name}</h4>
                <span class="status-badge ${report.type.includes('Utilization') ? 'status-active' : 'status-planning'}">
                    ${report.type}
                </span>
            </div>
            <p style="color: var(--muted); margin-bottom: 16px; font-size: 14px;">
                ${report.description}
            </p>
            <div style="display: flex; justify-content: space-between; align-items: center;">
                <span style="font-size: 12px; color: var(--muted);">
                    ${new Date(report.createdAt).toLocaleDateString()}
                </span>
            </div>
            <div class="report-actions">
                <button class="btn btn-sm btn-primary download-report" data-report-id="${report.id}">
                    <i class="fas fa-download"></i> Download CSV
                </button>
                <button class="btn btn-sm btn-secondary view-report" data-report-id="${report.id}">
                    <i class="fas fa-eye"></i> View Details
                </button>
            </div>
        </div>
    `).join('');
    
    // Add download event listeners
    document.querySelectorAll('.download-report').forEach(btn => {
        btn.addEventListener('click', (e) => {
            const reportId = e.target.closest('.download-report').getAttribute('data-report-id');
            downloadReport(reportId);
        });
    });
    
    // Add view event listeners
    document.querySelectorAll('.view-report').forEach(btn => {
        btn.addEventListener('click', (e) => {
            const reportId = e.target.closest('.view-report').getAttribute('data-report-id');
            viewReport(reportId);
        });
    });
}

function downloadReport(reportId) {
    window.open(`/api/reports/export/${reportId}`, '_blank');
}

function viewReport(reportId) {
    const report = reports.find(r => r.id == reportId);
    if (report) {
        const body = `
            <div>
                <h4>${report.name}</h4>
                <p><strong>Type:</strong> ${report.type}</p>
                <p><strong>Generated By:</strong> ${report.generatedBy}</p>
                <p><strong>Created:</strong> ${new Date(report.createdAt).toLocaleString()}</p>
                <p><strong>Description:</strong> ${report.description}</p>
                <div style="margin-top: 20px;">
                    <p>Click the download button below to export this report as CSV:</p>
                    <button class="btn btn-primary" onclick="downloadReport(${reportId})">
                        <i class="fas fa-download"></i> Download CSV Report
                    </button>
                </div>
            </div>
        `;
        
        const footer = `
            <button type="button" class="btn btn-secondary" onclick="hideModal()">Close</button>
        `;
        
        showModal('Report Details', body, footer);
    }
}

function initializeCharts() {
    // Utilization Chart
    const utilCtx = document.getElementById('utilizationChart').getContext('2d');
    new Chart(utilCtx, {
        type: 'line',
        data: {
            labels: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun'],
            datasets: [{
                label: 'Resource Utilization',
                data: [65, 75, 70, 80, 75, 85],
                borderColor: '#6c63ff',
                backgroundColor: 'rgba(108, 99, 255, 0.1)',
                tension: 0.4,
                fill: true
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    display: false
                }
            }
        }
    });

    // Project Chart
    const projectCtx = document.getElementById('projectChart').getContext('2d');
    new Chart(projectCtx, {
        type: 'doughnut',
        data: {
            labels: ['Active', 'Completed', 'Planning'],
            datasets: [{
                data: [60, 25, 15],
                backgroundColor: [
                    '#10b981',
                    '#6b7280',
                    '#3b82f6'
                ]
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'bottom'
                }
            }
        }
    });
}

// Export all reports
document.getElementById('export-all-btn').addEventListener('click', () => {
    if (confirm('This will download all available reports as separate CSV files. Continue?')) {
        reports.forEach(report => {
            downloadReport(report.id);
        });
    }
});

// Generate new report (placeholder functionality)
document.getElementById('generate-report-btn').addEventListener('click', () => {
    const body = `
        <div>
            <p>Generate a custom report by selecting the parameters below:</p>
            <form id="reportForm">
                <div class="form-group">
                    <label for="reportType">Report Type</label>
                    <select id="reportType" class="select">
                        <option value="utilization">Resource Utilization</option>
                        <option value="workload">Workload Analysis</option>
                        <option value="skills">Skills Gap Analysis</option>
                        <option value="performance">Performance Report</option>
                    </select>
                </div>
                <div class="form-group">
                    <label for="reportPeriod">Time Period</label>
                    <select id="reportPeriod" class="select">
                        <option value="current">Current Month</option>
                        <option value="last">Last Month</option>
                        <option value="quarter">This Quarter</option>
                        <option value="year">This Year</option>
                    </select>
                </div>
                <div class="form-group">
                    <label for="reportFormat">Format</label>
                    <select id="reportFormat" class="select">
                        <option value="csv">CSV</option>
                        <option value="pdf">PDF (Coming Soon)</option>
                        <option value="excel">Excel (Coming Soon)</option>
                    </select>
                </div>
            </form>
            <div style="background: #f8fafc; padding: 16px; border-radius: 8px; margin-top: 16px;">
                <p style="margin: 0; font-size: 14px; color: var(--muted);">
                    <i class="fas fa-info-circle"></i> Custom report generation is coming in a future update.
                </p>
            </div>
        </div>
    `;
    
    const footer = `
        <button type="button" class="btn btn-secondary" onclick="hideModal()">Cancel</button>
        <button type="button" class="btn btn-primary" onclick="generateCustomReport()">
            Generate Report
        </button>
    `;
    
    showModal('Generate Custom Report', body, footer);
});

function generateCustomReport() {
    alert('Custom report generation feature is coming soon! For now, please use the available reports above.');
    hideModal();
}

document.addEventListener('DOMContentLoaded', () => {
    loadReports();
    initializeCharts();
});
</script>
''').replace('{% block title %}DevResource{% endblock %}', 'Reports — DevResource')

# --- Application Entry Point ---
if __name__ == '__main__':
    # Check and migrate database if needed
    check_and_migrate_db()
    
    # Run the application
    app.run(debug=True, host='0.0.0.0', port=5000)