# database_sqlite.py
import sqlite3
import hashlib
from pathlib import Path

def init_database():
    """Initialize SQLite database with required tables"""
    db_path = Path("academic_helper.db")
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Drop and recreate tables to ensure clean schema
    cursor.execute('DROP TABLE IF EXISTS analysis_results')
    cursor.execute('DROP TABLE IF EXISTS assignments') 
    cursor.execute('DROP TABLE IF EXISTS students')
    
    # Create students table WITH role column
    cursor.execute('''
        CREATE TABLE students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            full_name TEXT NOT NULL,
            student_id TEXT NOT NULL,
            role TEXT DEFAULT 'student',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Create assignments table
    cursor.execute('''
        CREATE TABLE assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER,
            filename TEXT,
            original_text TEXT,
            topic TEXT,
            academic_level TEXT,
            word_count INTEGER,
            uploaded_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students (id)
        )
    ''')
    
    # Create analysis_results table
    cursor.execute('''
        CREATE TABLE analysis_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            assignment_id INTEGER,
            suggested_sources TEXT,
            plagiarism_score REAL,
            flagged_sections TEXT,
            research_suggestions TEXT,
            citation_recommendations TEXT,
            confidence_score REAL,
            analyzed_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (assignment_id) REFERENCES assignments (id)
        )
    ''')
    
    conn.commit()
    conn.close()
    print("✅ SQLite database initialized with all tables (including role column)")

def get_password_hash(password: str) -> str:
    """Simple password hashing"""
    return hashlib.sha256(password.encode()).hexdigest()

def create_default_accounts():
    """Create default instructor and student accounts"""
    instructor_email = "instructor@academichelper.com"
    instructor_password = "instructor123"
    student_email = "student@academichelper.com" 
    student_password = "student123"
    
    try:
        conn = sqlite3.connect("academic_helper.db")
        cursor = conn.cursor()
        
        # Create instructor account
        cursor.execute("SELECT id FROM students WHERE email = ?", (instructor_email,))
        if not cursor.fetchone():
            password_hash = get_password_hash(instructor_password)
            cursor.execute(
                "INSERT INTO students (email, password_hash, full_name, student_id, role) VALUES (?, ?, ?, ?, ?)",
                (instructor_email, password_hash, "Default Instructor", "INST001", "instructor")
            )
            print("🎓 Instructor account created:")
            print(f"   📧 {instructor_email}")
            print(f"   🔑 {instructor_password}")
        
        # Create student account  
        cursor.execute("SELECT id FROM students WHERE email = ?", (student_email,))
        if not cursor.fetchone():
            password_hash = get_password_hash(student_password)
            cursor.execute(
                "INSERT INTO students (email, password_hash, full_name, student_id, role) VALUES (?, ?, ?, ?, ?)",
                (student_email, password_hash, "Test Student", "STU001", "student")
            )
            print("🎒 Student account created:")
            print(f"   📧 {student_email}") 
            print(f"   🔑 {student_password}")
            
        conn.commit()
        conn.close()
        
    except Exception as e:
        print(f"❌ Error creating accounts: {e}")

def show_all_users():
    """Display all users in the database"""
    try:
        conn = sqlite3.connect("academic_helper.db")
        cursor = conn.cursor()
        
        cursor.execute("SELECT email, full_name, role FROM students")
        users = cursor.fetchall()
        
        print("\n📊 Database Users:")
        for user in users:
            print(f"   {user[0]} - {user[1]} ({user[2]})")
            
        conn.close()
    except Exception as e:
        print(f"Error showing users: {e}")

if __name__ == "__main__":
    print("🚀 Setting up SQLite database with role support...")
    init_database()
    create_default_accounts()
    show_all_users()
    print("\n✅ Setup complete! You can now:")
    print("   1. Login as instructor: instructor@academichelper.com / instructor123")
    print("   2. Login as student: student@academichelper.com / student123")