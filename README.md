# FOTA Lab - Certificate Provisioning & ECU Verification

A web-based interface for FOTA (Firmware Over The Air) lab operations including certificate provisioning, manifest signing, and ECU verification.

## Features

- **Root CA Certificate Generation**: Generate Root Certificate Authority with custom settings
- **OEM Certificate Provisioning**: Generate CSR and sign OEM certificates using Root CA
- **Manifest Management**: Create and sign update manifests with digital signatures
- **ECU Verification**: Verify manifest signatures on ECU simulator
- **Modern Web Interface**: User-friendly interface replacing complex command-line operations

## Prerequisites

- Python 3.7+
- OpenSSL (must be installed and available in PATH)

## Installation

1. Install Python dependencies:
```bash
pip install -r requirements.txt
```

## Running the Application

1. Start the Flask server:
```bash
python app.py
```

2. Open your web browser and navigate to:
```
http://localhost:5000
```

## Usage

### Step 1: Generate Root CA
1. Enter a Common Name for the Root CA
2. Set validity period (in days)
3. Click "Generate Root CA"

### Step 2: OEM Certificate Provisioning
1. **Generate CSR**: Enter OEM Common Name and click "Generate CSR"
2. **Sign Certificate**: Set validity period and click "Sign with Root CA"

### Step 3: Manifest Management
1. Fill in manifest details (version, target ECU, hash, size)
2. Click "Save Manifest" to save the manifest
3. Click "Sign Manifest" to sign it with OEM private key

### Step 4: ECU Verification
1. Click "Verify on ECU" to verify the signed manifest
2. The system will verify the signature and show the result

## Project Structure

```
fota-lab-2/
├── app.py                 # Flask backend application
├── templates/
│   └── index.html        # Main web interface
├── static/
│   ├── css/
│   │   └── style.css     # Stylesheet
│   └── js/
│       └── app.js        # Frontend JavaScript
├── certs/                # Certificate storage
├── ecu_sim/
│   └── ecu_simulator.py  # ECU simulator
├── manifest.json         # Manifest file
└── manifest_signed.json  # Signed manifest
```

## API Endpoints

- `GET /` - Main web interface
- `GET /api/status` - Get status of certificates and files
- `POST /api/generate-root-ca` - Generate Root CA certificate
- `POST /api/generate-oem-csr` - Generate OEM Certificate Signing Request
- `POST /api/sign-oem-cert` - Sign OEM certificate with Root CA
- `GET /api/get-manifest` - Get current manifest
- `POST /api/save-manifest` - Save manifest
- `POST /api/sign-manifest` - Sign manifest with OEM key
- `POST /api/verify-ecu` - Verify manifest signature
- `GET /api/certificate/<type>` - Get certificate content

## Notes

- Ensure OpenSSL is installed and accessible from command line
- Certificates are stored in the `certs/` directory
- The application uses SHA-256 for signing operations
- All operations are performed locally - no external services required


