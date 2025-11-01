# diagnostic_tester.py
import socket
import struct
import time

HOST, PORT = "127.0.0.1", 7000

def uds_send(req_bytes):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.connect((HOST, PORT))
        s.sendall(req_bytes)
        resp = s.recv(1024)
        return resp

def diag_session_control():
    print("[Tester] Requesting Diagnostic Session Control (0x10)")
    resp = uds_send(bytes([0x10, 0x03]))
    print("[Tester] →", resp.hex())

def read_did(did):
    print(f"[Tester] Reading DID {hex(did)} (0x22)")
    req = struct.pack(">BH", 0x22, did)
    resp = uds_send(req)
    print("[Tester] →", resp.hex())
    if resp[0] == 0x62:
        print("Decoded:", resp[3:].decode(errors="ignore"))
    return resp

def routine_control():
    print("[Tester] Starting Checksum Verification Routine (0x31)")
    req = struct.pack(">BBH", 0x31, 0x01, 0x0201)
    resp = uds_send(req)
    if resp[0] == 0x71:
        crc = int.from_bytes(resp[4:], "big")
        print(f"[Tester] Firmware CRC: {hex(crc)}")
    else:
        print("[Tester] Checksum routine failed:", resp.hex())

def clear_dtcs():
    print("[Tester] Clearing DTCs (0x14)")
    resp = uds_send(bytes([0x14, 0xFF, 0xFF, 0xFF]))
    print("[Tester] →", resp.hex())

def ecu_reset():
    print("[Tester] Requesting ECU Reset (0x11)")
    resp = uds_send(bytes([0x11, 0x01]))
    print("[Tester] →", resp.hex())

if __name__ == "__main__":
    diag_session_control()
    read_did(0xF190)
    read_did(0xF195)
    read_did(0xF197)
    routine_control()
    clear_dtcs()
    ecu_reset()
