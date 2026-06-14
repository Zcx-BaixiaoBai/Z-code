# -*- coding: utf-8 -*-
import sqlite3
con = sqlite3.connect('backend/zcode_enterprise.db')
cur = con.execute('SELECT id, username, display_name, password_hash FROM users')
for row in cur.fetchall():
    print(row)
print('---IDENTITIES---')
cur = con.execute('SELECT id, name FROM identities')
for row in cur.fetchall():
    print(row)

