from pathlib import Path

def save_raw_json(raw_json, file_path):
    file_path = Path(file_path)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    with file_path.open("x", encoding="utf-8") as file:
        file.write(raw_json)
    return file_path
 
def read_raw_json(file_path) : 
    file_path = Path(file_path)
    return file_path.read_text(encoding="utf-8")
