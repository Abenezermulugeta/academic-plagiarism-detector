import requests
import json

def test_embeddings():
    print("?? Testing Vector Embeddings Generation...")
    
    # Authenticate
    auth_response = requests.post("http://localhost:8000/auth/token", data={
        "username": "student@example.com",
        "password": "password123"
    })
    
    if auth_response.status_code != 200:
        print("? Authentication failed")
        return
    
    token = auth_response.json().get("access_token")
    headers = {"Authorization": f"Bearer {token}"}
    
    # Upload a document that should generate embeddings
    test_content = """
    Artificial Intelligence (AI) refers to the simulation of human intelligence in machines. 
    Machine Learning (ML) is a subset of AI that enables computers to learn without explicit programming.
    Deep Learning uses neural networks with multiple layers to analyze various factors.
    Natural Language Processing (NLP) allows computers to understand and generate human language.
    """
    
    files = {"file": ("ai_concepts.txt", test_content)}
    response = requests.post("http://localhost:8000/upload", files=files, headers=headers)
    
    if response.status_code == 200:
        print("? Document uploaded successfully")
        document_id = response.json().get("document_id")
        
        # Check if embeddings were stored in database
        from sqlalchemy import create_engine, text
        engine = create_engine("sqlite:///./academic_helper.db")
        with engine.connect() as conn:
            result = conn.execute(text(
                "SELECT id, title, embedding FROM academic_sources WHERE id = :id"
            ), {"id": document_id})
            row = result.fetchone()
            
            if row and row[2]:  # Check if embedding exists
                print(f"? Embedding generated: {len(row[2])} dimensions")
            else:
                print("? No embedding found in database")
    else:
        print(f"? Upload failed: {response.status_code}")

if __name__ == "__main__":
    test_embeddings()
