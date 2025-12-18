from flask import Flask, render_template, url_for, request, redirect, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
from functools import wraps

app = Flask(__name__)

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = 'sjfbvjsbvjdvoadoubdefs' 

db = SQLAlchemy(app)

# Models
class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    date_created = db.Column(db.DateTime, default=datetime.utcnow)
    
    votes = db.relationship('Vote', backref='user', lazy=True)
    likes = db.relationship('Like', backref='user', lazy=True)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def __repr__(self):
        return f'<User {self.username}>'

class Poll(db.Model):
    __tablename__ = 'polls'
    
    id = db.Column(db.Integer, primary_key=True)
    question = db.Column(db.String(255), nullable=False) 
    date_created = db.Column(db.DateTime, default=datetime.utcnow)
    creator_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    creator = db.relationship('User', backref='polls')
    options = db.relationship('Option', backref='poll', lazy=True, cascade='all, delete-orphan')
    votes = db.relationship('Vote', backref='poll', lazy=True, cascade='all, delete-orphan')
    likes = db.relationship('Like', backref='poll', lazy=True, cascade='all, delete-orphan')
    
    @property
    def likes_count(self):
        return len(self.likes)
    
    def __repr__(self):
        return f'<Poll {self.id}: {self.question}>'

class Option(db.Model):
    __tablename__ = 'options'
    
    id = db.Column(db.Integer, primary_key=True)
    option_text = db.Column(db.String(100), nullable=False) 
    poll_id = db.Column(db.Integer, db.ForeignKey('polls.id'), nullable=False)
    
    votes = db.relationship('Vote', backref='option', lazy=True)
    
    @property
    def votes_count(self):
        return len(self.votes)
    
    def __repr__(self):
        return f'<Option {self.id}: {self.option_text}>'

class Vote(db.Model):
    __tablename__ = 'votes'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    poll_id = db.Column(db.Integer, db.ForeignKey('polls.id'), nullable=False)
    option_id = db.Column(db.Integer, db.ForeignKey('options.id'), nullable=False)
    date_created = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (db.UniqueConstraint('user_id', 'poll_id', name='_user_poll_uc'),)
    
    def __repr__(self):
        return f'<Vote user:{self.user_id} poll:{self.poll_id}>'

class Like(db.Model):
    __tablename__ = 'likes'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    poll_id = db.Column(db.Integer, db.ForeignKey('polls.id'), nullable=False)
    date_created = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (db.UniqueConstraint('user_id', 'poll_id', name='_user_poll_like_uc'),)
    
    def __repr__(self):
        return f'<Like user:{self.user_id} poll:{self.poll_id}>'

# Login required decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Routes
@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_id' in session:
        return redirect('/')
    
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        
        if password != confirm_password:
            flash('Passwords do not match.', 'error')
            return redirect(url_for('register'))
        
        if User.query.filter_by(username=username).first():
            flash('Username already exists.', 'error')
            return redirect(url_for('register'))
        
        new_user = User(username=username)
        new_user.set_password(password)
        db.session.add(new_user)
        db.session.commit()
        
        flash('Registration successful. Please log in.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect('/')
    
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            session['user_id'] = user.id
            session['username'] = user.username
            flash('Logged in successfully.', 'success')
            return redirect('/')
        else:
            flash('Invalid username or password.', 'error')
            return redirect(url_for('login'))
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    session.pop('username', None)
    flash('Logged out successfully.', 'success')
    return redirect(url_for('login'))

@app.route('/')
@login_required
def index():
    polls = Poll.query.order_by(Poll.date_created.desc()).all()
    
    # Get user's votes and likes
    user_votes = {vote.poll_id: vote.option_id for vote in Vote.query.filter_by(user_id=session['user_id']).all()}
    user_likes = {like.poll_id for like in Like.query.filter_by(user_id=session['user_id']).all()}
    
    return render_template('index.html', polls=polls, user_votes=user_votes, user_likes=user_likes)

@app.route('/addpoll', methods=['POST', 'GET'])
@login_required
def addpoll():
    if request.method == 'POST':
        question = request.form['question']
        options = request.form.getlist('options')
        
        new_poll = Poll(question=question, creator_id=session['user_id'])
        db.session.add(new_poll)
        db.session.commit()
        
        for option_text in options:
            if option_text.strip():
                new_option = Option(option_text=option_text, poll_id=new_poll.id)
                db.session.add(new_option)
        
        db.session.commit()
        flash('Poll created successfully.', 'success')
        return redirect('/')
    
    return render_template('addpoll.html')

@app.route('/vote/<int:poll_id>', methods=['POST'])
@login_required
def vote(poll_id):
    # Check if user already voted
    existing_vote = Vote.query.filter_by(user_id=session['user_id'], poll_id=poll_id).first()
    
    if existing_vote:
        flash('You have already voted on this poll.', 'error')
        return redirect(url_for('results', poll_id=poll_id))
    
    option_id = request.form.get('option')
    
    if option_id:
        option = Option.query.get_or_404(option_id)
        new_vote = Vote(user_id=session['user_id'], poll_id=poll_id, option_id=option_id)
        db.session.add(new_vote)
        db.session.commit()
        flash('Vote submitted successfully.', 'success')
    
    return redirect(url_for('results', poll_id=poll_id))

@app.route('/results/<int:poll_id>')
@login_required
def results(poll_id):
    poll = Poll.query.get_or_404(poll_id)
    total_votes = len(poll.votes)
    
    # Check if user has voted
    user_vote = Vote.query.filter_by(user_id=session['user_id'], poll_id=poll_id).first()
    
    return render_template('results.html', poll=poll, total_votes=total_votes, user_vote=user_vote)

@app.route('/delete/<int:poll_id>')
@login_required
def delete(poll_id):
    poll = Poll.query.get_or_404(poll_id)
    
    # Only allow creator to delete
    if poll.creator_id != session['user_id']:
        flash('You can only delete your own polls.', 'error')
        return redirect('/')
    
    db.session.delete(poll)
    db.session.commit()
    flash('Poll deleted successfully.', 'success')
    return redirect('/')

@app.route('/likes/<int:poll_id>')
@login_required
def likes(poll_id):
    poll = Poll.query.get_or_404(poll_id)
    
    # Check if user already liked
    existing_like = Like.query.filter_by(user_id=session['user_id'], poll_id=poll_id).first()
    
    if existing_like:
        # Unlike
        db.session.delete(existing_like)
        db.session.commit()
        flash('Poll unliked.', 'success')
    else:
        # Like
        new_like = Like(user_id=session['user_id'], poll_id=poll_id)
        db.session.add(new_like)
        db.session.commit()
        flash('Poll liked.', 'success')
    
    return redirect('/')


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)