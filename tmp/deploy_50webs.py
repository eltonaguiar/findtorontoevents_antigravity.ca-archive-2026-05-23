#!/usr/bin/env python3
"""Deploy Mercy fix to 50webs (findtorontoevents.ca)"""
import ftplib
import time

FTP_HOST = "ftps2.50webs.com"
FTP_USER = "ejaguiar1"
FTP_PASS = "$a^FzN7BqKapSQMsZxD&^FeTJ"

def deploy():
    print("=" * 60)
    print("DEPLOYING MERCY FIX TO 50WEBS (findtorontoevents.ca)")
    print("=" * 60)
    
    print(f"\n[1/5] Connecting to {FTP_HOST}...")
    ftp = ftplib.FTP(FTP_HOST, timeout=30)
    ftp.login(FTP_USER, FTP_PASS)
    print("[OK] Connected to 50webs")
    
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
    print("DEPLOYED TO 50WEBS!")
    print("Test: https://findtorontoevents.ca/MOVIESHOWS3/")
    print("=" * 60)

if __name__ == "__main__":
    deploy()
