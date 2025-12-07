# FOTA Lab - Certificate Provisioning & ECU Verification

A web-based interface for FOTA (Firmware Over The Air) lab operations including certificate provisioning, manifest signing, and ECU verification. Now featuring a modern **Dark Theme** for better usability.

## Features

- **Root CA Certificate Generation**: Generate Root Certificate Authority with custom settings.
- **OEM Certificate Provisioning**: Generate CSR and sign OEM certificates using Root CA.
- **Manifest Management**: Create and sign update manifests with digital signatures.
- **ECU Verification**: Verify manifest signatures on ECU simulator.
- **Modern Dark Interface**: sleek, user-friendly dark-themed interface replacing complex command-line operations.

## Prerequisites

- **Python 3.7+**: Ensure Python is installed and added to your system PATH.
- **OpenSSL**: Must be installed and available in your system PATH.
  - *Windows*: Install via [Git for Windows](https://gitforwindows.org/) or [Win32OpenSSL](https://slproweb.com/products/Win32OpenSSL.html).
  - *Linux/Mac*: Usually pre-installed.

## Libraries Installed

The project relies on the following Python libraries (defined in `requirements.txt`):

- **Flask**: The web framework used for the backend application.
- **Werkzeug**: WSGI utility library for Flask.

## Installation

1. **Clone or Download** the repository to your local machine.
2. **Open a terminal** in the project directory.
3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

## Running the Application

1. **Start the Flask server**:
   ```bash
   python app.py
   ```
2. **Access the Web Interface**:
   Open your web browser and navigate to:
   ```
   http://localhost:5000
   ```

## Logic Explanation

This application simulates a secure supply chain for Firmware Over The Air (FOTA) updates. Here is the step-by-step logic:

### 1. Root CA Generation
- **Goal**: Establish a root of trust.
- **Process**:
  - The system uses OpenSSL to generate a 2048-bit RSA private key (`rootCA.key`).
  - It then creates a self-signed X.509 certificate (`rootCA.crt`) using this key.
  - This Root CA is used to sign other certificates in the chain.

### 2. OEM Certificate Provisioning
- **Goal**: Issue a certificate to the Original Equipment Manufacturer (OEM) who will sign firmware updates.
- **Process**:
  - **CSR Generation**: The OEM generates a private key (`oem.key`) and a Certificate Signing Request (`oem.csr`).
  - **Signing**: The Root CA takes the CSR and signs it using the Root CA's private key and certificate.
  - **Result**: A signed OEM Certificate (`oem.crt`) is produced. The OEM now has a valid certificate chained to the Root CA.

### 3. Manifest Signing
- **Goal**: Ensure the integrity and authenticity of the firmware update manifest.
- **Process**:
  - A `manifest.json` file is created containing update details (version, size, hash).
  - **Hashing**: The content of the manifest is hashed using SHA-256.
  - **Signing**: The hash is encrypted using the OEM's **Private Key** (`oem.key`).
  - **Signature**: The resulting digital signature is encoded in Base64 and appended to the manifest (`manifest_signed.json`).

### 4. ECU Verification
- **Goal**: The Electronic Control Unit (ECU) verifies that the update comes from a trusted source and hasn't been tampered with.
- **Process**:
  - The ECU receives the signed manifest.
  - It extracts the signature and the manifest content.
  - **Verification**: It uses the OEM's **Public Key** (`oem_public.pem`) to decrypt the signature, revealing the original hash.
  - It independently calculates the SHA-256 hash of the manifest content.
  - **Comparison**: If the calculated hash matches the decrypted hash, the signature is valid. This proves:
    1. **Authenticity**: It was signed by the holder of the OEM Private Key.
    2. **Integrity**: The content has not been changed since signing.

## Project Structure

```
fota-lab-2/
├── app.py                 # Flask backend application
├── templates/
│   └── index.html        # Main web interface
├── static/
│   ├── css/
│   │   └── style.css     # Dark theme styles
│   └── js/
│       └── app.js        # Frontend JavaScript
├── certs/                # Certificate storage (generated keys/certs)
├── ecu_sim/
│   └── ecu_simulator.py  # ECU simulator logic
├── manifest.json         # Raw manifest file
└── manifest_signed.json  # Manifest with digital signature
```

## Troubleshooting

- **OpenSSL not found**: Ensure `openssl` is in your system PATH. Try running `openssl version` in your terminal.
- **Permission errors**: Ensure the application has write permissions to the `certs/` directory.
