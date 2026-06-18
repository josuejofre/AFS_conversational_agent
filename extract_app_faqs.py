import json
import re

with open(".afs_kb_cache.json", "r", encoding="utf-8") as f:
    data = json.load(f)

queries = [
    "trocar", "troca de família", "viajar com", "devolver", "dormir", "quarto", "compartilhar"
]

with open("app_faqs_answers.txt", "w", encoding="utf-8") as out:
    for q in queries:
        out.write(f"\n=========================================\nQUERY: {q}\n=========================================\n")
        matches = []
        for file_path, file_data in data.items():
            filename = file_data.get("relative_path", file_path)
            for chunk in file_data.get("chunks", []):
                content = chunk.get("content", "")
                if re.search(r'\b' + re.escape(q) + r'|' + re.escape(q)[:-1] if q.endswith('r') else q, content, re.IGNORECASE):
                    matches.append((filename, content))
        for filename, content in matches[:5]:
            out.write(f"FILE: {filename}\n")
            out.write(content)
            out.write("\n-----------------------------------------\n")
