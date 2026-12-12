import sys
import requests
import json
from pathlib import Path

def download_file_from_google_drive(id, destination):
    URL = "https://docs.google.com/uc?export=download"
    session = requests.Session()
    response = session.get(URL, params={'id': id}, stream=True)
    token = get_confirm_token(response)

    if token:
        params = {'id': id, 'confirm': token}
        response = session.get(URL, params=params, stream=True)

    save_response_content(response, destination)    

def get_confirm_token(response):
    for key, value in response.cookies.items():
        if key.startswith('download_warning'):
            return value
    return None

def save_response_content(response, destination):
    CHUNK_SIZE = 32768
    with open(destination, "wb") as f:
        for chunk in response.iter_content(CHUNK_SIZE):
            if chunk: # filter out keep-alive new chunks
                f.write(chunk)

def main():
    file_id = '1382R9RhGUFZZpuRsfi8BMKuv3yorOB9H'
    dest = Path('data/hotpot_100.json')
    dest.parent.mkdir(parents=True, exist_ok=True)
    
    print(f"Downloading from Google Drive ID: {file_id} ...")
    try:
        download_file_from_google_drive(file_id, dest)
        print(f"File downloaded successfully to {dest}")
        
        # Verify JSON
        content = dest.read_text(encoding='utf-8')
        data = json.loads(content)
        print(f"Loaded JSON containing {len(data)} items.")
        
        # Check first item schema
        if len(data) > 0:
            first_item = data[0]
            print("First item keys:", list(first_item.keys()))
            
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()
