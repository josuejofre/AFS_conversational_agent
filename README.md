# 🏠 Guia AFS: Agente Conversacional (Chatbot)

Este é um agente conversacional (chatbot) inteligente com busca semântica em documentos locais (RAG), desenvolvido para apoiar voluntários do AFS Brasil nas suas dúvidas do dia a dia.

O sistema pode rodar de duas maneiras:
1. **100% Local e Grátis (Ollama)**: Utiliza modelos de linguagem locais rodando no seu próprio computador, sem custos de API e mantendo a privacidade total dos dados.
2. **Nuvem (Gemini API)**: Utiliza os modelos topo de linha da Google (como `gemini-2.5-flash`), oferecendo respostas extremamente rápidas, precisas e com cota gratuita generosa.

---

## 🛠️ Pré-requisitos e Instalação

Como o seu computador já possui Python e as dependências instaladas, o processo de execução é muito simples!

### 1. (Opcional) Configurar o Modo Local (Ollama)
Se você deseja que o processador rode localmente e de graça:
1. Baixe e instale o **Ollama** a partir de [ollama.com](https://ollama.com).
2. Abra o seu Terminal ou PowerShell e baixe o modelo recomendado em português:
   ```bash
   ollama pull qwen2.5:3b-instruct
   ```
   *(Você também pode usar outros modelos como `llama3.2` ou `llama3` se preferir).*

### 2. Rodar o Aplicativo
Abra o seu terminal na pasta do projeto e execute o comando abaixo:
```bash
streamlit run app.py
```
Isso abrirá automaticamente a interface do chatbot no seu navegador de internet!

---

## 🚀 Recursos Premium Inclusos

- **Cache Inteligente**: O leitor de documentos processa arquivos PDF e DOCX uma única vez. Ao iniciar o app novamente, o carregamento é instantâneo. O cache se atualiza automaticamente se você adicionar ou modificar arquivos na pasta.
- **RAG Local e Leve**: Busca de trechos relevantes usando TF-IDF (`scikit-learn`), garantindo respostas precisas e contextualizadas sem custos extras.
- **Perguntas Rápidas**: Atalhos na tela inicial com botões interativos para as dúvidas mais comuns dos voluntários.
- **Transparência de Fontes**: Cada resposta da IA exibe um menu retrátil indicando exatamente quais trechos de quais arquivos foram consultados para formular a resposta, garantindo segurança total de que a IA não inventou informações.

---

## 📂 Estrutura do Projeto

- [app.py](file:///c:/Users/jj/OneDrive/AFS/Base%20de%20conhecimento%20AFS/app.py): Código da interface do Streamlit.
- [document_processor.py](file:///c:/Users/jj/OneDrive/AFS/Base%20de%20conhecimento%20AFS/document_processor.py): Extração e chunking de PDFs/DOCX e gerenciamento do cache local JSON.
- [rag_engine.py](file:///c:/Users/jj/OneDrive/AFS/Base%20de%20conhecimento%20AFS/rag_engine.py): Mecanismo local de busca e ranking semântico por similaridade de cosseno.
- [llm_client.py](file:///c:/Users/jj/OneDrive/AFS/Base%20de%20conhecimento%20AFS/llm_client.py): Integração e formatação de prompts para as APIs do Ollama e Gemini.
