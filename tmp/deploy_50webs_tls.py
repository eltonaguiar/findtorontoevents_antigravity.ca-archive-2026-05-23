#!/usr/bin/env python3
"""Deploy Mercy fix to 50webs using FTP_TLS"""
from ftplib import FTP_TLS
import time

FTP_HOST = "ftps2.50webs.com"
FTP_USER = "ejaguiar1"
FTP_PASS = "$a^FzN7BqKapSQMsZxD&^FeTJ"

def deploy():
    print("=" * 60)
    print("DEPLOYING TO 50WEBS VIA FTP_TLS")
    print("=" * 60)
    
    print(f"\n[1/5] Connecting to {FTP_HOST} via FTP_TLS...")
    ftp = FTP_TLS(FTP_HOST, timeout=30)
    ftp.login(FTP_USER, FTP_PASS)
    ftp.prot_p()  # Enable secure data connection
    print("[OK] Connected via TLS")
    
    print("\n[2/5] Navigating to MOVIESHOWS3...")
    ftp.cwd("/findtorontoevents.ca/MOVIESHOWS3")
    print(f"[OK] In: {ftp.pwd()}")
    
    print("\n[3/5] Creating backup...")
    backup = f"index.html.backup_{int(time.time())}"
    ftp.rename("index.html", backup)
    print(f"[OK] Backup: {backup}")
    
    print("\n[4/5] Reading local file...")
    with open("fte_clone/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS3/index.html", "rb") as f:
        content = f.read()
    
    if b"100vw;height:100vh" not in content:
        print("[ERROR] Local file missing the fix!")
        ftp.quit()
        return
    print(f"[OK] Local file has fix ({len(content)} bytes)")
    
    print("\n[5/5] Uploading...")
    with open("fte_clone/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS3/index.html", "rb") as f:
        ftp.storbinary("STOR index.html", f)
    
    size = ftp.size("index.html")
    print(f"[OK] Uploaded: {size} bytes")
    
    ftp.quit()
    print("\n" + "=" * 60)
    print("DEPLOYED TO 50WEBS (FTP_TLS)!")
    print("Test: https://findtorontoevents.ca/MOVIESHOWS3/")
    print("=" * 60)

if __name__ == "__main__":
    deploy()
