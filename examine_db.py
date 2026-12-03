import sqlite3
conn = sqlite3.connect('data/triage.db')
cursor = conn.cursor()
cursor.execute('SELECT name FROM sqlite_master WHERE type="table"')
tables = cursor.fetchall()
print('Tables:', tables)
for table in tables:
    t = table[0]
    cursor.execute('SELECT * FROM ' + t + ' LIMIT 5')
    rows = cursor.fetchall()
    cursor.execute('PRAGMA table_info(' + t + ')')
    cols = cursor.fetchall()
    print('\n--- ' + t + ' ---')
    print('Columns:', [c[1] for c in cols])
    for row in rows:
        print(row)
conn.close()