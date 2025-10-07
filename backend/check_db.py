import sqlite3

conn = sqlite3.connect("academic_helper.db")
cursor = conn.cursor()

print("✅ Connected to database!")
print("Tables:")
cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
tables = cursor.fetchall()
for t in tables:
    print("-", t[0])

print("\n--- Sample Data ---")
for table in tables:
    print(f"\nTable: {table[0]}")
    for row in cursor.execute(f"SELECT * FROM {table[0]} LIMIT 3;"):
        print(row)

conn.close()
