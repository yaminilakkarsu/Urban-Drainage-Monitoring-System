import os, re, jwt, bcrypt, random
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
from pymongo import MongoClient, DESCENDING
from bson import ObjectId
from bson.errors import InvalidId
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
CORS(app)

# ── MongoDB ──
client         = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017/udirms"))
db             = client["udirms"]
users_col      = db["users"]
complaints_col = db["complaints"]
otps_col       = db["otps"]
notifs_col     = db["notifications"]   # persistent notifications

# Indexes
users_col.create_index("email", unique=True)
users_col.create_index("phone", unique=True)

JWT_SECRET = os.getenv("JWT_SECRET", "udirms_secret")

# ── Division Map ──
DIVISIONS = {
    "KU": {
        "num": "Division 1",
        "corporator": "Corporator KU",
        "corp_email": "ku@admin.com",
        "color": "#00d4ff",
        "gps": "18.0012° N, 79.5333° E",
        "lat": 18.0012, "lng": 79.5333,
        "address": "Kakatiya University Campus Road, Warangal – 506009",
        "landmarks": "KU Main Gate, Engineering Block, Science Block, Hostels"
    },
    "Gopalpur": {
        "num": "Division 2",
        "corporator": "Corporator Gopalpur",
        "corp_email": "gopalpur@admin.com",
        "color": "#10d9a0",
        "gps": "17.9843° N, 79.5672° E",
        "lat": 17.9843, "lng": 79.5672,
        "address": "Gopalpur Main Road, Hanamkonda, Warangal – 506002",
        "landmarks": "Gopalpur Market, Old Bus Stand, Water Tank Road"
    },
    "Waddepally": {
        "num": "Division 3",
        "corporator": "Corporator Waddepally",
        "corp_email": "waddepally@admin.com",
        "color": "#f97316",
        "gps": "17.9740° N, 79.5810° E",
        "lat": 17.9740, "lng": 79.5810,
        "address": "Waddepally Ring Road, Warangal – 506005",
        "landmarks": "Waddepally Lake, Government Hospital Road, NH-163 Junction"
    },
    "Hanamkonda Chowrastha": {
        "num": "Division 4",
        "corporator": "Corporator Hanamkonda",
        "corp_email": "hanamkonda@admin.com",
        "color": "#fbbf24",
        "gps": "18.0066° N, 79.5576° E",
        "lat": 18.0066, "lng": 79.5576,
        "address": "Hanamkonda Chowrastha, Warangal – 506001",
        "landmarks": "Chowrastha Junction, LB Stadium, Collectorate Office, Bus Stand"
    }
}

CORP_CREDS = {
    "ku@admin.com":         {"password": "1234", "area": "KU"},
    "gopalpur@admin.com":   {"password": "1234", "area": "Gopalpur"},
    "waddepally@admin.com": {"password": "1234", "area": "Waddepally"},
    "hanamkonda@admin.com": {"password": "1234", "area": "Hanamkonda Chowrastha"},
}

# ══════════════════════════════════════
#  HELPERS
# ══════════════════════════════════════
def make_token(user_id, role, area=None):
    return jwt.encode(
        {"id": str(user_id), "role": role, "area": area,
         "exp": datetime.utcnow() + timedelta(days=7)},
        JWT_SECRET, algorithm="HS256"
    )

def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth = request.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            return jsonify({"success": False, "message": "No token"}), 401
        try:
            request.user = jwt.decode(auth.split(" ")[1], JWT_SECRET, algorithms=["HS256"])
        except jwt.ExpiredSignatureError:
            return jsonify({"success": False, "message": "Token expired"}), 401
        except Exception:
            return jsonify({"success": False, "message": "Invalid token"}), 401
        return f(*args, **kwargs)
    return decorated

def corp_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if request.user.get("role") != "corporator":
            return jsonify({"success": False, "message": "Corporators only"}), 403
        return f(*args, **kwargs)
    return decorated

def citizen_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if request.user.get("role") != "citizen":
            return jsonify({"success": False, "message": "Citizens only"}), 403
        return f(*args, **kwargs)
    return decorated
def now_str():
    return datetime.now().strftime("%d %b %Y, %I:%M %p")

def gen_complaint_id():
    count = complaints_col.count_documents({})
    return f"DRN-{1001 + count}"

def serialize_user(u):
    return {"id": str(u["_id"]), "name": u["name"], "email": u["email"],
            "phone": u.get("phone",""), "role": u["role"], "area": u.get("area")}

def serialize_complaint(c):
    return {
        "id": str(c["_id"]),
        "complaintId":    c.get("complaintId",""),
        "problem":        c.get("problem",""),
        "area":           c.get("area",""),
        "street":         c.get("street",""),
        "gps":            c.get("gps",""),
        "lat":            c.get("lat"),
        "lng":            c.get("lng"),
        "address":        c.get("address",""),
        "mapLink":        c.get("mapLink",""),
        "locationAccuracy": c.get("locationAccuracy"),
        "corporator":     c.get("corporator",""),
        "divisionNum":    c.get("divisionNum",""),
        "status":         c.get("status","pending"),
        "image":          c.get("image",""),
        "resolutionImage":c.get("resolutionImage",""),
        "resolutionNote": c.get("resolutionNote",""),
        "citizenName":    c.get("citizenName",""),
        "citizenPhone":   c.get("citizenPhone",""),
        "citizenEmail":   c.get("citizenEmail",""),
        "citizenId":      str(c.get("citizenId","")) if c.get("citizenId") else "",
        "deleteRequested":    c.get("deleteRequested", False),
        "deleteRequestedBy":  c.get("deleteRequestedBy",""),
        "submittedAt":    c.get("submittedAt",""),
        "resolvedAt":     c.get("resolvedAt",""),
        "confirmedAt":    c.get("confirmedAt",""),
    }

def serialize_notif(n):
    return {
        "id":        str(n["_id"]),
        "recipient": n.get("recipient",""),      # user_id or "corp:area"
        "role":      n.get("role",""),
        "icon":      n.get("icon","🔔"),
        "title":     n.get("title",""),
        "message":   n.get("message",""),
        "type":      n.get("type","info"),
        "read":      n.get("read", False),
        "complaintId": n.get("complaintId",""),
        "createdAt": n.get("createdAt",""),
    }

# ── Push notification to DB ──
def push_notif(recipient, role, icon, title, message, ntype="info", complaint_id=""):
    """
    recipient: str  — for citizen: user ObjectId str; for corporator: corp email
    role: "citizen" | "corporator"
    """
    notifs_col.insert_one({
        "recipient":   recipient,
        "role":        role,
        "icon":        icon,
        "title":       title,
        "message":     message,
        "type":        ntype,
        "read":        False,
        "complaintId": complaint_id,
        "createdAt":   now_str()
    })

# ══════════════════════════════════════
#  PAGES
# ══════════════════════════════════════
@app.route("/")
def index():      return render_template("index.html")

@app.route("/citizen")
def citizen_page(): return render_template("citizen.html")

@app.route("/corporator")
def corp_page():    return render_template("corporator.html")

# ══════════════════════════════════════
#  AUTH
# ══════════════════════════════════════
@app.route("/api/auth/send-otp", methods=["POST"])
def send_otp():
    d = request.json or {}
    name = d.get("name","").strip()
    email = d.get("email","").strip().lower()
    phone = d.get("phone","").strip()
    if not all([name, email, phone]):
        return jsonify({"success": False, "message": "All fields required"}), 400
    if len(phone) != 10 or not phone.isdigit():
        return jsonify({"success": False, "message": "Enter valid 10-digit phone"}), 400
    if not re.match(r"[^@]+@[^@]+\.[^@]+", email):
        return jsonify({"success": False, "message": "Enter valid email"}), 400
    if users_col.find_one({"$or": [{"email": email}, {"phone": phone}]}):
        return jsonify({"success": False, "message": "Account already exists with this email or phone"}), 409
    otp = str(random.randint(100000, 999999))
    otps_col.delete_many({"phone": phone})
    otps_col.insert_one({"phone": phone, "otp": otp, "name": name, "email": email,
                          "expiresAt": datetime.utcnow() + timedelta(minutes=5)})
    print(f"\n===== OTP =====\nName: {name}  Phone: {phone}\nOTP: {otp}\n===============\n")
    return jsonify({"success": True, "message": "OTP sent"})

@app.route("/api/auth/resend-otp", methods=["POST"])
def resend_otp():
    phone = (request.json or {}).get("phone","").strip()
    rec = otps_col.find_one({"phone": phone})
    if not rec:
        return jsonify({"success": False, "message": "No pending OTP. Start over."}), 400
    otp = str(random.randint(100000, 999999))
    otps_col.update_one({"phone": phone}, {"$set": {"otp": otp, "expiresAt": datetime.utcnow()+timedelta(minutes=5)}})
    print(f"\n===== OTP RESENT =====\nPhone: {phone}  OTP: {otp}\n======================\n")
    return jsonify({"success": True, "message": "OTP resent", "otp": otp})

@app.route("/api/auth/verify-otp", methods=["POST"])
def verify_otp():
    d = request.json or {}
    phone, otp = d.get("phone","").strip(), d.get("otp","").strip()
    rec = otps_col.find_one({"phone": phone})
    if not rec:
        return jsonify({"success": False, "message": "OTP expired or not found"}), 400
    if datetime.utcnow() > rec["expiresAt"]:
        otps_col.delete_one({"phone": phone})
        return jsonify({"success": False, "message": "OTP expired. Resend."}), 400
    if rec["otp"] != otp:
        return jsonify({"success": False, "message": "Invalid OTP"}), 400
    otps_col.update_one({"phone": phone}, {"$set": {"verified": True}})
    return jsonify({"success": True, "message": "OTP verified"})

@app.route("/api/auth/signup", methods=["POST"])
def signup():
    d = request.json or {}
    phone, password, confirm = d.get("phone","").strip(), d.get("password",""), d.get("confirm","")
    rec = otps_col.find_one({"phone": phone, "verified": True})
    if not rec:
        return jsonify({"success": False, "message": "OTP not verified"}), 400
    if len(password) < 6:
        return jsonify({"success": False, "message": "Password min 6 characters"}), 400
    if password != confirm:
        return jsonify({"success": False, "message": "Passwords do not match"}), 400
    if users_col.find_one({"$or": [{"email": rec["email"]}, {"phone": phone}]}):
        return jsonify({"success": False, "message": "Account already exists"}), 409
    hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    res = users_col.insert_one({
        "name": rec["name"], "email": rec["email"], "phone": phone,
        "password": hashed, "role": "citizen", "area": None,
        "createdAt": now_str()
    })
    otps_col.delete_one({"phone": phone})
    user = users_col.find_one({"_id": res.inserted_id})
    print(f"\n✅ REGISTERED: {rec['name']} | {rec['email']} | {phone}\n")
    # Welcome notification
    push_notif(str(res.inserted_id), "citizen", "🎉", "Welcome to UDIRMS!",
               f"Hello {rec['name']}! Your account is ready. Report drainage issues in your area.", "success")
    return jsonify({
        "success": True, "message": "Account created! Welcome.",
        "token": make_token(res.inserted_id, "citizen"),
        "user": serialize_user(user)
    }), 201

@app.route("/api/auth/login", methods=["POST"])
def login():
    d = request.json or {}
    identifier, password = d.get("identifier","").strip().lower(), d.get("password","")
    if not identifier or not password:
        return jsonify({"success": False, "message": "Email/Phone and password required"}), 400
    user = users_col.find_one({"$or": [{"email": identifier}, {"phone": identifier}], "role": "citizen"})
    if not user or not bcrypt.checkpw(password.encode(), user["password"].encode()):
        return jsonify({"success": False, "message": "Invalid credentials"}), 401
    return jsonify({
        "success": True, "message": "Login successful",
        "token": make_token(user["_id"], "citizen"),
        "user": serialize_user(user)
    })

@app.route("/api/auth/corp-login", methods=["POST"])
def corp_login():
    d = request.json or {}
    email, password = d.get("email","").strip().lower(), d.get("password","")
    cred = CORP_CREDS.get(email)
    if not cred or cred["password"] != password:
        return jsonify({"success": False, "message": "Invalid corporator credentials"}), 401
    area = cred["area"]
    div  = DIVISIONS[area]
    user = users_col.find_one_and_update(
        {"email": email},
        {"$set": {"name": div["corporator"], "email": email, "phone": f"corp_{area}",
                  "role": "corporator", "area": area, "password": "fixed", "createdAt": now_str()}},
        upsert=True, return_document=True
    )
    return jsonify({
        "success": True, "message": f"Welcome {div['corporator']}",
        "token": make_token(user["_id"], "corporator", area),
        "user": {"id": str(user["_id"]), "name": div["corporator"],
                 "email": email, "role": "corporator", "area": area}
    })

# ══════════════════════════════════════
#  COMPLAINTS
# ══════════════════════════════════════
@app.route("/api/complaints", methods=["POST"])
@token_required
@citizen_required
def submit_complaint():
    d = request.json or {}
    problem = d.get("problem","").strip()
    area    = d.get("area","")
    street  = d.get("street","").strip()
    image   = d.get("image","")
    lat     = d.get("lat")
    lng     = d.get("lng")
    gps_str = d.get("gps","")
    address_str = d.get("address","")
    accuracy = d.get("accuracy")

    if not all([problem, area, street, image]):
        return jsonify({"success": False, "message": "Problem, area, street and photo are required"}), 400
    if area not in DIVISIONS:
        return jsonify({"success": False, "message": "Invalid area"}), 400

    div = DIVISIONS[area]
    final_lat  = lat if lat else div["lat"]
    final_lng  = lng if lng else div["lng"]
    final_gps  = gps_str if gps_str else div["gps"]
    final_addr = address_str if address_str else div["address"]

    # Google Maps link with exact pin
    map_link = f"https://www.google.com/maps?q={final_lat},{final_lng}&z=18" if lat and lng else \
               f"https://www.google.com/maps?q={div['lat']},{div['lng']}&z=16"

    uid  = request.user["id"]
    user = users_col.find_one({"_id": ObjectId(uid)})

    doc = {
        "complaintId": gen_complaint_id(),
        "problem": problem, "area": area, "street": street,
        "gps": final_gps, "lat": final_lat, "lng": final_lng,
        "address": final_addr, "mapLink": map_link,
        "locationAccuracy": accuracy,
        "corporator": div["corporator"], "divisionNum": div["num"],
        "status": "pending",
        "image": image, "resolutionImage": "", "resolutionNote": "",
        "citizenName":  user["name"] if user else "",
        "citizenPhone": user.get("phone","") if user else "",
        "citizenEmail": user.get("email","") if user else "",
        "citizenId":    ObjectId(uid),
        "deleteRequested": False, "deleteRequestedBy": "",
        "submittedAt": now_str(), "resolvedAt": "", "confirmedAt": ""
    }
    result = complaints_col.insert_one(doc)
    c = complaints_col.find_one({"_id": result.inserted_id})
    cid = c["complaintId"]

    # ── Notify citizen ──
    push_notif(uid, "citizen", "✅", "Complaint Submitted",
               f"Your complaint {cid} has been submitted successfully and assigned to {div['corporator']} ({div['num']}).",
               "success", cid)

    # ── Notify corporator ──
    push_notif(div["corp_email"], "corporator", "🚨", "New Complaint Received",
               f"New complaint {cid} in {area}: \"{problem}\" from {user['name'] if user else 'citizen'} at {final_addr}. Location: {final_gps}",
               "warning", cid)

    return jsonify({"success": True, "message": "Complaint submitted", "complaint": serialize_complaint(c)}), 201

@app.route("/api/complaints", methods=["GET"])
@token_required
def get_complaints():
    role = request.user["role"]
    uid  = request.user["id"]
    area = request.user.get("area")
    q = {}
    if role == "citizen":    q["citizenId"] = ObjectId(uid)
    elif role == "corporator": q["area"] = area
    sf = request.args.get("status")
    if sf: q["status"] = sf
    items = list(complaints_col.find(q).sort("submittedAt", DESCENDING))
    return jsonify({"success": True, "complaints": [serialize_complaint(c) for c in items]})

@app.route("/api/complaints/<cid>/status", methods=["PATCH"])
@token_required
def update_status(cid):
    try: obj = ObjectId(cid)
    except: return jsonify({"success": False, "message": "Invalid ID"}), 400
    c = complaints_col.find_one({"_id": obj})
    if not c: return jsonify({"success": False, "message": "Not found"}), 404
    d = request.json or {}
    role       = request.user["role"]
    new_status = d.get("status","")
    uid        = request.user["id"]
    comp_id    = c["complaintId"]

    if role == "corporator":
        if request.user.get("area") != c["area"]:
            return jsonify({"success": False, "message": "Not your division"}), 403
        if new_status != "in-progress":
            return jsonify({"success": False, "message": "Use /resolve to mark resolved"}), 400
        complaints_col.update_one({"_id": obj}, {"$set": {"status": "in-progress"}})

        # Notify citizen
        push_notif(str(c["citizenId"]), "citizen", "🔄", "Complaint In Progress",
                   f"Your complaint {comp_id} is now being worked on by {c['corporator']}.", "info", comp_id)
        # Notify corporator self-confirm
        push_notif(request.user.get("area",""), "corporator", "🔄", "Status Updated",
                   f"Complaint {comp_id} marked as In Progress.", "info", comp_id)

    elif role == "citizen":
        if str(c.get("citizenId","")) != uid:
            return jsonify({"success": False, "message": "Not your complaint"}), 403
        if new_status == "confirmed" and c["status"] == "resolved":
            complaints_col.update_one({"_id": obj}, {"$set": {"status": "confirmed", "confirmedAt": now_str()}})

            # Notify citizen
            push_notif(uid, "citizen", "✅", "Issue Confirmed Resolved",
                       f"You confirmed complaint {comp_id} as resolved. Thank you for your feedback!", "success", comp_id)
            # Notify corporator
            div = DIVISIONS.get(c["area"],{})
            push_notif(div.get("corp_email",""), "corporator", "✅", "Citizen Confirmed Resolution",
                       f"Citizen {c['citizenName']} confirmed complaint {comp_id} as resolved. Great work!", "success", comp_id)
        else:
            return jsonify({"success": False, "message": "Cannot update"}), 400

    updated = complaints_col.find_one({"_id": obj})
    return jsonify({"success": True, "complaint": serialize_complaint(updated)})

@app.route("/api/complaints/<cid>/resolve", methods=["PATCH"])
@token_required
@corp_required
def resolve_complaint(cid):
    try: obj = ObjectId(cid)
    except: return jsonify({"success": False, "message": "Invalid ID"}), 400
    c = complaints_col.find_one({"_id": obj})
    if not c: return jsonify({"success": False, "message": "Not found"}), 404
    if request.user.get("area") != c["area"]:
        return jsonify({"success": False, "message": "Not your division"}), 403
    d = request.json or {}
    proof = d.get("resolutionImage","")
    note  = d.get("resolutionNote","").strip()
    if not proof:
        return jsonify({"success": False, "message": "Resolution proof image required"}), 400

    complaints_col.update_one({"_id": obj}, {"$set": {
        "status": "resolved", "resolutionImage": proof,
        "resolutionNote": note, "resolvedAt": now_str()
    }})
    comp_id = c["complaintId"]

    # Notify citizen — needs to confirm
    push_notif(str(c["citizenId"]), "citizen", "📸", "Issue Resolved – Please Confirm",
               f"Your complaint {comp_id} has been resolved by {c['corporator']}. Please open the app and confirm resolution.",
               "warning", comp_id)
    # Notify corporator
    push_notif(request.user.get("area",""), "corporator", "📸", "Resolution Proof Uploaded",
               f"Proof uploaded for {comp_id}. Awaiting citizen confirmation.", "info", comp_id)

    updated = complaints_col.find_one({"_id": obj})
    return jsonify({"success": True, "message": "Proof uploaded. Citizen notified.", "complaint": serialize_complaint(updated)})

@app.route("/api/complaints/<cid>/not-resolved", methods=["PATCH"])
@token_required
@citizen_required
def mark_not_resolved(cid):
    try:
        obj = ObjectId(cid)
    except:
        return jsonify({"success": False, "message": "Invalid ID"}), 400

    c = complaints_col.find_one({"_id": obj})
    if not c:
        return jsonify({"success": False, "message": "Not found"}), 404

    # Check ownership
    if str(c.get("citizenId","")) != request.user["id"]:
        return jsonify({"success": False, "message": "Not your complaint"}), 403

    # Only allowed when status = resolved
    if c["status"] != "resolved":
        return jsonify({"success": False, "message": "Complaint not in resolved state"}), 400

    # 🔁 Change status back to in-progress
    complaints_col.update_one({"_id": obj}, {"$set": {
        "status": "in-progress"
    }})

    comp_id = c["complaintId"]
    div = DIVISIONS.get(c["area"], {})

    # 🔔 Notify corporator
    push_notif(
        div.get("corp_email",""),
        "corporator",
        "❌",
        "Issue Marked Not Resolved",
        f"Citizen {c['citizenName']} marked complaint {comp_id} as NOT resolved. Please recheck and fix the issue.",
        "warning",
        comp_id
    )

    # 🔔 Notify citizen (optional but good UX)
    push_notif(
        request.user["id"],
        "citizen",
        "🔄",
        "Complaint Reopened",
        f"You marked complaint {comp_id} as not resolved. It has been sent back to the corporator.",
        "info",
        comp_id
    )

    updated = complaints_col.find_one({"_id": obj})

    return jsonify({
        "success": True,
        "message": "Marked as not resolved. Corporator notified.",
        "complaint": serialize_complaint(updated)
    }) 
    
@app.route("/api/complaints/<cid>/request-delete", methods=["PATCH"])
@token_required
@corp_required
def request_delete(cid):
    try: obj = ObjectId(cid)
    except: return jsonify({"success": False, "message": "Invalid ID"}), 400
    c = complaints_col.find_one({"_id": obj})
    if not c: return jsonify({"success": False, "message": "Not found"}), 404
    if request.user.get("area") != c["area"]:
        return jsonify({"success": False, "message": "Not your division"}), 403
    corp_name = DIVISIONS[c["area"]]["corporator"]
    complaints_col.update_one({"_id": obj}, {"$set": {
        "deleteRequested": True, "deleteRequestedBy": corp_name
    }})
    comp_id = c["complaintId"]

    # Notify citizen — must approve
    push_notif(str(c["citizenId"]), "citizen", "⚠️", "Delete Request – Action Required",
               f"{corp_name} has requested to delete your complaint {comp_id}. Please review and approve or reject.",
               "danger", comp_id)
    # Notify corporator
    push_notif(request.user.get("area",""), "corporator", "🗑", "Delete Request Sent",
               f"Delete request sent to citizen for complaint {comp_id}. Awaiting approval.", "info", comp_id)

    updated = complaints_col.find_one({"_id": obj})
    return jsonify({"success": True, "message": "Delete request sent to citizen", "complaint": serialize_complaint(updated)})

@app.route("/api/complaints/<cid>/confirm-delete", methods=["DELETE"])
@token_required
@citizen_required
def confirm_delete(cid):
    try: obj = ObjectId(cid)
    except: return jsonify({"success": False, "message": "Invalid ID"}), 400
    c = complaints_col.find_one({"_id": obj})
    if not c: return jsonify({"success": False, "message": "Not found"}), 404
    if str(c.get("citizenId","")) != request.user["id"]:
        return jsonify({"success": False, "message": "Not your complaint"}), 403
    comp_id = c["complaintId"]
    div = DIVISIONS.get(c["area"],{})

    complaints_col.delete_one({"_id": obj})

    # Notify citizen
    push_notif(request.user["id"], "citizen", "🗑", "Complaint Deleted",
               f"Complaint {comp_id} has been deleted as per your approval.", "info", comp_id)
    # Notify corporator
    push_notif(div.get("corp_email",""), "corporator", "✅", "Complaint Deleted",
               f"Citizen approved deletion of complaint {comp_id}.", "success", comp_id)

    return jsonify({"success": True, "message": "Complaint deleted"})

@app.route("/api/complaints/<cid>/reject-delete", methods=["PATCH"])
@token_required
@citizen_required
def reject_delete(cid):
    try: obj = ObjectId(cid)
    except: return jsonify({"success": False, "message": "Invalid ID"}), 400
    c = complaints_col.find_one({"_id": obj})
    if not c: return jsonify({"success": False, "message": "Not found"}), 404
    if str(c.get("citizenId","")) != request.user["id"]:
        return jsonify({"success": False, "message": "Not your complaint"}), 403
    comp_id = c["complaintId"]
    div = DIVISIONS.get(c["area"],{})

    complaints_col.update_one({"_id": obj}, {"$set": {"deleteRequested": False, "deleteRequestedBy": ""}})

    # Notify citizen
    push_notif(request.user["id"], "citizen", "❌", "Delete Request Rejected",
               f"You rejected the delete request for complaint {comp_id}. It remains active.", "info", comp_id)
    # Notify corporator
    push_notif(div.get("corp_email",""), "corporator", "❌", "Citizen Rejected Deletion",
               f"Citizen {c['citizenName']} rejected your delete request for complaint {comp_id}.", "warning", comp_id)

    updated = complaints_col.find_one({"_id": obj})
    return jsonify({"success": True, "message": "Delete rejected", "complaint": serialize_complaint(updated)})

# ══════════════════════════════════════
#  NOTIFICATIONS
# ══════════════════════════════════════
@app.route("/api/notifications", methods=["GET"])
@token_required
def get_notifs():
    role = request.user["role"]
    uid  = request.user["id"]
    area = request.user.get("area","")

    if role == "citizen":
        q = {"recipient": uid, "role": "citizen"}
    else:
        # Corporator notifications: by email (stored as corp_email) OR by area
        corp_email = ""
        for email, cred in CORP_CREDS.items():
            if cred["area"] == area:
                corp_email = email
                break
        q = {"recipient": corp_email, "role": "corporator"}

    items = list(notifs_col.find(q).sort("createdAt", DESCENDING).limit(50))
    unread = notifs_col.count_documents({**q, "read": False})
    return jsonify({"success": True, "notifications": [serialize_notif(n) for n in items], "unread": unread})

@app.route("/api/notifications/read-all", methods=["PATCH"])
@token_required
def mark_all_read():
    role = request.user["role"]
    uid  = request.user["id"]
    area = request.user.get("area","")
    if role == "citizen":
        notifs_col.update_many({"recipient": uid, "role": "citizen"}, {"$set": {"read": True}})
    else:
        corp_email = ""
        for email, cred in CORP_CREDS.items():
            if cred["area"] == area:
                corp_email = email
                break
        notifs_col.update_many({"recipient": corp_email, "role": "corporator"}, {"$set": {"read": True}})
    return jsonify({"success": True})

@app.route("/api/notifications/<nid>/read", methods=["PATCH"])
@token_required
def mark_read(nid):
    try: notifs_col.update_one({"_id": ObjectId(nid)}, {"$set": {"read": True}})
    except: pass
    return jsonify({"success": True})

@app.route("/api/notifications/unread-count", methods=["GET"])
@token_required
def unread_count():
    role = request.user["role"]
    uid  = request.user["id"]
    area = request.user.get("area","")
    if role == "citizen":
        cnt = notifs_col.count_documents({"recipient": uid, "role": "citizen", "read": False})
    else:
        corp_email = next((e for e,c in CORP_CREDS.items() if c["area"]==area), "")
        cnt = notifs_col.count_documents({"recipient": corp_email, "role": "corporator", "read": False})
    return jsonify({"success": True, "count": cnt})

# ── Stats ──
@app.route("/api/stats", methods=["GET"])
@token_required
def get_stats():
    role = request.user["role"]
    uid  = request.user["id"]
    area = request.user.get("area")
    base = {"citizenId": ObjectId(uid)} if role == "citizen" else {"area": area}
    return jsonify({"success": True, "stats": {
        "total":      complaints_col.count_documents(base),
        "pending":    complaints_col.count_documents({**base, "status": "pending"}),
        "inProgress": complaints_col.count_documents({**base, "status": "in-progress"}),
        "resolved":   complaints_col.count_documents({**base, "status": "resolved"}),
        "confirmed":  complaints_col.count_documents({**base, "status": "confirmed"}),
        "deleteRequested": complaints_col.count_documents({**base, "deleteRequested": True})
    }})

@app.route("/api/divisions", methods=["GET"])
def get_divisions():
    return jsonify({"success": True, "divisions": DIVISIONS})

if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    print(f"\n🌊 UDIRMS → http://localhost:{port}\n")
    app.run(debug=True, port=port)
