"""
Sürekli Kimlik Doğrulama Sistemi
OpenCV LBPH + Admin Paneli + Ekran Kilitleme
"""

from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from flask_socketio import SocketIO, emit, join_room
import cv2
import numpy as np
import base64
import os
import threading
import time
import random
import logging
import subprocess
from database import Database

app = Flask(__name__)
app.secret_key = "gizli_anahtar_buraya_degistir"
socketio = SocketIO(app, cors_allowed_origins="*")

logging.basicConfig(
    filename="auth_log.txt",
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

db = Database()
FACES_DIR = os.path.join("instance", "faces")
os.makedirs(FACES_DIR, exist_ok=True)
active_sessions = {}



# Admin şifresi 
ADMIN_PASSWORD = "4815162342"

CASCADE_PATH = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
face_cascade = cv2.CascadeClassifier(CASCADE_PATH)


def b64_to_frame(b64_str):
    img_bytes = base64.b64decode(b64_str.split(",")[1])
    np_arr = np.frombuffer(img_bytes, np.uint8)
    return cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

def frame_to_path(frame, filename):
    path = os.path.join("instance", filename)
    cv2.imwrite(path, frame)
    return path

def detect_and_crop_face(frame):
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    faces = face_cascade.detectMultiScale(
        gray, scaleFactor=1.1, minNeighbors=5, minSize=(80, 80)
    )
    if len(faces) == 0:
        return None
    x, y, w, h = sorted(faces, key=lambda f: f[2]*f[3], reverse=True)[0]
    face_roi = gray[y:y+h, x:x+w]
    face_roi = cv2.resize(face_roi, (200, 200))
    return face_roi

def train_recognizer(username):
    recognizer = cv2.face.LBPHFaceRecognizer_create()
    user_dir = os.path.join(FACES_DIR, username)
    faces, labels = [], []
    for fname in os.listdir(user_dir):
        if fname.endswith(".jpg"):
            img = cv2.imread(os.path.join(user_dir, fname), cv2.IMREAD_GRAYSCALE)
            img = cv2.resize(img, (200, 200))
            faces.append(img)
            labels.append(0)
    if not faces:
        return False
    recognizer.train(faces, np.array(labels))
    model_path = os.path.join(FACES_DIR, f"{username}_model.yml")
    recognizer.save(model_path)
    return True

def verify_face(face_roi, model_path):
    if not os.path.exists(model_path):
        return False, 999
    recognizer = cv2.face.LBPHFaceRecognizer_create()
    recognizer.read(model_path)
    label, confidence = recognizer.predict(face_roi)
    return confidence < 80, round(float(confidence), 1)

def lock_screen():
    """Ekranı kilitle."""
    try:
        env = os.environ.copy()
        env["DISPLAY"] = ":0"
        env["XAUTHORITY"] = "/home/neo/.Xauthority"
        subprocess.Popen(["xset", "s", "activate"], env=env)
        logging.info("Ekran kilitlendi!")
    except Exception as e:
        logging.error(f"Ekran kilitleme hatası: {e}") 

def send_notification(title, message):
    """Masaüstü bildirimi gönder."""
    try:
        os.environ["DISPLAY"] = ":0"
        subprocess.Popen(["notify-send", title, message])
    except Exception as e:
        logging.error(f"Bildirim hatası: {e}")

class AuthSession:
    def __init__(self, user_id, username, model_path, mode, interval):
        self.user_id    = user_id
        self.username   = username
        self.model_path = model_path
        self.mode       = mode
        self.interval   = interval
        self.active     = True
        self.fail_count = 0
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def _next_wait(self):
        if self.mode == "random":
            low = max(5, self.interval // 3)
            return random.randint(low, self.interval)
        return self.interval

    def _loop(self):
        while self.active:
            wait = self._next_wait()
            for _ in range(wait):
                if not self.active:
                    return
                time.sleep(1)
            if not self.active:
                return
            send_notification("🔐 Kimlik Doğrulama", "Lütfen tarayıcıda yüzünüzü doğrulayın!") 

            os.environ["DISPLAY"] = ":0"
            subprocess.Popen(["firefox", "--new-tab", "http://localhost:5000/dashboard"])


            socketio.emit(
                "verify_request",
                {"message": "Kimliğinizi doğrulamak için kameraya bakın.", "countdown": 15},
                room=self.user_id
            )
            logging.info(f"Doğrulama isteği → {self.username}")

    def verify_frame(self, frame_b64):
        try:
            frame = b64_to_frame(frame_b64)
            face_roi = detect_and_crop_face(frame)
            if face_roi is None:
                self.fail_count += 1
                self._record(False, "Yüz algılanamadı")
                if self.fail_count >= 3:
                    lock_screen()
                return {"success": False, "reason": "Yüz algılanamadı", "fail_count": self.fail_count}
            matched, confidence = verify_face(face_roi, self.model_path)
            if matched:
                self.fail_count = 0
                self._record(True, f"Başarılı, güven: {confidence}")
                return {"success": True, "confidence": confidence}
            else:
                self.fail_count += 1
                self._record(False, f"Eşleşmedi, güven: {confidence}")
                if self.fail_count >= 3:
                    lock_screen()
                return {"success": False, "reason": "Yüz eşleşmedi",
                        "confidence": confidence, "fail_count": self.fail_count}
        except Exception as e:
            logging.error(f"verify_frame hatası: {e}")
            return {"success": False, "reason": "İşlem hatası"}

    def _record(self, success, note=""):
        db.add_log(self.user_id, self.username, success, note)
        logging.info(f"[{'OK' if success else 'FAIL'}] {self.username} | {note}")

    def stop(self):
        self.active = False


# ── Rotalar ──────────────────────────────────

@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return render_template("index.html")


@app.route("/login", methods=["POST"])
def login():
    data      = request.json
    username  = data.get("username", "").strip()
    frame_b64 = data.get("frame", "")
    user = db.get_user(username)
    if not user:
        return jsonify({"success": False, "error": "Kullanıcı bulunamadı"})
    try:
        frame    = b64_to_frame(frame_b64)
        face_roi = detect_and_crop_face(frame)
        if face_roi is None:
            return jsonify({"success": False, "error": "Yüz tespit edilemedi. Kameraya bakın."})
        matched, confidence = verify_face(face_roi, user["face_path"])
        if not matched:
            db.add_log(user["id"], username, False, f"Giriş başarısız, skor: {confidence}")
            return jsonify({"success": False, "error": f"Yüz eşleşmedi (skor: {confidence}). Tekrar deneyin."})
        session["user_id"]    = user["id"]
        session["username"]   = username
        session["model_path"] = user["face_path"]
        db.add_log(user["id"], username, True, f"Giriş başarılı, skor: {confidence}")
        return jsonify({"success": True})
    except Exception as e:
        logging.error(f"Giriş hatası: {e}")
        return jsonify({"success": False, "error": f"Sunucu hatası: {str(e)}"})


@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("index"))
    logs = db.get_logs(session["user_id"], limit=20)
    return render_template("dashboard.html", username=session["username"], logs=logs)


@app.route("/logout")
def logout():
    uid = session.get("user_id")
    if uid and uid in active_sessions:
        active_sessions[uid].stop()
        del active_sessions[uid]
    session.clear()
    return redirect(url_for("index"))


@app.route("/api/logs")
def api_logs():
    if "user_id" not in session:
        return jsonify({"error": "Yetkisiz"}), 401
    logs = db.get_logs(session["user_id"], limit=50)
    return jsonify(logs)


# ── Admin Paneli ─────────────────────────────

@app.route("/admin", methods=["GET", "POST"])
def admin():
    if request.method == "POST":
        password = request.form.get("password", "")
        if password == ADMIN_PASSWORD:
            session["is_admin"] = True
            return redirect(url_for("admin"))
        return render_template("admin_login.html", error="Yanlış şifre")
    if not session.get("is_admin"):
        return render_template("admin_login.html", error=None)
    users = db.get_all_users()
    all_logs = db.get_all_logs(limit=50)
    return render_template("admin.html", users=users, logs=all_logs)


@app.route("/admin/add_user", methods=["POST"])
def admin_add_user():
    if not session.get("is_admin"):
        return jsonify({"success": False, "error": "Yetkisiz"})
    data      = request.json
    username  = data.get("username", "").strip()
    frame_b64 = data.get("frame", "")
    if not username or not frame_b64:
        return jsonify({"success": False, "error": "Eksik veri"})
    if db.user_exists(username):
        return jsonify({"success": False, "error": "Bu kullanıcı adı zaten alınmış"})
    try:
        frame    = b64_to_frame(frame_b64)
        face_roi = detect_and_crop_face(frame)
        if face_roi is None:
            return jsonify({"success": False, "error": "Yüz tespit edilemedi."})
        user_dir = os.path.join(FACES_DIR, username)
        os.makedirs(user_dir, exist_ok=True)
        cv2.imwrite(os.path.join(user_dir, "face_0.jpg"), face_roi)
        for i, alpha in enumerate([0.85, 0.95, 1.05, 1.15], start=1):
            variant = cv2.convertScaleAbs(face_roi, alpha=alpha, beta=5*i)
            cv2.imwrite(os.path.join(user_dir, f"face_{i}.jpg"), variant)
        model_path = os.path.join(FACES_DIR, f"{username}_model.yml")
        train_recognizer(username)
        user_id = db.add_user(username, model_path)
        logging.info(f"Admin kullanıcı ekledi: {username}")
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


@app.route("/admin/delete_user/<int:user_id>", methods=["POST"])
def admin_delete_user(user_id):
    if not session.get("is_admin"):
        return jsonify({"success": False, "error": "Yetkisiz"})
    user = db.get_user_by_id(user_id)
    if user:
        # Dosyaları sil
        import shutil
        user_dir = os.path.join(FACES_DIR, user["username"])
        if os.path.exists(user_dir):
            shutil.rmtree(user_dir)
        model_path = os.path.join(FACES_DIR, f"{user['username']}_model.yml")
        if os.path.exists(model_path):
            os.remove(model_path)
        db.delete_user(user_id)
        logging.info(f"Admin kullanıcı sildi: {user['username']}")
    return jsonify({"success": True})


@app.route("/admin/logout")
def admin_logout():
    session.pop("is_admin", None)
    return redirect(url_for("index"))


# ── Socket.IO ────────────────────────────────

@socketio.on("start_monitoring")
def handle_start_monitoring(data):
    if "user_id" not in session:
        return
    uid        = session["user_id"]
    username   = session["username"]
    model_path = session.get("model_path", "")
    mode       = data.get("mode", "fixed")
    interval   = int(data.get("interval", 60))
    if uid in active_sessions:
        active_sessions[uid].stop()
    join_room(uid)
    auth_sess = AuthSession(uid, username, model_path, mode, interval)
    active_sessions[uid] = auth_sess
    emit("monitoring_started", {
        "message": f"İzleme başladı — {'Sabit' if mode=='fixed' else 'Rastgele'} ({interval}s)",
        "mode": mode, "interval": interval
    })


@socketio.on("verify_response")
def handle_verify_response(data):
    if "user_id" not in session:
        return
    uid = session["user_id"]
    if uid not in active_sessions:
        return
    result = active_sessions[uid].verify_frame(data.get("frame", ""))
    emit("verify_result", result)
    if not result["success"]:
        emit("security_alert", {
            "message": f"⚠️ Doğrulama başarısız! {result.get('reason', '')}",
            "fail_count": result.get("fail_count", 0)
        })
        if active_sessions[uid].fail_count >= 3:
            emit("force_logout", {"message": "3 başarısız deneme. Ekran kilitleniyor."})


@socketio.on("disconnect")
def handle_disconnect():
    uid = session.get("user_id")
    if uid and uid in active_sessions:
        active_sessions[uid].stop()
        del active_sessions[uid]


if __name__ == "__main__":
    os.makedirs("instance", exist_ok=True)
    print("=" * 50)
    print("  ContinuousAuth başlatılıyor...")
    print("  http://localhost:5000")
    print("  Admin: http://localhost:5000/admin")
    print("=" * 50)
    socketio.run(app, debug=False, host="0.0.0.0", port=5000, allow_unsafe_werkzeug=True)
