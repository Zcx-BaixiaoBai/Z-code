# -*- coding: utf-8 -*-
import sqlite3, hashlib, base64, os
def _hash(pw):
    salt = os.urandom(16)
    key = hashlib.pbkdf2_hmac('sha256', pw.encode(), salt, 100000)
    return base64.b64encode(salt + key).decode()
con = sqlite3.connect('backend/zcode_enterprise.db')
cur = con.execute("SELECT username, is_active, length(password_hash) FROM users WHERE username='admin'")
print('BEFORE:', cur.fetchone())
new_hash = _hash('adminPass12')
con.execute("UPDATE users SET password_hash=?, is_active='1' WHERE username='admin'", (new_hash,))
con.commit()
cur = con.execute("SELECT username, is_active, length(password_hash) FROM users WHERE username='admin'")
print('AFTER:', cur.fetchone())
