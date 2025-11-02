import json
import base64
import subprocess
import os
import sys

def verify_manifest_signature(manifest_path, cert_path):
    """Verify the digital signature of a manifest using OEM public key."""
    if not os.path.exists(manifest_path):
        print(f"[ECU] ❌ Manifest file not found: {manifest_path}")
        return False
    if not os.path.exists(cert_path):
        print(f"[ECU] ❌ Certificate file not found: {cert_path}")
        return False

    with open(manifest_path, 'r') as f:
        manifest = json.load(f)

    sig_b64 = manifest.pop('signature', None)
    if not sig_b64:
        print("[ECU] ❌ No signature found in manifest")
        return False

    try:
        sig_bytes = base64.b64decode(sig_b64)
    except Exception as e:
        print(f"[ECU] ❌ Failed to decode signature: {e}")
        return False

    # Use absolute paths for temp files in the same directory as the script
    base_dir = os.path.dirname(os.path.abspath(__file__))
    temp_manifest = os.path.join(base_dir, 'manifest_verify.json')
    temp_sig = os.path.join(base_dir, 'manifest.sig')
    
    try:
        # Try different JSON formats to match how the signature was created
        with open(temp_sig, 'wb') as f:
            f.write(sig_bytes)
        
        # First, try using the original manifest.json if it exists (as it was when signed)
        original_manifest = os.path.join(os.path.dirname(manifest_path), "manifest.json")
        if os.path.exists(original_manifest):
            result = subprocess.run([
                "openssl", "dgst", "-sha256",
                "-verify", cert_path,
                "-signature", temp_sig,
                original_manifest
            ], capture_output=True, text=True)
            
            if result.returncode == 0:
                print("[ECU] ✅ Signature verified OK (using original manifest.json)")
                return True
        
        # Try different JSON serialization formats
        formats_to_try = [
            ("compact, no sort", {'separators': (',', ':')}),
            ("compact, sorted", {'sort_keys': True, 'separators': (',', ':')}),
            ("pretty, no sort", {'indent': 2}),
            ("pretty, sorted", {'indent': 2, 'sort_keys': True}),
        ]
        
        for format_name, json_kwargs in formats_to_try:
            with open(temp_manifest, 'w') as f:
                json.dump(manifest, f, **json_kwargs)
            
            result = subprocess.run([
                "openssl", "dgst", "-sha256",
                "-verify", cert_path,
                "-signature", temp_sig,
                temp_manifest
            ], capture_output=True, text=True)
            
            if result.returncode == 0:
                print(f"[ECU] ✅ Signature verified OK (format: {format_name})")
                return True
        
        # None of the formats worked
        print("[ECU] ❌ Signature verification FAILED with all JSON formats")
        # Use the last result for error reporting
        if result.stdout.strip():
            print(f"[ECU] OpenSSL output: {result.stdout.strip()}")
        if result.stderr.strip():
            print(f"[ECU] OpenSSL error: {result.stderr.strip()}")
        return False
    finally:
        # Clean up temp files
        if os.path.exists(temp_manifest):
            try:
                os.remove(temp_manifest)
            except:
                pass
        if os.path.exists(temp_sig):
            try:
                os.remove(temp_sig)
            except:
                pass


def perform_update():
    """Simulate ECU update verification process."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    manifest_file = os.path.join(base_dir, "..", "manifest_signed.json")
    cert_file = os.path.join(base_dir, "..", "certs", "oem_public.pem")

    print("[ECU] Checking manifest signature...")
    if not verify_manifest_signature(manifest_file, cert_file):
        print("[ECU] ❌ Rejecting manifest – invalid signature")
        sys.exit(1)
    else:
        print("[ECU] ✅ Manifest accepted — ready to proceed with update.")


if __name__ == "__main__":
    perform_update()
