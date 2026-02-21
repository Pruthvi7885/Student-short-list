from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from flask_mail import Mail, Message
from werkzeug.utils import secure_filename
import pandas as pd
import numpy as np
import os
import random
import string
from datetime import datetime

app = Flask(__name__)
app.secret_key = "lpu_deep_neural_portal_2026_v12"

# --- 1. CONFIGURATION ---
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///lpu_final_admission.db'
app.config['UPLOAD_FOLDER'] = os.path.join('static', 'uploads')
EXCEL_FILE = 'lpu_advanced_records.xlsx'
CSV_FILE = 'lpu_merit_records.csv'

# Mail Configuration
app.config.update(
    MAIL_SERVER='smtp.gmail.com', MAIL_PORT=587, MAIL_USE_TLS=True,
    MAIL_USERNAME='kittureddy7885@gmail.com', MAIL_PASSWORD='ayzg ffya clnc nujx' 
)

db = SQLAlchemy(app)
mail = Mail(app)

# --- 2. DEEP ANN ARCHITECTURE (4-8-4-1) ---
class DeepANN:
    def __init__(self):
        self.W1 = np.random.randn(4, 8) * np.sqrt(2/4)
        self.b1 = np.zeros((1, 8))
        self.W2 = np.random.randn(8, 4) * np.sqrt(2/8)
        self.b2 = np.zeros((1, 4))
        self.W3 = np.random.randn(4, 1) * np.sqrt(2/4)
        self.b3 = np.zeros((1, 1))

    def relu(self, x): return np.maximum(0, x)
    def sigmoid(self, x): return 1 / (1 + np.exp(-x))

    def predict(self, X):
        a1 = self.relu(np.dot(X, self.W1) + self.b1)
        a2 = self.relu(np.dot(a1, self.W2) + self.b2)
        return float(self.sigmoid(np.dot(a2, self.W3) + self.b3))

model = DeepANN()

# --- 3. DATABASE SCHEMA ---
class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    unique_id = db.Column(db.String(20), unique=True)
    name = db.Column(db.String(100))
    email = db.Column(db.String(100), unique=True)
    mobile = db.Column(db.String(15))
    father_name = db.Column(db.String(100))
    father_occ = db.Column(db.String(100))
    mother_occ = db.Column(db.String(100))
    major_branch = db.Column(db.String(50))
    sub_branch = db.Column(db.String(50))
    marks_10 = db.Column(db.Float)
    prev_pct = db.Column(db.Float) 
    reg_date = db.Column(db.DateTime, default=datetime.now)
    mat = db.Column(db.Integer)
    phy = db.Column(db.Integer)
    che = db.Column(db.Integer)
    photo = db.Column(db.String(100))
    is_notified = db.Column(db.Boolean, default=False) 

# --- 4. DATA LOGGING ---
def sync_data(s, ann_score):
    row = {
        'UID': s.unique_id, 'Name': s.name, 'Email': s.email, 'Mobile': s.mobile,
        'Branch': s.major_branch, 'AI_Prob': f"{ann_score:.2f}", 
        'Reg_Date': s.reg_date.strftime('%Y-%m-%d %H:%M')
    }
    df = pd.DataFrame([row])
    df.to_csv(CSV_FILE, mode='a', index=False, header=not os.path.exists(CSV_FILE))
    if not os.path.exists(EXCEL_FILE): 
        df.to_excel(EXCEL_FILE, index=False)
    else:
        with pd.ExcelWriter(EXCEL_FILE, mode='a', engine='openpyxl', if_sheet_exists='overlay') as writer:
            start_row = writer.book['Sheet1'].max_row
            df.to_excel(writer, index=False, header=False, startrow=start_row)

# --- 5. ROUTES ---

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        data = request.form
        
        # 5.1 Silent Duplicate Check
        existing = Student.query.filter_by(email=data['email']).first()
        if existing:
            return render_template('registration_completed.html')

        # 5.2 Unique ID & Photo
        u_id = "LPU" + "".join(random.choices(string.digits, k=6))
        f = request.files.get('photo')
        fname = secure_filename(f.filename) if f else "default.png"
        if f: f.save(os.path.join(app.config['UPLOAD_FOLDER'], fname))

        # 5.3 Commit Student
        new_s = Student(
            unique_id=u_id, name=data['name'], email=data['email'], mobile=data['mobile'],
            father_name=data['father_name'], father_occ=data['father_occ'], mother_occ=data['mother_occ'],
            major_branch=data['major_branch'], sub_branch=data['sub_branch'],
            marks_10=float(data['marks_10']), prev_pct=float(data['prev_pct']),
            mat=int(data['mat']), phy=int(data['phy']), che=int(data['che']), photo=fname
        )
        db.session.add(new_s); db.session.commit()
        
        # 5.4 Send ID via Email
        try:
            msg = Message("LPU Registration ID", sender=app.config['MAIL_USERNAME'], recipients=[new_s.email])
            msg.body = f"Hello {new_s.name},\n\nRegistration complete. Your Unique ID is: {u_id}.\nLogin after admin shortlist."
            mail.send(msg)
        except: pass

        # 5.5 ANN Logic & Sync
        X = np.array([[new_s.prev_pct/100, new_s.mat/100, new_s.phy/100, new_s.che/100]])
        sync_data(new_s, model.predict(X))
        
        return render_template('registration_completed.html')
    return render_template('register.html')

@app.route('/student-login', methods=['GET', 'POST'])
def student_login():
    if request.method == 'POST':
        email, u_id = request.form['email'], request.form['unique_id']
        s = Student.query.filter_by(email=email, unique_id=u_id).first()
        if s:
            if s.is_notified:
                session['student_id'] = s.id
                return redirect(url_for('student_portal'))
            flash("Login disabled until Admin shortlisting is completed.")
        else:
            flash("Invalid credentials.")
    return render_template('student_login.html')

@app.route('/student-portal')
def student_portal():
    if not session.get('student_id'): return redirect(url_for('student_login'))
    s = Student.query.get(session['student_id'])
    avg = (s.marks_10 + s.prev_pct) / 2
    scholarship = 50 if avg >= 95 else 40 if avg >= 90 else 30 if avg >= 80 else 0
    return render_template('student_portal.html', s=s, scholarship=scholarship)

@app.route('/admin-dashboard')
def admin_dashboard():
    if not session.get('admin'): return redirect(url_for('admin_login'))
    search = request.args.get('search')
    if search:
        students = Student.query.filter((Student.name.contains(search)) | (Student.mobile.contains(search))).all()
    else:
        students = Student.query.order_by(Student.reg_date.desc()).all()
    
    ranked = sorted(students, key=lambda x: model.predict(np.array([[x.prev_pct/100, x.mat/100, x.phy/100, x.che/100]])), reverse=True)
    return render_template('admin_dashboard.html', students=ranked)

@app.route('/allocate-seat/<int:s_id>/<int:rank>')
def allocate_seat(s_id, rank):
    s = Student.query.get_or_404(s_id)
    s.is_notified = True 
    db.session.commit()
    # Logic to notify student via email about activation...
    flash(f"Student {s.name} activated.")
    return redirect(url_for('admin_dashboard'))

@app.route('/admin-login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST' and request.form['username'] == 'kittu' and request.form['password'] == 'lpu@123':
        session['admin'] = True; return redirect(url_for('admin_dashboard'))
    return render_template('admin_login.html')

@app.route('/logout')
def logout():
    session.clear(); return redirect(url_for('index'))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        if not os.path.exists(app.config['UPLOAD_FOLDER']): os.makedirs(app.config['UPLOAD_FOLDER'])
    app.run(debug=True)