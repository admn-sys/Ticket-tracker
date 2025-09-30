
from flask import Flask, render_template, request, redirect, url_for, flash, session, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(BASE_DIR, 'instance', 'bugtracker.sqlite')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024  # 5MB uploads

os.makedirs(os.path.join(BASE_DIR, 'instance'), exist_ok=True)
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

db = SQLAlchemy(app)

# --- Models ---
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120))
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=True)
    role = db.Column(db.String(20), default='user')  # 'user' or 'admin'

    def set_password(self, pw):
        self.password_hash = generate_password_hash(pw)

    def check_password(self, pw):
        if not self.password_hash:
            return False
        return check_password_hash(self.password_hash, pw)

class Issue(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    module = db.Column(db.String(120))
    description = db.Column(db.Text)
    steps = db.Column(db.Text)
    priority = db.Column(db.String(20), default='Low')
    status = db.Column(db.String(30), default='Open')
    screenshot = db.Column(db.String(256), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    assigned_to = db.Column(db.String(120), nullable=True)

    user = db.relationship('User', backref=db.backref('issues', lazy=True))

# Initialize DB + default admin when app starts
with app.app_context():
    db.create_all()
    admin_email = os.environ.get('BUG_ADMIN_EMAIL', 'admin@college.local')
    admin_pw = os.environ.get('BUG_ADMIN_PW', 'adminpass')
    admin = User.query.filter_by(email=admin_email).first()
    if not admin:
        admin = User(name='Administrator', email=admin_email, role='admin')
        admin.set_password(admin_pw)
        db.session.add(admin)
        db.session.commit()
        print(f"Created default admin: {admin_email} (change the password ASAP)")


# --- Routes (user-facing) ---
@app.route('/')
def index():
    return render_template('report.html')

@app.route('/submit', methods=['POST'])
def submit_issue():
    name = request.form.get('name')
    email = request.form.get('email')
    module = request.form.get('module')
    description = request.form.get('description')
    steps = request.form.get('steps')
    priority = request.form.get('priority')

    if not email or not description:
        flash('Please provide at least your email and a description.', 'danger')
        return redirect(url_for('index'))

    user = User.query.filter_by(email=email).first()
    if not user:
        user = User(name=name or email.split('@')[0], email=email)
        db.session.add(user)
        db.session.commit()

    filename = None
    file = request.files.get('screenshot')
    if file and file.filename:
        fn = secure_filename(file.filename)
        filename = f"{int(datetime.utcnow().timestamp())}_{fn}"
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

    issue = Issue(user_id=user.id, module=module, description=description, steps=steps, priority=priority or 'Low', screenshot=filename)
    db.session.add(issue)
    db.session.commit()
    flash('Issue submitted — thank you! Note the ID: ' + str(issue.id), 'success')
    return redirect(url_for('index'))

@app.route('/my-issues', methods=['GET','POST'])
def my_issues():
    issues = None
    email = None
    if request.method == 'POST':
        email = request.form.get('email')
        if email:
            user = User.query.filter_by(email=email).first()
            issues = user.issues if user else []
    return render_template('my_issues.html', issues=issues, email=email)

@app.route('/uploads/<path:filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# --- Admin auth ---
@app.route('/admin/login', methods=['GET','POST'])
def admin_login():
    if request.method == 'POST':
        email = request.form.get('email')
        pw = request.form.get('password')
        user = User.query.filter_by(email=email, role='admin').first()
        if user and user.check_password(pw):
            session['admin_id'] = user.id
            return redirect(url_for('admin_dashboard'))
        flash('Invalid credentials', 'danger')
    return render_template('admin_login.html')

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_id', None)
    return redirect(url_for('admin_login'))

def admin_required(fn):
    from functools import wraps
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if 'admin_id' not in session:
            return redirect(url_for('admin_login'))
        return fn(*args, **kwargs)
    return wrapper

# --- Admin dashboard ---
@app.route('/admin')
@admin_required
def admin_dashboard():
    total = Issue.query.count()
    open_count = Issue.query.filter_by(status='Open').count()
    in_progress = Issue.query.filter_by(status='In Progress').count()
    closed = Issue.query.filter_by(status='Closed').count()
    issues = Issue.query.order_by(Issue.created_at.desc()).limit(200).all()
    from sqlalchemy import func
    per_module = db.session.query(Issue.module, func.count(Issue.id)).group_by(Issue.module).all()
    return render_template('admin_dashboard.html', total=total, open_count=open_count, in_progress=in_progress, closed=closed, issues=issues, per_module=per_module)

@app.route('/admin/issue/<int:issue_id>', methods=['GET','POST'])
@admin_required
def admin_issue_detail(issue_id):
    issue = Issue.query.get_or_404(issue_id)
    if request.method == 'POST':
        issue.status = request.form.get('status') or issue.status
        issue.assigned_to = request.form.get('assigned_to')
        note = request.form.get('note')
        if note:
            issue.steps = (issue.steps or '') + f"\\n\\n[Admin note at {datetime.utcnow().isoformat()}]: {note}"
        db.session.commit()
        flash('Issue updated', 'success')
        return redirect(url_for('admin_issue_detail', issue_id=issue.id))
    return render_template('issue_detail.html', issue=issue)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
