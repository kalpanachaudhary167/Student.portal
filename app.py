"""
Student Portal - Academic Management System
A full-stack web application for student management, course enrollment, and grade tracking
"""

from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
from functools import wraps
import os

# Initialize Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///student_portal.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Initialize database
db = SQLAlchemy(app)

# ============================================================================
# DATABASE MODELS
# ============================================================================

class User(db.Model):
    """User model for students and administrators"""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(20), unique=True, nullable=False)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20))
    department = db.Column(db.String(100))
    semester = db.Column(db.Integer)
    is_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    enrollments = db.relationship('Enrollment', backref='student', lazy=True, cascade='all, delete-orphan')
    assignments = db.relationship('Assignment', backref='student', lazy=True, cascade='all, delete-orphan')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Course(db.Model):
    """Course model"""
    __tablename__ = 'courses'
    
    id = db.Column(db.Integer, primary_key=True)
    course_code = db.Column(db.String(20), unique=True, nullable=False)
    course_name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    credits = db.Column(db.Integer, nullable=False)
    instructor = db.Column(db.String(100))
    semester = db.Column(db.Integer)
    department = db.Column(db.String(100))
    max_students = db.Column(db.Integer, default=50)
    
    # Relationships
    enrollments = db.relationship('Enrollment', backref='course', lazy=True, cascade='all, delete-orphan')
    assignments = db.relationship('Assignment', backref='course', lazy=True, cascade='all, delete-orphan')


class Enrollment(db.Model):
    """Enrollment model - students enrolled in courses"""
    __tablename__ = 'enrollments'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    enrolled_at = db.Column(db.DateTime, default=datetime.utcnow)
    grade = db.Column(db.String(5))  # A+, A, B+, etc.
    status = db.Column(db.String(20), default='enrolled')  # enrolled, completed, dropped


class Assignment(db.Model):
    """Assignment submission model"""
    __tablename__ = 'assignments'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    submission_date = db.Column(db.DateTime, default=datetime.utcnow)
    due_date = db.Column(db.DateTime)
    marks_obtained = db.Column(db.Integer)
    total_marks = db.Column(db.Integer, default=100)
    status = db.Column(db.String(20), default='pending')  # pending, graded


# ============================================================================
# DECORATORS
# ============================================================================

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in.', 'warning')
            return redirect(url_for('login'))
        
        user = User.query.get(session['user_id'])
        if not user or not user.is_admin:
            flash('Admin access required.', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function


def get_current_user():
    if 'user_id' in session:
        return User.query.get(session['user_id'])
    return None


# ============================================================================
# PUBLIC ROUTES
# ============================================================================

@app.route('/')
def index():
    """Homepage"""
    total_students = User.query.filter_by(is_admin=False).count()
    total_courses = Course.query.count()
    departments = db.session.query(Course.department).distinct().all()
    
    return render_template('index.html',
                         current_user=get_current_user(),
                         total_students=total_students,
                         total_courses=total_courses,
                         departments=[d[0] for d in departments if d[0]])


@app.route('/about')
def about():
    """About page"""
    return render_template('about.html', current_user=get_current_user())


@app.route('/contact', methods=['GET', 'POST'])
def contact():
    """Contact page"""
    if request.method == 'POST':
        flash('Thank you for your message! We will get back to you soon.', 'success')
        return redirect(url_for('contact'))
    return render_template('contact.html', current_user=get_current_user())


@app.route('/courses')
def courses():
    """Public course listing"""
    search = request.args.get('search', '')
    department = request.args.get('department', '')
    
    query = Course.query
    
    if search:
        query = query.filter(
            db.or_(
                Course.course_name.contains(search),
                Course.course_code.contains(search)
            )
        )
    
    if department:
        query = query.filter_by(department=department)
    
    courses = query.all()
    departments = db.session.query(Course.department).distinct().all()
    
    return render_template('courses.html',
                         courses=courses,
                         departments=[d[0] for d in departments if d[0]],
                         current_user=get_current_user())


# ============================================================================
# AUTHENTICATION ROUTES
# ============================================================================

@app.route('/register', methods=['GET', 'POST'])
def register():
    """Student registration"""
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        student_id = request.form.get('student_id')
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        full_name = request.form.get('full_name')
        phone = request.form.get('phone')
        department = request.form.get('department')
        semester = request.form.get('semester')
        
        # Validation
        if not all([student_id, username, email, password, full_name]):
            flash('All required fields must be filled.', 'danger')
            return redirect(url_for('register'))
        
        if password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return redirect(url_for('register'))
        
        if len(password) < 8:
            flash('Password must be at least 8 characters.', 'danger')
            return redirect(url_for('register'))
        
        if User.query.filter_by(student_id=student_id).first():
            flash('Student ID already registered.', 'danger')
            return redirect(url_for('register'))
        
        if User.query.filter_by(email=email).first():
            flash('Email already registered.', 'danger')
            return redirect(url_for('register'))
        
        # Create user
        user = User(
            student_id=student_id,
            username=username,
            email=email,
            full_name=full_name,
            phone=phone,
            department=department,
            semester=int(semester) if semester else None
        )
        user.set_password(password)
        
        db.session.add(user)
        db.session.commit()
        
        flash('Registration successful! Please log in.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    """User login"""
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        user = User.query.filter_by(email=email).first()
        
        if user and user.check_password(password):
            session['user_id'] = user.id
            session['username'] = user.username
            session['is_admin'] = user.is_admin
            flash(f'Welcome, {user.full_name}!', 'success')
            
            if user.is_admin:
                return redirect(url_for('admin_dashboard'))
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password.', 'danger')
    
    return render_template('login.html')


@app.route('/logout')
def logout():
    """User logout"""
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))


# ============================================================================
# STUDENT DASHBOARD
# ============================================================================

@app.route('/dashboard')
@login_required
def dashboard():
    """Student dashboard"""
    user = get_current_user()
    
    if user.is_admin:
        return redirect(url_for('admin_dashboard'))
    
    # Get enrolled courses
    enrollments = Enrollment.query.filter_by(student_id=user.id).all()
    
    # Get assignments
    assignments = Assignment.query.filter_by(student_id=user.id).order_by(Assignment.submission_date.desc()).all()
    
    # Calculate statistics
    total_courses = len(enrollments)
    completed_courses = len([e for e in enrollments if e.status == 'completed'])
    total_credits = sum([e.course.credits for e in enrollments if e.status == 'enrolled'])
    
    # Calculate GPA (simplified)
    grade_points = {'A+': 4.0, 'A': 4.0, 'A-': 3.7, 'B+': 3.3, 'B': 3.0, 'B-': 2.7, 
                   'C+': 2.3, 'C': 2.0, 'C-': 1.7, 'D': 1.0, 'F': 0.0}
    graded = [e for e in enrollments if e.grade in grade_points]
    gpa = sum([grade_points[e.grade] for e in graded]) / len(graded) if graded else 0.0
    
    stats = {
        'total_courses': total_courses,
        'completed_courses': completed_courses,
        'total_credits': total_credits,
        'gpa': round(gpa, 2)
    }
    
    return render_template('dashboard.html',
                         user=user,
                         enrollments=enrollments,
                         assignments=assignments,
                         stats=stats,
                         current_user=user)


@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    """User profile"""
    user = get_current_user()
    
    if request.method == 'POST':
        user.phone = request.form.get('phone')
        user.department = request.form.get('department')
        user.semester = int(request.form.get('semester')) if request.form.get('semester') else None
        
        new_password = request.form.get('new_password')
        if new_password:
            if len(new_password) >= 8:
                user.set_password(new_password)
            else:
                flash('Password must be at least 8 characters.', 'danger')
                return redirect(url_for('profile'))
        
        db.session.commit()
        flash('Profile updated successfully!', 'success')
        return redirect(url_for('profile'))
    
    return render_template('profile.html', user=user, current_user=user)


# ============================================================================
# COURSE ENROLLMENT
# ============================================================================

@app.route('/enroll/<int:course_id>', methods=['POST'])
@login_required
def enroll_course(course_id):
    """Enroll in a course"""
    user = get_current_user()
    course = Course.query.get_or_404(course_id)
    
    # Check if already enrolled
    existing = Enrollment.query.filter_by(student_id=user.id, course_id=course_id).first()
    if existing:
        flash('You are already enrolled in this course.', 'warning')
        return redirect(url_for('courses'))
    
    # Check maximum capacity
    current_enrolled = Enrollment.query.filter_by(course_id=course_id).count()
    if current_enrolled >= course.max_students:
        flash('This course is full.', 'danger')
        return redirect(url_for('courses'))
    
    # Create enrollment
    enrollment = Enrollment(student_id=user.id, course_id=course_id)
    db.session.add(enrollment)
    db.session.commit()
    
    flash(f'Successfully enrolled in {course.course_name}!', 'success')
    return redirect(url_for('dashboard'))


@app.route('/drop/<int:enrollment_id>', methods=['POST'])
@login_required
def drop_course(enrollment_id):
    """Drop a course"""
    user = get_current_user()
    enrollment = Enrollment.query.get_or_404(enrollment_id)
    
    if enrollment.student_id != user.id:
        flash('Unauthorized action.', 'danger')
        return redirect(url_for('dashboard'))
    
    enrollment.status = 'dropped'
    db.session.commit()
    
    flash('Course dropped successfully.', 'success')
    return redirect(url_for('dashboard'))


# ============================================================================
# ASSIGNMENTS
# ============================================================================

@app.route('/assignment/submit/<int:course_id>', methods=['GET', 'POST'])
@login_required
def submit_assignment(course_id):
    """Submit assignment"""
    user = get_current_user()
    course = Course.query.get_or_404(course_id)
    
    # Check enrollment
    enrollment = Enrollment.query.filter_by(student_id=user.id, course_id=course_id).first()
    if not enrollment:
        flash('You are not enrolled in this course.', 'danger')
        return redirect(url_for('courses'))
    
    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        
        assignment = Assignment(
            title=title,
            description=description,
            student_id=user.id,
            course_id=course_id
        )
        
        db.session.add(assignment)
        db.session.commit()
        
        flash('Assignment submitted successfully!', 'success')
        return redirect(url_for('dashboard'))
    
    return render_template('submit_assignment.html', course=course, current_user=user)


# ============================================================================
# ADMIN ROUTES
# ============================================================================

@app.route('/admin')
@admin_required
def admin_dashboard():
    """Admin dashboard"""
    total_students = User.query.filter_by(is_admin=False).count()
    total_courses = Course.query.count()
    total_enrollments = Enrollment.query.count()
    total_assignments = Assignment.query.count()
    
    recent_students = User.query.filter_by(is_admin=False).order_by(User.created_at.desc()).limit(5).all()
    recent_enrollments = Enrollment.query.order_by(Enrollment.enrolled_at.desc()).limit(5).all()
    
    stats = {
        'students': total_students,
        'courses': total_courses,
        'enrollments': total_enrollments,
        'assignments': total_assignments
    }
    
    return render_template('admin/dashboard.html',
                         stats=stats,
                         recent_students=recent_students,
                         recent_enrollments=recent_enrollments,
                         current_user=get_current_user())


@app.route('/admin/courses', methods=['GET', 'POST'])
@admin_required
def manage_courses():
    """Manage courses"""
    if request.method == 'POST':
        course_code = request.form.get('course_code')
        course_name = request.form.get('course_name')
        description = request.form.get('description')
        credits = request.form.get('credits')
        instructor = request.form.get('instructor')
        department = request.form.get('department')
        semester = request.form.get('semester')
        max_students = request.form.get('max_students')
        
        if Course.query.filter_by(course_code=course_code).first():
            flash('Course code already exists.', 'danger')
            return redirect(url_for('manage_courses'))
        
        course = Course(
            course_code=course_code,
            course_name=course_name,
            description=description,
            credits=int(credits),
            instructor=instructor,
            department=department,
            semester=int(semester) if semester else None,
            max_students=int(max_students) if max_students else 50
        )
        
        db.session.add(course)
        db.session.commit()
        
        flash('Course created successfully!', 'success')
        return redirect(url_for('manage_courses'))
    
    courses = Course.query.all()
    return render_template('admin/courses.html', courses=courses, current_user=get_current_user())


@app.route('/admin/course/delete/<int:course_id>', methods=['POST'])
@admin_required
def delete_course(course_id):
    """Delete course"""
    course = Course.query.get_or_404(course_id)
    db.session.delete(course)
    db.session.commit()
    
    flash('Course deleted successfully!', 'success')
    return redirect(url_for('manage_courses'))


@app.route('/admin/students')
@admin_required
def manage_students():
    """View all students"""
    students = User.query.filter_by(is_admin=False).all()
    return render_template('admin/students.html', students=students, current_user=get_current_user())


# ============================================================================
# ERROR HANDLERS
# ============================================================================

@app.errorhandler(404)
def not_found(error):
    return render_template('errors/404.html', current_user=get_current_user()), 404


@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return render_template('errors/500.html', current_user=get_current_user()), 500


# ============================================================================
# CONTEXT PROCESSORS
# ============================================================================

@app.context_processor
def inject_globals():
    return {
        'site_name': 'Student Portal',
        'year': datetime.now().year
    }


# ============================================================================
# INITIALIZATION
# ============================================================================

def init_db():
    """Initialize database with sample data"""
    with app.app_context():
        db.create_all()
        
        # Check if admin exists
        if not User.query.filter_by(email='admin@portal.com').first():
            # Create admin
            admin = User(
                student_id='ADMIN001',
                username='admin',
                email='admin@portal.com',
                full_name='System Administrator',
                is_admin=True
            )
            admin.set_password('admin123')
            db.session.add(admin)
            
            # Create sample student
            student = User(
                student_id='STU2024001',
                username='johnsmith',
                email='john@student.com',
                full_name='John Smith',
                phone='+1234567890',
                department='Computer Science',
                semester=3
            )
            student.set_password('password123')
            db.session.add(student)
            
            # Create sample courses
            courses_data = [
                {
                    'course_code': 'CS101',
                    'course_name': 'Introduction to Programming',
                    'description': 'Learn programming fundamentals with Python',
                    'credits': 3,
                    'instructor': 'Dr. Sarah Johnson',
                    'department': 'Computer Science',
                    'semester': 1
                },
                {
                    'course_code': 'CS201',
                    'course_name': 'Data Structures',
                    'description': 'Advanced data structures and algorithms',
                    'credits': 4,
                    'instructor': 'Prof. Michael Chen',
                    'department': 'Computer Science',
                    'semester': 2
                },
                {
                    'course_code': 'WEB233',
                    'course_name': 'Web Technology',
                    'description': 'Full-stack web development',
                    'credits': 3,
                    'instructor': 'Mr. Ashish Gautam',
                    'department': 'Information Technology',
                    'semester': 3
                },
                {
                    'course_code': 'DB301',
                    'course_name': 'Database Management',
                    'description': 'Database design and SQL',
                    'credits': 3,
                    'instructor': 'Dr. Emily Wong',
                    'department': 'Information Technology',
                    'semester': 3
                },
                {
                    'course_code': 'NET401',
                    'course_name': 'Computer Networks',
                    'description': 'Network protocols and architecture',
                    'credits': 4,
                    'instructor': 'Prof. David Lee',
                    'department': 'Computer Science',
                    'semester': 4
                }
            ]
            
            for course_data in courses_data:
                course = Course(**course_data)
                db.session.add(course)
            
            db.session.commit()
            
            # Create sample enrollment
            enrollment = Enrollment(student_id=2, course_id=3, grade='A')
            db.session.add(enrollment)
            db.session.commit()
            
            print("Database initialized successfully!")
            print("\nDefault credentials:")
            print("Admin - Email: admin@portal.com, Password: admin123")
            print("Student - Email: john@student.com, Password: password123")


if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0', port=5000)
