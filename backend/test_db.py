import os
import sys
import asyncio
import sqlite3
from datetime import datetime, timedelta
from typing import List, Dict, Any
import uuid

# Add the current directory to Python path so we can import our modules
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from models import (
    UserCreate, UserInDB, AssignmentCreate, AssignmentInDB,
    AnalysisInDB, AssignmentStatus, FileType, AnalysisType,
    AcademicSource, PlagiarismMatch, WritingAnalysis, CitationAnalysis
)

class TestDatabase:
    """Test database implementation using SQLite for development and testing"""
    
    def __init__(self, db_path: str = "test_academic_helper.db"):
        self.db_path = db_path
        self.connection = None
        self._init_database()
    
    def _init_database(self):
        """Initialize database with required tables"""
        try:
            self.connection = sqlite3.connect(self.db_path)
            cursor = self.connection.cursor()
            
            # Enable foreign keys
            cursor.execute("PRAGMA foreign_keys = ON")
            
            # Create users table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    email TEXT UNIQUE NOT NULL,
                    hashed_password TEXT NOT NULL,
                    full_name TEXT NOT NULL,
                    student_id TEXT NOT NULL,
                    is_active BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_login TIMESTAMP
                )
            ''')
            
            # Create assignments table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS assignments (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    original_filename TEXT NOT NULL,
                    file_type TEXT NOT NULL,
                    file_size INTEGER NOT NULL,
                    status TEXT DEFAULT 'uploaded',
                    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    processed_at TIMESTAMP,
                    job_id TEXT,
                    storage_path TEXT,
                    FOREIGN KEY (user_id) REFERENCES users (id)
                )
            ''')
            
            # Create analyses table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS analyses (
                    id TEXT PRIMARY KEY,
                    assignment_id TEXT NOT NULL,
                    analysis_type TEXT NOT NULL,
                    status TEXT DEFAULT 'processing',
                    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    completed_at TIMESTAMP,
                    results TEXT,  -- JSON string of analysis results
                    error_message TEXT,
                    FOREIGN KEY (assignment_id) REFERENCES assignments (id)
                )
            ''')
            
            # Create academic_sources table (for caching/search)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS academic_sources (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    authors TEXT NOT NULL,  -- JSON array of authors
                    year INTEGER NOT NULL,
                    abstract TEXT,
                    source_type TEXT NOT NULL,
                    publisher TEXT,
                    url TEXT,
                    doi TEXT,
                    citation_count INTEGER,
                    embedding_vector BLOB,  -- For vector search
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Create user_sessions table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS user_sessions (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    access_token TEXT NOT NULL,
                    expires_at TIMESTAMP NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    is_active BOOLEAN DEFAULT TRUE,
                    FOREIGN KEY (user_id) REFERENCES users (id)
                )
            ''')
            
            self.connection.commit()
            print("✅ Database initialized successfully")
            
        except sqlite3.Error as e:
            print(f"❌ Database initialization failed: {e}")
            raise
    
    def close(self):
        """Close database connection"""
        if self.connection:
            self.connection.close()
            print("🔌 Database connection closed")
    
    # User operations
    def create_user(self, user_data: UserCreate) -> UserInDB:
        """Create a new user in the database"""
        try:
            cursor = self.connection.cursor()
            user_id = str(uuid.uuid4())
            
            cursor.execute('''
                INSERT INTO users (id, email, hashed_password, full_name, student_id)
                VALUES (?, ?, ?, ?, ?)
            ''', (
                user_id,
                user_data.email,
                user_data.password,  # In real app, this should be hashed
                user_data.full_name,
                user_data.student_id
            ))
            
            self.connection.commit()
            
            return UserInDB(
                id=user_id,
                email=user_data.email,
                hashed_password=user_data.password,
                full_name=user_data.full_name,
                student_id=user_data.student_id,
                created_at=datetime.utcnow(),
                is_active=True
            )
            
        except sqlite3.IntegrityError:
            raise ValueError("User with this email already exists")
        except sqlite3.Error as e:
            raise Exception(f"Failed to create user: {e}")
    
    def get_user_by_email(self, email: str) -> UserInDB:
        """Get user by email"""
        try:
            cursor = self.connection.cursor()
            cursor.execute('''
                SELECT id, email, hashed_password, full_name, student_id, is_active, created_at, last_login
                FROM users WHERE email = ?
            ''', (email,))
            
            row = cursor.fetchone()
            if not row:
                return None
            
            return UserInDB(
                id=row[0],
                email=row[1],
                hashed_password=row[2],
                full_name=row[3],
                student_id=row[4],
                is_active=bool(row[5]),
                created_at=datetime.fromisoformat(row[6]) if row[6] else None,
                last_login=datetime.fromisoformat(row[7]) if row[7] else None
            )
            
        except sqlite3.Error as e:
            raise Exception(f"Failed to get user: {e}")
    
    def update_user_last_login(self, user_id: str):
        """Update user's last login timestamp"""
        try:
            cursor = self.connection.cursor()
            cursor.execute('''
                UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = ?
            ''', (user_id,))
            self.connection.commit()
        except sqlite3.Error as e:
            print(f"Failed to update last login: {e}")
    
    # Assignment operations
    def create_assignment(self, assignment_data: AssignmentCreate) -> AssignmentInDB:
        """Create a new assignment record"""
        try:
            cursor = self.connection.cursor()
            assignment_id = str(uuid.uuid4())
            job_id = str(uuid.uuid4())[:8]
            
            cursor.execute('''
                INSERT INTO assignments (id, user_id, filename, original_filename, file_type, file_size, job_id)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                assignment_id,
                assignment_data.user_id,
                assignment_data.filename,
                assignment_data.original_filename,
                assignment_data.file_type.value,
                assignment_data.file_size,
                job_id
            ))
            
            self.connection.commit()
            
            return AssignmentInDB(
                id=assignment_id,
                user_id=assignment_data.user_id,
                filename=assignment_data.filename,
                original_filename=assignment_data.original_filename,
                file_type=assignment_data.file_type,
                file_size=assignment_data.file_size,
                status=AssignmentStatus.UPLOADED,
                uploaded_at=datetime.utcnow(),
                job_id=job_id
            )
            
        except sqlite3.Error as e:
            raise Exception(f"Failed to create assignment: {e}")
    
    def get_assignment(self, assignment_id: str) -> AssignmentInDB:
        """Get assignment by ID"""
        try:
            cursor = self.connection.cursor()
            cursor.execute('''
                SELECT id, user_id, filename, original_filename, file_type, file_size, 
                       status, uploaded_at, processed_at, job_id, storage_path
                FROM assignments WHERE id = ?
            ''', (assignment_id,))
            
            row = cursor.fetchone()
            if not row:
                return None
            
            return AssignmentInDB(
                id=row[0],
                user_id=row[1],
                filename=row[2],
                original_filename=row[3],
                file_type=FileType(row[4]),
                file_size=row[5],
                status=AssignmentStatus(row[6]),
                uploaded_at=datetime.fromisoformat(row[7]) if row[7] else None,
                processed_at=datetime.fromisoformat(row[8]) if row[8] else None,
                job_id=row[9],
                storage_path=row[10]
            )
            
        except sqlite3.Error as e:
            raise Exception(f"Failed to get assignment: {e}")
    
    def update_assignment_status(self, assignment_id: str, status: AssignmentStatus):
        """Update assignment status"""
        try:
            cursor = self.connection.cursor()
            processed_at = datetime.utcnow() if status == AssignmentStatus.COMPLETED else None
            
            cursor.execute('''
                UPDATE assignments 
                SET status = ?, processed_at = ? 
                WHERE id = ?
            ''', (status.value, processed_at, assignment_id))
            
            self.connection.commit()
        except sqlite3.Error as e:
            raise Exception(f"Failed to update assignment status: {e}")
    
    def get_user_assignments(self, user_id: str) -> List[AssignmentInDB]:
        """Get all assignments for a user"""
        try:
            cursor = self.connection.cursor()
            cursor.execute('''
                SELECT id, user_id, filename, original_filename, file_type, file_size, 
                       status, uploaded_at, processed_at, job_id, storage_path
                FROM assignments 
                WHERE user_id = ?
                ORDER BY uploaded_at DESC
            ''', (user_id,))
            
            assignments = []
            for row in cursor.fetchall():
                assignments.append(AssignmentInDB(
                    id=row[0],
                    user_id=row[1],
                    filename=row[2],
                    original_filename=row[3],
                    file_type=FileType(row[4]),
                    file_size=row[5],
                    status=AssignmentStatus(row[6]),
                    uploaded_at=datetime.fromisoformat(row[7]) if row[7] else None,
                    processed_at=datetime.fromisoformat(row[8]) if row[8] else None,
                    job_id=row[9],
                    storage_path=row[10]
                ))
            
            return assignments
            
        except sqlite3.Error as e:
            raise Exception(f"Failed to get user assignments: {e}")
    
    # Analysis operations
    def create_analysis(self, analysis_data: AnalysisInDB) -> AnalysisInDB:
        """Create a new analysis record"""
        try:
            cursor = self.connection.cursor()
            analysis_id = str(uuid.uuid4())
            
            # Convert results dict to JSON string
            results_json = None
            if analysis_data.results:
                import json
                results_json = json.dumps(analysis_data.results)
            
            cursor.execute('''
                INSERT INTO analyses (id, assignment_id, analysis_type, status, results, error_message)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                analysis_id,
                analysis_data.assignment_id,
                analysis_data.analysis_type.value,
                analysis_data.status.value,
                results_json,
                analysis_data.error_message
            ))
            
            self.connection.commit()
            
            return AnalysisInDB(
                id=analysis_id,
                assignment_id=analysis_data.assignment_id,
                analysis_type=analysis_data.analysis_type,
                status=analysis_data.status,
                started_at=analysis_data.started_at,
                results=analysis_data.results,
                error_message=analysis_data.error_message
            )
            
        except sqlite3.Error as e:
            raise Exception(f"Failed to create analysis: {e}")
    
    def get_analysis_by_assignment(self, assignment_id: str) -> List[AnalysisInDB]:
        """Get all analyses for an assignment"""
        try:
            cursor = self.connection.cursor()
            cursor.execute('''
                SELECT id, assignment_id, analysis_type, status, started_at, 
                       completed_at, results, error_message
                FROM analyses 
                WHERE assignment_id = ?
                ORDER BY started_at DESC
            ''', (assignment_id,))
            
            analyses = []
            for row in cursor.fetchall():
                # Parse results JSON back to dict
                results_dict = None
                if row[6]:
                    import json
                    results_dict = json.loads(row[6])
                
                analyses.append(AnalysisInDB(
                    id=row[0],
                    assignment_id=row[1],
                    analysis_type=AnalysisType(row[2]),
                    status=AssignmentStatus(row[3]),
                    started_at=datetime.fromisoformat(row[4]) if row[4] else None,
                    completed_at=datetime.fromisoformat(row[5]) if row[5] else None,
                    results=results_dict,
                    error_message=row[7]
                ))
            
            return analyses
            
        except sqlite3.Error as e:
            raise Exception(f"Failed to get analyses: {e}")
    
    # Test data generation
    def create_test_data(self):
        """Create test data for development"""
        try:
            print("🧪 Creating test data...")
            
            # Create test users
            test_users = [
                UserCreate(
                    email="student@university.edu",
                    password="password123",
                    full_name="John Student",
                    student_id="S12345"
                ),
                UserCreate(
                    email="researcher@academic.edu",
                    password="research123",
                    full_name="Dr. Jane Researcher",
                    student_id="R67890"
                )
            ]
            
            created_users = []
            for user_data in test_users:
                try:
                    user = self.create_user(user_data)
                    created_users.append(user)
                    print(f"✅ Created user: {user.email}")
                except ValueError as e:
                    print(f"⚠️ User {user_data.email} already exists")
                    user = self.get_user_by_email(user_data.email)
                    if user:
                        created_users.append(user)
            
            # Create test assignments
            for user in created_users:
                assignment_data = AssignmentCreate(
                    user_id=user.id,
                    filename=f"assignment_{user.student_id}.pdf",
                    original_filename=f"my_assignment.pdf",
                    file_type=FileType.PDF,
                    file_size=1024000  # 1MB
                )
                
                assignment = self.create_assignment(assignment_data)
                print(f"✅ Created assignment: {assignment.filename} for {user.email}")
                
                # Create test analysis
                analysis_data = AnalysisInDB(
                    assignment_id=assignment.id,
                    analysis_type=AnalysisType.PLAGIARISM_CHECK,
                    status=AssignmentStatus.COMPLETED,
                    results={
                        "plagiarism_score": 5.2,
                        "suggested_sources": [
                            {
                                "title": "Machine Learning Fundamentals",
                                "authors": ["Smith, J.", "Johnson, A."],
                                "year": 2023,
                                "relevance_score": 0.92
                            }
                        ]
                    }
                )
                
                analysis = self.create_analysis(analysis_data)
                print(f"✅ Created analysis: {analysis.id}")
            
            print("🎉 Test data creation completed!")
            
        except Exception as e:
            print(f"❌ Failed to create test data: {e}")
    
    # Database statistics
    def get_database_stats(self) -> Dict[str, Any]:
        """Get database statistics"""
        try:
            cursor = self.connection.cursor()
            
            stats = {}
            
            # Count users
            cursor.execute("SELECT COUNT(*) FROM users")
            stats['total_users'] = cursor.fetchone()[0]
            
            # Count assignments
            cursor.execute("SELECT COUNT(*) FROM assignments")
            stats['total_assignments'] = cursor.fetchone()[0]
            
            # Count analyses
            cursor.execute("SELECT COUNT(*) FROM analyses")
            stats['total_analyses'] = cursor.fetchone()[0]
            
            # Assignment status distribution
            cursor.execute('''
                SELECT status, COUNT(*) 
                FROM assignments 
                GROUP BY status
            ''')
            stats['assignment_status'] = dict(cursor.fetchall())
            
            # Analysis status distribution
            cursor.execute('''
                SELECT status, COUNT(*) 
                FROM analyses 
                GROUP BY status
            ''')
            stats['analysis_status'] = dict(cursor.fetchall())
            
            return stats
            
        except sqlite3.Error as e:
            raise Exception(f"Failed to get database stats: {e}")


# Test functions
def run_database_tests():
    """Run comprehensive database tests"""
    print("🚀 Starting database tests...")
    
    # Initialize database
    db = TestDatabase()
    
    try:
        # Test 1: Database initialization
        print("\n📊 Test 1: Database Statistics")
        stats = db.get_database_stats()
        print(f"   Total users: {stats['total_users']}")
        print(f"   Total assignments: {stats['total_assignments']}")
        print(f"   Total analyses: {stats['total_analyses']}")
        
        # Test 2: Create test data
        print("\n🧪 Test 2: Creating test data")
        db.create_test_data()
        
        # Test 3: Verify test data
        print("\n✅ Test 3: Verifying test data")
        stats_after = db.get_database_stats()
        print(f"   Total users: {stats_after['total_users']}")
        print(f"   Total assignments: {stats_after['total_assignments']}")
        print(f"   Total analyses: {stats_after['total_analyses']}")
        
        # Test 4: User operations
        print("\n👤 Test 4: User operations")
        user = db.get_user_by_email("student@university.edu")
        if user:
            print(f"   Found user: {user.full_name} ({user.email})")
            assignments = db.get_user_assignments(user.id)
            print(f"   User has {len(assignments)} assignments")
        
        # Test 5: Assignment operations
        print("\n📄 Test 5: Assignment operations")
        if assignments:
            assignment = assignments[0]
            print(f"   Assignment: {assignment.filename} - Status: {assignment.status}")
            
            # Update status
            db.update_assignment_status(assignment.id, AssignmentStatus.COMPLETED)
            updated_assignment = db.get_assignment(assignment.id)
            print(f"   Updated status: {updated_assignment.status}")
        
        # Test 6: Analysis operations
        print("\n🔍 Test 6: Analysis operations")
        if assignments:
            analyses = db.get_analysis_by_assignment(assignments[0].id)
            print(f"   Found {len(analyses)} analyses")
            for analysis in analyses:
                print(f"   Analysis: {analysis.analysis_type} - {analysis.status}")
        
        print("\n🎉 All tests completed successfully!")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
    
    finally:
        db.close()


if __name__ == "__main__":
    # Run the tests
    run_database_tests()