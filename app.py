import os, sqlite3
from functools import wraps
from flask import Flask, request, redirect, url_for, session, flash, render_template_string, g
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or "zcity-local-development-only-change-me"
DB = os.environ.get("DATABASE_PATH", "/data/zcity.db" if os.path.isdir("/data") else "zcity.db")

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

@app.teardown_appcontext
def close_db(_):
    conn = g.pop("db", None)
    if conn: conn.close()

def init_db():
    conn = sqlite3.connect(DB)
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, password TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'member', gang_id INTEGER);
    CREATE TABLE IF NOT EXISTS gangs(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, description TEXT DEFAULT '', points INTEGER NOT NULL DEFAULT 0, level INTEGER NOT NULL DEFAULT 0, created_by INTEGER);
    CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY, gang_id INTEGER, title TEXT NOT NULL, details TEXT DEFAULT '', reward INTEGER NOT NULL DEFAULT 0, status TEXT DEFAULT 'مفتوحة');
    CREATE TABLE IF NOT EXISTS expansions(id INTEGER PRIMARY KEY, gang_id INTEGER NOT NULL, level INTEGER NOT NULL, cost INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'قيد المراجعة', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS join_requests(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, gang_id INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'قيد المراجعة', created_at TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(user_id,gang_id));
    """)
    conn.commit(); conn.close()

def login_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        if not session.get("uid"): return redirect(url_for("login"))
        return fn(*a, **kw)
    return wrapper

def user():
    if not session.get("uid"): return None
    return db().execute("SELECT * FROM users WHERE id=?", (session["uid"],)).fetchone()

BASE = """
<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Z Ctiy | منصة العصابات</title><style>
:root{--bg:#090812;--panel:#151126;--panel2:#20183a;--purple:#9560ff;--pink:#d26cff;--muted:#aaa3bd;--line:#30264b}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(circle at 80% 0,#241344 0,transparent 35%),var(--bg);color:#f7f3ff;font-family:Tahoma,Arial,sans-serif}
header{padding:18px 5%;display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid var(--line);background:#0d0a18eF;position:sticky;top:0}
.logo{font-size:22px;font-weight:bold;color:#d7b7ff;letter-spacing:1px}.wrap{max-width:1100px;margin:30px auto;padding:0 18px}
.hero{padding:28px;border:1px solid var(--line);border-radius:22px;background:linear-gradient(135deg,#21153b,#120f20);margin-bottom:22px}
h1{margin:0 0 8px;font-size:28px}h2{font-size:20px;color:#d8baff}p,.muted{color:var(--muted);line-height:1.8}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px}.card{background:var(--panel);border:1px solid var(--line);border-radius:18px;padding:20px;margin-bottom:16px}
.btn,button{display:inline-block;background:linear-gradient(120deg,var(--purple),#713bd1);color:white;border:0;border-radius:11px;padding:11px 17px;text-decoration:none;font-weight:bold;cursor:pointer}
.btn.secondary{background:#29213e;border:1px solid #51406f}.btn.danger{background:#6e294b}
input,textarea{width:100%;padding:12px;border-radius:10px;border:1px solid #493b65;background:#0e0b18;color:white;margin:7px 0 14px}label{color:#d9c8f5}
table{width:100%;border-collapse:collapse}td,th{text-align:right;padding:12px;border-bottom:1px solid var(--line)}th{color:#d7b7ff}
.stat{font-size:27px;font-weight:bold;color:#d7b7ff}.nav{display:flex;gap:10px;flex-wrap:wrap}.pill{display:inline-block;padding:5px 10px;background:#34224f;border-radius:30px;color:#e5d2ff;font-size:12px}
.notice{padding:12px;border-radius:10px;background:#251b3a;margin:10px 0}.empty{padding:18px;text-align:center;color:var(--muted)}
@media(max-width:600px){header{padding:14px}.wrap{margin:18px auto}.hero{padding:20px}h1{font-size:23px}td,th{padding:8px;font-size:13px}}
</style></head><body><header><div class="logo">🎖️ Z Ctiy</div><div class="nav">
{% if me %}<span class="pill">{{me.username}}</span><a class="btn secondary" href="{{url_for('dashboard')}}">لوحتي</a><a class="btn secondary" href="{{url_for('logout')}}">خروج</a>{% else %}<a class="btn secondary" href="{{url_for('login')}}">دخول</a><a class="btn" href="{{url_for('register')}}">إنشاء حساب</a>{% endif %}
</div></header><main class="wrap">
{% with msgs=get_flashed_messages() %}{% for m in msgs %}<div class="notice">{{m}}</div>{% endfor %}{% endwith %}
{{content|safe}}</main></body></html>
"""

def page(content, **ctx):
    return render_template_string(BASE, content=render_template_string(content, **ctx), me=user())

@app.route("/")
def home():
    gangs=db().execute("SELECT * FROM gangs ORDER BY points DESC").fetchall()
    content="""<section class="hero"><h1>منصة إدارة عصابات Z Ctiy</h1><p>نظام مستقل لإدارة العصابات والأعضاء والمهام والنقاط والتوسعات، بواجهة عربية مناسبة للآيباد والجوال.</p><div class="nav"><a class="btn" href="{{url_for('register')}}">ابدأ الآن</a><a class="btn secondary" href="{{url_for('gangs')}}">استعراض العصابات</a></div></section>
    <h2>العصابات المسجلة</h2><div class="grid">{% for gang in gangs %}<div class="card"><h3>{{gang.name}}</h3><p>{{gang.description or 'لا يوجد وصف'}}</p><span class="pill">{{gang.points}} نقطة</span></div>{% else %}<div class="card empty">لا توجد عصابات مسجلة حتى الآن.</div>{% endfor %}</div>"""
    return page(content, gangs=gangs)

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method=="POST":
        name=request.form.get("username","").strip(); pw=request.form.get("password","")
        if len(name)<3 or len(pw)<6: flash("اسم المستخدم 3 أحرف على الأقل وكلمة المرور 6 أحرف على الأقل."); return redirect(url_for("register"))
        try:
            cur=db().execute("INSERT INTO users(username,password) VALUES(?,?)",(name,generate_password_hash(pw))); db().commit()
            session["uid"]=cur.lastrowid; return redirect(url_for("dashboard"))
        except sqlite3.IntegrityError: flash("اسم المستخدم مستخدم بالفعل.")
    return page("""<div class="card"><h1>إنشاء حساب</h1><form method="post"><label>اسم المستخدم</label><input name="username" required minlength="3"><label>كلمة المرور</label><input type="password" name="password" required minlength="6"><button>إنشاء الحساب</button></form></div>""")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method=="POST":
        u=db().execute("SELECT * FROM users WHERE username=?",(request.form.get("username","").strip(),)).fetchone()
        if u and check_password_hash(u["password"],request.form.get("password","")):
            session["uid"]=u["id"]; return redirect(url_for("dashboard"))
        flash("بيانات الدخول غير صحيحة.")
    return page("""<div class="card"><h1>تسجيل الدخول</h1><form method="post"><label>اسم المستخدم</label><input name="username" required><label>كلمة المرور</label><input type="password" name="password" required><button>دخول</button></form></div>""")

@app.route("/logout")
def logout(): session.clear(); return redirect(url_for("home"))

@app.route("/gangs")
def gangs():
    rows=db().execute("SELECT g.*,u.username leader FROM gangs g LEFT JOIN users u ON u.id=g.created_by ORDER BY g.points DESC").fetchall()
    return page("""<h1>العصابات</h1><div class="grid">{% for g in rows %}<div class="card"><h2>{{g.name}}</h2><p>{{g.description or 'لا يوجد وصف'}}</p><p>القائد: {{g.leader or '—'}}</p><span class="pill">{{g.points}} نقطة</span>{% if me and not me.gang_id %}<form method="post" action="{{url_for('join_gang',gid=g.id)}}"><button class="btn secondary">طلب انضمام</button></form>{% endif %}</div>{% else %}<div class="card empty">لا توجد عصابات حاليًا.</div>{% endfor %}</div>""", rows=rows)

@app.route("/join/<int:gid>",methods=["POST"])
@login_required
def join_gang(gid):
    u=user()
    if u["gang_id"]: flash("أنت منضم إلى عصابة بالفعل.")
    else:
        gang=db().execute("SELECT id FROM gangs WHERE id=?",(gid,)).fetchone()
        if gang:
            db().execute("INSERT OR IGNORE INTO join_requests(user_id,gang_id) VALUES(?,?)",(u["id"],gid)); db().commit(); flash("تم إرسال طلب الانضمام لقائد العصابة.")
    return redirect(url_for("gangs"))

@app.route("/join-request/<int:rid>",methods=["POST"])
@login_required
def decide_join(rid):
    u=user(); req=db().execute("SELECT * FROM join_requests WHERE id=? AND status='قيد المراجعة'",(rid,)).fetchone()
    if not req: flash("الطلب غير موجود."); return redirect(url_for("dashboard"))
    gang=db().execute("SELECT * FROM gangs WHERE id=?",(req["gang_id"],)).fetchone()
    if not gang or (gang["created_by"]!=u["id"] and u["role"]!="admin"): return "غير مصرح",403
    if request.form.get("decision")=="approve":
        target=db().execute("SELECT gang_id FROM users WHERE id=?",(req["user_id"],)).fetchone()
        if target and not target["gang_id"]:
            db().execute("UPDATE users SET gang_id=? WHERE id=?",(req["gang_id"],req["user_id"]))
            db().execute("UPDATE join_requests SET status='مقبول' WHERE id=?",(rid,)); flash("تم قبول العضو.")
        else: db().execute("UPDATE join_requests SET status='مرفوض' WHERE id=?",(rid,)); flash("العضو مرتبط بعصابة أخرى.")
    else: db().execute("UPDATE join_requests SET status='مرفوض' WHERE id=?",(rid,)); flash("تم رفض الطلب.")
    db().commit(); return redirect(url_for("dashboard"))

@app.route("/create-gang",methods=["GET","POST"])
@login_required
def create_gang():
    if user()["gang_id"]: flash("أنت منضم إلى عصابة بالفعل."); return redirect(url_for("dashboard"))
    if request.method=="POST":
        name=request.form.get("name","").strip(); desc=request.form.get("description","").strip()
        if len(name)<2: flash("اكتب اسم العصابة."); return redirect(url_for("create_gang"))
        try:
            cur=db().execute("INSERT INTO gangs(name,description,created_by) VALUES(?,?,?)",(name,desc,session["uid"]))
            db().execute("UPDATE users SET gang_id=? WHERE id=?",(cur.lastrowid,session["uid"])); db().commit()
            flash("تم إنشاء العصابة وأصبحت قائدها."); return redirect(url_for("dashboard"))
        except sqlite3.IntegrityError: flash("اسم العصابة موجود مسبقًا.")
    return page("""<div class="card"><h1>إنشاء عصابة</h1><form method="post"><label>اسم العصابة</label><input name="name" required><label>الوصف</label><textarea name="description"></textarea><button>إنشاء العصابة</button></form></div>""")

@app.route("/dashboard")
@login_required
def dashboard():
    u=user()
    if not u["gang_id"]:
        return page("""<section class="hero"><h1>مرحبًا {{me.username}}</h1><p>ابدأ بإنشاء عصابتك أو استعرض العصابات الموجودة.</p><a class="btn" href="{{url_for('create_gang')}}">إنشاء عصابة</a> <a class="btn secondary" href="{{url_for('gangs')}}">استعراض العصابات</a></section>""")
    gang=db().execute("SELECT * FROM gangs WHERE id=?",(u["gang_id"],)).fetchone()
    members=db().execute("SELECT username,role FROM users WHERE gang_id=?",(gang["id"],)).fetchall()
    tasks=db().execute("SELECT * FROM tasks WHERE gang_id=? ORDER BY id DESC",(gang["id"],)).fetchall()
    join_requests=db().execute("SELECT jr.id,u.username FROM join_requests jr JOIN users u ON u.id=jr.user_id WHERE jr.gang_id=? AND jr.status='قيد المراجعة'",(gang["id"],)).fetchall()
    ex=db().execute("SELECT * FROM expansions WHERE gang_id=? ORDER BY id DESC",(gang["id"],)).fetchall()
    is_leader=gang["created_by"]==u["id"] or u["role"]=="admin"
    return page("""<section class="hero"><h1>لوحة {{gang.name}}</h1><p>{{gang.description}}</p><div class="grid"><div class="card"><div class="stat">{{gang.points}}</div><p>النقاط</p></div><div class="card"><div class="stat">{{members|length}}</div><p>الأعضاء</p></div><div class="card"><div class="stat">{{gang.level}}</div><p>مستوى التوسعة</p></div></div></section>
    <div class="nav"><a class="btn secondary" href="{{url_for('gangs')}}">العصابات</a>{% if is_leader %}<a class="btn secondary" href="#tasks">إدارة المهام</a>{% endif %}</div>
    <div class="card"><h2>الأعضاء</h2>{% for m in members %}<span class="pill">{{m.username}}</span> {% endfor %}</div>
    {% if is_leader %}<div class="card"><h2>طلبات الانضمام</h2>{% for r in join_requests %}<div class="notice">{{r.username}} <form method="post" action="{{url_for('decide_join',rid=r.id)}}" style="display:inline"><button name="decision" value="approve">قبول</button> <button class="btn danger" name="decision" value="reject">رفض</button></form></div>{% else %}<p>لا توجد طلبات معلقة.</p>{% endfor %}</div>{% endif %}
    <div class="card"><h2>التوسعات</h2><p>الأولى 150 نقطة — الثانية 400 نقطة — الثالثة 1000 نقطة.</p><form method="post" action="{{url_for('request_expansion')}}"><button class="btn">طلب التوسعة التالية</button></form><table><tr><th>المستوى</th><th>التكلفة</th><th>الحالة</th></tr>{% for x in ex %}<tr><td>{{x.level}}</td><td>{{x.cost}}</td><td>{{x.status}}</td></tr>{% else %}<tr><td colspan="3">لا توجد طلبات.</td></tr>{% endfor %}</table></div>
    <div class="card" id="tasks"><h2>المهام</h2>{% if is_leader %}<form method="post" action="{{url_for('add_task')}}"><input name="title" placeholder="اسم المهمة" required><input name="details" placeholder="تفاصيل المهمة"><input type="number" min="0" name="reward" placeholder="مكافأة النقاط" required><button>إضافة مهمة</button></form>{% endif %}{% for t in tasks %}<div class="notice"><b>{{t.title}}</b> — {{t.details}} <span class="pill">{{t.reward}} نقطة</span></div>{% else %}<p>لا توجد مهام.</p>{% endfor %}</div>""", gang=gang,members=members,tasks=tasks,ex=ex,is_leader=is_leader,join_requests=join_requests)

@app.route("/task",methods=["POST"])
@login_required
def add_task():
    u=user(); gang=db().execute("SELECT * FROM gangs WHERE id=?",(u["gang_id"],)).fetchone()
    if not gang or (gang["created_by"]!=u["id"] and u["role"]!="admin"): flash("هذه الخاصية للقائد فقط.")
    else:
        reward=max(0,min(100000,int(request.form.get("reward",0))))
        db().execute("INSERT INTO tasks(gang_id,title,details,reward) VALUES(?,?,?,?)",(gang["id"],request.form["title"],request.form.get("details",""),reward)); db().commit(); flash("تمت إضافة المهمة.")
    return redirect(url_for("dashboard"))

@app.route("/expansion",methods=["POST"])
@login_required
def request_expansion():
    u=user()
    if not u["gang_id"]: return redirect(url_for("dashboard"))
    gang=db().execute("SELECT * FROM gangs WHERE id=?",(u["gang_id"],)).fetchone()
    level=gang["level"]+1; costs={1:150,2:400,3:1000}
    if level not in costs: flash("وصلت العصابة إلى أعلى مستوى توسعة.")
    elif gang["points"]<costs[level]: flash("نقاط العصابة غير كافية.")
    else:
        pending=db().execute("SELECT id FROM expansions WHERE gang_id=? AND status='قيد المراجعة'",(gang["id"],)).fetchone()
        if pending: flash("لديكم طلب توسعة قيد المراجعة بالفعل.")
        else: db().execute("INSERT INTO expansions(gang_id,level,cost) VALUES(?,?,?)",(gang["id"],level,costs[level])); db().commit(); flash("تم إرسال طلب التوسعة إلى قائد العصابات.")
    return redirect(url_for("dashboard"))

@app.route("/admin")
@login_required
def admin():
    if user()["role"]!="admin": return "غير مصرح",403
    requests=db().execute("SELECT e.*,g.name FROM expansions e JOIN gangs g ON g.id=e.gang_id WHERE e.status='قيد المراجعة' ORDER BY e.id").fetchall()
    gangs=db().execute("SELECT * FROM gangs ORDER BY name").fetchall()
    return page("""<h1>لوحة قائد العصابات</h1><div class="card"><h2>طلبات التوسعة</h2>{% for r in requests %}<div class="notice"><b>{{r.name}}</b> — توسعة {{r.level}} — {{r.cost}} نقطة<form method="post" action="{{url_for('decide_expansion',eid=r.id)}}" style="display:inline"><button name="decision" value="approve">قبول</button> <button class="btn danger" name="decision" value="reject">رفض</button></form></div>{% else %}<p>لا توجد طلبات معلقة.</p>{% endfor %}</div>
    <div class="card"><h2>إدارة النقاط</h2>{% for g in gangs %}<form method="post" action="{{url_for('adjust_points',gid=g.id)}}"><b>{{g.name}}</b> — {{g.points}} نقطة <input type="number" name="amount" placeholder="عدد النقاط (+ أو -)" required><button>تحديث</button></form>{% endfor %}</div>""",requests=requests,gangs=gangs)

@app.route("/admin/expansion/<int:eid>",methods=["POST"])
@login_required
def decide_expansion(eid):
    if user()["role"]!="admin": return "غير مصرح",403
    conn=db(); e=conn.execute("SELECT * FROM expansions WHERE id=?",(eid,)).fetchone()
    if e and e["status"]=="قيد المراجعة":
        if request.form.get("decision")=="approve":
            gng=conn.execute("SELECT * FROM gangs WHERE id=?",(e["gang_id"],)).fetchone()
            if gng and gng["points"]>=e["cost"]:
                conn.execute("UPDATE gangs SET points=points-?,level=? WHERE id=?",(e["cost"],e["level"],e["gang_id"]))
                conn.execute("UPDATE expansions SET status='مقبولة' WHERE id=?",(eid,))
            else: conn.execute("UPDATE expansions SET status='مرفوضة' WHERE id=?",(eid,))
        else: conn.execute("UPDATE expansions SET status='مرفوضة' WHERE id=?",(eid,))
        conn.commit()
    return redirect(url_for("admin"))

@app.route("/admin/points/<int:gid>",methods=["POST"])
@login_required
def adjust_points(gid):
    if user()["role"]!="admin": return "غير مصرح",403
    amount=int(request.form.get("amount",0))
    db().execute("UPDATE gangs SET points=MAX(0,points+?) WHERE id=?",(amount,gid)); db().commit()
    flash("تم تحديث النقاط."); return redirect(url_for("admin"))

@app.cli.command("make-admin")
def make_admin():
    username=os.environ.get("ADMIN_USERNAME")
    password=os.environ.get("ADMIN_PASSWORD")
    if not username or not password: print("Set ADMIN_USERNAME and ADMIN_PASSWORD first."); return
    conn=sqlite3.connect(DB)
    conn.execute("INSERT OR IGNORE INTO users(username,password,role) VALUES(?,?, 'admin')",(username,generate_password_hash(password)))
    conn.execute("UPDATE users SET role='admin' WHERE username=?",(username,))
    conn.commit(); conn.close(); print("Admin account ready.")

init_db()
@app.route("/health")
def health(): return {"status":"ok","app":"Z Ctiy"}

if __name__=="__main__": app.run(host="0.0.0.0",port=int(os.environ.get("PORT",5000)))
