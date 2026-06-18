import streamlit as st
import os
import time
from dotenv import load_dotenv
load_dotenv()

from document_processor import DocumentProcessor
from rag_engine import RAGEngine
from llm_client import LLMClient

# Set page configuration with premium title and icon
st.set_page_config(
    page_title="Guia AFS - Assistente Inteligente",
    page_icon="🏠",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Inject custom CSS for premium styling (glassmorphism sidebar, customized chat, and smooth transitions)
st.markdown("""
<style>
    /* Dark / Light custom accent styling */
    .stApp {
        background-color: #0b0f19;
        color: #e2e8f0;
    }
    
    /* Sidebar styling */
    section[data-testid="stSidebar"] {
        background-color: rgba(17, 24, 39, 0.8) !important;
        backdrop-filter: blur(10px) !important;
        border-right: 1px solid rgba(255, 255, 255, 0.1) !important;
    }
    
    /* Elegant Title styling */
    .main-title {
        background: linear-gradient(90deg, #ffcc00, #ff9900, #0088cc);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-family: 'Outfit', 'Inter', sans-serif;
        font-weight: 800;
        font-size: 2.8rem;
        margin-bottom: 0.1rem;
    }
    
    .subtitle {
        font-size: 1.1rem;
        color: #94a3b8;
        margin-bottom: 2rem;
        font-weight: 400;
    }
    
    /* Card/Expander styling */
    div[data-testid="stExpander"] {
        background-color: rgba(30, 41, 59, 0.5) !important;
        border: 1px solid rgba(255, 255, 255, 0.05) !important;
        border-radius: 8px !important;
    }
    
    /* Reference pill tags */
    .doc-pill {
        display: inline-block;
        background-color: rgba(0, 136, 204, 0.2);
        color: #38bdf8;
        border: 1px solid rgba(56, 189, 248, 0.3);
        padding: 2px 8px;
        border-radius: 12px;
        font-size: 0.8rem;
        margin-right: 5px;
        margin-top: 5px;
        font-weight: 500;
    }

    /* Style quick question buttons */
    .stButton>button {
        background-color: rgba(30, 41, 59, 0.7) !important;
        color: #e2e8f0 !important;
        border: 1px solid rgba(255, 255, 255, 0.1) !important;
        border-radius: 8px !important;
        transition: all 0.3s ease !important;
        text-align: left !important;
        display: block !important;
        width: 100% !important;
    }
    
    .stButton>button:hover {
        background-color: rgba(255, 204, 0, 0.15) !important;
        border-color: #ffcc00 !important;
        color: #ffcc00 !important;
        box-shadow: 0 4px 15px rgba(255, 204, 0, 0.1);
        transform: translateY(-2px);
    }
</style>
""", unsafe_allow_html=True)

# ----------------- SESSION STATE & INITIALIZATION -----------------

if "messages" not in st.session_state:
    st.session_state.messages = []

if "selected_query" not in st.session_state:
    st.session_state.selected_query = None

# Initialize Document Processor & RAG Engine in cache
@st.cache_resource(show_spinner=False)
def initialize_knowledge_base(force_refresh=False):
    base_dir = "."
    processor = DocumentProcessor(base_dir=base_dir)
    with st.spinner("Indexando documentos da Base de Conhecimento AFS... Aguarde."):
        chunks = processor.process_documents(force_refresh=force_refresh)
    
    # Initialize TF-IDF index
    if chunks:
        rag_engine = RAGEngine(chunks)
        return rag_engine, len(processor.get_all_supported_files()), len(chunks)
    return None, 0, 0

# Initial load of knowledge base
try:
    rag_engine, doc_count, chunk_count = initialize_knowledge_base(force_refresh=False)
except Exception as e:
    st.error(f"Erro ao inicializar base de conhecimento: {e}")
    rag_engine, doc_count, chunk_count = None, 0, 0

# ----------------- SIDEBAR CONFIGURATION -----------------

with st.sidebar:
    # AFS Logo Mockup
    st.markdown("<h2 style='color:#ffcc00; font-family:sans-serif;'>🏠 AFS Brasil</h2>", unsafe_allow_html=True)
    st.markdown("<p style='color:#94a3b8; font-size:0.9rem;'>Portal de Suporte ao Voluntário</p>", unsafe_allow_html=True)
    st.markdown("---")
    
    st.subheader("⚙️ Configurações do Agente")
    
    # Model Provider Selector
    llm_provider = st.radio(
        "Provedor de LLM:",
        ["Ollama (100% Local e Grátis)", "Gemini API (Nuvem / Alta Precisão)"],
        index=0,
        help="Escolha se o processamento da IA deve ser local (100% gratuito e privado) ou na nuvem (usando Gemini)."
    )
    
    # Provider-specific configurations
    if llm_provider.startswith("Ollama"):
        provider_key = "ollama"
        ollama_model = st.text_input(
            "Modelo do Ollama:",
            value="qwen2.5:3b-instruct",
            help="Nome do modelo local instalado no seu Ollama (ex: qwen2.5:3b-instruct, llama3.2, gemma2:2b)"
        )
        api_key = None
    else:
        provider_key = "gemini"
        ollama_model = "gemini-2.5-flash"
        api_key = st.text_input(
            "Gemini API Key:",
            type="password",
            placeholder="Cole sua API Key aqui...",
            help="Obtenha uma chave gratuita no Google AI Studio (a_key...)"
        )
        # Fallback to env var if empty
        if not api_key:
            api_key = os.environ.get("GEMINI_API_KEY", "")
            if api_key:
                st.caption("✅ Chave API detectada automaticamente via variável de ambiente.")
                
    st.markdown("---")
    
    # Database stats
    st.subheader("📚 Status da Base")
    st.markdown(f"**Documentos Indexados:** `{doc_count}`")
    st.markdown(f"**Trechos de Texto (Chunks):** `{chunk_count}`")
    
    # Force Re-index Button
    if st.button("🔄 Atualizar Base de Documentos", help="Escanear a pasta novamente e atualizar o cache com novos arquivos"):
        st.cache_resource.clear()
        rag_engine, doc_count, chunk_count = initialize_knowledge_base(force_refresh=True)
        st.success("Base de conhecimento atualizada com sucesso!")
        st.rerun()

    # Expandable help section
    with st.expander("❓ Ajuda - Como rodar localmente?"):
        st.markdown("""
        **Para usar o modo Ollama Local:**
        1. Baixe o Ollama em [ollama.com](https://ollama.com) e instale no seu computador.
        2. Abra o terminal (PowerShell no Windows) e execute:
           ```bash
           ollama pull qwen2.5:3b-instruct
           ```
           *(Este modelo é super leve e excelente em português!)*
        3. Certifique-se de que o Ollama está ativo na bandeja do sistema antes de enviar mensagens.
        """)

# ----------------- MAIN UI -----------------

st.markdown("<h1 class='main-title'>🏠 Guia AFS</h1>", unsafe_allow_html=True)
st.markdown("<p class='subtitle'>Tire dúvidas com base nos documentos internos do AFS de forma instantânea, segura e privada.</p>", unsafe_allow_html=True)

# ----------------- QUICK QUESTIONS GRID -----------------

if len(st.session_state.messages) == 0:
    st.markdown("<h4 style='color:#ffcc00;'>💡 Perguntas Frequentes dos Voluntários:</h4>", unsafe_allow_html=True)
    st.markdown("<p style='color:#94a3b8; font-size:0.9rem; margin-top:-10px;'>Clique em uma pergunta para obter a resposta com base nos documentos oficiais:</p>", unsafe_allow_html=True)
    
    col1, col2 = st.columns(2)
    
    quick_questions_1 = [
        "Posso trocar o estudante de família?",
        "Posso viajar com o estudante?"
    ]
    
    quick_questions_2 = [
        "Posso devolver o estudante a qualquer momento?",
        "Tenho um filho que vem de vez em quando, ele pode dormir no mesmo quarto que o estudante?"
    ]
    
    with col1:
        for q in quick_questions_1:
            if st.button(q, key=f"btn_{q}"):
                st.session_state.selected_query = q
                
    with col2:
        for q in quick_questions_2:
            if st.button(q, key=f"btn_{q}"):
                st.session_state.selected_query = q

# ----------------- CHAT HISTORY & FLOW -----------------

# Display previous messages
for msg in st.session_state.messages:
    avatar = "👤" if msg["role"] == "user" else "🏠"
    with st.chat_message(msg["role"], avatar=avatar):
        if msg["role"] == "assistant" and (msg["content"].startswith("Erro:") or msg["content"].startswith("Não foi possível")):
            st.error(msg["content"])
        else:
            st.markdown(msg["content"])
        
        # Display sources if present in session state
        if msg.get("sources") and msg["role"] == "assistant":
            with st.expander("🔍 Ver trechos dos documentos consultados (RAG)"):
                for idx, src in enumerate(msg["sources"]):
                    st.markdown(f"**[{idx+1}] {src['source_file']}** (Relevância: `{src['score']:.2%}`)")
                    st.markdown(f"*\"{src['content']}\"*")
                    st.markdown("---")

# Handle quick question click or standard input
user_input = st.chat_input("Digite sua dúvida aqui...")
query_to_process = None

if st.session_state.selected_query:
    query_to_process = st.session_state.selected_query
    st.session_state.selected_query = None  # Reset state
elif user_input:
    query_to_process = user_input

# ----------------- RESPONSE GENERATION -----------------

if query_to_process:
    # 1. Add user message to history
    st.session_state.messages.append({"role": "user", "content": query_to_process})
    with st.chat_message("user", avatar="👤"):
        st.markdown(query_to_process)
        
    # 2. Process query
    with st.chat_message("assistant", avatar="🏠"):
        # Indicator of thinking
        response_placeholder = st.empty()
        response_placeholder.markdown("🔍 *Buscando respostas nos documentos oficiais...*")
        
        # Check if RAG is ready
        if not rag_engine:
            response_placeholder.error(
                "A base de conhecimento está vazia ou não pôde ser inicializada. "
                "Certifique-se de que existem arquivos `.pdf` ou `.docx` na pasta e clique em 'Atualizar Base de Documentos'."
            )
        else:
            # Search relevant chunks
            # Use top 5 chunks for query
            context_chunks = rag_engine.search(query_to_process, top_k=8)
            
            if not context_chunks:
                response_placeholder.warning(
                    "Não encontrei termos altamente relevantes nos documentos sobre essa pergunta. "
                    "Vou tentar formular uma resposta genérica com base na IA, mas recomendo revisar a base de conhecimento."
                )
                # Use a small empty list so client knows there's no context, it will output the default fallback
                context_chunks = []
            
            # Format and generate response via Selected LLM
            response_placeholder.markdown("🧠 *Elaborando resposta...*")
            
            client = LLMClient(
                provider=provider_key,
                model_name=ollama_model,
                api_key=api_key,
                base_dir="."
            )
            
            # Generate the response
            start_time = time.time()
            response_text = client.generate_response(query_to_process, context_chunks)
            elapsed_time = time.time() - start_time
            
            # Render response
            if response_text.startswith("Erro:") or response_text.startswith("Não foi possível"):
                response_placeholder.error(response_text)
            else:
                response_placeholder.markdown(response_text)
            
            # Show processing performance details in caption
            st.caption(f"⚡ Resposta gerada em {elapsed_time:.2f}s usando **{llm_provider}**.")
            
            # Show sources under expander
            if context_chunks:
                with st.expander("🔍 Ver trechos dos documentos consultados (RAG)"):
                    for idx, src in enumerate(context_chunks):
                        st.markdown(f"**[{idx+1}] {src['source_file']}** (Relevância: `{src['score']:.2%}`)")
                        st.markdown(f"*\"{src['content']}\"*")
                        st.markdown("---")
            
            # Append to message history
            st.session_state.messages.append({
                "role": "assistant",
                "content": response_text,
                "sources": context_chunks
            })
            
            # Force refresh to update quick questions display if first message
            if len(st.session_state.messages) == 2:
                st.rerun()
