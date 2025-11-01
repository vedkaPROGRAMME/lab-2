from flask import Flask, jsonify

app = Flask(__name__)

@app.route("/manifest")
def get_manifest():
    manifest = {
        "version": "2.0.0",
        "hash": "abc123fakehash",
        "url": "http://localhost:5000/download",
        "signature": "mocked_signature"
    }
    return jsonify(manifest)

@app.route("/download")
def download():
    return "FAKE_FIRMWARE_BINARY_DATA", 200, {"Content-Type": "application/octet-stream"}

if __name__ == "__main__":
    print("[Backend] Running on http://127.0.0.1:5000")
    app.run(host="127.0.0.1", port=5000, debug=False)
