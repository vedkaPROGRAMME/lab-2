from flask import Flask, render_template, request, jsonify, send_file
import json
import base64
import subprocess
import os
import tempfile
from datetime import datetime, timedelta

app = Flask(__name__)

# Ensure certs directory exists
CERTS_DIR = os.path.join(os.path.dirname(__file__), 'certs')
os.makedirs(CERTS_DIR, exist_ok=True)

# ECU state file for storing current version
ECU_STATE_FILE = os.path.join(os.path.dirname(__file__), 'ecu_state.json')

def get_ecu_state():
    """Read ECU state from file, provide defaults if missing."""
    default_state = {'currentVersion': '1.0.0', 'lastUpdatedAt': None}
    try:
        if not os.path.exists(ECU_STATE_FILE):
            return default_state
        with open(ECU_STATE_FILE, 'r') as f:
            data = json.load(f)
            if not isinstance(data, dict):
                return default_state
            # Ensure required keys exist
            data.setdefault('currentVersion', '1.0.0')
            data.setdefault('lastUpdatedAt', None)
            return data
    except Exception:
        return default_state

def set_ecu_version(new_version: str):
    """Persist ECU version to state file with timestamp."""
    state = get_ecu_state()
    state['currentVersion'] = str(new_version)
    state['lastUpdatedAt'] = datetime.utcnow().isoformat() + 'Z'
    try:
        with open(ECU_STATE_FILE, 'w') as f:
            json.dump(state, f, indent=2)
    except Exception:
        pass

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/status')
def get_status():
    """Get status of certificates and files"""
    status = {
        'rootCA': {
            'exists': os.path.exists(os.path.join(CERTS_DIR, 'rootCA.key')) and 
                     os.path.exists(os.path.join(CERTS_DIR, 'rootCA.crt')),
            'key': os.path.exists(os.path.join(CERTS_DIR, 'rootCA.key')),
            'cert': os.path.exists(os.path.join(CERTS_DIR, 'rootCA.crt')),
        },
        'oem': {
            'exists': os.path.exists(os.path.join(CERTS_DIR, 'oem.key')) and 
                     os.path.exists(os.path.join(CERTS_DIR, 'oem.crt')),
            'key': os.path.exists(os.path.join(CERTS_DIR, 'oem.key')),
            'cert': os.path.exists(os.path.join(CERTS_DIR, 'oem.crt')),
            'public': os.path.exists(os.path.join(CERTS_DIR, 'oem_public.pem')),
            'csr': os.path.exists(os.path.join(CERTS_DIR, 'oem.csr')),
        },
        'manifest': {
            'exists': os.path.exists('manifest.json'),
            'signed': os.path.exists('manifest_signed.json'),
        },
        'ecu': get_ecu_state()
    }
    return jsonify(status)

@app.route('/api/generate-root-ca', methods=['POST'])
def generate_root_ca():
    """Generate Root CA certificate - creates new certificate each time"""
    try:
        data = request.json
        common_name = data.get('commonName', 'Root CA')
        validity_days = int(data.get('validityDays', 365))
        
        # Generate unique filename with timestamp
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        unique_id = f"rootCA_{timestamp}"
        
        root_ca_key = os.path.join(CERTS_DIR, f'{unique_id}.key')
        root_ca_crt = os.path.join(CERTS_DIR, f'{unique_id}.crt')
        
        # Generate private key
        result = subprocess.run([
            'openssl', 'genrsa', '-out', root_ca_key, '2048'
        ], capture_output=True, text=True, check=True)
        
        # Generate self-signed certificate
        subprocess.run([
            'openssl', 'req', '-new', '-x509', '-days', str(validity_days),
            '-key', root_ca_key, '-out', root_ca_crt,
            '-subj', f'/CN={common_name}/O=Root CA Organization/C=US'
        ], capture_output=True, text=True, check=True)
        
        # Also create symlink to latest (for backward compatibility)
        latest_key = os.path.join(CERTS_DIR, 'rootCA.key')
        latest_crt = os.path.join(CERTS_DIR, 'rootCA.crt')
        
        # Copy to latest (overwrite)
        import shutil
        if os.path.exists(root_ca_key):
            shutil.copy2(root_ca_key, latest_key)
        if os.path.exists(root_ca_crt):
            shutil.copy2(root_ca_crt, latest_crt)
        
        # Get certificate details
        cert_info = get_certificate_info(root_ca_crt)
        
        return jsonify({
            'success': True,
            'message': f'Root CA certificate generated successfully (unique ID: {unique_id})',
            'certificate': cert_info,
            'unique_id': unique_id,
            'key_file': f'{unique_id}.key',
            'cert_file': f'{unique_id}.crt',
            'key_path': root_ca_key,
            'cert_path': root_ca_crt,
            'timestamp': timestamp
        })
    except subprocess.CalledProcessError as e:
        return jsonify({
            'success': False,
            'error': f'OpenSSL error: {e.stderr}'
        }), 500
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/generate-oem-csr', methods=['POST'])
def generate_oem_csr():
    """Generate OEM Certificate Signing Request - creates new CSR each time"""
    try:
        data = request.json
        common_name = data.get('commonName', 'OEM Update Signer')
        
        # Generate unique filename with timestamp
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        unique_id = f"oem_{timestamp}"
        
        oem_key = os.path.join(CERTS_DIR, f'{unique_id}.key')
        oem_csr = os.path.join(CERTS_DIR, f'{unique_id}.csr')
        
        # Generate private key
        subprocess.run([
            'openssl', 'genrsa', '-out', oem_key, '2048'
        ], capture_output=True, text=True, check=True)
        
        # Generate CSR
        subprocess.run([
            'openssl', 'req', '-new', '-key', oem_key, '-out', oem_csr,
            '-subj', f'/CN={common_name}/O=OEM Organization/C=US'
        ], capture_output=True, text=True, check=True)
        
        # Also create symlink to latest (for backward compatibility)
        latest_key = os.path.join(CERTS_DIR, 'oem.key')
        latest_csr = os.path.join(CERTS_DIR, 'oem.csr')
        
        # Copy to latest (overwrite)
        import shutil
        if os.path.exists(oem_key):
            shutil.copy2(oem_key, latest_key)
        if os.path.exists(oem_csr):
            shutil.copy2(oem_csr, latest_csr)
        
        # Read CSR
        with open(oem_csr, 'r') as f:
            csr_content = f.read()
        
        return jsonify({
            'success': True,
            'message': f'OEM CSR generated successfully (unique ID: {unique_id})',
            'csr': csr_content,
            'unique_id': unique_id,
            'key_file': f'{unique_id}.key',
            'csr_file': f'{unique_id}.csr',
            'key_path': oem_key,
            'csr_path': oem_csr,
            'timestamp': timestamp
        })
    except subprocess.CalledProcessError as e:
        return jsonify({
            'success': False,
            'error': f'OpenSSL error: {e.stderr}'
        }), 500
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/sign-oem-cert', methods=['POST'])
def sign_oem_cert():
    """Sign OEM certificate using Root CA - creates new signed certificate each time"""
    try:
        data = request.json
        validity_days = int(data.get('validityDays', 365))
        csr_file = data.get('csrFile', 'oem.csr')  # Use latest or specified
        
        # Find the latest CSR if using default
        if csr_file == 'oem.csr':
            oem_csr = os.path.join(CERTS_DIR, 'oem.csr')
        else:
            oem_csr = os.path.join(CERTS_DIR, csr_file)
        
        # Find corresponding key file
        if csr_file.startswith('oem_') and csr_file.endswith('.csr'):
            key_file = csr_file.replace('.csr', '.key')
            oem_key = os.path.join(CERTS_DIR, key_file)
        else:
            oem_key = os.path.join(CERTS_DIR, 'oem.key')
        
        # Use latest Root CA (or find most recent)
        root_ca_key = os.path.join(CERTS_DIR, 'rootCA.key')
        root_ca_crt = os.path.join(CERTS_DIR, 'rootCA.crt')
        
        if not os.path.exists(root_ca_key) or not os.path.exists(root_ca_crt):
            return jsonify({
                'success': False,
                'error': 'Root CA not found. Please generate Root CA first.'
            }), 400
        
        if not os.path.exists(oem_csr):
            return jsonify({
                'success': False,
                'error': f'OEM CSR not found: {csr_file}. Please generate OEM CSR first.'
            }), 400
        
        # Generate unique filename for signed certificate
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        unique_id = f"oem_{timestamp}"
        
        oem_crt = os.path.join(CERTS_DIR, f'{unique_id}.crt')
        
        # Sign the certificate
        subprocess.run([
            'openssl', 'x509', '-req', '-in', oem_csr, '-CA', root_ca_crt,
            '-CAkey', root_ca_key, '-CAcreateserial', '-out', oem_crt,
            '-days', str(validity_days), '-sha256'
        ], capture_output=True, text=True, check=True)
        
        # Extract public key with unique name
        oem_public = os.path.join(CERTS_DIR, f'{unique_id}_public.pem')
        subprocess.run([
            'openssl', 'x509', '-in', oem_crt, '-pubkey', '-noout', '-out', oem_public
        ], capture_output=True, text=True, check=True)
        
        # Also create symlink to latest (for backward compatibility)
        latest_crt = os.path.join(CERTS_DIR, 'oem.crt')
        latest_public = os.path.join(CERTS_DIR, 'oem_public.pem')
        
        # Copy to latest (overwrite)
        import shutil
        if os.path.exists(oem_crt):
            shutil.copy2(oem_crt, latest_crt)
        if os.path.exists(oem_public):
            shutil.copy2(oem_public, latest_public)
        
        cert_info = get_certificate_info(oem_crt)
        
        return jsonify({
            'success': True,
            'message': f'OEM certificate signed successfully (unique ID: {unique_id})',
            'certificate': cert_info,
            'unique_id': unique_id,
            'cert_file': f'{unique_id}.crt',
            'public_key_file': f'{unique_id}_public.pem',
            'cert_path': oem_crt,
            'public_key_path': oem_public,
            'timestamp': timestamp
        })
    except subprocess.CalledProcessError as e:
        return jsonify({
            'success': False,
            'error': f'OpenSSL error: {e.stderr}'
        }), 500
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/get-manifest', methods=['GET'])
def get_manifest():
    """Get current manifest"""
    try:
        if os.path.exists('manifest.json'):
            with open('manifest.json', 'r') as f:
                manifest = json.load(f)
        else:
            # Create default manifest
            manifest = {
                'version': '1.0.0',
                'target': 'ECU_GENERIC',
                'hash': 'abc123fakehash',
                'size': 1048576
            }
            with open('manifest.json', 'w') as f:
                json.dump(manifest, f, indent=2)
        
        signed_exists = os.path.exists('manifest_signed.json')
        signed_manifest = None
        if signed_exists:
            with open('manifest_signed.json', 'r') as f:
                signed_manifest = json.load(f)
        
        return jsonify({
            'success': True,
            'manifest': manifest,
            'signed': signed_manifest
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/save-manifest', methods=['POST'])
def save_manifest():
    """Save manifest"""
    try:
        data = request.json
        manifest = data.get('manifest')
        
        with open('manifest.json', 'w') as f:
            json.dump(manifest, f, indent=2)
        
        return jsonify({
            'success': True,
            'message': 'Manifest saved successfully'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/sign-manifest', methods=['POST'])
def sign_manifest():
    """Sign manifest using OEM private key with RSA-SHA256 cryptographic signing"""
    try:
        oem_key = os.path.join(CERTS_DIR, 'oem.key')
        manifest_file = 'manifest.json'
        
        if not os.path.exists(oem_key):
            return jsonify({
                'success': False,
                'error': 'OEM private key not found. Please complete OEM certificate provisioning first.'
            }), 400
        
        if not os.path.exists(manifest_file):
            return jsonify({
                'success': False,
                'error': 'Manifest file not found.'
            }), 400
        
        # CRYPTOGRAPHIC SIGNING using OpenSSL
        # Algorithm: RSA-SHA256
        # Process:
        # 1. Compute SHA-256 hash of manifest.json
        # 2. Encrypt the hash using OEM private key (RSA signing)
        # 3. The encrypted hash is the digital signature
        # 4. Encode signature to base64 for storage
        
        sig_file = os.path.join(CERTS_DIR, 'manifest.sig')
        result = subprocess.run([
            'openssl', 'dgst', '-sha256', '-sign', oem_key,
            '-out', sig_file, manifest_file
        ], capture_output=True, text=True, check=True)
        
        # Read signature bytes
        with open(sig_file, 'rb') as f:
            sig_bytes = f.read()
        
        if len(sig_bytes) == 0:
            return jsonify({
                'success': False,
                'error': 'Signature generation failed - empty signature'
            }), 500
        
        # Encode signature to base64 for JSON storage
        sig_b64 = base64.b64encode(sig_bytes).decode('utf-8')
        
        # Read manifest and add signature
        with open(manifest_file, 'r') as f:
            manifest = json.load(f)
        
        manifest['signature'] = sig_b64
        
        # Save signed manifest
        with open('manifest_signed.json', 'w') as f:
            json.dump(manifest, f, indent=2)
        
        return jsonify({
            'success': True,
            'message': 'Manifest signed successfully using RSA-SHA256',
            'signature': sig_b64,
            'algorithm': 'RSA-SHA256',
            'signing_method': 'Private key cryptography (OpenSSL)',
            'signature_length': len(sig_bytes)
        })
    except subprocess.CalledProcessError as e:
        return jsonify({
            'success': False,
            'error': f'OpenSSL cryptographic signing error: {e.stderr}'
        }), 500
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/get-signed-manifest', methods=['GET'])
def get_signed_manifest():
    """Get signed manifest with signature"""
    try:
        if not os.path.exists('manifest_signed.json'):
            return jsonify({
                'success': False,
                'error': 'Signed manifest not found. Please sign the manifest first.'
            }), 404
        
        with open('manifest_signed.json', 'r') as f:
            signed_manifest = json.load(f)
        
        # Get signature separately
        signature = signed_manifest.get('signature', '')
        
        # Get manifest without signature
        manifest_without_sig = {k: v for k, v in signed_manifest.items() if k != 'signature'}
        
        return jsonify({
            'success': True,
            'manifest': signed_manifest,
            'manifestWithoutSignature': manifest_without_sig,
            'signature': signature,
            'signatureLength': len(signature)
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/update-signature', methods=['POST'])
def update_signature():
    """Update signature in signed manifest (for testing tampering)"""
    try:
        data = request.json
        new_signature = data.get('signature', '')
        
        if not os.path.exists('manifest_signed.json'):
            return jsonify({
                'success': False,
                'error': 'Signed manifest not found. Please sign the manifest first.'
            }), 400
        
        # Load current signed manifest
        with open('manifest_signed.json', 'r') as f:
            manifest = json.load(f)
        
        # Update signature
        manifest['signature'] = new_signature
        
        # Save updated manifest
        with open('manifest_signed.json', 'w') as f:
            json.dump(manifest, f, indent=2)
        
        return jsonify({
            'success': True,
            'message': 'Signature updated in manifest (for testing tampering)',
            'signature': new_signature
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/verify-ecu', methods=['POST'])
def verify_ecu():
    """Verify manifest signature using cryptographic verification (RSA-SHA256)"""
    try:
        manifest_file = 'manifest_signed.json'
        oem_public = os.path.join(CERTS_DIR, 'oem_public.pem')
        
        if not os.path.exists(manifest_file):
            return jsonify({
                'success': False,
                'error': 'Signed manifest not found. Please sign the manifest first.'
            }), 400
        
        if not os.path.exists(oem_public):
            return jsonify({
                'success': False,
                'error': 'OEM public key not found. Please complete OEM certificate provisioning first.'
            }), 400
        
        if not os.path.exists('manifest.json'):
            return jsonify({
                'success': False,
                'error': 'Original manifest.json not found. Cannot verify signature.'
            }), 400
        
        # Load signed manifest
        with open(manifest_file, 'r') as f:
            signed_manifest = json.load(f)
        
        # Extract signature from signed manifest
        sig_b64 = signed_manifest.get('signature', None)
        if not sig_b64:
            return jsonify({
                'success': False,
                'error': 'No signature found in manifest'
            }), 400
        
        # Decode signature from base64
        try:
            sig_bytes = base64.b64decode(sig_b64)
            if len(sig_bytes) == 0:
                raise ValueError("Decoded signature is empty")
        except Exception as e:
            return jsonify({
                'success': True,
                'verified': False,
                'message': '❌ Invalid signature format (not valid base64)',
                'error': str(e),
                'cryptographic_details': 'Signature format is invalid - cannot proceed with cryptographic verification'
            })
        
        # Create temporary signature file for OpenSSL
        with tempfile.NamedTemporaryFile(mode='wb', delete=False, suffix='.sig') as sig_file:
            sig_file.write(sig_bytes)
            sig_path = sig_file.name
        
        verification_details = []
        
        try:
            # CRYPTOGRAPHIC VERIFICATION using OpenSSL
            # This uses RSA public key cryptography with SHA-256 hash
            # Algorithm: RSA-SHA256 signature verification
            # Process:
            # 1. Hash the manifest.json file with SHA-256
            # 2. Decrypt the signature using the OEM public key
            # 3. Compare the decrypted hash with the computed hash
            # 4. If they match, signature is valid
            
            verification_details.append('Using RSA-SHA256 cryptographic verification')
            verification_details.append(f'Public key: {oem_public}')
            verification_details.append(f'Manifest file: manifest.json')
            verification_details.append(f'Signature length: {len(sig_bytes)} bytes')
            
            # Perform cryptographic verification
            result = subprocess.run([
                'openssl', 'dgst', '-sha256',
                '-verify', oem_public,
                '-signature', sig_path,
                'manifest.json'
            ], capture_output=True, text=True)
            
            # OpenSSL returns 0 on success, non-zero on failure
            if result.returncode == 0:
                verification_details.append('✅ Cryptographic verification: PASSED')
                verification_details.append('The signature was created with the matching private key')
                verification_details.append('The manifest content has not been tampered with')

                # On successful verification, update ECU version from manifest.json
                try:
                    with open('manifest.json', 'r') as mf:
                        unsigned_manifest = json.load(mf)
                    new_version = unsigned_manifest.get('version')
                    if new_version:
                        set_ecu_version(str(new_version))
                except Exception:
                    new_version = None

                return jsonify({
                    'success': True,
                    'verified': True,
                    'message': '✅ Manifest signature verified successfully using RSA-SHA256',
                    'details': 'ECU accepts the manifest — ready to proceed with update.',
                    'cryptographic_details': verification_details,
                    'algorithm': 'RSA-SHA256',
                    'verification_method': 'Public key cryptography (OpenSSL)',
                    'ecu': get_ecu_state(),
                    'appliedVersion': new_version
                })
            else:
                # Verification failed - signature doesn't match
                verification_details.append('❌ Cryptographic verification: FAILED')
                verification_details.append('The signature does not match the manifest content')
                verification_details.append('Possible reasons:')
                verification_details.append('  • Signature was tampered with')
                verification_details.append('  • Manifest content was modified after signing')
                verification_details.append('  • Wrong public key used for verification')
                verification_details.append('  • Signature created with different private key')
                
                error_output = result.stderr or result.stdout or 'Signature verification failed'
                
                return jsonify({
                    'success': True,
                    'verified': False,
                    'message': '❌ Manifest signature verification FAILED',
                    'error': error_output,
                    'cryptographic_details': verification_details,
                    'algorithm': 'RSA-SHA256',
                    'verification_method': 'Public key cryptography (OpenSSL)',
                    'ecu': get_ecu_state()
                })
        finally:
            # Clean up temporary signature file
            if os.path.exists(sig_path):
                os.remove(sig_path)
            
    except subprocess.CalledProcessError as e:
        return jsonify({
            'success': False,
            'error': f'OpenSSL cryptographic verification error: {e.stderr}',
            'cryptographic_details': 'Error during RSA signature verification process'
        }), 500
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e),
            'cryptographic_details': 'Error during verification process'
        }), 500

@app.route('/api/ecu/version', methods=['GET'])
def api_ecu_version():
    """Return current ECU version state."""
    try:
        return jsonify({
            'success': True,
            'ecu': get_ecu_state()
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/get-certificate-location', methods=['GET'])
def get_certificate_location():
    """Get the exact local file paths where certificates are stored"""
    try:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        certs_dir = os.path.abspath(os.path.join(base_dir, 'certs'))
        
        # Get all certificate files
        cert_files = {
            'directory': {
                'relative_path': 'certs/',
                'absolute_path': certs_dir,
                'description': 'All certificates are stored in this directory'
            },
            'root_ca': {
                'private_key': {
                    'filename': 'rootCA.key',
                    'relative_path': 'certs/rootCA.key',
                    'absolute_path': os.path.join(certs_dir, 'rootCA.key'),
                    'exists': os.path.exists(os.path.join(certs_dir, 'rootCA.key')),
                    'size': os.path.getsize(os.path.join(certs_dir, 'rootCA.key')) if os.path.exists(os.path.join(certs_dir, 'rootCA.key')) else 0
                },
                'certificate': {
                    'filename': 'rootCA.crt',
                    'relative_path': 'certs/rootCA.crt',
                    'absolute_path': os.path.join(certs_dir, 'rootCA.crt'),
                    'exists': os.path.exists(os.path.join(certs_dir, 'rootCA.crt')),
                    'size': os.path.getsize(os.path.join(certs_dir, 'rootCA.crt')) if os.path.exists(os.path.join(certs_dir, 'rootCA.crt')) else 0
                }
            },
            'oem': {
                'private_key': {
                    'filename': 'oem.key',
                    'relative_path': 'certs/oem.key',
                    'absolute_path': os.path.join(certs_dir, 'oem.key'),
                    'exists': os.path.exists(os.path.join(certs_dir, 'oem.key')),
                    'size': os.path.getsize(os.path.join(certs_dir, 'oem.key')) if os.path.exists(os.path.join(certs_dir, 'oem.key')) else 0
                },
                'certificate': {
                    'filename': 'oem.crt',
                    'relative_path': 'certs/oem.crt',
                    'absolute_path': os.path.join(certs_dir, 'oem.crt'),
                    'exists': os.path.exists(os.path.join(certs_dir, 'oem.crt')),
                    'size': os.path.getsize(os.path.join(certs_dir, 'oem.crt')) if os.path.exists(os.path.join(certs_dir, 'oem.crt')) else 0
                },
                'public_key': {
                    'filename': 'oem_public.pem',
                    'relative_path': 'certs/oem_public.pem',
                    'absolute_path': os.path.join(certs_dir, 'oem_public.pem'),
                    'exists': os.path.exists(os.path.join(certs_dir, 'oem_public.pem')),
                    'size': os.path.getsize(os.path.join(certs_dir, 'oem_public.pem')) if os.path.exists(os.path.join(certs_dir, 'oem_public.pem')) else 0
                },
                'csr': {
                    'filename': 'oem.csr',
                    'relative_path': 'certs/oem.csr',
                    'absolute_path': os.path.join(certs_dir, 'oem.csr'),
                    'exists': os.path.exists(os.path.join(certs_dir, 'oem.csr')),
                    'size': os.path.getsize(os.path.join(certs_dir, 'oem.csr')) if os.path.exists(os.path.join(certs_dir, 'oem.csr')) else 0
                }
            },
            'other': {
                'manifest_sig': {
                    'filename': 'manifest.sig',
                    'relative_path': 'certs/manifest.sig',
                    'absolute_path': os.path.join(certs_dir, 'manifest.sig'),
                    'exists': os.path.exists(os.path.join(certs_dir, 'manifest.sig')),
                    'size': os.path.getsize(os.path.join(certs_dir, 'manifest.sig')) if os.path.exists(os.path.join(certs_dir, 'manifest.sig')) else 0
                },
                'serial': {
                    'filename': 'rootCA.srl',
                    'relative_path': 'certs/rootCA.srl',
                    'absolute_path': os.path.join(certs_dir, 'rootCA.srl'),
                    'exists': os.path.exists(os.path.join(certs_dir, 'rootCA.srl')),
                    'size': os.path.getsize(os.path.join(certs_dir, 'rootCA.srl')) if os.path.exists(os.path.join(certs_dir, 'rootCA.srl')) else 0
                }
            }
        }
        
        return jsonify({
            'success': True,
            'certificates': cert_files,
            'message': 'Certificate files are stored locally in the certs/ directory'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/list-certificates', methods=['GET'])
def list_certificates():
    """List all certificate files with their locations"""
    try:
        import os
        from pathlib import Path
        
        base_dir = os.path.dirname(os.path.abspath(__file__))
        certs_dir = os.path.join(base_dir, 'certs')
        
        certificates = {
            'root_ca': {
                'name': 'Root CA Certificate',
                'private_key': {
                    'file': 'rootCA.key',
                    'path': os.path.join(certs_dir, 'rootCA.key'),
                    'absolute_path': os.path.abspath(os.path.join(certs_dir, 'rootCA.key')),
                    'exists': os.path.exists(os.path.join(certs_dir, 'rootCA.key')),
                    'description': 'Root CA private key (kept secret)'
                },
                'certificate': {
                    'file': 'rootCA.crt',
                    'path': os.path.join(certs_dir, 'rootCA.crt'),
                    'absolute_path': os.path.abspath(os.path.join(certs_dir, 'rootCA.crt')),
                    'exists': os.path.exists(os.path.join(certs_dir, 'rootCA.crt')),
                    'description': 'Root CA certificate (public)'
                }
            },
            'oem': {
                'name': 'OEM Certificate',
                'private_key': {
                    'file': 'oem.key',
                    'path': os.path.join(certs_dir, 'oem.key'),
                    'exists': os.path.exists(os.path.join(certs_dir, 'oem.key')),
                    'description': 'OEM private key (kept secret)'
                },
                'certificate': {
                    'file': 'oem.crt',
                    'path': os.path.join(certs_dir, 'oem.crt'),
                    'exists': os.path.exists(os.path.join(certs_dir, 'oem.crt')),
                    'description': 'OEM certificate (signed by Root CA)'
                },
                'public_key': {
                    'file': 'oem_public.pem',
                    'path': os.path.join(certs_dir, 'oem_public.pem'),
                    'exists': os.path.exists(os.path.join(certs_dir, 'oem_public.pem')),
                    'description': 'OEM public key (for verification)'
                },
                'csr': {
                    'file': 'oem.csr',
                    'path': os.path.join(certs_dir, 'oem.csr'),
                    'exists': os.path.exists(os.path.join(certs_dir, 'oem.csr')),
                    'description': 'OEM Certificate Signing Request'
                }
            },
            'other': {
                'name': 'Other Files',
                'signature': {
                    'file': 'manifest.sig',
                    'path': os.path.join(certs_dir, 'manifest.sig'),
                    'exists': os.path.exists(os.path.join(certs_dir, 'manifest.sig')),
                    'description': 'Manifest signature file (binary)'
                },
                'serial': {
                    'file': 'rootCA.srl',
                    'path': os.path.join(certs_dir, 'rootCA.srl'),
                    'exists': os.path.exists(os.path.join(certs_dir, 'rootCA.srl')),
                    'description': 'Root CA serial number file'
                }
            },
            'location': {
                'certificates_directory': certs_dir,
                'certificates_directory_absolute': os.path.abspath(certs_dir),
                'base_directory': base_dir
            }
        }
        
        return jsonify({
            'success': True,
            'certificates': certificates
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/certificate/<cert_type>')
def get_certificate(cert_type):
    """Get certificate content - generated in real-time"""
    try:
        if cert_type == 'root':
            cert_path = os.path.join(CERTS_DIR, 'rootCA.crt')
            key_path = os.path.join(CERTS_DIR, 'rootCA.key')
            
            if not os.path.exists(cert_path):
                return jsonify({'error': 'Root CA certificate not found. Please generate it first.'}), 404
            
            # Generate certificate content in real-time using OpenSSL
            # This shows the actual certificate structure
            result = subprocess.run([
                'openssl', 'x509', '-in', cert_path, '-text', '-noout'
            ], capture_output=True, text=True, check=True)
            
            # Also get PEM format
            pem_result = subprocess.run([
                'openssl', 'x509', '-in', cert_path, '-out', '-'
            ], capture_output=True, text=True, check=True)
            
            cert_info = get_certificate_info(cert_path)
            
            return jsonify({
                'success': True,
                'content': pem_result.stdout,  # PEM format
                'details': result.stdout,  # Full certificate details
                'info': cert_info,
                'path': cert_path,
                'generated_in_real_time': True,
                'generation_method': 'OpenSSL x509 command'
            })
            
        elif cert_type == 'oem':
            cert_path = os.path.join(CERTS_DIR, 'oem.crt')
            
            if not os.path.exists(cert_path):
                return jsonify({'error': 'OEM certificate not found. Please generate it first.'}), 404
            
            # Generate certificate content in real-time using OpenSSL
            result = subprocess.run([
                'openssl', 'x509', '-in', cert_path, '-text', '-noout'
            ], capture_output=True, text=True, check=True)
            
            # Also get PEM format
            pem_result = subprocess.run([
                'openssl', 'x509', '-in', cert_path, '-out', '-'
            ], capture_output=True, text=True, check=True)
            
            cert_info = get_certificate_info(cert_path)
            
            return jsonify({
                'success': True,
                'content': pem_result.stdout,  # PEM format
                'details': result.stdout,  # Full certificate details
                'info': cert_info,
                'path': cert_path,
                'generated_in_real_time': True,
                'generation_method': 'OpenSSL x509 command'
            })
        else:
            return jsonify({'error': 'Invalid certificate type'}), 400
            
    except subprocess.CalledProcessError as e:
        return jsonify({
            'error': f'OpenSSL error: {e.stderr}',
            'generated_in_real_time': False
        }), 500
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/certificate-file/<file_type>')
def get_certificate_file(file_type):
    """Get certificate file content - generated in real-time using OpenSSL"""
    try:
        file_mapping = {
            'root_key': ('rootCA.key', 'rsa', True),
            'root_cert': ('rootCA.crt', 'x509', False),
            'oem_key': ('oem.key', 'rsa', True),
            'oem_cert': ('oem.crt', 'x509', False),
            'oem_public': ('oem_public.pem', 'rsa', False),
            'oem_csr': ('oem.csr', 'req', False),
            'manifest_sig': ('manifest.sig', None, True)
        }
        
        if file_type not in file_mapping:
            return jsonify({'error': 'Invalid file type'}), 400
        
        filename, openssl_type, is_key = file_mapping[file_type]
        file_path = os.path.join(CERTS_DIR, filename)
        
        if not os.path.exists(file_path):
            return jsonify({
                'success': False,
                'error': f'File not found: {filename}',
                'path': file_path
            }), 404
        
        content = None
        is_binary = False
        generation_method = None
        
        # Generate content in real-time using OpenSSL
        if openssl_type == 'x509':
            # Certificate - generate PEM format
            result = subprocess.run([
                'openssl', 'x509', '-in', file_path, '-out', '-'
            ], capture_output=True, text=True, check=True)
            content = result.stdout
            generation_method = 'OpenSSL x509 (real-time generation)'
            
        elif openssl_type == 'rsa':
            if is_key:
                # Private key - generate PEM format
                result = subprocess.run([
                    'openssl', 'rsa', '-in', file_path, '-out', '-'
                ], capture_output=True, text=True, check=True)
                content = result.stdout
                generation_method = 'OpenSSL rsa (real-time generation)'
            else:
                # Public key - extract from private key
                oem_key_path = os.path.join(CERTS_DIR, 'oem.key')
                if os.path.exists(oem_key_path):
                    result = subprocess.run([
                        'openssl', 'rsa', '-in', oem_key_path, '-pubout'
                    ], capture_output=True, text=True, check=True)
                    content = result.stdout
                    generation_method = 'OpenSSL rsa -pubout (real-time generation from private key)'
                else:
                    # Fallback to reading public key file
                    with open(file_path, 'r') as f:
                        content = f.read()
                    generation_method = 'File read (private key not found)'
                
        elif openssl_type == 'req':
            # CSR - generate PEM format
            result = subprocess.run([
                'openssl', 'req', '-in', file_path, '-out', '-', '-text'
            ], capture_output=True, text=True, check=True)
            content = result.stdout
            generation_method = 'OpenSSL req (real-time generation)'
            
        else:
            # Binary file (manifest.sig) - read as binary and encode
            with open(file_path, 'rb') as f:
                content = base64.b64encode(f.read()).decode('utf-8')
            is_binary = True
            generation_method = 'Base64 encoded (binary file)'
        
        return jsonify({
            'success': True,
            'content': content,
            'path': file_path,
            'filename': filename,
            'is_binary': is_binary,
            'size': os.path.getsize(file_path),
            'generated_in_real_time': True,
            'generation_method': generation_method or 'File read'
        })
        
    except subprocess.CalledProcessError as e:
        # Fallback to file read if OpenSSL fails
        try:
            with open(file_path, 'r') as f:
                content = f.read()
            is_binary = False
        except UnicodeDecodeError:
            with open(file_path, 'rb') as f:
                content = base64.b64encode(f.read()).decode('utf-8')
            is_binary = True
        
        return jsonify({
            'success': True,
            'content': content,
            'path': file_path,
            'filename': filename,
            'is_binary': is_binary,
            'size': os.path.getsize(file_path),
            'generated_in_real_time': False,
            'generation_method': 'File read (OpenSSL failed)',
            'openssl_error': e.stderr
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def get_certificate_info(cert_path):
    """Get certificate information using OpenSSL"""
    try:
        result = subprocess.run([
            'openssl', 'x509', '-in', cert_path, '-text', '-noout'
        ], capture_output=True, text=True, check=True)
        
        # Extract key information
        info = {}
        lines = result.stdout.split('\n')
        for i, line in enumerate(lines):
            if 'Subject:' in line:
                info['subject'] = line.split('Subject:')[1].strip()
            elif 'Issuer:' in line:
                info['issuer'] = line.split('Issuer:')[1].strip()
            elif 'Not Before' in line:
                info['notBefore'] = line.split('Not Before :')[1].strip() if ':' in line else line.split('Not Before:')[1].strip()
            elif 'Not After' in line:
                info['notAfter'] = line.split('Not After :')[1].strip() if ':' in line else line.split('Not After:')[1].strip()
        
        return info
    except:
        return {}

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)

