-- Enable pgvector extension for AI embeddings
CREATE EXTENSION IF NOT EXISTS vector;

-- Create students table (from PDF requirements)
CREATE TABLE IF NOT EXISTS students (
    id SERIAL PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL,
    student_id TEXT UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create assignments table (from PDF requirements)
CREATE TABLE IF NOT EXISTS assignments (
    id SERIAL PRIMARY KEY,
    student_id INTEGER REFERENCES students(id),
    filename TEXT NOT NULL,
    original_text TEXT,
    topic TEXT,
    academic_level TEXT,
    word_count INTEGER,
    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create analysis_results table (from PDF requirements)
CREATE TABLE IF NOT EXISTS analysis_results (
    id SERIAL PRIMARY KEY,
    assignment_id INTEGER REFERENCES assignments(id),
    suggested_sources JSONB,
    plagiarism_score FLOAT,
    flagged_sections JSONB,
    research_suggestions TEXT,
    citation_recommendations TEXT,
    confidence_score FLOAT,
    analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create academic_sources table for RAG (from PDF requirements)
CREATE TABLE IF NOT EXISTS academic_sources (
    id SERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    authors TEXT,
    publication_year INTEGER,
    abstract TEXT,
    full_text TEXT,
    source_type TEXT, -- 'paper', 'textbook', 'course_material'
    embedding VECTOR(1536) -- for similarity search
);

-- Create indexes for better performance
CREATE INDEX IF NOT EXISTS idx_assignments_student_id ON assignments(student_id);
CREATE INDEX IF NOT EXISTS idx_analysis_results_assignment_id ON analysis_results(assignment_id);
CREATE INDEX IF NOT EXISTS idx_academic_sources_embedding ON academic_sources USING ivfflat (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS idx_academic_sources_year ON academic_sources(publication_year);

-- Insert sample academic sources for testing
INSERT INTO academic_sources (title, authors, publication_year, abstract, source_type) VALUES
('Machine Learning Fundamentals', 'John Smith, Alice Johnson', 2023, 'Comprehensive introduction to machine learning algorithms and applications.', 'textbook'),
('Deep Learning for Natural Language Processing', 'Robert Chen', 2022, 'Advanced techniques in NLP using transformer architectures.', 'research_paper'),
('Ethical Considerations in AI Development', 'Maria Garcia, David Kim', 2024, 'Discussion of ethical frameworks for responsible AI implementation.', 'research_paper');