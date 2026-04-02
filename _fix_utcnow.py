"""
Script to replace deprecated datetime.utcnow() with timezone-aware alternatives.
"""
import re
import sys
import os

# Files to skip (test files)
SKIP_FILES = {
    'tests/test_failover_system.py',
    'test_data_validator.py',
    'alpha_engine/tests/test_confluence.py',
}

def normalize_path(p):
    return p.replace('\\', '/')

def fix_file(filepath):
    with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
        content = f.read()

    if 'utcnow()' not in content:
        return False

    original = content

    # Determine import style
    # Pattern 1: `import datetime` (used as datetime.datetime.utcnow())
    # Pattern 2: `import datetime as dt` (used as dt.datetime.utcnow())
    # Pattern 3: `from datetime import datetime` (used as datetime.utcnow())
    # Pattern 4: inline __import__('datetime').datetime.utcnow()

    has_from_datetime_import = bool(re.search(r'from\s+datetime\s+import\s+', content))
    has_import_datetime_as_dt = bool(re.search(r'import\s+datetime\s+as\s+dt', content))
    has_import_datetime = bool(re.search(r'^import\s+datetime\s*$', content, re.MULTILINE))

    # Check what's imported from datetime
    from_imports = re.findall(r'from\s+datetime\s+import\s+(.+)', content)
    imported_names = set()
    for imp in from_imports:
        # Handle multi-line imports and parenthesized imports
        names = re.split(r'[,\s]+', imp.strip().strip('(').strip(')'))
        for n in names:
            n = n.strip()
            if n and n != '\\':
                imported_names.add(n)

    changes_made = False

    # Handle inline __import__ pattern
    if "__import__('datetime').datetime.utcnow()" in content or '__import__("datetime").datetime.utcnow()' in content:
        content = content.replace(
            "__import__('datetime').datetime.utcnow()",
            "__import__('datetime').datetime.now(__import__('datetime').timezone.utc)"
        )
        content = content.replace(
            '__import__("datetime").datetime.utcnow()',
            '__import__("datetime").datetime.now(__import__("datetime").timezone.utc)'
        )
        changes_made = True

    # Handle `dt.datetime.utcnow()` pattern (import datetime as dt)
    if has_import_datetime_as_dt:
        if 'dt.datetime.utcnow()' in content:
            content = content.replace('dt.datetime.utcnow()', 'dt.datetime.now(dt.timezone.utc)')
            changes_made = True

    # Handle `datetime.datetime.utcnow()` pattern (import datetime)
    if has_import_datetime and not has_from_datetime_import:
        if 'datetime.datetime.utcnow()' in content:
            content = content.replace('datetime.datetime.utcnow()', 'datetime.datetime.now(datetime.timezone.utc)')
            changes_made = True

    # Handle `_dt.datetime.utcnow()` pattern
    if '_dt.datetime.utcnow()' in content:
        content = content.replace('_dt.datetime.utcnow()', '_dt.datetime.now(_dt.timezone.utc)')
        changes_made = True

    # Handle `from datetime import datetime` pattern -> datetime.utcnow()
    if has_from_datetime_import:
        # Need to check if timezone is imported
        has_timezone = 'timezone' in imported_names

        # Replace datetime.utcnow() but NOT datetime.datetime.utcnow() or dt.datetime.utcnow()
        # Use negative lookbehind to avoid matching module.datetime.utcnow()
        pattern = r'(?<![.\w])datetime\.utcnow\(\)'
        if re.search(pattern, content):
            if not has_timezone:
                # Add timezone to imports
                # Find the from datetime import line and add timezone
                def add_timezone_import(m):
                    line = m.group(0)
                    if 'timezone' in line:
                        return line
                    # Check if it's a parenthesized import
                    if '(' in line:
                        # Add before closing paren
                        return line
                    # Simple single-line import
                    return line.rstrip() + ', timezone'

                content = re.sub(r'from\s+datetime\s+import\s+[^(\n]+', add_timezone_import, content, count=1)
                has_timezone = True

            content = re.sub(pattern, 'datetime.now(timezone.utc)', content)
            changes_made = True

        # Also handle now.utcnow() - this is a weird pattern but exists in underdog_audit_trail.py
        if 'now.utcnow()' in content:
            if not has_timezone:
                content = re.sub(r'from\s+datetime\s+import\s+[^(\n]+',
                    lambda m: m.group(0).rstrip() + ', timezone' if 'timezone' not in m.group(0) else m.group(0),
                    content, count=1)
            content = content.replace('now.utcnow()', 'datetime.now(timezone.utc)')
            changes_made = True

    # Handle Timestamp.utcnow() (pandas)
    # run_custom_backtests.py uses pd.Timestamp.utcnow() - skip this, it's pandas not datetime

    if content != original:
        with open(filepath, 'w', encoding='utf-8', newline='') as f:
            f.write(content)
        return True
    return False


def main():
    base = os.path.dirname(os.path.abspath(__file__))

    # Get file list from grep results
    files = []
    for root, dirs, filenames in os.walk(base):
        # Skip hidden dirs, __pycache__, node_modules, .git
        dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ('__pycache__', 'node_modules', '.git', 'venv', 'env')]
        for fn in filenames:
            if fn.endswith('.py') and fn != '_fix_utcnow.py':
                full = os.path.join(root, fn)
                rel = os.path.relpath(full, base).replace('\\', '/')
                if rel in SKIP_FILES:
                    continue
                with open(full, 'r', encoding='utf-8', errors='replace') as f:
                    if 'utcnow()' in f.read():
                        files.append(full)

    print(f"Found {len(files)} files with utcnow()")

    fixed = []
    errors = []
    for fp in sorted(files):
        rel = os.path.relpath(fp, base).replace('\\', '/')
        try:
            if fix_file(fp):
                fixed.append(rel)
                print(f"  FIXED: {rel}")
            else:
                print(f"  SKIP (no change needed): {rel}")
        except Exception as e:
            errors.append((rel, str(e)))
            print(f"  ERROR: {rel}: {e}")

    print(f"\nFixed {len(fixed)} files")
    if errors:
        print(f"Errors in {len(errors)} files:")
        for f, e in errors:
            print(f"  {f}: {e}")


if __name__ == '__main__':
    main()
