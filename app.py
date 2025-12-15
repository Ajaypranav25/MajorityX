from flask import Flask, render_template, url_for, request, redirect
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

app = Flask(__name__)

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

class Poll(db.Model):
    __tablename__ = 'polls'
    
    id = db.Column(db.Integer, primary_key=True)
    question = db.Column(db.String(255), nullable=False) 
    date_created = db.Column(db.DateTime, default=datetime.utcnow) 
    

    likes = db.Column(db.Integer, default=0) 
    
    options = db.relationship('Option', backref='poll', lazy=True, cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<Poll {self.id}: {self.question}>'

class Option(db.Model):
    __tablename__ = 'options'
    
    id = db.Column(db.Integer, primary_key=True)
    option_text = db.Column(db.String(100), nullable=False) 
    votes = db.Column(db.Integer, default=0)
    poll_id = db.Column(db.Integer, db.ForeignKey('polls.id'), nullable=False)
    
    def __repr__(self):
        return f'<Option {self.id}: {self.option_text} ({self.votes} votes)>'

@app.route('/')
def index():
   
    polls = Poll.query.order_by(Poll.likes.desc()).all()
    return render_template('index.html', polls=polls)

@app.route('/addpoll', methods=['POST', 'GET'])
def addpoll():
    if request.method == 'POST':
        question = request.form['question']
        options = request.form.getlist('options')
        
        new_poll = Poll(question=question)
        db.session.add(new_poll)
        db.session.commit()
        
        for option_text in options:
            if option_text.strip():
                new_option = Option(option_text=option_text, poll_id=new_poll.id)
                db.session.add(new_option)
        
        db.session.commit()
        return redirect('/')
    
    return render_template('addpoll.html')

@app.route('/vote/<int:poll_id>', methods=['POST'])
def vote(poll_id):
    option_id = request.form.get('option')
    
    if option_id:
        option = Option.query.get_or_404(option_id)
        option.votes += 1
        db.session.commit()
    
    return redirect(url_for('results', poll_id=poll_id))

@app.route('/results/<int:poll_id>')
def results(poll_id):
    poll = Poll.query.get_or_404(poll_id)
    total_votes = sum(option.votes for option in poll.options)
    return render_template('results.html', poll=poll, total_votes=total_votes)

@app.route('/delete/<int:poll_id>')
def delete(poll_id):
    poll = Poll.query.get_or_404(poll_id)
    db.session.delete(poll)
    db.session.commit()
    return redirect('/')

@app.route('/likes/<int:poll_id>')
def likes(poll_id):
    
    poll = Poll.query.get_or_404(poll_id)
    poll.likes += 1 
    db.session.commit() 
    return redirect('/')





if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)