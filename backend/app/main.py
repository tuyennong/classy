# -*- coding: utf-8 -*-
"""Classy - Thời khóa biểu lớp học | FastAPI backend (SQLite, JWT stdlib HMAC).
Hỗ trợ nhiều lớp: GV tạo lớp, mỗi HS thuộc đúng 1 lớp, chọn lớp bằng dropdown.
"""
import os, json, csv, io, uuid, hmac, hashlib, base64, secrets
from datetime import datetime, timedelta, date
from typing import Optional
from fastapi import FastAPI, HTTPException, Depends, Request, Query
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DB_PATH = os.path.join(BASE, "database", "classy.db")
FRONTEND = os.path.join(BASE, "frontend", "index.html")
SECRET = os.environ.get("CLASSY_SECRET", "classy-secret-2026-doi-trong-production")

app = FastAPI(title="Classy – Thời khóa biểu của lớp mình", version="1.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# ---------------- DB ----------------
import sqlite3
def db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    c = sqlite3.connect(DB_PATH); c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON"); return c

USER_PROFILE_COLS = ["student_code","dob","gender","parent_name","parent_phone","address","email","profile_note"]

def init_db():
    c = db(); cur = c.cursor()
    cur.executescript("""
    CREATE TABLE IF NOT EXISTS classes(id TEXT PRIMARY KEY,name TEXT NOT NULL,year TEXT,teacher_id TEXT,chat_locked INTEGER DEFAULT 0,room TEXT,description TEXT);
    CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,full_name TEXT NOT NULL,username TEXT UNIQUE NOT NULL,password_hash TEXT NOT NULL,avatar TEXT,color TEXT DEFAULT '#B8A5F5',role TEXT NOT NULL,class_id TEXT,is_active INTEGER DEFAULT 1,teach_subject TEXT,
        student_code TEXT,dob TEXT,gender TEXT,parent_name TEXT,parent_phone TEXT,address TEXT,email TEXT,profile_note TEXT);
    CREATE TABLE IF NOT EXISTS subjects(id TEXT PRIMARY KEY,name TEXT UNIQUE NOT NULL,color TEXT NOT NULL,icon TEXT DEFAULT 'book');
    CREATE TABLE IF NOT EXISTS schedules(id TEXT PRIMARY KEY,class_id TEXT NOT NULL,subject_id TEXT,subject_name TEXT,teacher_name TEXT,weekday INTEGER,study_date TEXT NOT NULL,session TEXT NOT NULL,period_number INTEGER,start_time TEXT,end_time TEXT,room TEXT,note TEXT,status TEXT DEFAULT 'active',recurrence_type TEXT,created_by TEXT,updated_at TEXT);
    CREATE TABLE IF NOT EXISTS absences(id TEXT PRIMARY KEY,student_id TEXT NOT NULL,class_id TEXT NOT NULL,absence_date TEXT NOT NULL,absence_type TEXT NOT NULL,session TEXT,period_number INTEGER,half_period_type TEXT,reason TEXT,note TEXT,status TEXT DEFAULT 'pending',reviewed_by TEXT,review_note TEXT,reviewed_at TEXT,created_at TEXT);
    CREATE TABLE IF NOT EXISTS messages(id TEXT PRIMARY KEY,class_id TEXT NOT NULL,sender_id TEXT NOT NULL,message_type TEXT DEFAULT 'text',content TEXT NOT NULL,attachment_url TEXT,created_at TEXT,deleted_at TEXT);
    CREATE TABLE IF NOT EXISTS pins(id TEXT PRIMARY KEY,class_id TEXT NOT NULL,message_id TEXT NOT NULL,pinned_by TEXT,created_at TEXT);
    CREATE TABLE IF NOT EXISTS notifications(id TEXT PRIMARY KEY,user_id TEXT NOT NULL,title TEXT,content TEXT,type TEXT,reference_id TEXT,is_read INTEGER DEFAULT 0,created_at TEXT);
    """)
    # Migration cho DB cũ: thêm cột hồ sơ HS còn thiếu
    have = {r[1] for r in cur.execute("PRAGMA table_info(users)")}
    for col in USER_PROFILE_COLS:
        if col not in have: cur.execute(f"ALTER TABLE users ADD COLUMN {col} TEXT")
    have_c = {r[1] for r in cur.execute("PRAGMA table_info(classes)")}
    for col,typ in [("room","TEXT"),("description","TEXT")]:
        if col not in have_c: cur.execute(f"ALTER TABLE classes ADD COLUMN {col} {typ}")
    c.commit(); seed(c); c.close()

def hash_pw(pw):
    salt = secrets.token_hex(8)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 100_000).hex()
    return f"{salt}${h}"
def check_pw(pw, stored):
    try:
        salt, h = stored.split("$", 1)
        return hmac.compare_digest(hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 100_000).hex(), h)
    except Exception: return False

CLASS_ID = "class_10a1"
CLASS2_ID = "class_11a3"
SUBJECTS = [("Toán","#B8A5F5","calculator"),("Ngữ văn","#FFC6D9","book-open"),("Tiếng Anh","#B9DDF8","language"),
("Vật lý","#A9D6F5","atom"),("Hóa học","#B8E6D0","flask"),("Sinh học","#FFF3B0","leaf"),("Lịch sử","#FFE0B2","calendar"),
("Địa lý","#FFCFBF","map-pin"),("GDCD","#DCC7F5","heart"),("Thể dục","#B5E7A0","dumbbell")]
TEACHERS = ["Cô Lan","Thầy Minh","Cô Hoa","Thầy Nam","Cô Mai","Cô Hương"]
# username, họ tên, giới tính, ngày sinh, SĐT phụ huynh (demo), địa chỉ
STUDENTS = [
 ("hs.an","An Nguyễn","Nam","12/03/2010","Nguyễn Văn Hùng","0912345601","12 Lê Lợi, Quận 1, TP.HCM"),
 ("hs.binh","Bình Trần","Nam","28/07/2010","Trần Thị Lan","0912345602","45 Nguyễn Huệ, Quận 1, TP.HCM"),
 ("hs.chi","Chi Võ","Nữ","05/11/2010","Võ Minh Tuấn","0912345603","78 Pasteur, Quận 3, TP.HCM"),
 ("hs.minh","Minh Hoàng","Nam","19/01/2010","Hoàng Đức Anh","0912345604","9 Hai Bà Trưng, Quận 3, TP.HCM"),
 ("hs.lan","Lan Anh","Nữ","30/05/2010","Phạm Lan Chi","0912345605","21 Lý Tự Trọng, Quận 1, TP.HCM"),
 ("hs.tuan","Tuấn Anh","Nam","14/09/2010","Đỗ Tuấn Kiệt","0912345606","33 Đồng Khởi, Quận 1, TP.HCM"),
 ("hs.thao","Thảo Nguyên","Nữ","08/02/2010","Lê Thảo Phương","0912345607","56 Cách Mạng Tháng 8, Quận 3, TP.HCM"),
 ("hs.khoa","Khoa Đăng","Nam","22/12/2009","Đặng Quốc Bảo","0912345608","77 Điện Biên Phủ, Quận 1, TP.HCM"),
 ("hs.tam","Tâm Như","Nữ","17/06/2010","Bùi Tâm Thư","0912345609","18 Võ Văn Tần, Quận 3, TP.HCM"),
 ("hs.phuc","Phúc Thịnh","Nam","03/04/2010","Hồ Phúc Lộc","0912345610","60 Nam Kỳ Khởi Nghĩa, Quận 1, TP.HCM"),
]
STUDENTS2 = [
 ("hs.mai","Mai Phương","Nữ","11/08/2009","Trương Mai Hương","0912345701","5 Nguyễn Du, Quận 1, TP.HCM"),
 ("hs.nam","Đức Nam","Nam","26/10/2009","Ngô Đức Long","0912345702","14 Tôn Đức Thắng, Quận 1, TP.HCM"),
 ("hs.son","Sơn Tùng","Nam","09/03/2009","Vũ Sơn Hà","0912345703","88 Lê Thánh Tôn, Quận 1, TP.HCM"),
]

def monday(d: date): return d - timedelta(days=d.weekday())

def ensure_demo_class2(c):
    """DB cũ (chỉ có 10A1): bổ sung lớp demo 11A3 + 3 HS để thấy dropdown đa lớp."""
    cur = c.cursor()
    if cur.execute("SELECT 1 FROM classes WHERE id=?",(CLASS2_ID,)).fetchone(): return
    cur.execute("INSERT INTO classes(id,name,year,teacher_id,chat_locked) VALUES(?,?,?,?,0)", (CLASS2_ID,"11A3","2026–2027","teacher1"))
    colors = ["#FFC6D9","#B9DDF8","#B8E6D0","#FFF3B0","#FFE0B2","#DCC7F5"]
    for i,(un,name,gender,dob,pname,pphone,addr) in enumerate(STUDENTS2):
        if cur.execute("SELECT 1 FROM users WHERE username=?",(un,)).fetchone(): continue
        cur.execute("""INSERT INTO users(id,full_name,username,password_hash,color,role,class_id,is_active,student_code,dob,gender,parent_name,parent_phone,address,email)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (f"student2_{i+1}",name,un,hash_pw("123456"),colors[i%len(colors)],"student",CLASS2_ID,1,f"HS11A3-{i+1:03d}",dob,gender,pname,pphone,addr,f"{un}@school.edu.vn"))
    c.commit()

def seed(c):
    cur = c.cursor()
    if cur.execute("SELECT COUNT(*) FROM users").fetchone()[0] > 0:
        ensure_demo_class2(c)
        backfill_profiles(c)
        for row in cur.execute("SELECT id FROM classes").fetchall():
            ensure_schedules(c, row[0])
        return
    cur.execute("INSERT OR IGNORE INTO classes(id,name,year,teacher_id,chat_locked) VALUES(?,?,?,?,0)", (CLASS_ID,"10A1","2026–2027","teacher1"))
    cur.execute("INSERT OR IGNORE INTO classes(id,name,year,teacher_id,chat_locked) VALUES(?,?,?,?,0)", (CLASS2_ID,"11A3","2026–2027","teacher1"))
    for n,col,ic in SUBJECTS:
        sid = "sub_" + n.lower().replace(" ","_").replace("ụ","u").replace("ứ","u").replace("ă","a").replace("â","a").replace("ị","i").replace("ọ","o")
        sid = "".join(ch if ch.isalnum() or ch=="_" else "_" for ch in sid)
        cur.execute("INSERT OR IGNORE INTO subjects VALUES(?,?,?,?)",(sid,n,col,ic))
    cur.execute("""INSERT INTO users(id,full_name,username,password_hash,color,role,class_id,is_active,teach_subject)
                   VALUES(?,?,?,?,?,?,?,?,?)""",
        ("teacher1","Cô Nguyễn Thị Hương","gv.huong",hash_pw("123456"),"#B8A5F5","teacher",CLASS_ID,1,"Ngữ văn"))
    colors = ["#FFC6D9","#B9DDF8","#B8E6D0","#FFF3B0","#FFE0B2","#DCC7F5","#FFCFBF","#A9E5D0","#F5C6E0","#C6D9F5"]
    for i,(un,name,gender,dob,pname,pphone,addr) in enumerate(STUDENTS):
        cur.execute("""INSERT INTO users(id,full_name,username,password_hash,color,role,class_id,is_active,student_code,dob,gender,parent_name,parent_phone,address,email)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (f"student{i+1}",name,un,hash_pw("123456"),colors[i%len(colors)],"student",CLASS_ID,1,f"HS10A1-{i+1:03d}",dob,gender,pname,pphone,addr,f"{un}@school.edu.vn"))
    for i,(un,name,gender,dob,pname,pphone,addr) in enumerate(STUDENTS2):
        cur.execute("""INSERT INTO users(id,full_name,username,password_hash,color,role,class_id,is_active,student_code,dob,gender,parent_name,parent_phone,address,email)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (f"student2_{i+1}",name,un,hash_pw("123456"),colors[(i+3)%len(colors)],"student",CLASS2_ID,1,f"HS11A3-{i+1:03d}",dob,gender,pname,pphone,addr,f"{un}@school.edu.vn"))
    ensure_schedules(c, CLASS_ID); ensure_schedules(c, CLASS2_ID)
    today = date.today().isoformat(); yest = (date.today()-timedelta(days=1)).isoformat()
    samples = [("student1",today,"period","morning",3,None,"Có việc gia đình","pending"),
               ("student2",today,"half_day","morning",None,None,"Em bị ốm, sốt nhẹ","pending"),
               ("student3",yest,"full_day",None,None,None,"Đi du lịch cùng gia đình","confirmed")]
    for sid,ad,at,sn,pn,hp,rs,st in samples:
        if not cur.execute("SELECT 1 FROM absences WHERE student_id=? AND absence_date=?",(sid,ad)).fetchone():
            cur.execute("INSERT INTO absences VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (str(uuid.uuid4()),sid,CLASS_ID,ad,at,sn,pn,hp,rs,None,st,"teacher1" if st=="confirmed" else None,None,datetime.now().isoformat(),datetime.now().isoformat()))
    now = datetime.now().isoformat()
    msgs = [("teacher1","notice","📢 Tiết 3 hôm nay đổi sang Vật lý (Phòng A101) do cô Lan bận họp. Cả lớp chú ý nhé!"),
            ("student1","text","Cô ơi, em gửi đơn nghỉ tiết 3 rồi ạ 😷"),
            ("student3","text","Chào cả lớp! Tuần này có kiểm tra 15 phút Toán không vậy?")]
    for sender,typ,txt in msgs:
        cur.execute("INSERT INTO messages(id,class_id,sender_id,message_type,content,attachment_url,created_at) VALUES(?,?,?,?,?,?,?)",(str(uuid.uuid4()),CLASS_ID,sender,typ,txt,None,now))
    cur.execute("INSERT INTO notifications VALUES(?,?,?,?,?,?,0,?)",(str(uuid.uuid4()),"teacher1","Yêu cầu nghỉ mới","An Nguyễn báo nghỉ tiết 3 hôm nay","absence",None,now))
    cur.execute("INSERT INTO notifications VALUES(?,?,?,?,?,?,0,?)",(str(uuid.uuid4()),"student1","Thay đổi tiết học","Tiết 3 hôm nay: Toán → Vật lý","schedule",None,now))
    c.commit()

def backfill_profiles(c):
    """Điền hồ sơ mẫu cho HS demo cũ chưa có mã HS/ngày sinh..."""
    cur = c.cursor()
    demo = {u:(n,g,d,pn,pp,a) for u,n,g,d,pn,pp,a in STUDENTS+STUDENTS2}
    classes = {r[0]:r[1] for r in cur.execute("SELECT id,name FROM classes")}
    counters = {}
    for r in cur.execute("SELECT id,username,class_id,full_name FROM users WHERE role='student' ORDER BY class_id,username").fetchall():
        counters[r[2]] = counters.get(r[2],0)+1
        idx = counters[r[2]]
        if r[1] in demo:
            _,g,d,pn,pp,a = demo[r[1]]
        else:
            g,d,pn,pp,a = "Nam","01/01/2010","Phụ huynh "+r[3].split()[-1],"09xxxxxxxx","TP.HCM"
        cname = classes.get(r[2],"10A1")
        cur.execute("""UPDATE users SET student_code=COALESCE(student_code,?), dob=COALESCE(dob,?), gender=COALESCE(gender,?),
                       parent_name=COALESCE(parent_name,?), parent_phone=COALESCE(parent_phone,?), address=COALESCE(address,?),
                       email=COALESCE(email,?) WHERE id=?""",
            (f"HS{cname}-{idx:03d}",d,g,pn,pp,a,f"{r[1]}@school.edu.vn",r[0]))
    c.commit()

def ensure_schedules(c, class_id):
    cur = c.cursor()
    if not cur.execute("SELECT 1 FROM classes WHERE id=?",(class_id,)).fetchone(): return
    morning = [(1,"07:30","08:15"),(2,"08:15","09:00"),(3,"09:00","09:45"),(4,"09:45","10:30"),(5,"10:30","11:15")]
    afternoon = [(1,"13:00","13:45"),(2,"13:45","14:30"),(3,"14:30","15:15")]
    pattern = [["Toán","Ngữ văn","Tiếng Anh","Vật lý","Hóa học"],["Ngữ văn","Toán","Sinh học","Tiếng Anh","Lịch sử"],
               ["Tiếng Anh","Vật lý","Toán","Thể dục","Địa lý"],["Vật lý","Hóa học","Ngữ văn","Toán","GDCD"],
               ["Sinh học","Lịch sử","Tiếng Anh","Ngữ văn","Toán"],["Toán","Địa lý","Vật lý","Sinh học","Tiếng Anh"]]
    pm = [["Sinh học","Lịch sử","Thể dục"],["Lịch sử","GDCD","Sinh học"],["Thể dục","Toán","Hóa học"]]
    shift = sum(ord(ch) for ch in class_id) % 3
    base_mon = monday(date.today())
    for woff in range(-2, 9):
        for wd in range(6):
            d = base_mon + timedelta(days=woff*7+wd); ds = d.isoformat()
            if cur.execute("SELECT COUNT(*) FROM schedules WHERE class_id=? AND study_date=?",(class_id,ds)).fetchone()[0] > 0: continue
            day_pat = pattern[(wd+woff+shift) % len(pattern)]
            for i,(pn,st,en) in enumerate(morning):
                cur.execute("INSERT INTO schedules VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (str(uuid.uuid4()),class_id,None,day_pat[i],TEACHERS[(wd+i)%len(TEACHERS)],wd+1,ds,"morning",pn,st,en,"A101",None,"active","weekly","teacher1",datetime.now().isoformat()))
            day_pm = pm[(wd+woff+shift) % len(pm)]
            for i,(pn,st,en) in enumerate(afternoon):
                cur.execute("INSERT INTO schedules VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (str(uuid.uuid4()),class_id,None,day_pm[i],TEACHERS[(wd+i+2)%len(TEACHERS)],wd+1,ds,"afternoon",pn,st,en,"B201",None,"active","weekly","teacher1",datetime.now().isoformat()))
    c.commit()

init_db()

# ---------------- JWT ----------------
def b64(b): return base64.urlsafe_b64encode(b).rstrip(b"=").decode()
def unb64(s): return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
def make_token(u):
    head = b64(json.dumps({"alg":"HS256","typ":"JWT"}).encode())
    pay = b64(json.dumps({"sub":u["id"],"username":u["username"],"role":u["role"],"class_id":u["class_id"],"exp":(datetime.utcnow()+timedelta(days=7)).timestamp()}).encode())
    sig = b64(hmac.new(SECRET.encode(), f"{head}.{pay}".encode(), hashlib.sha256).digest())
    return f"{head}.{pay}.{sig}"
def verify_token(token):
    try:
        head,pay,sig = token.split(".")
        exp_sig = b64(hmac.new(SECRET.encode(), f"{head}.{pay}".encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, exp_sig): raise HTTPException(401,"Token không hợp lệ")
        data = json.loads(unb64(pay))
        if data["exp"] < datetime.utcnow().timestamp(): raise HTTPException(401,"Token đã hết hạn, hãy đăng nhập lại")
        return data
    except HTTPException: raise
    except Exception: raise HTTPException(401,"Token không hợp lệ")

def current(req: Request):
    auth = req.headers.get("Authorization","")
    if not auth.startswith("Bearer "): raise HTTPException(401,"Chưa đăng nhập")
    data = verify_token(auth[7:])
    c = db(); u = c.execute("SELECT * FROM users WHERE id=?",(data["sub"],)).fetchone(); c.close()
    if not u or not u["is_active"]: raise HTTPException(401,"Tài khoản không tồn tại hoặc đã bị khóa")
    return dict(u)
def require_teacher(u):
    if u["role"] != "teacher": raise HTTPException(403,"Chỉ giáo viên chủ nhiệm mới có quyền này")
def rows(q, args=()):
    c = db(); r = [dict(x) for x in c.execute(q,args).fetchall()]; c.close(); return r
def one(q, args=()):
    r = rows(q,args); return r[0] if r else None
def notify(user_ids, title, content, typ="info", ref=None):
    c = db()
    for uid in set(user_ids):
        if uid: c.execute("INSERT INTO notifications VALUES(?,?,?,?,?,?,0,?)",(str(uuid.uuid4()),uid,title,content,typ,ref,datetime.now().isoformat()))
    c.commit(); c.close()
def class_members(cid, role=None):
    q = "SELECT id FROM users WHERE class_id=? AND is_active=1" + (f" AND role='{role}'" if role else "")
    return [r["id"] for r in rows(q,(cid,))]

def get_class(cid):
    return one("SELECT * FROM classes WHERE id=?",(cid,)) if cid else None
def can_access_class(u, cls):
    if not cls: return False
    if u["role"]=="student": return cls["id"]==u["class_id"]
    return cls.get("teacher_id")==u["id"] or cls["id"]==u["class_id"]
def resolve_class(u, cid=None):
    """Chọn lớp: HS luôn lớp của mình; GV theo class_id gửi lên (dropdown), mặc định lớp đầu tiên mình chủ nhiệm."""
    if u["role"]=="student":
        cls = get_class(u["class_id"])
        if not cls: raise HTTPException(404,"Tài khoản chưa được xếp lớp")
        return cls
    if cid:
        cls = get_class(cid)
        if not cls: raise HTTPException(404,"Không tìm thấy lớp")
        if not can_access_class(u, cls): raise HTTPException(403,"Bạn không phải giáo viên chủ nhiệm lớp này")
        return cls
    owned = rows("SELECT * FROM classes WHERE teacher_id=? ORDER BY name",(u["id"],))
    if owned: return owned[0]
    cls = get_class(u["class_id"])
    if not cls: raise HTTPException(404,"Chưa có lớp nào — hãy tạo lớp mới")
    return cls
def class_teachers(cid):
    cls = get_class(cid); ids = []
    if cls and cls.get("teacher_id"): ids.append(cls["teacher_id"])
    ids += class_members(cid,"teacher")
    return list(dict.fromkeys(ids))

# ---------------- Models ----------------
class LoginIn(BaseModel): username: str; password: str
class ForgotIn(BaseModel): username: str
class PasswordIn(BaseModel): old_password: str; new_password: str
class ClassIn(BaseModel):
    name: str; year: Optional[str]="2026–2027"; room: Optional[str]=None; description: Optional[str]=None
    generate_template: bool=True
class ClassPatch(BaseModel):
    name: Optional[str]=None; year: Optional[str]=None; room: Optional[str]=None; description: Optional[str]=None
class ScheduleIn(BaseModel):
    class_id: Optional[str]=None
    subject_name: str; teacher_name: str; study_date: str; session: str; period_number: int
    start_time: Optional[str]=None; end_time: Optional[str]=None; room: Optional[str]=None; note: Optional[str]=None
    status: str="active"; recurrence_type: str="only_this"
class SchedulePatch(BaseModel):
    subject_name: Optional[str]=None; teacher_name: Optional[str]=None; study_date: Optional[str]=None
    session: Optional[str]=None; period_number: Optional[int]=None; start_time: Optional[str]=None
    end_time: Optional[str]=None; room: Optional[str]=None; note: Optional[str]=None; status: Optional[str]=None
    recurrence_type: Optional[str]=None
class AbsenceIn(BaseModel):
    absence_date: str; absence_type: str; session: Optional[str]=None; period_number: Optional[int]=None
    half_period_type: Optional[str]=None; reason: str; note: Optional[str]=None
class ReviewIn(BaseModel): status: str; note: Optional[str]=None
class MessageIn(BaseModel):
    class_id: Optional[str]=None; content: str; message_type: str="text"; attachment_url: Optional[str]=None
class StudentIn(BaseModel):
    full_name: str; username: str; password: str="123456"; class_id: Optional[str]=None
    student_code: Optional[str]=None; dob: Optional[str]=None; gender: Optional[str]=None
    parent_name: Optional[str]=None; parent_phone: Optional[str]=None; address: Optional[str]=None
    email: Optional[str]=None; profile_note: Optional[str]=None
class StudentPatch(BaseModel):
    full_name: Optional[str]=None; username: Optional[str]=None; is_active: Optional[int]=None; password: Optional[str]=None
    class_id: Optional[str]=None
    student_code: Optional[str]=None; dob: Optional[str]=None; gender: Optional[str]=None
    parent_name: Optional[str]=None; parent_phone: Optional[str]=None; address: Optional[str]=None
    email: Optional[str]=None; profile_note: Optional[str]=None
class LockIn(BaseModel): locked: bool

# ---------------- Auth ----------------
@app.post("/api/auth/login")
def login(body: LoginIn):
    u = one("SELECT * FROM users WHERE username=?", (body.username.strip(),))
    if not u or not check_pw(body.password, u["password_hash"]):
        raise HTTPException(401,"Sai tài khoản hoặc mật khẩu")
    if not u["is_active"]: raise HTTPException(403,"Tài khoản đã bị khóa bởi giáo viên")
    u.pop("password_hash",None)
    cls = get_class(u["class_id"]) if u["class_id"] else None
    return {"access_token": make_token(u), "token_type":"bearer", "user": u, "class": cls}

@app.post("/api/auth/forgot")
def forgot(body: ForgotIn):
    u = one("SELECT * FROM users WHERE username=?",(body.username.strip(),))
    if not u: raise HTTPException(404,"Không tìm thấy tài khoản")
    c=db(); c.execute("UPDATE users SET password_hash=? WHERE id=?",(hash_pw("123456"),u["id"])); c.commit(); c.close()
    return {"message":"Đã đặt lại mật khẩu demo thành 123456. Hãy đăng nhập và đổi mật khẩu trong Hồ sơ."}

@app.get("/api/auth/me")
def me(u=Depends(current)):
    u.pop("password_hash",None)
    u["class"] = get_class(u["class_id"]) if u["class_id"] else None
    return u

@app.put("/api/auth/password")
def change_pw(body: PasswordIn, u=Depends(current)):
    if not check_pw(body.old_password, u["password_hash"]): raise HTTPException(400,"Mật khẩu cũ không đúng")
    if len(body.new_password) < 6: raise HTTPException(400,"Mật khẩu mới tối thiểu 6 ký tự")
    c=db(); c.execute("UPDATE users SET password_hash=? WHERE id=?",(hash_pw(body.new_password),u["id"])); c.commit(); c.close()
    return {"message":"Đổi mật khẩu thành công"}

# ---------------- Lớp học (đa lớp) ----------------
@app.get("/api/classes")
def list_classes(u=Depends(current)):
    """GV: các lớp mình chủ nhiệm. HS: đúng 1 lớp của mình. Kèm sĩ số từng lớp."""
    if u["role"]=="student":
        cls_list = rows("SELECT * FROM classes WHERE id=?",(u["class_id"],))
    else:
        cls_list = rows("SELECT * FROM classes WHERE teacher_id=? OR id=? ORDER BY name",(u["id"],u["class_id"]))
    out=[]
    for cls in cls_list:
        n = one("SELECT COUNT(*) n FROM users WHERE class_id=? AND role='student'",(cls["id"],))["n"]
        n_active = one("SELECT COUNT(*) n FROM users WHERE class_id=? AND role='student' AND is_active=1",(cls["id"],))["n"]
        out.append({**cls,"student_count":n,"active_student_count":n_active})
    return out

@app.post("/api/classes")
def create_class(body: ClassIn, u=Depends(current)):
    require_teacher(u)
    name = body.name.strip()
    if not name: raise HTTPException(400,"Nhập tên lớp, VD: 10A2")
    if one("SELECT id FROM classes WHERE name=? AND teacher_id=?",(name,u["id"])):
        raise HTTPException(400,f"Lớp {name} đã tồn tại")
    cid = "class_" + uuid.uuid4().hex[:8]
    c=db(); c.execute("INSERT INTO classes(id,name,year,teacher_id,chat_locked,room,description) VALUES(?,?,?,?,0,?,?)",
                      (cid,name,body.year,u["id"],body.room,body.description))
    c.commit()
    if body.generate_template: ensure_schedules(c, cid)
    c.close()
    return {"message":f"Đã tạo lớp {name}","class":get_class(cid)}

@app.put("/api/classes/{cid}")
def update_class(cid: str, body: ClassPatch, u=Depends(current)):
    require_teacher(u); cls = resolve_class(u, cid)
    data = {k:v for k,v in body.dict(exclude_unset=True).items() if v is not None}
    if not data: return {"message":"Không có thay đổi","class":cls}
    c=db()
    for k,v in data.items(): c.execute(f"UPDATE classes SET {k}=? WHERE id=?",(v,cid))
    c.commit(); c.close()
    return {"message":"Đã cập nhật lớp","class":get_class(cid)}

@app.delete("/api/classes/{cid}")
def delete_class(cid: str, u=Depends(current)):
    require_teacher(u); cls = resolve_class(u, cid)
    n = one("SELECT COUNT(*) n FROM users WHERE class_id=?",(cid,))["n"]
    if n>0: raise HTTPException(400,f"Lớp đang có {n} tài khoản — hãy chuyển/xóa học sinh trước khi xóa lớp")
    c=db()
    for t,q in [("schedules","class_id=?"),("absences","class_id=?"),("messages","class_id=?"),("pins","class_id=?")]:
        c.execute(f"DELETE FROM {t} WHERE {q}",(cid,))
    c.execute("DELETE FROM classes WHERE id=?",(cid,)); c.commit(); c.close()
    return {"message":f"Đã xóa lớp {cls['name']}"}

# ---------------- Lịch ----------------
@app.get("/api/subjects")
def subjects(u=Depends(current)): return rows("SELECT * FROM subjects ORDER BY name")

@app.get("/api/schedules")
def schedules(date_q: str = Query("",alias="date"), class_id: str="", u=Depends(current)):
    cls = resolve_class(u, class_id or None)
    q = """SELECT s.*, sub.color, sub.icon FROM schedules s LEFT JOIN subjects sub ON sub.name=s.subject_name
           WHERE s.class_id=?"""
    args=[cls["id"]]
    if date_q: q += " AND s.study_date=?"; args.append(date_q)
    q += " ORDER BY s.study_date, (s.session='afternoon'), s.period_number"
    return rows(q,tuple(args))

@app.post("/api/schedules")
def create_schedule(body: ScheduleIn, u=Depends(current)):
    require_teacher(u); cls = resolve_class(u, body.class_id)
    c=db(); ids=[]
    dates=[body.study_date]
    if body.recurrence_type=="following":
        d0=date.fromisoformat(body.study_date); dates=[(d0+timedelta(days=7*i)).isoformat() for i in range(12)]
    for ds in dates:
        sid=str(uuid.uuid4()); ids.append(sid)
        c.execute("INSERT INTO schedules VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (sid,cls["id"],None,body.subject_name,body.teacher_name,date.fromisoformat(ds).weekday()+1,ds,body.session,body.period_number,body.start_time,body.end_time,body.room,body.note,body.status,body.recurrence_type,u["username"],datetime.now().isoformat()))
    c.commit(); c.close()
    notify(class_members(cls["id"],"student"),"📅 Thay đổi thời khóa biểu",
           f"Lớp {cls['name']}: {body.study_date} Tiết {body.period_number} — {body.subject_name} ({body.start_time or ''}–{body.end_time or ''})","schedule",ids[0])
    return {"message":"Đã lưu tiết học và đồng bộ cho học sinh","ids":ids}

@app.put("/api/schedules/{sid}")
def update_schedule(sid: str, body: SchedulePatch, u=Depends(current)):
    require_teacher(u)
    old = one("SELECT * FROM schedules WHERE id=?",(sid,))
    if not old: raise HTTPException(404,"Không tìm thấy tiết học")
    resolve_class(u, old["class_id"])
    data = body.dict(exclude_unset=True); rec = data.pop("recurrence_type",None)
    c=db(); targets=[old]
    if rec=="following":
        for r in rows("SELECT * FROM schedules WHERE class_id=? AND weekday=? AND study_date>=?",(old["class_id"],old["weekday"],old["study_date"])):
            if r["id"]!=old["id"]: targets.append(r)
    for t in targets:
        for k,v in data.items():
            if v is not None: c.execute(f"UPDATE schedules SET {k}=? WHERE id=?",(v,t["id"]))
    c.execute("UPDATE schedules SET updated_at=? WHERE id=?",(datetime.now().isoformat(),sid)); c.commit(); c.close()
    notify(class_members(old["class_id"],"student"),"✏️ Tiết học đã thay đổi",
           f"Ngày {old['study_date']} tiết {old['period_number']}: {data.get('subject_name') or old['subject_name']}","schedule",sid)
    return {"message":"Đã cập nhật tiết học"}

@app.delete("/api/schedules/{sid}")
def delete_schedule(sid: str, u=Depends(current)):
    require_teacher(u)
    old = one("SELECT * FROM schedules WHERE id=?",(sid,))
    if not old: raise HTTPException(404,"Không tìm thấy tiết học")
    resolve_class(u, old["class_id"])
    c=db(); c.execute("DELETE FROM schedules WHERE id=?",(sid,)); c.commit(); c.close()
    notify(class_members(old["class_id"],"student"),"🗑️ Đã xóa tiết học",f"Ngày {old['study_date']} tiết {old['period_number']} ({old['subject_name']}) đã bị xóa","schedule",sid)
    return {"message":"Đã xóa tiết học"}

# ---------------- Báo nghỉ ----------------
ABS_LABEL={"full_day":"Nghỉ cả ngày","half_day":"Nghỉ nửa ngày","period":"Nghỉ 1 tiết","half_period":"Nghỉ nửa tiết"}
@app.get("/api/absences")
def list_absences(status: str="", student_id: str="", absence_date: str="", class_id: str="", u=Depends(current)):
    cls = resolve_class(u, class_id or None)
    q="""SELECT a.*, u.full_name AS student_name, u.student_code FROM absences a JOIN users u ON u.id=a.student_id WHERE a.class_id=?"""
    args=[cls["id"]]
    if u["role"]=="student": q+=" AND a.student_id=?"; args.append(u["id"])
    if status: q+=" AND a.status=?"; args.append(status)
    if student_id and u["role"]=="teacher": q+=" AND a.student_id=?"; args.append(student_id)
    if absence_date: q+=" AND a.absence_date=?"; args.append(absence_date)
    q+=" ORDER BY a.absence_date DESC, a.created_at DESC"
    return rows(q,tuple(args))

@app.post("/api/absences")
def create_absence(body: AbsenceIn, u=Depends(current)):
    if u["role"]!="student": raise HTTPException(403,"Giáo viên không cần báo nghỉ")
    if body.absence_type not in ABS_LABEL: raise HTTPException(400,"Hình thức nghỉ không hợp lệ")
    if not body.reason.strip(): raise HTTPException(400,"Vui lòng nhập lý do nghỉ")
    aid=str(uuid.uuid4()); now=datetime.now().isoformat()
    c=db(); c.execute("INSERT INTO absences VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (aid,u["id"],u["class_id"],body.absence_date,body.absence_type,body.session,body.period_number,body.half_period_type,body.reason,body.note,"pending",None,None,None,now)); c.commit(); c.close()
    cls = get_class(u["class_id"])
    notify(class_teachers(u["class_id"]),"🙋 Yêu cầu nghỉ học mới",f"{u['full_name']} ({cls['name'] if cls else ''}): {ABS_LABEL[body.absence_type]} ngày {body.absence_date} — {body.reason}","absence",aid)
    return {"message":"Đã gửi báo nghỉ, giáo viên sẽ xác nhận","id":aid}

@app.put("/api/absences/{aid}/review")
def review_absence(aid: str, body: ReviewIn, u=Depends(current)):
    require_teacher(u)
    if body.status not in ("confirmed","rejected"): raise HTTPException(400,"Trạng thái không hợp lệ")
    a = one("SELECT * FROM absences WHERE id=?",(aid,))
    if not a: raise HTTPException(404,"Không tìm thấy yêu cầu")
    resolve_class(u, a["class_id"])
    now=datetime.now().isoformat()
    c=db(); c.execute("UPDATE absences SET status=?,reviewed_by=?,review_note=?,reviewed_at=? WHERE id=?",(body.status,u["id"],body.note,now,aid)); c.commit(); c.close()
    label="✅ Đã xác nhận nghỉ" if body.status=="confirmed" else "❌ Yêu cầu nghỉ bị từ chối"
    notify([a["student_id"]],label,f"Ngày {a['absence_date']}: {ABS_LABEL.get(a['absence_type'],a['absence_type'])}"+(f" — {body.note}" if body.note else ""),"absence",aid)
    return {"message":"Đã cập nhật trạng thái báo nghỉ"}

@app.delete("/api/absences/{aid}")
def cancel_absence(aid: str, u=Depends(current)):
    a = one("SELECT * FROM absences WHERE id=?",(aid,))
    if not a: raise HTTPException(404,"Không tìm thấy yêu cầu")
    if u["role"]=="teacher": resolve_class(u, a["class_id"])
    if u["role"]=="student" and (a["student_id"]!=u["id"] or a["status"]!="pending"):
        raise HTTPException(403,"Chỉ hủy được yêu cầu đang chờ của chính mình")
    c=db(); c.execute("UPDATE absences SET status='cancelled' WHERE id=?",(aid,)); c.commit(); c.close()
    if u["role"]=="student": notify(class_teachers(u["class_id"]),"↩️ Học sinh hủy báo nghỉ",f"{u['full_name']} đã hủy yêu cầu ngày {a['absence_date']}","absence",aid)
    return {"message":"Đã hủy yêu cầu nghỉ"}

@app.get("/api/absences/export.csv")
def export_absences(class_id: str="", u=Depends(current)):
    require_teacher(u); cls = resolve_class(u, class_id or None)
    data = rows("""SELECT a.*, u.full_name student_name, u.student_code FROM absences a JOIN users u ON u.id=a.student_id WHERE a.class_id=? ORDER BY a.absence_date DESC""",(cls["id"],))
    out=io.StringIO(); w=csv.writer(out); w.writerow(["Mã HS","Học sinh","Lớp","Ngày nghỉ","Hình thức","Buổi","Tiết","Lý do","Trạng thái","Ghi chú GV"])
    for r in data: w.writerow([r["student_code"] or "",r["student_name"],cls["name"],r["absence_date"],ABS_LABEL.get(r["absence_type"],r["absence_type"]),r["session"] or "",r["period_number"] or "",r["reason"],r["status"],r["review_note"] or ""])
    return PlainTextResponse("\ufeff"+out.getvalue(), media_type="text/csv; charset=utf-8", headers={"Content-Disposition":f"attachment; filename=nghi-hoc-{cls['name']}.csv"})

# ---------------- Chat ----------------
@app.get("/api/messages")
def messages(limit: int=100, class_id: str="", u=Depends(current)):
    cls = resolve_class(u, class_id or None)
    res = rows("""SELECT m.*, u.full_name sender_name, u.role sender_role, u.color sender_color
        FROM messages m JOIN users u ON u.id=m.sender_id WHERE m.class_id=? AND m.deleted_at IS NULL ORDER BY m.created_at DESC LIMIT ?""",(cls["id"],limit))
    pinned_ids={p["message_id"] for p in rows("SELECT message_id FROM pins WHERE class_id=?",(cls["id"],))}
    for m in res: m["pinned"]= m["id"] in pinned_ids
    return list(reversed(res))

@app.post("/api/messages")
def send_message(body: MessageIn, u=Depends(current)):
    cls = resolve_class(u, body.class_id)
    if cls["chat_locked"] and u["role"]!="teacher": raise HTTPException(403,"Giáo viên đã khóa chat lớp này")
    content = (body.content or "").strip()
    if not content and not body.attachment_url: raise HTTPException(400,"Tin nhắn trống")
    if body.attachment_url and len(body.attachment_url)>2_000_000: raise HTTPException(400,"Ảnh quá lớn (tối đa ~1.5MB)")
    mid=str(uuid.uuid4()); now=datetime.now().isoformat()
    c=db(); c.execute("INSERT INTO messages VALUES(?,?,?,?,?,?,?,NULL)",(mid,cls["id"],u["id"],body.message_type,content,body.attachment_url,now)); c.commit(); c.close()
    others=[x for x in class_members(cls["id"]) if x!=u["id"]]
    if cls.get("teacher_id") and cls["teacher_id"] not in others and u["id"]!=cls["teacher_id"]: others.append(cls["teacher_id"])
    notify(others,"💬 Tin nhắn mới",f"{u['full_name']} ({cls['name']}): {content[:80]}","chat",mid)
    return {"message":"Đã gửi","id":mid,"message":{
        "id":mid,"class_id":cls["id"],"sender_id":u["id"],"sender_name":u["full_name"],"sender_role":u["role"],
        "sender_color":u.get("color"),"message_type":body.message_type,"content":content,"attachment_url":body.attachment_url,
        "created_at":now,"pinned":False}}

@app.post("/api/messages/{mid}/pin")
def pin_message(mid: str, u=Depends(current)):
    require_teacher(u)
    m = one("SELECT * FROM messages WHERE id=?",(mid,))
    if not m: raise HTTPException(404,"Không tìm thấy tin nhắn")
    cls = resolve_class(u, m["class_id"])
    ex = one("SELECT * FROM pins WHERE message_id=?",(mid,)); c=db()
    if ex: c.execute("DELETE FROM pins WHERE id=?",(ex["id"],)); act=False
    else:
        c.execute("INSERT INTO pins VALUES(?,?,?,?,?)",(str(uuid.uuid4()),cls["id"],mid,u["id"],datetime.now().isoformat())); act=True
    c.commit(); c.close(); return {"pinned":act}

@app.delete("/api/messages/{mid}")
def delete_message(mid: str, u=Depends(current)):
    m = one("SELECT * FROM messages WHERE id=?",(mid,))
    if not m: raise HTTPException(404,"Không tìm thấy tin nhắn")
    if u["role"]=="teacher": resolve_class(u, m["class_id"])
    elif m["sender_id"]!=u["id"]: raise HTTPException(403,"Không có quyền xóa tin nhắn này")
    c=db(); c.execute("UPDATE messages SET deleted_at=? WHERE id=?",(datetime.now().isoformat(),mid)); c.execute("DELETE FROM pins WHERE message_id=?",(mid,)); c.commit(); c.close()
    return {"message":"Đã xóa tin nhắn"}

@app.put("/api/classes/{cid}/chat-lock")
def chat_lock(cid: str, body: LockIn, u=Depends(current)):
    require_teacher(u); cls = resolve_class(u, cid)
    c=db(); c.execute("UPDATE classes SET chat_locked=? WHERE id=?",(1 if body.locked else 0,cls["id"])); c.commit(); c.close()
    return {"message":"Đã khóa chat" if body.locked else "Đã mở chat"}

# ---------------- Thông báo ----------------
@app.get("/api/notifications")
def notifications(u=Depends(current)):
    return rows("SELECT * FROM notifications WHERE user_id=? ORDER BY created_at DESC LIMIT 100",(u["id"],))
@app.put("/api/notifications/read-all")
def read_all(u=Depends(current)):
    c=db(); c.execute("UPDATE notifications SET is_read=1 WHERE user_id=?",(u["id"],)); c.commit(); c.close(); return {"message":"Đã đọc tất cả"}
@app.put("/api/notifications/{nid}/read")
def read_one(nid: str, u=Depends(current)):
    c=db(); c.execute("UPDATE notifications SET is_read=1 WHERE id=? AND user_id=?",(nid,u["id"])); c.commit(); c.close(); return {"message":"Đã đánh dấu đã đọc"}

# ---------------- Dashboard / Học sinh ----------------
@app.get("/api/dashboard")
def dashboard(class_id: str="", u=Depends(current)):
    require_teacher(u); cls = resolve_class(u, class_id or None); cid = cls["id"]; today=date.today().isoformat()
    total = one("SELECT COUNT(*) n FROM users WHERE class_id=? AND role='student'",(cid,))["n"]
    today_abs = one("SELECT COUNT(*) n FROM absences WHERE class_id=? AND absence_date=? AND status='confirmed'",(cid,today))["n"]
    pending = one("SELECT COUNT(*) n FROM absences WHERE class_id=? AND status='pending'",(cid,))["n"]
    today_lessons = one("SELECT COUNT(*) n FROM schedules WHERE class_id=? AND study_date=? AND status='active'",(cid,today))["n"]
    recent = rows("""SELECT a.*, u.full_name student_name FROM absences a JOIN users u ON u.id=a.student_id
                     WHERE a.class_id=? ORDER BY a.created_at DESC LIMIT 8""",(cid,))
    stats = rows("""SELECT u.full_name, u.student_code, COUNT(a.id) cnt FROM users u LEFT JOIN absences a ON a.student_id=u.id AND a.status='confirmed'
                    WHERE u.class_id=? AND u.role='student' GROUP BY u.id ORDER BY cnt DESC""",(cid,))
    return {"total_students":total,"absences_today":today_abs,"pending":pending,"today_lessons":today_lessons,
            "class":cls,"recent_absences":recent,"absence_stats":stats}

PROFILE_FIELDS = ["student_code","dob","gender","parent_name","parent_phone","address","email","profile_note"]
@app.get("/api/students")
def students(class_id: str="", u=Depends(current)):
    require_teacher(u); cls = resolve_class(u, class_id or None)
    return rows(f"""SELECT u.id,u.full_name,u.username,u.color,u.is_active,u.class_id,{','.join('u.'+f for f in PROFILE_FIELDS)},
        (SELECT COUNT(*) FROM absences a WHERE a.student_id=u.id AND a.status='confirmed') absence_count
        FROM users u WHERE u.class_id=? AND u.role='student' ORDER BY u.full_name""",(cls["id"],))

@app.post("/api/students")
def create_student(body: StudentIn, u=Depends(current)):
    require_teacher(u); cls = resolve_class(u, body.class_id)
    if one("SELECT id FROM users WHERE username=?",(body.username,)): raise HTTPException(400,"Tên đăng nhập đã tồn tại")
    sid=str(uuid.uuid4())
    code = body.student_code or f"HS{cls['name']}-" + str(one("SELECT COUNT(*) n FROM users WHERE class_id=? AND role='student'",(cls["id"],))["n"]+1).zfill(3)
    c=db(); c.execute("""INSERT INTO users(id,full_name,username,password_hash,color,role,class_id,is_active,student_code,dob,gender,parent_name,parent_phone,address,email,profile_note)
                          VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (sid,body.full_name,body.username,hash_pw(body.password or "123456"),"#FFC6D9","student",cls["id"],1,
         code,body.dob,body.gender,body.parent_name,body.parent_phone,body.address,body.email,body.profile_note)); c.commit(); c.close()
    return {"message":f"Đã tạo tài khoản cho {body.full_name} vào lớp {cls['name']}","id":sid,"student_code":code}

@app.put("/api/students/{sid}")
def update_student(sid: str, body: StudentPatch, u=Depends(current)):
    require_teacher(u)
    s = one("SELECT * FROM users WHERE id=? AND role='student'",(sid,))
    if not s: raise HTTPException(404,"Không tìm thấy học sinh")
    resolve_class(u, s["class_id"])
    data=body.dict(exclude_unset=True); c=db()
    if "username" in data and data["username"]:
        if one("SELECT id FROM users WHERE username=? AND id!=?",(data["username"],sid)): raise HTTPException(400,"Tên đăng nhập đã tồn tại")
    if "class_id" in data and data["class_id"]:
        target = resolve_class(u, data["class_id"])
        c.execute("UPDATE users SET class_id=? WHERE id=?",(target["id"],sid))
        c.execute("UPDATE absences SET class_id=? WHERE student_id=? AND status='pending'",(target["id"],sid))
    for f in ["full_name","username","is_active"]+PROFILE_FIELDS:
        if f in data and data[f] is not None: c.execute(f"UPDATE users SET {f}=? WHERE id=?",(data[f],sid))
    if data.get("password"): c.execute("UPDATE users SET password_hash=? WHERE id=?",(hash_pw(data["password"]),sid))
    c.commit(); c.close(); return {"message":"Đã cập nhật học sinh"}

@app.delete("/api/students/{sid}")
def delete_student(sid: str, u=Depends(current)):
    require_teacher(u)
    s = one("SELECT * FROM users WHERE id=? AND role='student'",(sid,))
    if not s: raise HTTPException(404,"Không tìm thấy học sinh")
    resolve_class(u, s["class_id"])
    c=db(); c.execute("DELETE FROM users WHERE id=?",(sid,)); c.commit(); c.close()
    return {"message":"Đã xóa học sinh khỏi lớp"}

@app.post("/api/announce")
def announce(body: MessageIn, u=Depends(current)):
    require_teacher(u); cls = resolve_class(u, body.class_id)
    mid=str(uuid.uuid4()); now=datetime.now().isoformat()
    c=db(); c.execute("INSERT INTO messages(id,class_id,sender_id,message_type,content,created_at) VALUES(?,?,?,?,?,?)",(mid,cls["id"],u["id"],"notice",body.content,now)); c.commit(); c.close()
    notify(class_members(cls["id"],"student"),"📢 Thông báo quan trọng",body.content[:120],"notice",mid)
    return {"message":"Đã gửi thông báo quan trọng","id":mid}

@app.get("/api/health")
def health(): return {"status":"ok","app":"Classy","version":"1.1.0","time":datetime.now().isoformat()}

@app.get("/")
def home(): return FileResponse(FRONTEND)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
