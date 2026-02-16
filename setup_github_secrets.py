#!/usr/bin/env python3
"""
GitHub Secrets Setup Script
Sets up required secrets for MOVIESHOWS database automation
"""

import os
import base64
import json
import urllib.request
import urllib.error

# Configuration
OWNER = "eltonaguiar"
REPO = "findtorontoevents_antigravity.ca"
PAT = os.environ.get("GIT_HUB_PAT_GODMODE", "")

# Secrets to set (values from environment)
SECRETS = {
    "DB_HOST": "mysql.50webs.com",
    "DB_USER": "ejaguiar1_tvmoviestrailers",
    "DB_PASSWORD": os.environ.get("DBPASS_MOVIES", ""),
    "DB_NAME": os.environ.get("DBNAME_MOVIES", ""),
    "TMDB_API_KEY": os.environ.get("TMDB_API_KEY", ""),
    "OMDB_API_KEY": "",  # Need to get from user
    "FTP_HOST": os.environ.get("FTP_SERVER", ""),
    "FTP_USER": os.environ.get("FTP_USER", ""),
    "FTP_PASS": os.environ.get("FTP_PASS", ""),
}

def get_public_key(owner, repo, pat):
    """Get repository public key for secret encryption"""
    url = f"https://api.github.com/repos/{owner}/{repo}/actions/secrets/public-key"
    headers = {
        "Authorization": f"token {pat}",
        "Accept": "application/vnd.github.v3+json"
    }
    
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req) as response:
        return json.loads(response.read().decode())

def encrypt_secret(public_key, secret_value):
    """
    Encrypt a secret using libsodium sealed box.
    Requires PyNaCl library.
    """
    try:
        import nacl.public
        import nacl.encoding
        
        # Decode public key
        public_key_bytes = base64.b64decode(public_key)
        public_key_obj = nacl.public.PublicKey(public_key_bytes)
        
        # Encrypt secret
        sealed_box = nacl.public.SealedBox(public_key_obj)
        encrypted = sealed_box.encrypt(secret_value.encode())
        
        return base64.b64encode(encrypted).decode()
    except ImportError:
        print("⚠ PyNaCl not installed. Attempting alternative method...")
        return None

def set_secret(owner, repo, pat, secret_name, encrypted_value, key_id):
    """Set a GitHub secret"""
    url = f"https://api.github.com/repos/{owner}/{repo}/actions/secrets/{secret_name}"
    headers = {
        "Authorization": f"token {pat}",
        "Accept": "application/vnd.github.v3+json",
        "Content-Type": "application/json"
    }
    
    data = {
        "encrypted_value": encrypted_value,
        "key_id": key_id
    }
    
    req = urllib.request.Request(
        url, 
        data=json.dumps(data).encode(),
        headers=headers,
        method="PUT"
    )
    
    try:
        with urllib.request.urlopen(req) as response:
            return response.status == 201 or response.status == 204
    except urllib.error.HTTPError as e:
        print(f"  Error: HTTP {e.code} - {e.reason}")
        return False

def main():
    print("╔════════════════════════════════════════════════════════════╗")
    print("║       Setting up GitHub Secrets for MOVIESHOWS            ║")
    print("╚════════════════════════════════════════════════════════════╝")
    print()
    
    if not PAT:
        print("✗ Error: GIT_HUB_PAT_GODMODE environment variable not set")
        return 1
    
    # Check which secrets are available
    available = {k: v for k, v in SECRETS.items() if v}
    missing = [k for k, v in SECRETS.items() if not v]
    
    print(f"Found {len(available)} secrets to set")
    if missing:
        print(f"Missing values for: {', '.join(missing)}")
    print()
    
    # Try to get public key
    print("Fetching repository public key...")
    try:
        key_data = get_public_key(OWNER, REPO, PAT)
        public_key = key_data["key"]
        key_id = key_data["key_id"]
        print(f"✓ Got public key (ID: {key_id})")
    except Exception as e:
        print(f"✗ Failed to get public key: {e}")
        return 1
    
    print()
    print("Setting secrets...")
    
    success_count = 0
    for name, value in available.items():
        if not value:
            print(f"  ⚠ Skipping {name} (empty value)")
            continue
        
        # Encrypt and set
        encrypted = encrypt_secret(public_key, value)
        
        if encrypted:
            if set_secret(OWNER, REPO, PAT, name, encrypted, key_id):
                print(f"  ✓ Set {name}")
                success_count += 1
            else:
                print(f"  ✗ Failed to set {name}")
        else:
            print(f"  ⚠ Cannot encrypt {name} (PyNaCl not available)")
    
    print()
    print("════════════════════════════════════════════════════════════")
    print(f"Successfully set {success_count}/{len(available)} secrets")
    
    if success_count < len(available):
        print()
        print("Alternative: Manually add secrets at:")
        print(f"https://github.com/{OWNER}/{REPO}/settings/secrets/actions")
        print()
        print("Required secrets and their values:")
        for name, value in available.items():
            masked = value[:4] + "*" * (len(value) - 8) + value[-4:] if len(value) > 8 else "****"
            print(f"  {name}: {masked}")
    
    return 0

if __name__ == "__main__":
    exit(main())
