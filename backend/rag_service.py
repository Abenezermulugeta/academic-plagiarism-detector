import sqlite3
import json
from typing import List, Dict, Any, Optional
import hashlib
import os
import requests
import numpy as np
from datetime import datetime

class RAGService:
    def __init__(self, db_path: str = "academic_helper.db"):
        """Initialize the database connection"""
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.openai_api_key = os.getenv("OPENAI_API_KEY")

    def init_database(self):
        """Initialize SQLite database tables with enhanced schema"""
        with self.conn:
            # Students table
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS students (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    full_name TEXT NOT NULL,
                    student_id TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Instructors table with department
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS instructors (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    full_name TEXT NOT NULL,
                    department TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Assignments table with enhanced fields
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS assignments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER REFERENCES students(id),
                    filename TEXT NOT NULL,
                    original_text TEXT,
                    file_path TEXT,
                    topic TEXT,
                    academic_level TEXT,
                    word_count INTEGER,
                    status TEXT DEFAULT 'uploaded',
                    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Analysis results table with JSONB-like fields
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS analysis_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    assignment_id INTEGER REFERENCES assignments(id),
                    suggested_sources TEXT,  -- JSON stored as TEXT in SQLite
                    plagiarism_score REAL DEFAULT 0.0,
                    flagged_sections TEXT,   -- JSON stored as TEXT
                    research_suggestions TEXT,
                    citation_recommendations TEXT,
                    confidence_score REAL DEFAULT 0.0,
                    analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Academic sources table with embeddings (simulated for SQLite)
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS academic_sources (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    authors TEXT NOT NULL,
                    publication_year INTEGER,
                    abstract TEXT,
                    full_text TEXT,
                    source_type TEXT,
                    embedding BLOB,  -- Store embeddings as BLOB in SQLite
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Create indexes for better performance
            self.conn.execute("CREATE INDEX IF NOT EXISTS idx_sources_title ON academic_sources(title)")
            self.conn.execute("CREATE INDEX IF NOT EXISTS idx_sources_abstract ON academic_sources(abstract)")
            self.conn.execute("CREATE INDEX IF NOT EXISTS idx_assignments_student ON assignments(student_id)")
            self.conn.execute("CREATE INDEX IF NOT EXISTS idx_analysis_assignment ON analysis_results(assignment_id)")

        print("✅ SQLite database initialized successfully!")

    def populate_sample_data(self):
        """Populate database with comprehensive sample academic sources"""
        sample_sources = [
            {
                "title": "Machine Learning Fundamentals",
                "authors": "Smith, J.; Johnson, A.",
                "publication_year": 2023,
                "abstract": "Comprehensive guide to machine learning basics and algorithms including supervised and unsupervised learning techniques.",
                "full_text": "This textbook covers fundamental machine learning concepts...",
                "source_type": "textbook"
            },
            {
                "title": "Deep Learning in Computer Vision",
                "authors": "Brown, K.; Davis, M.",
                "publication_year": 2022,
                "abstract": "Advanced techniques for computer vision using deep learning architectures like CNNs and transformers.",
                "full_text": "Deep learning has revolutionized computer vision applications...",
                "source_type": "research_paper"
            },
            {
                "title": "Natural Language Processing with Transformers",
                "authors": "Wilson, R.; Lee, S.",
                "publication_year": 2023,
                "abstract": "Modern approaches to NLP using transformer architectures and attention mechanisms.",
                "full_text": "Transformers have become the dominant architecture for NLP tasks...",
                "source_type": "research_paper"
            },
            {
                "title": "Data Structures and Algorithm Analysis",
                "authors": "Miller, T.; Chen, L.",
                "publication_year": 2021,
                "abstract": "Fundamental data structures and algorithm analysis with complexity analysis and practical implementations.",
                "full_text": "Understanding data structures is essential for efficient algorithm design...",
                "source_type": "textbook"
            },
            {
                "title": "Computer Networks: Principles and Protocols",
                "authors": "Garcia, P.; Martinez, S.",
                "publication_year": 2022,
                "abstract": "Comprehensive overview of computer networking principles, protocols, and architecture.",
                "full_text": "Computer networks form the backbone of modern digital communication...",
                "source_type": "textbook"
            },
            {
                "title": "Artificial Intelligence Ethics and Society",
                "authors": "Taylor, M.; Anderson, R.",
                "publication_year": 2023,
                "abstract": "Ethical considerations and societal impacts of artificial intelligence systems.",
                "full_text": "As AI systems become more pervasive, ethical considerations...",
                "source_type": "research_paper"
            },
            {
                "title": "Cloud Computing Architecture",
                "authors": "Williams, B.; Thompson, K.",
                "publication_year": 2022,
                "abstract": "Design patterns and architectures for scalable cloud computing systems.",
                "full_text": "Cloud computing has transformed how organizations deploy applications...",
                "source_type": "textbook"
            }
        ]

        cursor = self.conn.cursor()
        for source in sample_sources:
            # Generate simple embedding simulation for SQLite
            embedding = self._generate_simple_embedding(source["title"] + " " + source["abstract"])
            
            cursor.execute("""
                INSERT OR IGNORE INTO academic_sources 
                (title, authors, publication_year, abstract, full_text, source_type, embedding)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                source["title"], 
                source["authors"], 
                source["publication_year"],
                source["abstract"],
                source["full_text"],
                source["source_type"],
                embedding
            ))
        
        self.conn.commit()
        print(f"✅ {len(sample_sources)} sample academic sources populated successfully!")

    def _generate_simple_embedding(self, text: str) -> bytes:
        """Generate a simple embedding simulation for SQLite"""
        # In a real implementation, you'd use OpenAI embeddings
        # This is a simplified version for SQLite compatibility
        text_lower = text.lower()
        embedding = []
        
        # Simple feature extraction based on common academic terms
        features = {
            'machine_learning': 1.0 if any(term in text_lower for term in ['machine learning', 'ml', 'ai']) else 0.0,
            'deep_learning': 1.0 if any(term in text_lower for term in ['deep learning', 'neural network', 'cnn']) else 0.0,
            'nlp': 1.0 if any(term in text_lower for term in ['natural language', 'nlp', 'transformer']) else 0.0,
            'computer_vision': 1.0 if any(term in text_lower for term in ['computer vision', 'image processing']) else 0.0,
            'data_structures': 1.0 if any(term in text_lower for term in ['data structure', 'algorithm']) else 0.0,
            'networking': 1.0 if any(term in text_lower for term in ['network', 'protocol', 'cloud']) else 0.0,
            'ethics': 1.0 if any(term in text_lower for term in ['ethics', 'societal', 'impact']) else 0.0,
        }
        
        embedding = list(features.values())
        return json.dumps(embedding).encode('utf-8')

    def search_sources(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Enhanced search for academic sources with simple similarity scoring"""
        cursor = self.conn.cursor()
        
        # First, try keyword-based search
        cursor.execute("""
            SELECT id, title, authors, publication_year, abstract, source_type, embedding
            FROM academic_sources 
            WHERE title LIKE ? OR abstract LIKE ? OR authors LIKE ?
            LIMIT ?
        """, (f'%{query}%', f'%{query}%', f'%{query}%', top_k * 2))

        results = []
        for row in cursor.fetchall():
            # Calculate simple similarity score
            similarity_score = self._calculate_similarity(query, row)
            
            results.append({
                'id': row['id'],
                'title': row['title'],
                'authors': row['authors'],
                'publication_year': row['publication_year'],
                'abstract': row['abstract'],
                'source_type': row['source_type'],
                'similarity_score': similarity_score
            })

        # Sort by similarity score and return top_k
        results.sort(key=lambda x: x['similarity_score'], reverse=True)
        return results[:top_k]

    def _calculate_similarity(self, query: str, source_row) -> float:
        """Calculate similarity between query and source using simple cosine similarity"""
        try:
            query_embedding = self._generate_simple_embedding(query)
            query_vec = np.array(json.loads(query_embedding.decode('utf-8')))
            
            if source_row['embedding']:
                source_vec = np.array(json.loads(source_row['embedding'].decode('utf-8')))
                
                # Cosine similarity
                dot_product = np.dot(query_vec, source_vec)
                query_norm = np.linalg.norm(query_vec)
                source_norm = np.linalg.norm(source_vec)
                
                if query_norm > 0 and source_norm > 0:
                    return dot_product / (query_norm * source_norm)
            
            # Fallback: keyword matching score
            text_to_search = f"{source_row['title']} {source_row['abstract']} {source_row['authors']}".lower()
            query_terms = query.lower().split()
            matches = sum(1 for term in query_terms if term in text_to_search)
            return matches / len(query_terms) if query_terms else 0.0
            
        except Exception:
            return 0.0

    def store_assignment(self, student_id: int, filename: str, original_text: str, file_path: str = None) -> int:
        """Store assignment and return assignment ID with enhanced metadata"""
        cursor = self.conn.cursor()
        
        # Basic text analysis
        word_count = len(original_text.split())
        
        # Try to extract topic from first few sentences
        topic = self._extract_topic(original_text)
        
        cursor.execute("""
            INSERT INTO assignments 
            (student_id, filename, original_text, file_path, word_count, topic, status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (student_id, filename, original_text, file_path, word_count, topic, 'uploaded'))
        
        assignment_id = cursor.lastrowid
        self.conn.commit()
        print(f"✅ Assignment stored successfully with ID {assignment_id}")
        return assignment_id

    def _extract_topic(self, text: str) -> str:
        """Extract potential topic from assignment text"""
        # Simple topic extraction - first sentence or first 50 chars
        sentences = text.split('.')
        if sentences:
            topic = sentences[0].strip()
            if len(topic) > 50:
                topic = topic[:50] + "..."
            return topic
        return "Unknown Topic"

    def store_analysis_results(self, assignment_id: int, analysis_data: Dict[str, Any]) -> int:
        """Store analysis results in the database"""
        cursor = self.conn.cursor()
        
        cursor.execute("""
            INSERT INTO analysis_results 
            (assignment_id, suggested_sources, plagiarism_score, flagged_sections, 
             research_suggestions, citation_recommendations, confidence_score)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            assignment_id,
            json.dumps(analysis_data.get('suggested_sources', [])),
            analysis_data.get('plagiarism_score', 0.0),
            json.dumps(analysis_data.get('flagged_sections', [])),
            analysis_data.get('research_suggestions', ''),
            analysis_data.get('citation_recommendations', ''),
            analysis_data.get('confidence_score', 0.0)
        ))
        
        analysis_id = cursor.lastrowid
        
        # Update assignment status
        cursor.execute("""
            UPDATE assignments SET status = 'analyzed' WHERE id = ?
        """, (assignment_id,))
        
        self.conn.commit()
        print(f"✅ Analysis results stored successfully for assignment {assignment_id}")
        return analysis_id

    def get_analysis_results(self, analysis_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve analysis results by ID"""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT * FROM analysis_results WHERE id = ?
        """, (analysis_id,))
        
        row = cursor.fetchone()
        if not row:
            return None
            
        return {
            'id': row['id'],
            'assignment_id': row['assignment_id'],
            'suggested_sources': json.loads(row['suggested_sources']) if row['suggested_sources'] else [],
            'plagiarism_score': row['plagiarism_score'],
            'flagged_sections': json.loads(row['flagged_sections']) if row['flagged_sections'] else [],
            'research_suggestions': row['research_suggestions'],
            'citation_recommendations': row['citation_recommendations'],
            'confidence_score': row['confidence_score'],
            'analyzed_at': row['analyzed_at']
        }

    def get_assignment_analysis(self, assignment_id: int) -> Optional[Dict[str, Any]]:
        """Get analysis for a specific assignment"""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT a.*, ar.* 
            FROM assignments a
            LEFT JOIN analysis_results ar ON a.id = ar.assignment_id
            WHERE a.id = ?
        """, (assignment_id,))
        
        row = cursor.fetchone()
        if not row:
            return None
            
        return {
            'assignment': {
                'id': row['id'],
                'filename': row['filename'],
                'topic': row['topic'],
                'academic_level': row['academic_level'],
                'word_count': row['word_count'],
                'uploaded_at': row['uploaded_at'],
                'status': row['status']
            },
            'analysis': {
                'suggested_sources': json.loads(row['suggested_sources']) if row['suggested_sources'] else [],
                'plagiarism_score': row['plagiarism_score'],
                'flagged_sections': json.loads(row['flagged_sections']) if row['flagged_sections'] else [],
                'research_suggestions': row['research_suggestions'],
                'citation_recommendations': row['citation_recommendations'],
                'confidence_score': row['confidence_score'],
                'analyzed_at': row['analyzed_at']
            } if row['suggested_sources'] else None
        }

    def register_instructor(self, email: str, password: str, full_name: str, department: str = None):
        """Register a new instructor"""
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        cursor = self.conn.cursor()
        try:
            cursor.execute("""
                INSERT INTO instructors (email, password_hash, full_name, department)
                VALUES (?, ?, ?, ?)
            """, (email, password_hash, full_name, department))
            self.conn.commit()
            return {"message": "Instructor registered successfully!"}
        except sqlite3.IntegrityError:
            return {"error": "Email already exists!"}

    def add_academic_source(self, title: str, authors: str, publication_year: int, 
                          abstract: str, full_text: str, source_type: str) -> int:
        """Add a new academic source to the database"""
        cursor = self.conn.cursor()
        embedding = self._generate_simple_embedding(title + " " + abstract)
        
        cursor.execute("""
            INSERT INTO academic_sources 
            (title, authors, publication_year, abstract, full_text, source_type, embedding)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (title, authors, publication_year, abstract, full_text, source_type, embedding))
        
        source_id = cursor.lastrowid
        self.conn.commit()
        return source_id

    def get_student_assignments(self, student_email: str) -> List[Dict[str, Any]]:
        """Get all assignments for a student"""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT a.*, ar.plagiarism_score, ar.confidence_score
            FROM assignments a
            LEFT JOIN analysis_results ar ON a.id = ar.assignment_id
            WHERE a.student_id = (SELECT id FROM students WHERE email = ?)
            ORDER BY a.uploaded_at DESC
        """, (student_email,))
        
        assignments = []
        for row in cursor.fetchall():
            assignments.append({
                'id': row['id'],
                'filename': row['filename'],
                'topic': row['topic'],
                'word_count': row['word_count'],
                'status': row['status'],
                'uploaded_at': row['uploaded_at'],
                'plagiarism_score': row['plagiarism_score'],
                'confidence_score': row['confidence_score']
            })
        
        return assignments

    def close(self):
        """Close database connection"""
        if self.conn:
            self.conn.close()

# Global instance for easy access
rag_service = RAGService()

if __name__ == "__main__":
    rag_service.init_database()
    rag_service.populate_sample_data()
    print("✅ RAG Service initialized and ready!")