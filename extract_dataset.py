import zipfile
import json
from pathlib import Path

def extract_and_convert():
    src_path = Path('data/hotpot_dev_distractor_v1.json')
    dest_path = Path('data/hotpot_100.json')
    
    # Read the JSON file directly
    print("Reading JSON file...")
    raw_data = json.loads(src_path.read_text(encoding='utf-8'))
    
    print(f"Total raw items available: {len(raw_data)}")
    
    # We will take the first 100 items
    subset = raw_data[:100]
    
    converted = []
    for item in subset:
        # Map difficulty (level in hotpotqa can be easy, medium, hard)
        difficulty = item.get("level", "medium")
        if difficulty not in ["easy", "medium", "hard"]:
            difficulty = "medium"
            
        # Map context
        context_chunks = []
        for title, sentences in item.get("context", []):
            text = " ".join(sentences).strip()
            context_chunks.append({
                "title": title,
                "text": text
            })
            
        converted.append({
            "qid": item["_id"],
            "difficulty": difficulty,
            "question": item["question"],
            "gold_answer": item["answer"],
            "context": context_chunks
        })
        
    print(f"Converted {len(converted)} items to QAExample schema.")
    
    # Write to target path
    dest_path.write_text(json.dumps(converted, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f"Successfully saved converted JSON to {dest_path}")

if __name__ == '__main__':
    extract_and_convert()
