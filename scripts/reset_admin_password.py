r"""Set a new password for an existing ADMIN account (run on your own PC only).

Passwords are stored as scrypt hashes, so an old password can never be read back.
This script asks for the admin phone and a new password (typing is hidden),
saves only the hash, and writes one line to the admin audit log.

    .\.venv\Scripts\Activate.ps1; $env:PYTHONPATH="src"
    python scripts/reset_admin_password.py
"""
from __future__ import annotations

import getpass
import sys

ADMIN_MIN = 10   # admins guard everything: longer than the farmer minimum


def main() -> int:
    from chashibondhu.web.db import connect, fetch_all
    from chashibondhu.web.passwords import hash_password
    from chashibondhu.web.repo_admin import _audit

    admins = fetch_all("SELECT id, full_name, phone FROM users WHERE role = 'admin' ORDER BY id")
    if not admins:
        print("No admin account exists in this database.")
        return 1
    print("Admin accounts:")
    for a in admins:
        print(f"  {a['phone']}  ({a['full_name']})")

    phone = input("Admin phone to reset: ").strip()
    match = [a for a in admins if a["phone"] == phone]
    if not match:
        print("That phone is not an admin account. Nothing changed.")
        return 1

    pw = getpass.getpass(f"New password (at least {ADMIN_MIN} characters, hidden): ")
    if len(pw) < ADMIN_MIN:
        print(f"Too short. Use at least {ADMIN_MIN} characters. Nothing changed.")
        return 1
    if getpass.getpass("Type it again: ") != pw:
        print("The two passwords are different. Nothing changed.")
        return 1

    uid = match[0]["id"]
    with connect() as conn:
        conn.execute("UPDATE users SET password_hash = %s WHERE id = %s AND role = 'admin'",
                     (hash_password(pw), uid))
        _audit(conn, uid, "admin.password_reset_cli", "user", uid)
    print("Done. Log in at /admin with this phone and the new password.")
    return 0


if __name__ == "__main__":
    try:
        code = main()
    finally:
        from chashibondhu.web.db import get_pool
        get_pool().close()        # stop pool threads cleanly
    sys.exit(code)
