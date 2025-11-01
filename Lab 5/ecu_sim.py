# mock_ecu_realistic.py
import socket
import threading
import time
import zlib
import os
import json

# === ECU "state" ===
ECU_STATE = {
    "vin": "TESTVIN123456",
    "firmware_path": "firmware_v2.bin",
    "version_file": "firmware_version.txt",
    "dtc_file": "dtc_store.json"
}


# Initialize mock firmware + version
def initialize_files():
    if not os.path.exists(ECU_STATE["firmware_path"]):
        with open(ECU_STATE["firmware_path"], "wb") as f:
            f.write(b"This is ECU firmware v2.0.0")
    if not os.path.exists(ECU_STATE["version_file"]):
        with open(ECU_STATE["version_file"], "w") as f:
            f.write("v2.0.0")
    if not os.path.exists(ECU_STATE["dtc_file"]):
        with open(ECU_STATE["dtc_file"], "w") as f:
            json.dump(["P1001", "P2002"], f)

initialize_files()


def get_firmware_version():
    with open(ECU_STATE["version_file"]) as f:
        return f.read().strip()


def compute_crc32():
    with open(ECU_STATE["firmware_path"], "rb") as f:
        data = f.read()
    crc = zlib.crc32(data) & 0xFFFFFFFF
    return crc


def load_dtcs():
    with open(ECU_STATE["dtc_file"]) as f:
        return json.load(f)


def clear_dtcs():
    with open(ECU_STATE["dtc_file"], "w") as f:
        json.dump([], f)


def handle_diagnostic(conn, addr):
    print(f"[ECU] Diagnostic connected from {addr}")
    try:
        while True:
            req = conn.recv(1024)
            if not req:
                break

            sid = req[0]
            resp = None

            # === 0x10 Diagnostic Session Control ===
            if sid == 0x10:
                session_type = req[1]
                resp = bytes([0x50, session_type])
                print(f"[ECU] Entered session type {session_type}")

            # === 0x22 Read Data By Identifier ===
            elif sid == 0x22:
                did = (req[1] << 8) + req[2]
                if did == 0xF190:  # VIN
                    vin = ECU_STATE["vin"].encode()
                    resp = bytes([0x62, 0xF1, 0x90]) + vin
                elif did == 0xF195:  # Software Version
                    ver = get_firmware_version().encode()
                    resp = bytes([0x62, 0xF1, 0x95]) + ver
                elif did == 0xF197:  # Stored DTCs
                    dtcs = ", ".join(load_dtcs()).encode()
                    resp = bytes([0x62, 0xF1, 0x97]) + dtcs
                else:
                    resp = bytes([0x7F, sid, 0x31])  # out of range

            # === 0x31 Routine Control (Checksum Verify) ===
            elif sid == 0x31:
                subfn = req[1]
                rid = (req[2] << 8) + req[3]
                if subfn == 0x01 and rid == 0x0201:
                    crc_val = compute_crc32()
                    print(f"[ECU] Firmware CRC check: {hex(crc_val)}")
                    # Return CRC value as response data
                    resp = bytes([0x71, 0x01, 0x02, 0x01]) + crc_val.to_bytes(4, "big")
                else:
                    resp = bytes([0x7F, sid, 0x31])

            # === 0x14 Clear DTCs ===
            elif sid == 0x14:
                clear_dtcs()
                print("[ECU] DTCs cleared")
                resp = bytes([0x54])

            # === 0x11 ECU Reset ===
            elif sid == 0x11:
                reset_type = req[1]
                print("[ECU] Simulated Reset Triggered")
                time.sleep(0.5)
                initialize_files()  # simulate reboot reload
                resp = bytes([0x51, reset_type])

            else:
                resp = bytes([0x7F, sid, 0x11])  # not supported

            conn.sendall(resp)
    finally:
        conn.close()
        print("[ECU] Diagnostic connection closed.")


def start_diagnostic_server():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 7000))
    s.listen(1)
    print("[ECU] Listening on 127.0.0.1:7000 for diagnostic requests...")
    while True:
        conn, addr = s.accept()
        threading.Thread(target=handle_diagnostic, args=(conn, addr), daemon=True).start()


if __name__ == "__main__":
    print("[ECU] Starting simulated ECU with firmware integrity features...")
    start_diagnostic_server()
