from flask import Flask, request, jsonify, send_file
import os
import sqlite3

app = Flask(__name__)

# Folder to store firmware files
UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Database setup
DB_FILE = "fota.db"

def init_db():
    with sqlite3.connect(DB_FILE) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS firmware (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT,
                version TEXT,
                signature TEXT
            )
        """)
        conn.commit()

init_db()

@app.route("/", methods=["GET"])
def home():
    return jsonify({"message": "✅ FOTA Backend Server Running"}), 200


# ---------------------------
# Upload firmware (POST /upload)
# ---------------------------
@app.route("/upload", methods=["POST"])
def upload_firmware():
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files["file"]
    version = request.form.get("version")
    signature = request.form.get("signature")

    if file.filename == "":
        return jsonify({"error": "No filename"}), 400

    filepath = os.path.join(UPLOAD_FOLDER, file.filename)
    file.save(filepath)

    # Store metadata in DB
    with sqlite3.connect(DB_FILE) as conn:
        conn.execute("INSERT INTO firmware (filename, version, signature) VALUES (?, ?, ?)",
                     (file.filename, version, signature))
        conn.commit()

    return jsonify({
        "message": "Firmware uploaded successfully",
        "filename": file.filename,
        "version": version,
        "signature": signature
    }), 200


# ---------------------------
# Get manifest (GET /manifest)
# ---------------------------
@app.route("/manifest", methods=["GET"])
def get_manifest():
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.execute("SELECT id, filename, version, signature FROM firmware ORDER BY id DESC LIMIT 1")
        row = cursor.fetchone()

    if not row:
        return jsonify({"message": "No update available"}), 404

    return jsonify({
        "pkg_id": row[0],
        "filename": row[1],
        "version": row[2],
        "signature": row[3]
    }), 200


# ---------------------------
# Download firmware (GET /download?pkg_id=1)
# ---------------------------
@app.route("/download", methods=["GET"])
def download_firmware():
    pkg_id = request.args.get("pkg_id")
    if not pkg_id:
        return jsonify({"error": "pkg_id required"}), 400

    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.execute("SELECT filename FROM firmware WHERE id=?", (pkg_id,))
        row = cursor.fetchone()

    if not row:
        return jsonify({"error": "Package not found"}), 404

    filepath = os.path.join(UPLOAD_FOLDER, row[0])
    if not os.path.exists(filepath):
        return jsonify({"error": "File missing on server"}), 404

    return send_file(filepath, as_attachment=True)


# ---------------------------
# Report status (POST /report)
# ---------------------------
@app.route("/report", methods=["POST"])
def report_status():
    data = request.get_json()
    vin = data.get("vin")
    status = data.get("status")
    version = data.get("version")

    print(f"Received report from VIN {vin}: {status} (version {version})")

    return jsonify({"message": "Report received"}), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
