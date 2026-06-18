import os
import json
import time
import re
import fitz  # PyMuPDF
import docx  # python-docx

class DocumentProcessor:
    def __init__(self, base_dir, cache_file=".afs_kb_cache.json", chunk_size=1000, chunk_overlap=200):
        self.base_dir = os.path.abspath(base_dir)
        self.cache_file = os.path.join(self.base_dir, cache_file)
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def get_all_supported_files(self):
        """Scans base_dir and subdirectories for supported document files."""
        supported_extensions = ('.pdf', '.docx', '.txt', '.md')
        document_files = []
        
        for root, _, files in os.walk(self.base_dir):
            for file in files:
                # Ignore temporary/lock files (e.g. ~$Doc.docx)
                if file.startswith("~$") or file.startswith("."):
                    continue
                if file.lower().endswith(supported_extensions):
                    full_path = os.path.join(root, file)
                    document_files.append(full_path)
                    
        return document_files

    def extract_text_from_pdf(self, file_path):
        """Extracts text from a PDF file using PyMuPDF."""
        text_content = []
        try:
            doc = fitz.open(file_path)
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                page_text = page.get_text()
                if page_text:
                    text_content.append(f"--- Página {page_num + 1} ---\n{page_text}")
            doc.close()
        except Exception as e:
            print(f"Erro ao extrair PDF {file_path}: {e}")
        return "\n".join(text_content)

    def extract_text_from_docx(self, file_path):
        """Extracts text from a DOCX file using python-docx."""
        text_content = []
        try:
            doc = docx.Document(file_path)
            for para in doc.paragraphs:
                if para.text.strip():
                    text_content.append(para.text)
            
            # Read tables too if present
            for table in doc.tables:
                for row in table.rows:
                    row_text = " | ".join([cell.text.strip() for cell in row.cells if cell.text.strip()])
                    if row_text:
                        text_content.append(row_text)
        except Exception as e:
            print(f"Erro ao extrair DOCX {file_path}: {e}")
        return "\n".join(text_content)

    def extract_text_from_txt(self, file_path):
        """Extracts text from a TXT file."""
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                return f.read()
        except Exception as e:
            print(f"Erro ao extrair TXT {file_path}: {e}")
            return ""

    def chunk_text(self, text, file_path):
        """Splits text into smaller overlapping chunks, retaining source metadata."""
        # Clean text basic formatting
        text = re.sub(r'\n{3,}', '\n\n', text)
        rel_path = os.path.relpath(file_path, self.base_dir)
        filename = os.path.basename(file_path)
        
        chunks = []
        start = 0
        text_len = len(text)
        
        if text_len <= self.chunk_size:
            chunks.append({
                "content": text,
                "source_file": filename,
                "relative_path": rel_path,
                "char_range": [0, text_len]
            })
            return chunks

        while start < text_len:
            end = min(start + self.chunk_size, text_len)
            
            # Try to align chunk end with a sentence or paragraph boundary if possible
            if end < text_len:
                # Search back up to 150 chars for a period or newline
                boundary_index = -1
                for i in range(end, max(end - 150, start), -1):
                    if text[i] in ['.', '\n', ';']:
                        boundary_index = i
                        break
                if boundary_index != -1:
                    end = boundary_index + 1

            chunk_text = text[start:end].strip()
            if chunk_text:
                chunks.append({
                    "content": chunk_text,
                    "source_file": filename,
                    "relative_path": rel_path,
                    "char_range": [start, end]
                })
                
            if end >= text_len:
                break
                
            start = end - self.chunk_overlap
            # If overlap makes no forward progress, force progress
            if start >= end:
                start = end

        return chunks

    def load_cache(self):
        """Loads cached document data if present."""
        if os.path.exists(self.cache_file):
            try:
                with open(self.cache_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                print(f"Erro ao ler cache JSON: {e}")
        return {}

    def save_cache(self, cache_data):
        """Saves document data to JSON cache."""
        try:
            with open(self.cache_file, "w", encoding="utf-8") as f:
                json.dump(cache_data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"Erro ao salvar cache JSON: {e}")

    def process_documents(self, force_refresh=False):
        """
        Scans, parses, chunks, and caches all supported files in the base directory.
        Only processes files that have changed or are new (based on mtime).
        Returns a list of all text chunks.
        """
        all_files = self.get_all_supported_files()
        cache = {} if force_refresh else self.load_cache()
        updated_cache = {}
        all_chunks = []
        cache_hit_count = 0
        cache_miss_count = 0

        for file_path in all_files:
            try:
                mtime = os.path.getmtime(file_path)
            except Exception:
                mtime = 0
            
            # Key cache by absolute path
            file_key = os.path.abspath(file_path)
            rel_path = os.path.relpath(file_path, self.base_dir)
            
            # Check cache validity
            if (file_key in cache and 
                cache[file_key].get("mtime") == mtime and 
                "chunks" in cache[file_key]):
                # Cache hit!
                updated_cache[file_key] = cache[file_key]
                all_chunks.extend(cache[file_key]["chunks"])
                cache_hit_count += 1
            else:
                # Cache miss! Parse file
                cache_miss_count += 1
                print(f"Processando arquivo: {rel_path}")
                
                text = ""
                if file_path.lower().endswith('.pdf'):
                    text = self.extract_text_from_pdf(file_path)
                elif file_path.lower().endswith('.docx'):
                    text = self.extract_text_from_docx(file_path)
                elif file_path.lower().endswith(('.txt', '.md')):
                    text = self.extract_text_from_txt(file_path)
                
                if text.strip():
                    chunks = self.chunk_text(text, file_path)
                    updated_cache[file_key] = {
                        "relative_path": rel_path,
                        "mtime": mtime,
                        "chunks": chunks
                    }
                    all_chunks.extend(chunks)
                else:
                    # Ignore empty files, but don't crash
                    updated_cache[file_key] = {
                        "relative_path": rel_path,
                        "mtime": mtime,
                        "chunks": []
                    }

        # Write updated cache back to disk
        self.save_cache(updated_cache)
        print(f"Processamento concluído. Cache hits: {cache_hit_count}, Chaves processadas: {cache_miss_count}. Total de chunks: {len(all_chunks)}")
        return all_chunks

if __name__ == "__main__":
    # Test execution
    processor = DocumentProcessor(base_dir=".")
    chunks = processor.process_documents()
    print(f"Total de chunks extraídos: {len(chunks)}")
    if chunks:
        # Encode to ascii/ignore to prevent terminal print encoding errors
        content_preview = chunks[0]['content'][:200].encode('ascii', errors='ignore').decode('ascii')
        print(f"Exemplo de chunk:\nArquivo: {chunks[0]['source_file']}\nConteudo: {content_preview}...")
