# app/routes.py
from flask import Blueprint, render_template, redirect, url_for, request, flash, session, current_app
from flask_login import login_user, login_required, logout_user, current_user
from werkzeug.utils import secure_filename
from models import db, User, Post, LostPet, PageStatus
from model_utils import predict_animal
import os
from init import bcrypt
from werkzeug.security import generate_password_hash, check_password_hash


main = Blueprint('main', __name__)

# Load ML model once
#model, class_indices = load_model(os.path.join('..','model','animal_species_model.h5'),
                                  #os.path.join('..','model','class_indices.json'))

ALLOWED_EXTENSIONS = {'png','jpg','jpeg','gif'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.',1)[1].lower() in ALLOWED_EXTENSIONS

# --- Home ---
@main.route('/')
def index():
    return render_template('index.html')

# --- Signup ---
@main.route('/signup', methods=['GET','POST'])
def signup():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        role = request.form['role']
        location = request.form.get('location', None)

        if User.query.filter((User.username==username)|(User.email==email)).first():
            flash("User already exists", "danger")
            return redirect(url_for('main.signup'))
        
        hashed_pw = generate_password_hash(password)
        user = User(username=username, email=email, password=hashed_pw, role=role, location=location)
        db.session.add(user)
        db.session.commit()
        flash("Account created! Login now.", "success")
        return redirect(url_for('main.login'))

    return render_template('signup.html')

# --- Login ---
@main.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        if not email or not password:
            flash('Please enter both email and password.', 'warning')
            return redirect(url_for('main.login'))

        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            
            # Redirect based on role
            if user.role == 'admin':
                return redirect(url_for('main.admin_dashboard'))
            elif user.role == 'help_center':
                return redirect(url_for('main.help_center_dashboard'))
            else:  # Normal user
                return redirect(url_for('main.predict'))
        else:
            flash('Invalid email or password.', 'danger')
            return redirect(url_for('main.login'))

    return render_template('login.html')



# --- Logout ---
@main.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('main.index'))

# --- Animal Species Prediction ---
@main.route('/predict', methods=['GET', 'POST'])
@login_required
def predict():
    prediction = None
    uploaded_image = None
    if request.method == 'POST':
        file = request.files['animal_image']
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            prediction = predict_animal(filepath)
            uploaded_image = filename  # pass to template
        else:
            flash("Invalid file format", "danger")

    page_status = PageStatus.query.filter_by(page_name='predict').first()
    if page_status and not page_status.is_active:
        return render_template('maintenance.html', page='Predict Page')

    return render_template('predict.html', prediction=prediction, uploaded_image=uploaded_image)


# --- User posts a stray animal report ---
@main.route('/help_center_post', methods=['GET', 'POST'])
@login_required
def help_center_post():
    if request.method == 'POST':
        file = request.files['image']
        location = request.form['location']
        description = request.form['description']

        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)

            post = Post(
                user_id=current_user.id,
                image_path=filepath,
                location=location,
                description=description
            )
            db.session.add(post)
            db.session.commit()
            flash("Post submitted! Help centers in your area will be notified.", "success")
            return redirect(url_for('main.help_center_post'))
        else:
            flash("Invalid image format.", "danger")

    # show user’s submitted posts + any help center responses
    user_posts = Post.query.filter_by(user_id=current_user.id).all()
    page_status = PageStatus.query.filter_by(page_name='predict').first()
    if page_status and not page_status.is_active:
        return render_template('maintenance.html', page='Predict Page')

    return render_template('help_center.html', posts=user_posts)


from flask import jsonify

# --- Display all lost pet posts on the same page ---
@main.route('/lost_pets_list')
@login_required
def lost_pets_list():
    pets = LostPet.query.order_by(LostPet.id.desc()).all()
    pets_data = []
    for pet in pets:
        pets_data.append({
            'id': pet.id,
            'user_id': pet.user_id,
            'username': pet.user.username,
            'image': pet.image_path.split('/')[-1],
            'location': pet.location,
            'contact': pet.contact_number,
            'seen': pet.seen_count,
            'shared': pet.shared_count
        })
    return jsonify(pets_data)


# --- Increment seen count ---
@main.route('/update_seen/<int:pet_id>', methods=['POST'])
@login_required
def update_seen(pet_id):
    pet = LostPet.query.get_or_404(pet_id)
    if pet.user_id != current_user.id:  # Don’t count self-view
        pet.seen_count += 1
        db.session.commit()
    return jsonify({'status': 'ok', 'seen': pet.seen_count})


# --- Increment shared count ---
@main.route('/update_shared/<int:pet_id>', methods=['POST'])
@login_required
def update_shared(pet_id):
    pet = LostPet.query.get_or_404(pet_id)
    pet.shared_count += 1
    db.session.commit()
    return jsonify({'status': 'ok', 'shared': pet.shared_count})


# --- Notify pet owner when someone clicks Contact ---
@main.route('/notify_contact/<int:pet_id>', methods=['POST'])
@login_required
def notify_contact(pet_id):
    pet = LostPet.query.get_or_404(pet_id)
    if pet.user_id != current_user.id:
        owner = pet.user
        flash(f"{current_user.username} wants to contact you about your lost pet (ID {pet.id})!", "info")
    return jsonify({'status': 'notified'})

# --- Show Lost Pet Page (for all users/help centers) ---
@main.route('/lost_pets', methods=['GET', 'POST'])
@login_required
def lost_pets():
    if request.method == 'POST':
        file = request.files['image']
        location = request.form['location']
        contact = request.form['contact']

        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            upload_folder = os.path.join(current_app.root_path, 'static', 'uploads')
            os.makedirs(upload_folder, exist_ok=True)

            filepath = os.path.join(upload_folder, filename)
            file.save(filepath)

            relative_path = f'static/uploads/{filename}'

            lost_pet_post = LostPet(
                user_id=current_user.id,
                image_path=relative_path,
                location=location,
                contact_number=contact
            )
            db.session.add(lost_pet_post)
            db.session.commit()
            flash("Lost pet post submitted!", "success")
        else:
            flash("Invalid image", "danger")
            
    page_status = PageStatus.query.filter_by(page_name='predict').first()
    if page_status and not page_status.is_active:
        return render_template('maintenance.html', page='Predict Page')

    return render_template('lost_pet.html')


# --- Help Center Dashboard (receives posts in same location) ---
@main.route('/dashboard/help_center')
@login_required
def help_center_dashboard():
    if current_user.role != 'help_center':
        flash("Access denied", "danger")
        return redirect(url_for('main.index'))

    # Show all pending posts in this help center's location
    posts = Post.query.filter_by(location=current_user.location, status='pending').all()
    return render_template('dashboard/help_center.html', posts=posts)


# --- Respond to a user’s post ---
@main.route('/respond_post/<int:post_id>', methods=['POST'])
@login_required
def respond_post(post_id):
    if current_user.role != 'help_center':
        flash("Access denied", "danger")
        return redirect(url_for('main.index'))

    post = Post.query.get_or_404(post_id)
    response = request.form['response']

    # update the post with help center info and response
    post.response_details = response
    post.center_name = current_user.username
    post.status = 'responded'
    db.session.commit()

    flash("Response sent to user successfully!", "success")
    return redirect(url_for('main.help_center_dashboard'))

@main.route('/dashboard/admin')
@login_required
def admin_dashboard():
    if current_user.role != 'admin':
        flash("Access denied", "danger")
        return redirect(url_for('main.index'))

    all_users = User.query.all()
    all_posts = Post.query.all()
    lost_pets = LostPet.query.all()
    page_statuses = PageStatus.query.all()

    return render_template(
        'dashboard/admin.html',
        users=all_users,
        posts=all_posts,
        lost_pets=lost_pets,
        page_statuses=page_statuses
    )

# --- Toggle Page Hold/Release ---
@main.route('/admin/toggle_page/<page_name>', methods=['POST'])
@login_required
def toggle_page(page_name):
    if current_user.role != 'admin':
        return "Unauthorized", 403

    page = PageStatus.query.filter_by(page_name=page_name).first()
    if page:
        page.is_active = not page.is_active
        db.session.commit()
    return redirect(url_for('main.admin_dashboard'))

# --- Clear Data (example for predict and lost_pets) ---
@main.route('/admin/clear/<section>', methods=['POST'])
@login_required
def clear_section(section):
    if current_user.role != 'admin':
        return "Unauthorized", 403

    if section == 'predict':
        Post.query.delete()
    elif section == 'lost_pet':
        LostPet.query.delete()
    db.session.commit()
    flash(f"Cleared {section} data", "info")
    return redirect(url_for('main.admin_dashboard'))
