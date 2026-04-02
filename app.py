from flask import Flask, render_template, redirect, url_for, flash, request, abort
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from datetime import datetime
from models import db, User, Student, Room, Allocation, Fee, Complaint, Notice

app = Flask(__name__)
app.config['SECRET_KEY'] = 'hostel-secret-key-2024'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///hostel.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def role_required(*roles):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if not current_user.is_authenticated or current_user.role not in roles:
                abort(403)
            return f(*args, **kwargs)
        return decorated
    return decorator

# ─── AUTH ────────────────────────────────────────────────────────────────────

@app.route('/')
def index():
    if current_user.is_authenticated:
        if current_user.role == 'student':
            return redirect(url_for('student_portal'))
        if current_user.role == 'maintenance':
            return redirect(url_for('maintenance_portal'))
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form['username']).first()
        if user and check_password_hash(user.password, request.form['password']):
            login_user(user)
            if user.role == 'student':
                return redirect(url_for('student_portal'))
            if user.role == 'maintenance':
                return redirect(url_for('maintenance_portal'))
            return redirect(url_for('dashboard'))
        flash('Invalid credentials', 'danger')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.errorhandler(403)
def forbidden(e):
    return render_template('403.html'), 403

# ─── DASHBOARD ───────────────────────────────────────────────────────────────

@app.route('/dashboard')
@login_required
@role_required('admin', 'warden')
def dashboard():
    stats = {
        'total_students': Student.query.filter_by(is_active=True).count(),
        'total_rooms': Room.query.count(),
        'occupied_rooms': Room.query.filter_by(is_available=False).count(),
        'open_complaints': Complaint.query.filter_by(status='open').count(),
        'assigned_complaints': Complaint.query.filter_by(status='assigned').count(),
        'pending_fees': Fee.query.filter_by(status='pending').count(),
        'notices': Notice.query.filter_by(is_active=True).order_by(Notice.posted_date.desc()).limit(5).all()
    }
    recent_students = Student.query.order_by(Student.joined_date.desc()).limit(5).all()
    recent_complaints = Complaint.query.order_by(Complaint.filed_date.desc()).limit(6).all()
    return render_template('dashboard.html', stats=stats,
                           recent_students=recent_students,
                           recent_complaints=recent_complaints)

# ─── STUDENTS ────────────────────────────────────────────────────────────────

@app.route('/students')
@login_required
@role_required('admin', 'warden')
def students():
    search = request.args.get('search', '')
    query = Student.query.filter_by(is_active=True)
    if search:
        query = query.filter(
            Student.name.ilike(f'%{search}%') |
            Student.roll_no.ilike(f'%{search}%')
        )
    all_students = query.order_by(Student.name).all()
    return render_template('students.html', students=all_students, search=search)

@app.route('/students/add', methods=['POST'])
@login_required
@role_required('admin', 'warden')
def add_student():
    s = Student(
        name=request.form['name'],
        roll_no=request.form['roll_no'],
        email=request.form['email'],
        phone=request.form['phone'],
        course=request.form['course'],
        year=request.form['year'],
        address=request.form['address']
    )
    db.session.add(s)
    db.session.commit()
    flash('Student added successfully!', 'success')
    return redirect(url_for('students'))

@app.route('/students/delete/<int:sid>')
@login_required
@role_required('admin', 'warden')
def delete_student(sid):
    s = Student.query.get_or_404(sid)
    s.is_active = False
    db.session.commit()
    flash('Student removed.', 'info')
    return redirect(url_for('students'))

@app.route('/students/register-login/<int:sid>')
@login_required
@role_required('admin', 'warden')
def register_student_user(sid):
    s = Student.query.get_or_404(sid)
    if User.query.filter_by(username=s.roll_no).first():
        flash('Student already has a login.', 'warning')
        return redirect(url_for('students'))
    u = User(
        username=s.roll_no,
        password=generate_password_hash(s.roll_no),
        role='student',
        full_name=s.name,
        student_id=s.id
    )
    db.session.add(u)
    db.session.commit()
    flash(f'Login created for {s.name}. Username & password: {s.roll_no}', 'success')
    return redirect(url_for('students'))

# ─── ROOMS ───────────────────────────────────────────────────────────────────

@app.route('/rooms')
@login_required
@role_required('admin', 'warden')
def rooms():
    all_rooms = Room.query.order_by(Room.floor, Room.room_no).all()
    return render_template('rooms.html', rooms=all_rooms)

@app.route('/rooms/add', methods=['POST'])
@login_required
@role_required('admin', 'warden')
def add_room():
    r = Room(
        room_no=request.form['room_no'],
        floor=request.form['floor'],
        capacity=request.form['capacity'],
        room_type=request.form['room_type'],
        amenities=request.form['amenities']
    )
    db.session.add(r)
    db.session.commit()
    flash('Room added!', 'success')
    return redirect(url_for('rooms'))

@app.route('/rooms/delete/<int:rid>')
@login_required
@role_required('admin')
def delete_room(rid):
    r = Room.query.get_or_404(rid)
    db.session.delete(r)
    db.session.commit()
    flash('Room deleted.', 'info')
    return redirect(url_for('rooms'))

# ─── ALLOCATIONS ─────────────────────────────────────────────────────────────

@app.route('/allocations')
@login_required
@role_required('admin', 'warden')
def allocations():
    all_allocs = Allocation.query.filter_by(is_active=True).all()
    students = Student.query.filter_by(is_active=True).all()
    rooms = Room.query.filter_by(is_available=True).all()
    return render_template('allocations.html', allocations=all_allocs,
                           students=students, rooms=rooms)

@app.route('/allocations/add', methods=['POST'])
@login_required
@role_required('admin', 'warden')
def add_allocation():
    student_id = request.form['student_id']
    room_id = request.form['room_id']
    if Allocation.query.filter_by(student_id=student_id, is_active=True).first():
        flash('Student already has an active room.', 'warning')
        return redirect(url_for('allocations'))
    room = Room.query.get(room_id)
    current_occupants = Allocation.query.filter_by(room_id=room_id, is_active=True).count()
    if current_occupants >= room.capacity:
        flash('Room is at full capacity!', 'danger')
        return redirect(url_for('allocations'))
    alloc = Allocation(student_id=student_id, room_id=room_id)
    if current_occupants + 1 >= room.capacity:
        room.is_available = False
    db.session.add(alloc)
    db.session.commit()
    flash('Room allocated successfully!', 'success')
    return redirect(url_for('allocations'))

@app.route('/allocations/vacate/<int:aid>')
@login_required
@role_required('admin', 'warden')
def vacate_room(aid):
    alloc = Allocation.query.get_or_404(aid)
    alloc.is_active = False
    alloc.vacate_date = datetime.utcnow()
    alloc.room.is_available = True
    db.session.commit()
    flash('Room vacated.', 'info')
    return redirect(url_for('allocations'))

# ─── FEES ────────────────────────────────────────────────────────────────────

@app.route('/fees')
@login_required
@role_required('admin', 'warden')
def fees():
    status_filter = request.args.get('status', '')
    query = Fee.query
    if status_filter:
        query = query.filter_by(status=status_filter)
    all_fees = query.order_by(Fee.paid_date.desc()).all()
    students = Student.query.filter_by(is_active=True).all()
    return render_template('fees.html', fees=all_fees, students=students,
                           status_filter=status_filter)

@app.route('/fees/add', methods=['POST'])
@login_required
@role_required('admin', 'warden')
def add_fee():
    fee = Fee(
        student_id=request.form['student_id'],
        amount=request.form['amount'],
        month=request.form['month'],
        status=request.form['status'],
        payment_mode=request.form['payment_mode']
    )
    db.session.add(fee)
    db.session.commit()
    flash('Fee record added!', 'success')
    return redirect(url_for('fees'))

# ─── COMPLAINTS ──────────────────────────────────────────────────────────────

@app.route('/complaints')
@login_required
@role_required('admin', 'warden')
def complaints():
    status_filter = request.args.get('status', '')
    query = Complaint.query
    if status_filter:
        query = query.filter_by(status=status_filter)
    all_complaints = query.order_by(Complaint.filed_date.desc()).all()
    students = Student.query.filter_by(is_active=True).all()
    maintenance_staff = User.query.filter_by(role='maintenance').all()
    return render_template('complaints.html', complaints=all_complaints,
                           students=students, status_filter=status_filter,
                           maintenance_staff=maintenance_staff)

@app.route('/complaints/add', methods=['POST'])
@login_required
@role_required('admin', 'warden')
def add_complaint():
    c = Complaint(
        student_id=request.form['student_id'],
        title=request.form['title'],
        description=request.form['description'],
        category=request.form['category'],
        priority=request.form.get('priority', 'normal')
    )
    db.session.add(c)
    db.session.commit()
    flash('Complaint filed!', 'success')
    return redirect(url_for('complaints'))

@app.route('/complaints/assign/<int:cid>', methods=['POST'])
@login_required
@role_required('admin', 'warden')
def assign_complaint(cid):
    c = Complaint.query.get_or_404(cid)
    c.assigned_to = request.form['assigned_to']
    c.assigned_by = current_user.id
    c.assigned_date = datetime.utcnow()
    c.warden_note = request.form['warden_note']
    c.status = 'assigned'
    db.session.commit()
    flash('Complaint assigned to maintenance staff.', 'success')
    return redirect(url_for('complaints'))

@app.route('/complaints/resolve/<int:cid>', methods=['POST'])
@login_required
@role_required('admin', 'warden', 'maintenance')
def resolve_complaint(cid):
    c = Complaint.query.get_or_404(cid)
    c.status = 'resolved'
    c.resolution_note = request.form['resolution_note']
    c.resolved_date = datetime.utcnow()
    db.session.commit()
    flash('Complaint marked as resolved.', 'success')
    if current_user.role == 'maintenance':
        return redirect(url_for('maintenance_portal'))
    return redirect(url_for('complaints'))

# ─── NOTICES ─────────────────────────────────────────────────────────────────

@app.route('/notices')
@login_required
@role_required('admin', 'warden')
def notices():
    all_notices = Notice.query.order_by(Notice.posted_date.desc()).all()
    return render_template('notices.html', notices=all_notices)

@app.route('/notices/add', methods=['POST'])
@login_required
@role_required('admin', 'warden')
def add_notice():
    n = Notice(
        title=request.form['title'],
        content=request.form['content'],
        posted_by=current_user.full_name or current_user.username
    )
    db.session.add(n)
    db.session.commit()
    flash('Notice posted!', 'success')
    return redirect(url_for('notices'))

@app.route('/notices/delete/<int:nid>')
@login_required
@role_required('admin', 'warden')
def delete_notice(nid):
    n = Notice.query.get_or_404(nid)
    db.session.delete(n)
    db.session.commit()
    flash('Notice deleted.', 'info')
    return redirect(url_for('notices'))

# ─── USER MANAGEMENT ─────────────────────────────────────────────────────────

@app.route('/users')
@login_required
@role_required('admin')
def manage_users():
    all_users = User.query.filter(User.role != 'student').all()
    return render_template('users.html', users=all_users)

@app.route('/users/add', methods=['POST'])
@login_required
@role_required('admin')
def add_user():
    if User.query.filter_by(username=request.form['username']).first():
        flash('Username already exists.', 'danger')
        return redirect(url_for('manage_users'))
    u = User(
        username=request.form['username'],
        password=generate_password_hash(request.form['password']),
        role=request.form['role'],
        full_name=request.form['full_name']
    )
    db.session.add(u)
    db.session.commit()
    flash(f'User {u.full_name} ({u.role}) created!', 'success')
    return redirect(url_for('manage_users'))

@app.route('/users/delete/<int:uid>')
@login_required
@role_required('admin')
def delete_user(uid):
    u = User.query.get_or_404(uid)
    if u.username == 'admin':
        flash('Cannot delete the main admin.', 'danger')
        return redirect(url_for('manage_users'))
    db.session.delete(u)
    db.session.commit()
    flash('User deleted.', 'info')
    return redirect(url_for('manage_users'))

# ─── STUDENT PORTAL ──────────────────────────────────────────────────────────

@app.route('/student-portal')
@login_required
@role_required('student')
def student_portal():
    student = Student.query.get(current_user.student_id)
    my_complaints = Complaint.query.filter_by(student_id=student.id).order_by(Complaint.filed_date.desc()).all()
    my_fees = Fee.query.filter_by(student_id=student.id).order_by(Fee.paid_date.desc()).all()
    notices = Notice.query.filter_by(is_active=True).order_by(Notice.posted_date.desc()).limit(5).all()
    return render_template('student_portal.html', student=student,
                           complaints=my_complaints, fees=my_fees, notices=notices)

@app.route('/student-portal/complaint', methods=['POST'])
@login_required
@role_required('student')
def student_file_complaint():
    student = Student.query.get(current_user.student_id)
    c = Complaint(
        student_id=student.id,
        title=request.form['title'],
        description=request.form['description'],
        category=request.form['category'],
        priority=request.form['priority']
    )
    db.session.add(c)
    db.session.commit()
    flash('Complaint submitted! The warden will review it shortly.', 'success')
    return redirect(url_for('student_portal'))

# ─── MAINTENANCE PORTAL ──────────────────────────────────────────────────────

@app.route('/maintenance-portal')
@login_required
@role_required('maintenance')
def maintenance_portal():
    my_tasks = Complaint.query.filter_by(assigned_to=current_user.id)\
                .filter(Complaint.status != 'resolved')\
                .order_by(Complaint.priority.desc(), Complaint.assigned_date).all()
    resolved = Complaint.query.filter_by(assigned_to=current_user.id, status='resolved')\
                .order_by(Complaint.resolved_date.desc()).limit(10).all()
    return render_template('maintenance_portal.html', tasks=my_tasks, resolved=resolved)

# ─── INIT DB ─────────────────────────────────────────────────────────────────

def create_tables():
    with app.app_context():
        db.create_all()
        if not User.query.filter_by(username='admin').first():
            admin = User(
                username='admin',
                password=generate_password_hash('admin123'),
                role='admin',
                full_name='Administrator'
            )
            db.session.add(admin)
            db.session.commit()
            print("✅ Admin created: admin / admin123")

if __name__ == '__main__':
    create_tables()
    app.run(debug=True)