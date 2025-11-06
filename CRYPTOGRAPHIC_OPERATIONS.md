# Cryptographic Operations in FOTA Lab

This document shows the **actual cryptographic code** that performs RSA-SHA256 signing and verification.

## 1. CRYPTOGRAPHIC SIGNING (Creating the Signature)

**Location:** `app.py` lines 266-269

```python
# ACTUAL CRYPTOGRAPHIC OPERATION - Line 266-269
result = subprocess.run([
    'openssl', 'dgst', '-sha256', '-sign', oem_key,  # ← Uses OEM PRIVATE KEY
    '-out', sig_file, manifest_file                   # ← Signs manifest.json
], capture_output=True, text=True, check=True)
```

**What this does:**
- **Line 267**: Calls OpenSSL to perform RSA-SHA256 signing
- **`-sha256`**: Uses SHA-256 hash algorithm
- **`-sign`**: Performs RSA signing operation
- **`oem_key`**: Uses the OEM private key to sign
- **`manifest_file`**: Signs the content of `manifest.json`

**This is REAL cryptography:**
- Computes SHA-256 hash of `manifest.json`
- Encrypts the hash using RSA private key
- Creates the digital signature

---

## 2. CRYPTOGRAPHIC VERIFICATION (Verifying the Signature)

**Location:** `app.py` lines 454-459

```python
# ACTUAL CRYPTOGRAPHIC OPERATION - Line 454-459
result = subprocess.run([
    'openssl', 'dgst', '-sha256',                    # ← SHA-256 hash
    '-verify', oem_public,                           # ← Uses OEM PUBLIC KEY
    '-signature', sig_path,                          # ← The signature to verify
    'manifest.json'                                  # ← The file that was signed
], capture_output=True, text=True)
```

**What this does:**
- **Line 455**: Calls OpenSSL to perform RSA-SHA256 verification
- **`-sha256`**: Uses SHA-256 hash algorithm
- **`-verify`**: Performs RSA signature verification
- **`oem_public`**: Uses the OEM public key to verify
- **`-signature sig_path`**: The signature file to verify
- **`manifest.json`**: The original file that was signed

**This is REAL cryptography:**
- Computes SHA-256 hash of `manifest.json`
- Decrypts the signature using RSA public key
- Compares the hashes
- Returns 0 if match (valid), non-zero if no match (invalid)

---

## 3. Verification Result Check

**Location:** `app.py` lines 462-475

```python
# OpenSSL returns 0 on success, non-zero on failure
if result.returncode == 0:
    # ✅ Cryptographic verification PASSED
    return jsonify({
        'success': True,
        'verified': True,
        ...
    })
else:
    # ❌ Cryptographic verification FAILED
    return jsonify({
        'success': True,
        'verified': False,
        ...
    })
```

**What this does:**
- Checks the OpenSSL exit code
- **`returncode == 0`**: Signature is cryptographically valid
- **`returncode != 0`**: Signature is cryptographically invalid

---

## Key Points

1. **OpenSSL is actually called** - These are real system calls to OpenSSL
2. **RSA-SHA256 is used** - Not fake checks, actual cryptographic algorithms
3. **Private key signs** - Line 267 uses private key for signing
4. **Public key verifies** - Line 456 uses public key for verification
5. **Exit code checked** - Line 462 checks OpenSSL's cryptographic result

These are **actual cryptographic operations**, not just displaying messages!


