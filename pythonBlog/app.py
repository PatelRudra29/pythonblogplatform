from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os
from datetime import datetime

app = Flask(__name__)
app.config['SECRET_KEY'] = 'indus'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///blog.db'
app.config['UPLOAD_FOLDER'] = 'static/uploads'

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Create upload directory if it doesn't exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# User model
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(120), nullable=False)
    blogs = db.relationship('Blog', backref='author', lazy=True)

# Category model
class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    blogs = db.relationship('Blog', backref='category', lazy=True)

# Blog model
class Blog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    image_filename = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'), nullable=True)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        
        if User.query.filter_by(username=username).first():
            flash('Username already exists')
            return render_template('register.html')
        
        if User.query.filter_by(email=email).first():
            flash('Email already exists')
            return render_template('register.html')
        
        user = User(
            username=username,
            email=email,
            password_hash=generate_password_hash(password)
        )
        db.session.add(user)
        db.session.commit()
        
        login_user(user)
        return redirect(url_for('dashboard'))
    
    return render_template('register.html')

@app.route('/dashboard')
@login_required
def dashboard():
    category_id = request.args.get('category')
    categories = Category.query.all()
    
    if category_id:
        blogs = Blog.query.filter_by(user_id=current_user.id, category_id=category_id).order_by(Blog.created_at.desc()).all()
    else:
        blogs = Blog.query.filter_by(user_id=current_user.id).order_by(Blog.created_at.desc()).all()
    
    return render_template('dashboard.html', blogs=blogs, categories=categories, selected_category=category_id)

@app.route('/create_blog', methods=['GET', 'POST'])
@login_required
def create_blog():
    categories = Category.query.all()
    
    if request.method == 'POST':
        title = request.form['title']
        content = request.form['content']
        category_name = request.form.get('category')
        new_category = request.form.get('new_category')
        
        # Handle category
        category_id = None
        if new_category:
            # Create new category
            existing_category = Category.query.filter_by(name=new_category).first()
            if not existing_category:
                category = Category(name=new_category)
                db.session.add(category)
                db.session.flush()  # Get the ID
                category_id = category.id
            else:
                category_id = existing_category.id
        elif category_name:
            # Use existing category
            category = Category.query.filter_by(name=category_name).first()
            if category:
                category_id = category.id
        
        # Handle image upload
        image_filename = None
        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename:
                filename = secure_filename(file.filename)
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                image_filename = filename
        
        blog = Blog(
            title=title,
            content=content,
            image_filename=image_filename,
            user_id=current_user.id,
            category_id=category_id
        )
        db.session.add(blog)
        db.session.commit()
        
        flash('Blog post created successfully!')
        return redirect(url_for('dashboard'))
    
    return render_template('create_blog.html', categories=categories)

@app.route('/blog/<int:blog_id>')
@login_required
def view_blog(blog_id):
    blog = Blog.query.get_or_404(blog_id)
    # Ensure user can only view their own blogs
    if blog.user_id != current_user.id:
        flash('You can only view your own blog posts')
        return redirect(url_for('dashboard'))
    return render_template('view_blog.html', blog=blog)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
