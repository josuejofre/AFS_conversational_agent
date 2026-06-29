import streamlit as st
import os
import time
from dotenv import load_dotenv
load_dotenv()

from document_processor import DocumentProcessor
from rag_engine import RAGEngine
from llm_client import LLMClient
import anonymizer_processor

# Set page configuration with premium title and icon
st.set_page_config(
    page_title="Guia AFS - Assistente Inteligente",
    page_icon="🏠",
    layout="wide",
    initial_sidebar_state="collapsed"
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
    
    /* Adjust main content container padding to avoid overlap with raised input */
    .block-container {
        padding-bottom: 120px !important;
    }

    /* Raise the bottom container (which houses the chat input) to make space for the footer */
    div[data-testid="stBottom"] {
        bottom: 30px !important;
        background-color: #0b0f19 !important;
    }
    
    /* Fixed footer at the absolute bottom, below the chat input */
    .fixed-footer {
        position: fixed;
        left: 0;
        bottom: 0;
        width: 100%;
        height: 30px;
        background-color: #0b0f19;
        color: #94a3b8;
        text-align: center;
        font-size: 0.8rem;
        z-index: 999999;
        display: flex;
        justify-content: center;
        align-items: center;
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

# ----------------- LLM PROVIDER CONFIGURATION (GEMINI ONLY) -----------------
llm_provider = "Gemini API (Nuvem / Alta Precisão)"
provider_key = "gemini"
ollama_model = "gemini-2.5-flash"
api_key = os.environ.get("GEMINI_API_KEY", "")

# ----------------- MAIN UI -----------------

st.markdown("<h1 class='main-title'>🏠 Guia AFS</h1>", unsafe_allow_html=True)
st.markdown("<p class='subtitle'>Tire dúvidas com base nos documentos internos do AFS de forma instantânea, segura e privada.</p>", unsafe_allow_html=True)

tab1, tab2 = st.tabs(["💬 Assistente Virtual", "🛡️ Anonimizar Ficha"])

with tab1:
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

with tab2:
    st.markdown("<h3 style='color:#ffcc00; margin-top: 1rem;'>🛡️ Anonimizador de Fichas de Estudantes</h3>", unsafe_allow_html=True)
    st.markdown(
        "<p style='color:#94a3b8; font-size:1.0rem; margin-bottom: 1.5rem;'>"
        "Faça o upload de uma ficha de estudante no formato PDF. Selecione os campos que deseja anonimizar, "
        "aplique as tarjas pretas e gere um arquivo seguro em conformidade com a LGPD/GDPR. "
        "Ao final, um prompt pronto para criar um poster AFS será gerado automaticamente."
        "</p>",
        unsafe_allow_html=True
    )

    uploaded_file = st.file_uploader(
        "Arraste ou selecione a ficha em formato PDF",
        type=["pdf"],
        key="fichas_uploader",
        help="Apenas arquivos PDF são aceitos para processamento automático."
    )

    if uploaded_file is not None:
        # ------------------------------------------------------------------
        # File metadata card
        # ------------------------------------------------------------------
        st.markdown(
            "<div style='background-color: rgba(30, 41, 59, 0.4); padding: 15px; border-radius: 8px; "
            "border: 1px solid rgba(255, 255, 255, 0.05); margin-bottom: 20px;'>",
            unsafe_allow_html=True
        )
        col_a, col_b = st.columns(2)
        with col_a:
            st.markdown(f"**Arquivo selecionado:** {uploaded_file.name}")
        with col_b:
            st.markdown(f"**Tamanho:** {uploaded_file.size / 1024 / 1024:.2f} MB")
        st.markdown("</div>", unsafe_allow_html=True)

        # ------------------------------------------------------------------
        # Checkboxes — Seleção Granular do que Anonimizar
        # ------------------------------------------------------------------
        st.markdown(
            "<h4 style='color:#38bdf8; margin-bottom: 0.3rem;'>🎛️ Selecione o que deseja anonimizar:</h4>",
            unsafe_allow_html=True
        )
        st.markdown(
            "<p style='color:#64748b; font-size:0.85rem; margin-bottom: 0.8rem; margin-top: -0.3rem;'>"
            "Todos os itens estão marcados por padrão. Desmarque os que não precisam ser redigidos.</p>",
            unsafe_allow_html=True
        )

        # Quick select buttons
        col_btn1, col_btn2, col_btn_spacer = st.columns([1, 1, 4])
        with col_btn1:
            if st.button("✅ Marcar todos", key="btn_check_all"):
                for k in anonymizer_processor.DEFAULT_OPTIONS:
                    st.session_state[f"anon_{k}"] = True
        with col_btn2:
            if st.button("☐ Desmarcar todos", key="btn_uncheck_all"):
                for k in anonymizer_processor.DEFAULT_OPTIONS:
                    st.session_state[f"anon_{k}"] = False

        # Initialize session state defaults (only on first render)
        for k, v in anonymizer_processor.DEFAULT_OPTIONS.items():
            if f"anon_{k}" not in st.session_state:
                st.session_state[f"anon_{k}"] = v

        # Checkbox grid — 2 colunas
        CHECKBOX_LABELS = {
            "student_emails":     "📧 E-mail do estudante",
            "student_phones":     "📱 Telefone do estudante",
            "student_addresses":  "🏠 Endereço do estudante",
            "parent_emails":      "📧 E-mail da família (pais/responsáveis)",
            "parent_phones":      "📱 Telefone da família (pais/responsáveis)",
            "parent_addresses":   "🏡 Endereço da família (pais/responsáveis)",
            "emergency_contacts": "🚨 Contatos de emergência (telefone e e-mail)",
            "passport_numbers":   "🎫 Número de passaporte",
            "document_pages":     "📄 Fotos e documentos digitalizados (passaporte, laudos)",
        }

        keys_list = list(CHECKBOX_LABELS.keys())
        col_left, col_right = st.columns(2)
        for idx, k in enumerate(keys_list):
            target_col = col_left if idx % 2 == 0 else col_right
            with target_col:
                st.session_state[f"anon_{k}"] = st.checkbox(
                    CHECKBOX_LABELS[k],
                    value=st.session_state[f"anon_{k}"],
                    key=f"cb_{k}"
                )

        st.markdown("<hr style='border-color: rgba(255,255,255,0.06); margin: 1.2rem 0;'>", unsafe_allow_html=True)

        # ------------------------------------------------------------------
        # Nome do estudante para personalizar o prompt do poster
        # ------------------------------------------------------------------
        with st.expander("✏️ Personalizar nome do estudante (opcional — para o prompt do poster)"):
            student_name_override = st.text_input(
                "Nome do estudante (como deve aparecer no poster)",
                placeholder="Ex: Isabella Marie Asmar Hernandez",
                key="student_name_input"
            )

        # ------------------------------------------------------------------
        # Botão de Anonimização
        # ------------------------------------------------------------------
        if st.button("🚀 Anonimizar Ficha", key="btn_anonymize", type="primary"):
            import tempfile

            # Collect options from session state
            selected_options = {k: st.session_state.get(f"anon_{k}", True) for k in anonymizer_processor.DEFAULT_OPTIONS}

            with st.spinner("Processando ficha e aplicando tarjas pretas..."):
                temp_in_fd, temp_in_path = tempfile.mkstemp(suffix=".pdf")
                temp_out_fd, temp_out_path = tempfile.mkstemp(suffix=".pdf")

                try:
                    with os.fdopen(temp_in_fd, 'wb') as tmp_in:
                        tmp_in.write(uploaded_file.getbuffer())
                    os.close(temp_out_fd)

                    # Run selective anonymization
                    result = anonymizer_processor.anonymize_pdf_selective(
                        temp_in_path, temp_out_path, options=selected_options
                    )

                    if result["success"]:
                        st.success("🎉 Ficha anonimizada com sucesso!")

                        with open(temp_out_path, "rb") as f:
                            pdf_bytes = f.read()

                        # ---- Summary ----
                        st.markdown(
                            "<h4 style='color:#38bdf8; margin-top:1.5rem;'>📋 Resumo da Anonimização:</h4>",
                            unsafe_allow_html=True
                        )
                        st.markdown(f"**Total de tarjas aplicadas:** `{result['redact_count']}`")

                        cls_data = result.get("classified_data", {})
                        if cls_data.get("emails"):
                            st.markdown(f"📧 **E-mails removidos ({len(cls_data['emails'])}):**")
                            st.markdown(", ".join([f"`{e}`" for e in cls_data["emails"]]))
                        if cls_data.get("phones"):
                            st.markdown(f"📞 **Telefones removidos ({len(cls_data['phones'])}):**")
                            st.markdown(", ".join([f"`{p}`" for p in cls_data["phones"]]))
                        if cls_data.get("addresses_and_others"):
                            st.markdown(f"🏠 **Endereços e outros dados removidos ({len(cls_data['addresses_and_others'])}):**")
                            st.markdown(", ".join([f"`{a}`" for a in cls_data["addresses_and_others"]]))
                        if result.get("passport_pages"):
                            st.markdown(
                                f"🎫 **Páginas de passaporte ocultadas:** "
                                f"{', '.join([f'Página {p}' for p in result['passport_pages']])}"
                            )
                        if result.get("document_pages"):
                            st.markdown(
                                f"📁 **Páginas de documentos digitalizados ocultadas:** "
                                f"{', '.join([f'Página {p}' for p in result['document_pages']])}"
                            )

                        # ---- Download button ----
                        st.markdown("<div style='margin-top: 15px;'></div>", unsafe_allow_html=True)
                        base_name, _ = os.path.splitext(uploaded_file.name)
                        st.download_button(
                            label="⬇️ Baixar Ficha Anonimizada",
                            data=pdf_bytes,
                            file_name=f"{base_name}_anonimizado.pdf",
                            mime="application/pdf",
                            key="btn_download_pdf"
                        )

                        # -------------------------------------------------------
                        # 🎨 GERADOR DE PROMPT PARA POSTER AFS
                        # -------------------------------------------------------
                        st.markdown("<hr style='border-color: rgba(255,255,255,0.06); margin: 2rem 0;'>", unsafe_allow_html=True)
                        st.markdown(
                            "<h4 style='color:#ffcc00; margin-bottom: 0.3rem;'>🎨 Gerar Poster AFS para este Estudante</h4>",
                            unsafe_allow_html=True
                        )
                        st.markdown(
                            "<p style='color:#94a3b8; font-size:0.9rem; margin-bottom: 1rem;'>"
                            "O prompt abaixo foi gerado automaticamente com base nos dados desta ficha. "
                            "Copie-o e cole em <strong>Midjourney, DALL-E, Leonardo AI, Gemini ou Adobe Firefly</strong> "
                            "para criar um poster personalizado no estilo AFS.</p>",
                            unsafe_allow_html=True
                        )

                        student_profile = result.get("student_profile", {})
                        name_override = st.session_state.get("student_name_input", "").strip()

                        poster_prompt = anonymizer_processor.build_poster_prompt(
                            student_profile, student_name_override=name_override
                        )

                        # Display profile info detected
                        prof_name    = name_override or student_profile.get("name", "")
                        prof_country = student_profile.get("country", "")
                        prof_dob     = student_profile.get("birth_date", "")
                        prof_ints    = student_profile.get("interests", [])

                        if any([prof_name, prof_country, prof_dob, prof_ints]):
                            st.markdown(
                                "<div style='background: rgba(255,204,0,0.07); border: 1px solid rgba(255,204,0,0.2); "
                                "border-radius: 8px; padding: 12px 16px; margin-bottom: 12px;'>",
                                unsafe_allow_html=True
                            )
                            st.markdown("**📌 Dados detectados para o poster:**")
                            if prof_name:    st.markdown(f"- **Nome:** {prof_name}")
                            if prof_country: st.markdown(f"- **País:** {prof_country}")
                            if prof_dob:     st.markdown(f"- **Data de nascimento:** {prof_dob}")
                            if prof_ints:    st.markdown(f"- **Interesses:** {', '.join(prof_ints[:6])}")
                            st.markdown("</div>", unsafe_allow_html=True)
                        else:
                            st.info(
                                "Não foi possível extrair dados do perfil automaticamente. "
                                "O prompt gerado usa valores genéricos — edite conforme necessário antes de usar."
                            )

                        st.markdown("**📋 Prompt pronto para copiar:**")
                        st.code(poster_prompt, language="markdown")

                        st.markdown(
                            "<p style='color:#64748b; font-size:0.8rem; margin-top: 0.5rem;'>"
                            "💡 <strong>Dica:</strong> Para melhores resultados no Midjourney, adicione ao final: "
                            "<code>--ar 9:16 --style raw --v 6</code></p>",
                            unsafe_allow_html=True
                        )

                    else:
                        st.warning("⚠️ Atenção: Nenhum dado confidencial foi detectado para anonimização nesta ficha.")

                except Exception as e:
                    st.error(f"Erro ao processar arquivo: {e}")
                finally:
                    try:
                        if os.path.exists(temp_in_path):
                            os.remove(temp_in_path)
                        if os.path.exists(temp_out_path):
                            os.remove(temp_out_path)
                    except Exception:
                        pass

# ----------------- FOOTER -----------------
st.markdown(
    "<div class='fixed-footer'>"
    "Desenvolvido por <a href='https://www.linkedin.com/in/josuejofre/' target='_blank' style='color: #ffcc00; text-decoration: none; font-weight: bold; margin-left: 5px;'>Josué Jofre</a>"
    "</div>",
    unsafe_allow_html=True
)

