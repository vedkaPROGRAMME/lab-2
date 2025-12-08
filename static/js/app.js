// API base URL
const API_BASE = '';

/**
 * SoundFX Controller using Web Audio API
 * Generates sci-fi interface sounds programmatically
 */
const SoundFX = {
    ctx: null,

    init: function () {
        try {
            window.AudioContext = window.AudioContext || window.webkitAudioContext;
            this.ctx = new AudioContext();
        } catch (e) {
            console.warn('Web Audio API not supported');
        }
    },

    // Helper to create an oscillator
    playTone: function (freq, type, duration, vol = 0.1, slideTo = null) {
        if (!this.ctx) this.init();
        if (!this.ctx) return;

        const osc = this.ctx.createOscillator();
        const gain = this.ctx.createGain();

        osc.type = type;
        osc.frequency.setValueAtTime(freq, this.ctx.currentTime);

        if (slideTo) {
            osc.frequency.exponentialRampToValueAtTime(slideTo, this.ctx.currentTime + duration);
        }

        gain.gain.setValueAtTime(vol, this.ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.01, this.ctx.currentTime + duration);

        osc.connect(gain);
        gain.connect(this.ctx.destination);

        osc.start();
        osc.stop(this.ctx.currentTime + duration);
    },

    playClick: function () {
        // Standard UI click
        // 800Hz, short (50ms)
        this.playTone(800, 'sine', 0.05, 0.1);
    },

    playHover: function () {
        // Disabled per user request
    },

    playSuccess: function () {
        // Disabled per user request
    },

    playError: function () {
        // Disabled per user request
    },

    playSmooth: function () {
        // Disabled per user request
    }
};

// Initialize audio context on first user interaction to satisfy browser policies
document.addEventListener('click', function initAudio() {
    SoundFX.init();
    if (SoundFX.ctx && SoundFX.ctx.state === 'suspended') {
        SoundFX.ctx.resume();
    }
    document.removeEventListener('click', initAudio);
}, { once: true });


// Status check on page load
document.addEventListener('DOMContentLoaded', function () {
    checkStatus();
    loadManifest();
    refreshECUVersion();

    // Attach sound effects to all buttons
    document.addEventListener('click', (e) => {
        if (e.target.closest('button') || e.target.closest('.btn')) {
            SoundFX.playClick();
        }
    });

    document.addEventListener('mouseover', (e) => {
        if (e.target.closest('button') || e.target.closest('.btn')) {
            SoundFX.playHover();
        }
    });

    // Initialize 3D Tilt Effect
    const cards = document.querySelectorAll('.step-card');
    cards.forEach(card => {
        card.addEventListener('mousemove', (e) => {
            const rect = card.getBoundingClientRect();
            const x = e.clientX - rect.left;
            const y = e.clientY - rect.top;
            const centerX = rect.width / 2;
            const centerY = rect.height / 2;

            // Calculate rotation (max 5 deg)
            const rotateX = ((y - centerY) / centerY) * -5;
            const rotateY = ((x - centerX) / centerX) * 5;

            card.style.transform = `perspective(1000px) rotateX(${rotateX}deg) rotateY(${rotateY}deg) scale(1.02)`;
            // Add subtle shininess locally if we wanted, but transform is enough for now
        });

        card.addEventListener('mouseleave', () => {
            card.style.transform = 'perspective(1000px) rotateX(0) rotateY(0) scale(1)';
        });
    });
});

/**
 * Typewriter effect for text logs
 * @param {HTMLElement} element Target element
 * @param {string} text Text to type
 * @param {number} speed Speed in ms
 */
function typeWriter(element, text, speed = 2) {
    element.innerHTML = '';
    const lines = text.split('\n');
    let lineIndex = 0;

    function typeLine() {
        if (lineIndex < lines.length) {
            const line = lines[lineIndex];
            const div = document.createElement('div');
            div.style.minHeight = '1.2em'; // Prevent collapsing
            element.appendChild(div);

            let charIndex = 0;
            function typeChar() {
                if (charIndex < line.length) {
                    div.textContent += line.charAt(charIndex);
                    charIndex++;

                    // Randomize speed slightly for realism
                    setTimeout(typeChar, speed + Math.random() * 5);
                } else {
                    lineIndex++;
                    setTimeout(typeLine, speed);
                }
            }
            typeChar();
        }
    }
    typeLine();
}

// Check status of all certificates and files
async function checkStatus() {
    try {
        const response = await fetch(`${API_BASE}/api/status`);
        const data = await response.json();

        updateStatus('root-status', data.rootCA.exists);
        updateStatus('oem-status', data.oem.exists && data.oem.public);
        updateStatus('manifest-status', data.manifest.signed);
        updateStatus('ecu-status', false); // ECU status is always pending until verification

        return data;
    } catch (error) {
        console.error('Error checking status:', error);
        showResult('root-result', 'Error checking status: ' + error.message, 'error');
    }
}

// Display result message
function showResult(elementId, message, type) {
    const resultBox = document.getElementById(elementId);
    if (resultBox) {
        // Use innerHTML directly for instant display
        resultBox.innerHTML = message.replace(/\n/g, '<br>');
        resultBox.className = `result-box ${type}`;
        resultBox.style.display = 'block';

        // Play appropriate sound
        if (type === 'success') {
            SoundFX.playSuccess();
        } else if (type === 'error') {
            SoundFX.playError();
        }
    }
}

// Refresh ECU version display
async function refreshECUVersion() {
    try {
        const response = await fetch(`${API_BASE}/api/ecu/version`);
        const data = await response.json();
        if (data.success && data.ecu) {
            const vEl = document.getElementById('ecu-current-version');
            const tEl = document.getElementById('ecu-updated-at');
            if (vEl) vEl.textContent = data.ecu.currentVersion || 'unknown';
            if (tEl) tEl.textContent = data.ecu.lastUpdatedAt ? `(updated ${data.ecu.lastUpdatedAt})` : '';
        }
    } catch (e) {
        // Silent fail in UI
    }
}

// Update status indicator
function updateStatus(elementId, isComplete) {
    const element = document.getElementById(elementId);
    if (element) {
        const icon = element.querySelector('i');
        if (icon) {
            icon.className = isComplete ? 'fas fa-check-circle status-success' : 'fas fa-circle status-pending';
        }
    }
}

// Generate Root CA
async function generateRootCA() {
    const cn = document.getElementById('root-cn').value || 'Root CA';
    const validity = parseInt(document.getElementById('root-validity').value) || 365;

    showResult('root-result', 'Generating Root CA certificate...', 'info');

    try {
        const response = await fetch(`${API_BASE}/api/generate-root-ca`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                commonName: cn,
                validityDays: validity
            })
        });

        const data = await response.json();

        if (data.success) {
            let resultMsg = data.message + '\n\n';
            if (data.unique_id) {
                resultMsg += '📁 Unique Certificate ID: ' + data.unique_id + '\n';
                resultMsg += '📅 Generated: ' + data.timestamp + '\n';
                resultMsg += '📄 Key File: ' + data.key_file + '\n';
                resultMsg += '📄 Certificate File: ' + data.cert_file + '\n';
                resultMsg += '\n📍 File Locations:\n';
                resultMsg += '   Key: ' + data.key_path + '\n';
                resultMsg += '   Certificate: ' + data.cert_path + '\n';
                resultMsg += '\n✅ New certificate created! Each generation creates a unique certificate file.';
            }
            showResult('root-result', resultMsg, 'success');
            updateStatus('root-status', true);
            if (data.certificate) {
                displayCertInfo('root-cert-info', data.certificate);
            }
        } else {
            showResult('root-result', 'Error: ' + data.error, 'error');
        }
    } catch (error) {
        showResult('root-result', 'Error: ' + error.message, 'error');
    }
}

// Generate OEM CSR
async function generateOEMCSR() {
    const cn = document.getElementById('oem-cn').value || 'OEM Update Signer';

    showResult('oem-csr-result', 'Generating OEM CSR...', 'info');

    try {
        const response = await fetch(`${API_BASE}/api/generate-oem-csr`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                commonName: cn
            })
        });

        const data = await response.json();

        if (data.success) {
            let resultMsg = data.message + '\n\n';
            if (data.unique_id) {
                resultMsg += '📁 Unique CSR ID: ' + data.unique_id + '\n';
                resultMsg += '📅 Generated: ' + data.timestamp + '\n';
                resultMsg += '📄 Key File: ' + data.key_file + '\n';
                resultMsg += '📄 CSR File: ' + data.csr_file + '\n';
                resultMsg += '\n📍 File Locations:\n';
                resultMsg += '   Key: ' + data.key_path + '\n';
                resultMsg += '   CSR: ' + data.csr_path + '\n';
                resultMsg += '\n✅ New CSR created! Each generation creates a unique CSR file.\n\n';
            }
            if (data.csr) {
                resultMsg += 'CSR Content:\n' + data.csr;
            }
            showResult('oem-csr-result', resultMsg, 'success');
        } else {
            showResult('oem-csr-result', 'Error: ' + data.error, 'error');
        }
    } catch (error) {
        showResult('oem-csr-result', 'Error: ' + error.message, 'error');
    }
}

// Sign OEM Certificate
async function signOEMCert() {
    const validity = parseInt(document.getElementById('oem-validity').value) || 365;

    showResult('oem-cert-result', 'Signing OEM certificate...', 'info');

    try {
        const response = await fetch(`${API_BASE}/api/sign-oem-cert`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                validityDays: validity
            })
        });

        const data = await response.json();

        if (data.success) {
            let resultMsg = data.message + '\n\n';
            if (data.unique_id) {
                resultMsg += '📁 Unique Certificate ID: ' + data.unique_id + '\n';
                resultMsg += '📅 Generated: ' + data.timestamp + '\n';
                resultMsg += '📄 Certificate File: ' + data.cert_file + '\n';
                resultMsg += '📄 Public Key File: ' + data.public_key_file + '\n';
                resultMsg += '\n📍 File Locations:\n';
                resultMsg += '   Certificate: ' + data.cert_path + '\n';
                resultMsg += '   Public Key: ' + data.public_key_path + '\n';
                resultMsg += '\n✅ New signed certificate created! Each signing creates a unique certificate file.';
            }
            showResult('oem-cert-result', resultMsg, 'success');
            updateStatus('oem-status', true);
            if (data.certificate) {
                displayCertInfo('oem-cert-info', data.certificate);
            }
        } else {
            showResult('oem-cert-result', 'Error: ' + data.error, 'error');
        }
    } catch (error) {
        showResult('oem-cert-result', 'Error: ' + error.message, 'error');
    }
}

// Load manifest
async function loadManifest() {
    try {
        const response = await fetch(`${API_BASE}/api/get-manifest`);
        const data = await response.json();

        if (data.success) {
            if (data.manifest) {
                document.getElementById('manifest-version').value = data.manifest.version || '1.0.0';
                document.getElementById('manifest-target').value = data.manifest.target || 'ECU_GENERIC';
                document.getElementById('manifest-hash').value = data.manifest.hash || 'abc123fakehash';
                document.getElementById('manifest-size').value = data.manifest.size || 1048576;
            }

            if (data.signed) {
                updateStatus('manifest-status', true);
                displayManifest(data.signed);
                // Show signed manifest section if it exists
                viewSignedManifest();
            }
        }
    } catch (error) {
        console.error('Error loading manifest:', error);
    }
}

// Save manifest
async function saveManifest() {
    const manifest = {
        version: document.getElementById('manifest-version').value,
        target: document.getElementById('manifest-target').value,
        hash: document.getElementById('manifest-hash').value,
        size: parseInt(document.getElementById('manifest-size').value) || 1048576
    };

    showResult('manifest-result', 'Saving manifest...', 'info');

    try {
        const response = await fetch(`${API_BASE}/api/save-manifest`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ manifest })
        });

        const data = await response.json();

        if (data.success) {
            showResult('manifest-result', data.message, 'success');
        } else {
            showResult('manifest-result', 'Error: ' + data.error, 'error');
        }
    } catch (error) {
        showResult('manifest-result', 'Error: ' + error.message, 'error');
    }
}

// Sign manifest
async function signManifest() {
    showResult('manifest-result',
        '🔐 Performing cryptographic signing...\n\n' +
        'Algorithm: RSA-SHA256\n' +
        'Method: Private Key Cryptography (OpenSSL)\n' +
        'Process:\n' +
        '  1. Computing SHA-256 hash of manifest.json\n' +
        '  2. Encrypting hash using OEM private key (RSA)\n' +
        '  3. Creating digital signature...',
        'info');

    try {
        const response = await fetch(`${API_BASE}/api/sign-manifest`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            }
        });

        const data = await response.json();

        if (data.success) {
            let resultMsg = '✅ ' + data.message + '\n\n';

            if (data.algorithm) {
                resultMsg += `🔐 Cryptographic Algorithm: ${data.algorithm}\n`;
            }
            if (data.signing_method) {
                resultMsg += `Method: ${data.signing_method}\n`;
            }
            if (data.signature_length) {
                resultMsg += `Signature size: ${data.signature_length} bytes\n`;
            }

            resultMsg += '\n✅ Signature has been cryptographically generated';
            resultMsg += '\n✅ Signature has been added to manifest_signed.json';
            resultMsg += '\n\nThe signature is now embedded in the manifest and can be verified using the OEM public key.';

            showResult('manifest-result', resultMsg, 'success');
            updateStatus('manifest-status', true);
            loadManifest(); // Reload to show signed manifest
            // Automatically show signed manifest
            setTimeout(() => {
                viewSignedManifest();
            }, 500);
        } else {
            showResult('manifest-result', '❌ Cryptographic Signing Error: ' + data.error, 'error');
        }
    } catch (error) {
        showResult('manifest-result', '❌ Network Error: ' + error.message, 'error');
    }
}

// View signed manifest with signature
async function viewSignedManifest() {
    const section = document.getElementById('signed-manifest-section');
    const signatureField = document.getElementById('signature-field');
    const signatureInfo = document.getElementById('signature-info');
    const signedContent = document.getElementById('signed-manifest-content');

    try {
        const response = await fetch(`${API_BASE}/api/get-signed-manifest`);
        const data = await response.json();

        if (data.success) {
            // Show the section
            section.style.display = 'block';

            // Display signature in textarea
            signatureField.value = data.signature || '';

            // Show signature info
            if (data.signature) {
                signatureInfo.innerHTML = `
                    <i class="fas fa-info-circle"></i> 
                    Signature length: ${data.signatureLength} characters
                    <br>
                    <i class="fas fa-exclamation-triangle" style="color: #ffc107;"></i> 
                    <strong>Warning:</strong> Editing this signature will cause ECU verification to fail!
                `;
            }

            // Display full signed manifest
            signedContent.textContent = JSON.stringify(data.manifest, null, 2);

            // Scroll to section
            section.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        } else {
            showResult('manifest-result', 'Error: ' + data.error + '\n\nPlease sign the manifest first.', 'error');
        }
    } catch (error) {
        showResult('manifest-result', 'Error: ' + error.message, 'error');
    }
}

// Update signature (for testing tampering)
async function updateSignature() {
    const signatureField = document.getElementById('signature-field');
    const newSignature = signatureField.value.trim();

    if (!newSignature) {
        showResult('signature-update-result', 'Error: Please enter a signature', 'error');
        return;
    }

    showResult('signature-update-result', 'Updating signature in manifest...', 'info');

    try {
        const response = await fetch(`${API_BASE}/api/update-signature`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                signature: newSignature
            })
        });

        const data = await response.json();

        if (data.success) {
            showResult('signature-update-result',
                data.message + '\n\n⚠️ Signature has been modified! Now try verifying on ECU - it should FAIL because the signature was tampered with.',
                'info');

            // Reload signed manifest to show updated content
            viewSignedManifest();

            // Reset ECU status
            updateStatus('ecu-status', false);
        } else {
            showResult('signature-update-result', 'Error: ' + data.error, 'error');
        }
    } catch (error) {
        showResult('signature-update-result', 'Error: ' + error.message, 'error');
    }
}

// Verify ECU
async function verifyECU() {
    showResult('ecu-result',
        '🔄 Performing cryptographic verification...\n\n' +
        'Algorithm: RSA-SHA256\n' +
        'Method: Public Key Cryptography (OpenSSL)\n' +
        'Process:\n' +
        '  1. Computing SHA-256 hash of manifest.json\n' +
        '  2. Decrypting signature using OEM public key\n' +
        '  3. Comparing hashes...',
        'info');

    try {
        const response = await fetch(`${API_BASE}/api/verify-ecu`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            }
        });

        const data = await response.json();

        if (data.success) {
            let resultMsg = '';

            // Add cryptographic details
            if (data.cryptographic_details && Array.isArray(data.cryptographic_details)) {
                resultMsg += '🔐 Cryptographic Verification Details:\n';
                resultMsg += '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n';
                data.cryptographic_details.forEach(detail => {
                    resultMsg += detail + '\n';
                });
                resultMsg += '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n';
            }

            if (data.algorithm) {
                resultMsg += `Algorithm: ${data.algorithm}\n`;
            }
            if (data.verification_method) {
                resultMsg += `Method: ${data.verification_method}\n\n`;
            }

            if (data.verified) {
                resultMsg += data.message + '\n\n';
                resultMsg += data.details || '';
                resultMsg += '\n\n✅ Cryptographic verification PASSED';
                resultMsg += '\n✅ Signature is valid and authentic';
                resultMsg += '\n✅ Manifest content has not been tampered with';
                if (data.appliedVersion) {
                    resultMsg += `\n\n🚀 ECU version updated to: ${data.appliedVersion}`;
                }

                showResult('ecu-result', resultMsg, 'success');
                updateStatus('ecu-status', true);
                refreshECUVersion();
            } else {
                resultMsg += data.message + '\n\n';

                if (data.error) {
                    resultMsg += 'OpenSSL Error:\n' + data.error + '\n\n';
                }

                resultMsg += '❌ Cryptographic verification FAILED';
                resultMsg += '\n❌ The signature does NOT match the manifest content';
                resultMsg += '\n\nThis means the signature was cryptographically verified and found to be invalid.';

                showResult('ecu-result', resultMsg, 'error');
                updateStatus('ecu-status', false);
                refreshECUVersion();
            }
        } else {
            let errorMsg = '❌ Verification Error: ' + data.error;
            if (data.cryptographic_details) {
                errorMsg += '\n\n' + data.cryptographic_details;
            }
            showResult('ecu-result', errorMsg, 'error');
        }
    } catch (error) {
        showResult('ecu-result', '❌ Network Error: ' + error.message, 'error');
    }
}

// View certificates
async function viewCertificates() {
    const modal = document.getElementById('certModal');
    const content = document.getElementById('certModalContent');

    content.innerHTML = '<div class="spinner"></div> Loading certificates...';
    modal.style.display = 'block';
    SoundFX.playSmooth();

    try {
        let html = '<h3>Root CA Certificate</h3>';

        // Root CA
        try {
            const rootResponse = await fetch(`${API_BASE}/api/certificate/root`);
            const rootData = await rootResponse.json();
            if (rootData.success) {
                if (rootData.generated_in_real_time) {
                    html += '<div style="background: rgba(40, 167, 69, 0.2); padding: 10px; border-radius: 5px; margin-bottom: 10px;">';
                    html += '<strong>🔄 Generated in Real-Time</strong><br>';
                    html += '<small>Method: ' + escapeHtml(rootData.generation_method || 'OpenSSL') + '</small>';
                    html += '</div>';
                }
                if (rootData.path) {
                    html += '<p><strong>Location:</strong> <code>' + escapeHtml(rootData.path) + '</code></p>';
                }
                html += '<pre>' + escapeHtml(rootData.content) + '</pre>';
                if (rootData.details) {
                    html += '<h4>Certificate Details (Generated):</h4>';
                    html += '<pre style="max-height: 300px; overflow: auto; font-size: 0.85em;">' + escapeHtml(rootData.details) + '</pre>';
                }
                if (rootData.info) {
                    html += '<div class="cert-info">';
                    html += '<strong>Subject:</strong> ' + escapeHtml(rootData.info.subject || 'N/A') + '<br>';
                    html += '<strong>Issuer:</strong> ' + escapeHtml(rootData.info.issuer || 'N/A') + '<br>';
                    html += '<strong>Valid From:</strong> ' + escapeHtml(rootData.info.notBefore || 'N/A') + '<br>';
                    html += '<strong>Valid To:</strong> ' + escapeHtml(rootData.info.notAfter || 'N/A') + '<br>';
                    html += '</div>';
                }
            } else {
                html += '<p>Root CA certificate not found.</p>';
            }
        } catch (e) {
            html += '<p>Root CA certificate not found.</p>';
        }

        html += '<hr><h3>OEM Certificate</h3>';

        // OEM Certificate
        try {
            const oemResponse = await fetch(`${API_BASE}/api/certificate/oem`);
            const oemData = await oemResponse.json();
            if (oemData.success) {
                if (oemData.generated_in_real_time) {
                    html += '<div style="background: rgba(40, 167, 69, 0.2); padding: 10px; border-radius: 5px; margin-bottom: 10px;">';
                    html += '<strong>🔄 Generated in Real-Time</strong><br>';
                    html += '<small>Method: ' + escapeHtml(oemData.generation_method || 'OpenSSL') + '</small>';
                    html += '</div>';
                }
                if (oemData.path) {
                    html += '<p><strong>Location:</strong> <code>' + escapeHtml(oemData.path) + '</code></p>';
                }
                html += '<pre>' + escapeHtml(oemData.content) + '</pre>';
                if (oemData.details) {
                    html += '<h4>Certificate Details (Generated):</h4>';
                    html += '<pre style="max-height: 300px; overflow: auto; font-size: 0.85em;">' + escapeHtml(oemData.details) + '</pre>';
                }
                if (oemData.info) {
                    html += '<div class="cert-info">';
                    html += '<strong>Subject:</strong> ' + escapeHtml(oemData.info.subject || 'N/A') + '<br>';
                    html += '<strong>Issuer:</strong> ' + escapeHtml(oemData.info.issuer || 'N/A') + '<br>';
                    html += '<strong>Valid From:</strong> ' + escapeHtml(oemData.info.notBefore || 'N/A') + '<br>';
                    html += '<strong>Valid To:</strong> ' + escapeHtml(oemData.info.notAfter || 'N/A') + '<br>';
                    html += '</div>';
                }
            } else {
                html += '<p>OEM certificate not found.</p>';
            }
        } catch (e) {
            html += '<p>OEM certificate not found.</p>';
        }

        content.innerHTML = html;
    } catch (error) {
        content.innerHTML = '<p>Error loading certificates: ' + error.message + '</p>';
    }
}

// List all certificate files with locations
async function listAllCertificates() {
    const modal = document.getElementById('certModal');
    const content = document.getElementById('certModalContent');

    content.innerHTML = '<div class="spinner"></div> Loading certificate files...';
    modal.style.display = 'block';

    try {
        const response = await fetch(`${API_BASE}/api/list-certificates`);
        const data = await response.json();

        if (data.success) {
            let html = '<h2><i class="fas fa-folder-open"></i> All Certificate Files</h2>';

            // Location info
            if (data.certificates.location) {
                html += '<div style="background: rgba(0, 212, 212, 0.1); padding: 15px; border-radius: 8px; margin-bottom: 20px;">';
                html += '<h3 style="margin-top: 0;"><i class="fas fa-map-marker-alt"></i> Storage Location</h3>';
                html += '<p><strong>Certificates Directory:</strong><br>';
                html += '<code style="background: #121216; padding: 5px; border-radius: 4px; display: block; margin: 5px 0;">' + escapeHtml(data.certificates.location.certificates_directory_absolute) + '</code></p>';
                html += '</div>';
            }

            // Root CA
            html += '<h3><i class="fas fa-shield-alt"></i> ' + data.certificates.root_ca.name + '</h3>';
            html += '<div style="margin-left: 20px;">';

            const rootKey = data.certificates.root_ca.private_key;
            html += '<div style="margin: 10px 0; padding: 10px; background: #232328; border-radius: 5px;">';
            html += '<strong>' + rootKey.file + '</strong> ';
            html += rootKey.exists ? '<span style="color: green;">✓ Exists</span>' : '<span style="color: red;">✗ Not Found</span>';
            html += '<br><small>' + rootKey.description + '</small>';
            if (rootKey.exists) {
                html += '<br><code style="font-size: 0.85em; color: #95959e;">' + escapeHtml(rootKey.path) + '</code>';
            }
            html += '</div>';

            const rootCert = data.certificates.root_ca.certificate;
            html += '<div style="margin: 10px 0; padding: 10px; background: #232328; border-radius: 5px;">';
            html += '<strong>' + rootCert.file + '</strong> ';
            html += rootCert.exists ? '<span style="color: green;">✓ Exists</span>' : '<span style="color: red;">✗ Not Found</span>';
            html += '<br><small>' + rootCert.description + '</small>';
            if (rootCert.exists) {
                html += '<br><code style="font-size: 0.85em; color: #95959e;">' + escapeHtml(rootCert.path) + '</code>';
                html += '<br><button class="btn btn-sm" onclick="viewFile(\'root_cert\')" style="margin-top: 5px; padding: 5px 10px; font-size: 0.85em;">View Content</button>';
            }
            html += '</div>';

            html += '</div>';

            // OEM
            html += '<hr><h3><i class="fas fa-certificate"></i> ' + data.certificates.oem.name + '</h3>';
            html += '<div style="margin-left: 20px;">';

            const oemKey = data.certificates.oem.private_key;
            html += '<div style="margin: 10px 0; padding: 10px; background: #232328; border-radius: 5px;">';
            html += '<strong>' + oemKey.file + '</strong> ';
            html += oemKey.exists ? '<span style="color: green;">✓ Exists</span>' : '<span style="color: red;">✗ Not Found</span>';
            html += '<br><small>' + oemKey.description + '</small>';
            if (oemKey.exists) {
                html += '<br><code style="font-size: 0.85em; color: #95959e;">' + escapeHtml(oemKey.path) + '</code>';
                html += '<br><button class="btn btn-sm" onclick="viewFile(\'oem_key\')" style="margin-top: 5px; padding: 5px 10px; font-size: 0.85em;">View Content</button>';
            }
            html += '</div>';

            const oemCert = data.certificates.oem.certificate;
            html += '<div style="margin: 10px 0; padding: 10px; background: #232328; border-radius: 5px;">';
            html += '<strong>' + oemCert.file + '</strong> ';
            html += oemCert.exists ? '<span style="color: green;">✓ Exists</span>' : '<span style="color: red;">✗ Not Found</span>';
            html += '<br><small>' + oemCert.description + '</small>';
            if (oemCert.exists) {
                html += '<br><code style="font-size: 0.85em; color: #95959e;">' + escapeHtml(oemCert.path) + '</code>';
                html += '<br><button class="btn btn-sm" onclick="viewFile(\'oem_cert\')" style="margin-top: 5px; padding: 5px 10px; font-size: 0.85em;">View Content</button>';
            }
            html += '</div>';

            const oemPublic = data.certificates.oem.public_key;
            html += '<div style="margin: 10px 0; padding: 10px; background: #232328; border-radius: 5px;">';
            html += '<strong>' + oemPublic.file + '</strong> ';
            html += oemPublic.exists ? '<span style="color: green;">✓ Exists</span>' : '<span style="color: red;">✗ Not Found</span>';
            html += '<br><small>' + oemPublic.description + '</small>';
            if (oemPublic.exists) {
                html += '<br><code style="font-size: 0.85em; color: #95959e;">' + escapeHtml(oemPublic.path) + '</code>';
                html += '<br><button class="btn btn-sm" onclick="viewFile(\'oem_public\')" style="margin-top: 5px; padding: 5px 10px; font-size: 0.85em;">View Content</button>';
            }
            html += '</div>';

            const oemCSR = data.certificates.oem.csr;
            html += '<div style="margin: 10px 0; padding: 10px; background: #232328; border-radius: 5px;">';
            html += '<strong>' + oemCSR.file + '</strong> ';
            html += oemCSR.exists ? '<span style="color: green;">✓ Exists</span>' : '<span style="color: red;">✗ Not Found</span>';
            html += '<br><small>' + oemCSR.description + '</small>';
            if (oemCSR.exists) {
                html += '<br><code style="font-size: 0.85em; color: #95959e;">' + escapeHtml(oemCSR.path) + '</code>';
                html += '<br><button class="btn btn-sm" onclick="viewFile(\'oem_csr\')" style="margin-top: 5px; padding: 5px 10px; font-size: 0.85em;">View Content</button>';
            }
            html += '</div>';

            html += '</div>';

            // Other files
            html += '<hr><h3><i class="fas fa-file"></i> ' + data.certificates.other.name + '</h3>';
            html += '<div style="margin-left: 20px;">';

            const manifestSig = data.certificates.other.signature;
            html += '<div style="margin: 10px 0; padding: 10px; background: #232328; border-radius: 5px;">';
            html += '<strong>' + manifestSig.file + '</strong> ';
            html += manifestSig.exists ? '<span style="color: green;">✓ Exists</span>' : '<span style="color: red;">✗ Not Found</span>';
            html += '<br><small>' + manifestSig.description + '</small>';
            if (manifestSig.exists) {
                html += '<br><code style="font-size: 0.85em; color: #95959e;">' + escapeHtml(manifestSig.path) + '</code>';
            }
            html += '</div>';

            const serial = data.certificates.other.serial;
            html += '<div style="margin: 10px 0; padding: 10px; background: #232328; border-radius: 5px;">';
            html += '<strong>' + serial.file + '</strong> ';
            html += serial.exists ? '<span style="color: green;">✓ Exists</span>' : '<span style="color: red;">✗ Not Found</span>';
            html += '<br><small>' + serial.description + '</small>';
            if (serial.exists) {
                html += '<br><code style="font-size: 0.85em; color: #95959e;">' + escapeHtml(serial.path) + '</code>';
            }
            html += '</div>';

            html += '</div>';

            content.innerHTML = html;
        } else {
            content.innerHTML = '<p>Error loading certificate files: ' + data.error + '</p>';
        }
    } catch (error) {
        content.innerHTML = '<p>Error loading certificate files: ' + error.message + '</p>';
    }
}

// Show certificate locations
async function showCertificateLocations() {
    const modal = document.getElementById('certModal');
    const content = document.getElementById('certModalContent');

    content.innerHTML = '<div class="spinner"></div> Loading certificate locations...';
    modal.style.display = 'block';
    SoundFX.playSmooth();

    try {
        const response = await fetch(`${API_BASE}/api/get-certificate-location`);
        const data = await response.json();

        if (data.success) {
            let html = '<h2><i class="fas fa-map-marker-alt"></i> Certificate Storage Locations</h2>';

            // Directory location
            if (data.certificates.directory) {
                html += '<div style="background: rgba(0, 212, 212, 0.1); padding: 20px; border-radius: 10px; margin-bottom: 20px; border: 2px solid #00d4d4;">';
                html += '<h3 style="margin-top: 0;"><i class="fas fa-folder"></i> Storage Directory</h3>';
                html += '<p><strong>Relative Path:</strong><br><code style="font-size: 1.1em; padding: 8px;">' + escapeHtml(data.certificates.directory.relative_path) + '</code></p>';
                html += '<p><strong>Absolute Path:</strong><br><code style="font-size: 1.1em; padding: 8px; background: #121216; display: block; word-break: break-all;">' + escapeHtml(data.certificates.directory.absolute_path) + '</code></p>';
                html += '<p><em>' + escapeHtml(data.certificates.directory.description) + '</em></p>';
                html += '</div>';
            }

            // Root CA
            html += '<h3><i class="fas fa-shield-alt"></i> Root CA Certificate</h3>';
            html += '<div style="margin-left: 20px;">';

            const rootKey = data.certificates.root_ca.private_key;
            html += '<div style="margin: 15px 0; padding: 15px; background: #232328; border-radius: 8px; border-left: 4px solid #f44336;">';
            html += '<strong><i class="fas fa-key"></i> ' + rootKey.filename + '</strong> ';
            html += rootKey.exists ? '<span style="color: green; font-weight: bold;">✓ EXISTS</span>' : '<span style="color: red; font-weight: bold;">✗ NOT FOUND</span>';
            if (rootKey.exists) {
                html += '<br><strong>Size:</strong> ' + rootKey.size + ' bytes';
            }
            html += '<br><strong>Relative Path:</strong> <code>' + escapeHtml(rootKey.relative_path) + '</code>';
            html += '<br><strong>Absolute Path:</strong><br><code style="font-size: 0.9em; word-break: break-all; display: block; margin-top: 5px;">' + escapeHtml(rootKey.absolute_path) + '</code>';
            html += '</div>';

            const rootCert = data.certificates.root_ca.certificate;
            html += '<div style="margin: 15px 0; padding: 15px; background: #232328; border-radius: 8px; border-left: 4px solid #4CAF50;">';
            html += '<strong><i class="fas fa-certificate"></i> ' + rootCert.filename + '</strong> ';
            html += rootCert.exists ? '<span style="color: green; font-weight: bold;">✓ EXISTS</span>' : '<span style="color: red; font-weight: bold;">✗ NOT FOUND</span>';
            if (rootCert.exists) {
                html += '<br><strong>Size:</strong> ' + rootCert.size + ' bytes';
            }
            html += '<br><strong>Relative Path:</strong> <code>' + escapeHtml(rootCert.relative_path) + '</code>';
            html += '<br><strong>Absolute Path:</strong><br><code style="font-size: 0.9em; word-break: break-all; display: block; margin-top: 5px;">' + escapeHtml(rootCert.absolute_path) + '</code>';
            html += '</div>';

            html += '</div>';

            // OEM
            html += '<hr><h3><i class="fas fa-certificate"></i> OEM Certificate</h3>';
            html += '<div style="margin-left: 20px;">';

            const oemKey = data.certificates.oem.private_key;
            html += '<div style="margin: 15px 0; padding: 15px; background: #232328; border-radius: 8px; border-left: 4px solid #f44336;">';
            html += '<strong><i class="fas fa-key"></i> ' + oemKey.filename + '</strong> ';
            html += oemKey.exists ? '<span style="color: green; font-weight: bold;">✓ EXISTS</span>' : '<span style="color: red; font-weight: bold;">✗ NOT FOUND</span>';
            if (oemKey.exists) {
                html += '<br><strong>Size:</strong> ' + oemKey.size + ' bytes';
            }
            html += '<br><strong>Relative Path:</strong> <code>' + escapeHtml(oemKey.relative_path) + '</code>';
            html += '<br><strong>Absolute Path:</strong><br><code style="font-size: 0.9em; word-break: break-all; display: block; margin-top: 5px;">' + escapeHtml(oemKey.absolute_path) + '</code>';
            html += '</div>';

            const oemCert = data.certificates.oem.certificate;
            html += '<div style="margin: 15px 0; padding: 15px; background: #232328; border-radius: 8px; border-left: 4px solid #4CAF50;">';
            html += '<strong><i class="fas fa-certificate"></i> ' + oemCert.filename + '</strong> ';
            html += oemCert.exists ? '<span style="color: green; font-weight: bold;">✓ EXISTS</span>' : '<span style="color: red; font-weight: bold;">✗ NOT FOUND</span>';
            if (oemCert.exists) {
                html += '<br><strong>Size:</strong> ' + oemCert.size + ' bytes';
            }
            html += '<br><strong>Relative Path:</strong> <code>' + escapeHtml(oemCert.relative_path) + '</code>';
            html += '<br><strong>Absolute Path:</strong><br><code style="font-size: 0.9em; word-break: break-all; display: block; margin-top: 5px;">' + escapeHtml(oemCert.absolute_path) + '</code>';
            html += '</div>';

            const oemPublic = data.certificates.oem.public_key;
            html += '<div style="margin: 15px 0; padding: 15px; background: #232328; border-radius: 8px; border-left: 4px solid #00d4d4;">';
            html += '<strong><i class="fas fa-unlock"></i> ' + oemPublic.filename + '</strong> ';
            html += oemPublic.exists ? '<span style="color: green; font-weight: bold;">✓ EXISTS</span>' : '<span style="color: red; font-weight: bold;">✗ NOT FOUND</span>';
            if (oemPublic.exists) {
                html += '<br><strong>Size:</strong> ' + oemPublic.size + ' bytes';
            }
            html += '<br><strong>Relative Path:</strong> <code>' + escapeHtml(oemPublic.relative_path) + '</code>';
            html += '<br><strong>Absolute Path:</strong><br><code style="font-size: 0.9em; word-break: break-all; display: block; margin-top: 5px;">' + escapeHtml(oemPublic.absolute_path) + '</code>';
            html += '</div>';

            const oemCSR = data.certificates.oem.csr;
            html += '<div style="margin: 15px 0; padding: 15px; background: #232328; border-radius: 8px; border-left: 4px solid #FF9800;">';
            html += '<strong><i class="fas fa-file-signature"></i> ' + oemCSR.filename + '</strong> ';
            html += oemCSR.exists ? '<span style="color: green; font-weight: bold;">✓ EXISTS</span>' : '<span style="color: red; font-weight: bold;">✗ NOT FOUND</span>';
            if (oemCSR.exists) {
                html += '<br><strong>Size:</strong> ' + oemCSR.size + ' bytes';
            }
            html += '<br><strong>Relative Path:</strong> <code>' + escapeHtml(oemCSR.relative_path) + '</code>';
            html += '<br><strong>Absolute Path:</strong><br><code style="font-size: 0.9em; word-break: break-all; display: block; margin-top: 5px;">' + escapeHtml(oemCSR.absolute_path) + '</code>';
            html += '</div>';

            html += '</div>';

            // Other files
            html += '<hr><h3><i class="fas fa-file"></i> Other Files</h3>';
            html += '<div style="margin-left: 20px;">';

            const manifestSig = data.certificates.other.manifest_sig;
            html += '<div style="margin: 15px 0; padding: 15px; background: #232328; border-radius: 8px; border-left: 4px solid #9C27B0;">';
            html += '<strong><i class="fas fa-file-signature"></i> ' + manifestSig.filename + '</strong> ';
            html += manifestSig.exists ? '<span style="color: green; font-weight: bold;">✓ EXISTS</span>' : '<span style="color: red; font-weight: bold;">✗ NOT FOUND</span>';
            if (manifestSig.exists) {
                html += '<br><strong>Size:</strong> ' + manifestSig.size + ' bytes';
            }
            html += '<br><strong>Relative Path:</strong> <code>' + escapeHtml(manifestSig.relative_path) + '</code>';
        } else {
            content.innerHTML = '<p>Error loading certificate locations: ' + data.error + '</p>';
        }
    } catch (error) {
        content.innerHTML = '<p>Error loading certificate locations: ' + error.message + '</p>';
    }
}

// View certificate file content
async function viewFile(fileType) {
    const modal = document.getElementById('certModal');
    const content = document.getElementById('certModalContent');

    content.innerHTML = '<div class="spinner"></div> Loading file...';

    try {
        const response = await fetch(`${API_BASE}/api/certificate-file/${fileType}`);
        const data = await response.json();

        if (data.success) {
            let html = '<h2><i class="fas fa-file"></i> ' + data.filename + '</h2>';

            // Show real-time generation indicator
            if (data.generated_in_real_time) {
                html += '<div style="background: rgba(40, 167, 69, 0.2); padding: 10px; border-radius: 5px; margin-bottom: 15px;">';
                html += '<strong>🔄 Generated in Real-Time</strong><br>';
                html += '<small>Method: ' + escapeHtml(data.generation_method || 'OpenSSL') + '</small>';
                html += '</div>';
            }

            html += '<p><strong>Location:</strong><br><code>' + escapeHtml(data.path) + '</code></p>';
            html += '<p><strong>Size:</strong> ' + data.size + ' bytes</p>';
            html += '<p><strong>Type:</strong> ' + (data.is_binary ? 'Binary' : 'Text') + '</p>';

            if (data.is_binary) {
                html += '<p><em>This is a binary file. Content shown as Base64:</em></p>';
                html += '<pre style="max-height: 400px; overflow: auto;">' + escapeHtml(data.content) + '</pre>';
            } else {
                html += '<pre style="max-height: 400px; overflow: auto;">' + escapeHtml(data.content) + '</pre>';
            }

            html += '<button class="btn btn-primary" onclick="listAllCertificates()" style="margin-top: 15px;">Back to File List</button>';

            content.innerHTML = html;
        } else {
            content.innerHTML = '<p>Error: ' + data.error + '</p>';
            content.innerHTML += '<button class="btn btn-primary" onclick="listAllCertificates()" style="margin-top: 15px;">Back to File List</button>';
        }
    } catch (error) {
        content.innerHTML = '<p>Error loading file: ' + error.message + '</p>';
        content.innerHTML += '<button class="btn btn-primary" onclick="listAllCertificates()" style="margin-top: 15px;">Back to File List</button>';
    }
}

// Close modal
function closeModal() {
    document.getElementById('certModal').style.display = 'none';
}

// Close modal when clicking outside
window.onclick = function (event) {
    const modal = document.getElementById('certModal');
    if (event.target == modal) {
        modal.style.display = 'none';
    }
}

// Helper functions


function displayCertInfo(elementId, certInfo) {
    const element = document.getElementById(elementId);
    if (element && certInfo) {
        let html = '<strong>Certificate Information:</strong><br>';
        if (certInfo.subject) html += 'Subject: ' + escapeHtml(certInfo.subject) + '<br>';
        if (certInfo.issuer) html += 'Issuer: ' + escapeHtml(certInfo.issuer) + '<br>';
        if (certInfo.notBefore) html += 'Valid From: ' + escapeHtml(certInfo.notBefore) + '<br>';
        if (certInfo.notAfter) html += 'Valid To: ' + escapeHtml(certInfo.notAfter) + '<br>';
        element.innerHTML = html;
        element.classList.add('show');
    }
}

function displayManifest(manifest) {
    const element = document.getElementById('manifest-content');
    if (element) {
        element.textContent = JSON.stringify(manifest, null, 2);
    }
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

