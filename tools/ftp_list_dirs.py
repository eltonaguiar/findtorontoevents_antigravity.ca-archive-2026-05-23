import os, sys
from ftplib import FTP

def list_ftp_recursive(ftp, path, prefix="", depth=0, max_depth=10):
    if depth > max_depth: return []
    out = []
    try:
        ftp.cwd(path)
        items = ftp.nlst()
    except Exception as e:
        return [prefix + "[Error: " + str(e) + "]"]
    for name in sorted(items):
        if name in (".", ".."): continue
        full = path + "/" + name if not path.endswith("/") else path + name
        out.append(prefix + name)
        try:
            ftp.cwd(full); ftp.cwd("..")
            out += list_ftp_recursive(ftp, full, prefix + "  ", depth+1, max_depth)
        except: pass
    try: ftp.cwd("..")
    except: pass
    return out

def collect_names(ftp, path, depth=0, max_depth=2):
    names = []
    if depth > max_depth: return names
    try:
        ftp.cwd(path)
        for name in ftp.nlst():
            if name in (".", ".."): continue
            rel = path.replace("findtorontoevents.ca", "").strip("/")
            names.append((rel + "/" + name) if rel else name)
            try:
                c = path + "/" + name if not path.endswith("/") else path + name
                ftp.cwd(c); ftp.cwd("..")
                names += collect_names(ftp, c, depth+1, max_depth)
            except: pass
        ftp.cwd("..")
    except: pass
    return names

def main():
    s, u, p = os.environ.get("FTP_SERVER"), os.environ.get("FTP_USER"), os.environ.get("FTP_PASS")
    if not all([s, u, p]):
        print("Missing env: set FTP_SERVER, FTP_USER, FTP_PASS"); sys.exit(1)
    check = ["rapid_validation", "api/rapid_signal_engine.php", "dashboard_CLAUDECODE_Feb152026.html",
             "fast_validator_CLAUDECODE_Feb152026.py", "rapid_signal_generator.py",
             "strategy_ranker_CLAUDECODE_Feb152026.py", "test_runner_CLAUDECODE_Feb152026.py"]
    print("Connecting to " + s + "...")
    ftp = FTP(s, u, p, timeout=30)
    try:
        print("\n" + "="*60); print("1. /htdocs/rapid_validation/"); print("="*60)
        for L in list_ftp_recursive(ftp, "htdocs/rapid_validation"): print(L)
        try: ftp.cwd("/")
        except Exception:
            try: ftp.cwd(".."); ftp.cwd("..")
            except: pass
        print("\n" + "="*60); print("2. /findtorontoevents.ca/"); print("="*60)
        try:
            ftp.cwd("findtorontoevents.ca")
            for name in sorted(ftp.nlst()):
                if name not in (".", ".."): print(name)
            ftp.cwd("..")
        except Exception as e: print("[Error: " + str(e) + "]")
        all_n = set(collect_names(ftp, "findtorontoevents.ca"))
        print("\n" + "="*60); print("3. Check specific files/dirs"); print("="*60)
        for n in check:
            found = any(x == n or x.startswith(n + "/") for x in all_n)
            print("  " + n + ": " + ("FOUND" if found else "not found"))
    finally:
        try: ftp.quit()
        except Exception: pass

if __name__ == "__main__": main()
