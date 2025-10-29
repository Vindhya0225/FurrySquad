#import datetime
from init import db
from flask_login import UserMixin

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # 'user', 'help_center', 'admin'
    location = db.Column(db.String(50))

class Post(db.Model):
    __tablename__ = 'posts'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    user = db.relationship('User', backref='posts')
    image_path = db.Column(db.String(255))
    location = db.Column(db.String(50))
    description = db.Column(db.Text)
    status = db.Column(db.String(20), default='pending')
    center_name = db.Column(db.String(100))
    response_details = db.Column(db.Text)

class LostPet(db.Model):
    __tablename__ = 'lost_pets'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    image_path = db.Column(db.String(255))
    location = db.Column(db.String(50))
    contact_number = db.Column(db.String(20))
    seen_count = db.Column(db.Integer, default=0)
    shared_count = db.Column(db.Integer, default=0)

    user = db.relationship('User', backref='lost_pets')

class PageStatus(db.Model):
    __tablename__ = 'page_status'
    id = db.Column(db.Integer, primary_key=True)
    page_name = db.Column(db.String(50), unique=True)
    is_active = db.Column(db.Boolean, default=True)  # True = Released, False = On Hold


