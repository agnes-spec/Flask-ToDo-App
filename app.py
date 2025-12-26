from flask import Flask, render_template, redirect, url_for, request, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

# --- 1. Initialization ---
app = Flask(__name__)
# Set a secret key for session management (CRITICAL for security)
app.config['SECRET_KEY'] = 'your_super_secret_key_change_me'
# Configuration for the SQLite database (the file will be created in the 'instance' folder)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + app.instance_path + '/users.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login' # Defines the page users are redirected to for login

# --- 2. Database Models (M in MVC) ---

# User model for authentication
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    todos = db.relationship('Todo', backref='owner', lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

# app.py (around line 40)
class Todo(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.String(200), nullable=False)
    complete = db.Column(db.Boolean, default=False)
    
    # --- ADD THIS LINE ---
    due_date = db.Column(db.DateTime, nullable=True) # Will store date and time
    # ---------------------
    
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)


# --- 3. User Loader for Flask-Login ---
@login_manager.user_loader
def load_user(user_id):
    # This function loads a user object given a user_id
    return User.query.get(int(user_id))

# --- 4. Routes (C in MVC) ---

# Registration Route
@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        # Check if user already exists
        user = User.query.filter_by(username=username).first()
        if user:
            flash('Username already exists. Please choose a different one.', 'danger')
            return redirect(url_for('register'))

        # Create new user
        new_user = User(username=username)
        new_user.set_password(password) # Hash and save the password
        
        db.session.add(new_user)
        db.session.commit()
        
        flash('Registration successful! You can now log in.', 'success')
        return redirect(url_for('login'))
        
    return render_template('register.html')

# Login Route
@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
        
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()

        # Check if user exists and password is correct
        if user and user.check_password(password):
            login_user(user) # Log the user in
            flash(f'Welcome back, {user.username}!', 'success')
            return redirect(url_for('index'))
        else:
            flash('Login failed. Check your username and password.', 'danger')

    return render_template('login.html')

# Logout Route
@app.route('/logout')
@login_required # Ensure only logged-in users can access this
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

@app.route('/', methods=['GET', 'POST'])
@login_required
def index():
    if request.method == 'POST':
        todo_text = request.form.get('todo-item')
        due_date_str = request.form.get('due-date') # New input field
        
        # --- NEW DATE HANDLING LOGIC ---
        due_date = None
        if due_date_str:
            try:
                # Flask expects the input format from the HTML date-time picker
                due_date = datetime.strptime(due_date_str, '%Y-%m-%dT%H:%M')
            except ValueError:
                flash('Invalid date format provided.', 'danger')
                return redirect(url_for('index'))
        # -------------------------------
        
        if todo_text:
            # Pass the new due_date to the Todo object
            new_todo = Todo(text=todo_text, user_id=current_user.id, due_date=due_date)
            db.session.add(new_todo)
            db.session.commit()
            flash('To-Do item added!', 'success')
        return redirect(url_for('index'))
    
    todo_list = Todo.query.filter_by(user_id=current_user.id).order_by(Todo.complete, Todo.due_date).all()
    # Note: Added Todo.due_date to ordering
    return render_template('index.html', todo_list=todo_list)

# Route to toggle the complete status
@app.route('/complete/<int:todo_id>')
@login_required
def complete(todo_id):
    # Retrieve the todo, ensuring it belongs to the current user
    todo = Todo.query.filter_by(id=todo_id, user_id=current_user.id).first()
    if todo:
        todo.complete = not todo.complete
        db.session.commit()
        flash('To-Do item status updated!', 'info')
    return redirect(url_for('index'))

# Route to delete a todo item
@app.route('/delete/<int:todo_id>')
@login_required
def delete(todo_id):
    # Retrieve the todo, ensuring it belongs to the current user
    todo = Todo.query.filter_by(id=todo_id, user_id=current_user.id).first()
    if todo:
        db.session.delete(todo)
        db.session.commit()
        flash('To-Do item deleted!', 'danger')
    return redirect(url_for('index'))

# --- 5. Main Execution ---
if __name__ == '__main__':
    # Creates the application context necessary to interact with SQLAlchemy
    with app.app_context():
        # Creates all tables (User and Todo) in the database file
        db.create_all() 
    app.run(debug=True) # Run the Flask development server