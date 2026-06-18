import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

class RAGEngine:
    def __init__(self, chunks):
        self.chunks = chunks
        # Safe minimal stop words that only filter out basic prepositions and conjunctions,
        # ensuring key rule verbs (ter, poder, dever, ser, etc.) and pronouns are never removed.
        # Stripped of accents to prevent TfidfVectorizer pre-processing inconsistency warnings.
        portuguese_stopwords = [
            "de", "a", "o", "que", "e", "do", "da", "em", "um", "para", "com", "nao", "uma", "os", "no", "se", "na", 
            "por", "as", "dos", "mas", "ao", "das", "ou", "nos", "pelo", "pela", "pelos", "pelas", "num", "numa", "nas", 
            "aos", "como", "entre", "sem", "sob", "sobre"
        ]
        
        self.vectorizer = TfidfVectorizer(
            lowercase=True,
            strip_accents='unicode',
            stop_words=portuguese_stopwords,
            ngram_range=(1, 2)
        )
        self.tfidf_matrix = None
        self._build_index()

    def _build_index(self):
        """Builds the TF-IDF matrix from document chunks."""
        if not self.chunks:
            print("Aviso: RAGEngine inicializado com 0 chunks.")
            return

        corpus = [chunk["content"] for chunk in self.chunks]
        self.tfidf_matrix = self.vectorizer.fit_transform(corpus)
        print(f"Index RAG construído com sucesso para {len(self.chunks)} chunks.")

    def search(self, query, top_k=5, threshold=0.05):
        """
        Searches the chunks for the query using cosine similarity.
        Returns a list of matching chunks sorted by relevance, with their similarity scores.
        """
        if not self.chunks or self.tfidf_matrix is None:
            return []

        # Vectorize query
        query_vector = self.vectorizer.transform([query])
        
        # Calculate cosine similarity
        similarities = cosine_similarity(query_vector, self.tfidf_matrix).flatten()
        
        # Get top_k indices sorted descending
        top_indices = np.argsort(similarities)[::-1]
        
        results = []
        for idx in top_indices:
            score = float(similarities[idx])
            if score >= threshold:
                chunk = self.chunks[idx].copy()
                chunk["score"] = score
                results.append(chunk)
            
            if len(results) >= top_k:
                break
                
        return results

if __name__ == "__main__":
    # Test execution
    test_chunks = [
        {"content": "O estudante pode viajar com a família hospedeira se houver autorização prévia por escrito da coordenação regional do AFS.", "source_file": "viagem.pdf", "relative_path": "viagem.pdf"},
        {"content": "A troca de família hospedeira é um processo complexo que requer mediação e aprovação do comitê local do AFS.", "source_file": "familias.pdf", "relative_path": "familias.pdf"},
        {"content": "O reembolso de consultas médicas deve ser solicitado pelo formulário oficial anexando os recibos correspondentes.", "source_file": "seguro.pdf", "relative_path": "seguro.pdf"}
    ]
    engine = RAGEngine(test_chunks)
    results = engine.search("posso viajar com o estudante?")
    print("Resultados da busca de teste:")
    for r in results:
        print(f"[{r['source_file']}] Score: {r['score']:.4f} - Conteúdo: {r['content']}")
