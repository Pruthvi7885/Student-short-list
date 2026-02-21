from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from flask_mail import Mail, Message
from werkzeug.utils import secure_filename
import pandas as pd
import numpy as np
import os
from datetime import datetime

app = Flask(__name__)
app.secret_key = "lpu_deep_neural_master_final_2026"

# --- 1. CONFIGURATION & PATHS ---
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///lpu_final_admission.db'
app.config['UPLOAD_FOLDER'] = os.path.join('static', 'uploads')
EXCEL_FILE = 'lpu_advanced_records.xlsx'
CSV_FILE = 'lpu_merit_records.csv'

# Mail Setup
app.config.update(
    MAIL_SERVER='smtp.gmail.com', MAIL_PORT=587, MAIL_USE_TLS=True,
    MAIL_USERNAME='kittureddy7885@gmail.com', MAIL_PASSWORD='ayzg ffya clnc nujx' 
)

db = SQLAlchemy(app)
mail = Mail(app)

# --- 2. DEEP ANN ARCHITECTURE (4-8-4-1) ---
class DeepANN:
    def __init__(self):
        # Input(4) -> Hidden1(8) -> Hidden2(4) -> Output(1)
        self.W1 = np.random.randn(4, 8) * np.sqrt(2/4)
        self.b1 = np.zeros((1, 8))
        self.W2 = np.random.randn(8, 4) * np.sqrt(2/8)
        self.b2 = np.zeros((1, 4))
        self.W3 = np.random.randn(4, 1) * np.sqrt(2/4)
        self.b3 = np.zeros((1, 1))

    def relu(self, x): return np.maximum(0, x)
    def sigmoid(self, x): return 1 / (1 + np.exp(-x))

    def predict(self, X):
        # Forward pass through deep layers
        a1 = self.relu(np.dot(X, self.W1) + self.b1)
        a2 = self.relu(np.dot(a1, self.W2) + self.b2)
        return float(self.sigmoid(np.dot(a2, self.W3) + self.b3))

model = DeepANN()

# --- 3. SCHOLARSHIP & BRANCH DATA ---
COURSE_CRITERIA = {
    'CSE': {'total': 75, 'math': 80, 'phy': 70, 'subs': ['AI & ML', 'Data Science']},
    'ECE': {'total': 70, 'math': 70, 'phy': 80, 'subs': ['IoT', 'VLSI']},
    'ME':  {'total': 65, 'math': 65, 'phy': 70, 'subs': ['Robotics', 'EV Tech']},
    'Civil':{'total': 60, 'math': 60, 'phy': 60, 'subs': ['Smart Cities']}
}

def calculate_scholarship(avg_marks):
    now = datetime.now()
    phase1_end = datetime(2026, 2, 10)
    phase2_end = datetime(2026, 2, 20)
    
    if avg_marks >= 95: base = 50
    elif avg_marks >= 90: base = 40
    elif avg_marks >= 80: base = 30
    else: base = 0
    
    # Phase Timing Reductions
    if now <= phase1_end: return base
    elif now <= phase2_end: return max(0, base - 5)
    else: return max(0, base - 10)

# --- 4. DATABASE SCHEMA ---
class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    email = db.Column(db.String(100))
    mobile = db.Column(db.String(15))
    major_branch = db.Column(db.String(50))
    sub_branch = db.Column(db.String(50))
    marks_10 = db.Column(db.Float) #
    prev_pct = db.Column(db.Float) # 12th Marks
    reg_date = db.Column(db.DateTime, default=datetime.now) #
    mat = db.Column(db.Integer)
    phy = db.Column(db.Integer)
    che = db.Column(db.Integer)
    photo = db.Column(db.String(100))

# --- 5. DATA LOGGING (CSV & EXCEL) ---
def sync_data(s, ann_score, scholarship):
    row = {
        'ID': s.id, 'Name': s.name, 'Branch': s.major_branch, 
        '10th%': s.marks_10, '12th%': s.prev_pct, 
        'AI_Prob': f"{ann_score:.2f}", 'Scholarship': f"{scholarship}%",
        'Reg_Date': s.reg_date.strftime('%Y-%m-%d %H:%M:%S')
    }
    df = pd.DataFrame([row])
    # CSV Log
    df.to_csv(CSV_FILE, mode='a', index=False, header=not os.path.exists(CSV_FILE))
    # Excel Log
    if not os.path.exists(EXCEL_FILE): df.to_excel(EXCEL_FILE, index=False)
    else:
        with pd.ExcelWriter(EXCEL_FILE, mode='a', engine='openpyxl', if_sheet_exists='overlay') as writer:
            start_row = writer.book['Sheet1'].max_row
            df.to_excel(writer, index=False, header=False, startrow=start_row)

# --- 6. ROUTES ---

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        data = request.form
        pct, mat, phy = float(data['prev_pct']), int(data['mat']), int(data['phy'])
        branch = data['major_branch']
        
        # 6.1 Eligibility Check
        crit = COURSE_CRITERIA.get(branch)
        if pct < crit['total'] or mat < crit['math'] or phy < crit['phy']:
            recs = [b for b, c in COURSE_CRITERIA.items() if pct >= c['total'] and mat >= c['math'] and phy >= c['phy']]
            return render_template('register.html', error=True, recommendations=recs)

        # 6.2 Calculate Scholarship
        avg_marks = (float(data['marks_10']) + pct) / 2
        sch = calculate_scholarship(avg_marks)

        f = request.files.get('photo')
        fname = secure_filename(f.filename) if f else "default.png"
        if f: f.save(os.path.join(app.config['UPLOAD_FOLDER'], fname))

        new_s = Student(name=data['name'], email=data['email'], mobile=data['mobile'],
                        major_branch=branch, sub_branch=data['sub_branch'],
                        marks_10=float(data['marks_10']), prev_pct=pct,
                        mat=mat, phy=phy, che=int(data['che']), photo=fname)
        
        db.session.add(new_s); db.session.commit()
        
        # 6.3 Deep ANN Merit & Log
        X = np.array([[pct/100, mat/100, phy/100, int(data['che'])/100]])
        ai_val = model.predict(X)
        sync_data(new_s, ai_val, sch)
        
        return render_template('success.html', scholarship=sch)
    return render_template('register.html')

@app.route('/admin-login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST' and request.form['username'] == 'kittu' and request.form['password'] == 'lpu@123':
        session['admin'] = True; return redirect(url_for('admin_dashboard'))
    return render_template('admin_login.html')

@app.route('/admin-dashboard')
def admin_dashboard():
    if not session.get('admin'): return redirect(url_for('admin_login'))
    all_s = Student.query.order_by(Student.reg_date.desc()).all()
    # Rank globally by AI Prob
    ranked = sorted(all_s, key=lambda s: model.predict(np.array([[s.prev_pct/100, s.mat/100, s.phy/100, s.che/100]])), reverse=True)
    # Branch filters
    top5 = {b: [s for s in ranked if s.major_branch == b][:5] for b in COURSE_CRITERIA.keys()}
    return render_template('admin_dashboard.html', students=ranked, top5=top5)

@app.route('/view-student/<int:s_id>')
def view_student(s_id):
    if not session.get('admin'): return redirect(url_for('admin_login'))
    s = Student.query.get_or_404(s_id)
    return render_template('view_student.html', s=s)

@app.route('/allocate-seat/<int:s_id>/<int:rank>')
def allocate_seat(s_id, rank):
    if not session.get('admin'): return redirect(url_for('admin_login'))
    s = Student.query.get_or_404(s_id)
    msg_txt = f"LPU Admission: {s.name}, Rank #{rank} for {s.major_branch}. Check portal for details."
    try:
        # Dual Notification
        for target in [s.email, f"{s.mobile}@vtext.com"]:
            msg = Message("Shortlist Notice", sender=app.config['MAIL_USERNAME'], recipients=[target])
            msg.body = msg_txt; mail.send(msg)
        flash(f"✅ Notified {s.name}")
    except Exception as e: flash(f"❌ Error: {str(e)}")
    return redirect(url_for('admin_dashboard'))

@app.route('/logout')
def logout(): session.clear(); return redirect(url_for('index'))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        if not os.path.exists(app.config['UPLOAD_FOLDER']): os.makedirs(app.config['UPLOAD_FOLDER'])
    app.run(debug=True)