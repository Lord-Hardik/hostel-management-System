from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()
   
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), default='warden')
    full_name = db.Column(db.String(100))
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=True)

class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    roll_no = db.Column(db.String(30), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(15))
    course = db.Column(db.String(100))
    year = db.Column(db.Integer)
    address = db.Column(db.Text)
    joined_date = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)
    allocation = db.relationship('Allocation', backref='student', uselist=False)
    fees = db.relationship('Fee', backref='student')
    complaints = db.relationship('Complaint', backref='student', foreign_keys='Complaint.student_id')

class Room(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    room_no = db.Column(db.String(10), unique=True, nullable=False)
    floor = db.Column(db.Integer)
    capacity = db.Column(db.Integer, default=2)
    room_type = db.Column(db.String(20))
    amenities = db.Column(db.String(200))
    is_available = db.Column(db.Boolean, default=True)
    allocations = db.relationship('Allocation', backref='room')

class Allocation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=False)
    room_id = db.Column(db.Integer, db.ForeignKey('room.id'), nullable=False)
    alloc_date = db.Column(db.DateTime, default=datetime.utcnow)
    vacate_date = db.Column(db.DateTime)
    is_active = db.Column(db.Boolean, default=True)

class Fee(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    month = db.Column(db.String(20))
    paid_date = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), default='paid')
    payment_mode = db.Column(db.String(30))

class Complaint(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=False)
    title = db.Column(db.String(100))
    description = db.Column(db.Text)
    category = db.Column(db.String(50))
    priority = db.Column(db.String(10), default='normal')
    status = db.Column(db.String(20), default='open')
    filed_date = db.Column(db.DateTime, default=datetime.utcnow)
    resolved_date = db.Column(db.DateTime)
    assigned_to = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    assigned_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    assigned_date = db.Column(db.DateTime)
    warden_note = db.Column(db.Text)
    resolution_note = db.Column(db.Text)
    assignee = db.relationship('User', foreign_keys=[assigned_to], backref='assigned_complaints')

class Notice(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150))
    content = db.Column(db.Text)
    posted_by = db.Column(db.String(80))
    posted_date = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)