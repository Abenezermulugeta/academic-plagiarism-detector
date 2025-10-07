#!/usr/bin/env python3
"""
Utility script to import sample academic sources into the database
"""

import json
import sqlite3
import sys
import os

def import_sources(db_path: str, sources_file: str):
    """Import academic sources from JSON file into database"""
    
    # Read the JSON file
    with open(sources_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    sources = data.get('academic_sources', [])
    
    # Connect to database
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Clear existing data (optional)
    cursor.execute("DELETE FROM academic_sources")
    
    # Insert sources
    for source in sources:
        cursor.execute("""
            INSERT INTO academic_sources 
            (title, authors, publication_year, abstract, full_text, source_type, keywords)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            source['title'],
            source['authors'],
            source['publication_year'],
            source['abstract'],
            source.get('full_text', ''),
            source['source_type'],
            source.get('keywords', '')
        ))
    
    conn.commit()
    conn.close()
    
    print(f"✅ Successfully imported {len(sources)} academic sources into database")

def export_sources(db_path: str, output_file: str):
    """Export academic sources from database to JSON file"""
    
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM academic_sources")
    sources = cursor.fetchall()
    
    export_data = {
        "academic_sources": [],
        "metadata": {
            "total_sources": len(sources),
            "exported_at": "2024-01-15T10:00:00Z",
            "version": "1.0.0"
        }
    }
    
    for source in sources:
        export_data["academic_sources"].append({
            "id": source['id'],
            "title": source['title'],
            "authors": source['authors'],
            "publication_year": source['publication_year'],
            "abstract": source['abstract'],
            "full_text": source['full_text'],
            "source_type": source['source_type'],
            "keywords": source.get('keywords', '')
        })
    
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(export_data, f, indent=2, ensure_ascii=False)
    
    conn.close()
    print(f"✅ Successfully exported {len(sources)} academic sources to {output_file}")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python import_sources.py <db_path> <sources_json_file>")
        print("Example: python import_sources.py ../academic_helper.db sample_academic_sources.json")
        sys.exit(1)
    
    db_path = sys.argv[1]
    sources_file = sys.argv[2]
    
    if not os.path.exists(db_path):
        print(f"❌ Database file {db_path} not found")
        sys.exit(1)
    
    if not os.path.exists(sources_file):
        print(f"❌ Sources file {sources_file} not found")
        sys.exit(1)
    
    import_sources(db_path, sources_file)