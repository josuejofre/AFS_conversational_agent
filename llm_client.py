import requests
import json
import os
from dotenv import load_dotenv
load_dotenv()

class LLMClient:
    def __init__(self, provider="ollama", model_name="qwen2.5:3b-instruct", api_key=None, base_dir="."):
        self.provider = provider  # "ollama" or "gemini"
        self.model_name = model_name
        self.api_key = api_key
        self.base_dir = os.path.abspath(base_dir)
        
        # Configure Gemini if selected
        if self.provider == "gemini" and self.api_key:
            import google.generativeai as genai
            genai.configure(api_key=self.api_key)

    def generate_response(self, query, context_chunks):
        """Generates a response from the selected LLM provider using the RAG context."""
        # System instructions force synthesis and friendly explanations in Portuguese
        system_prompt = (
            "Você é o 'Guia AFS', um assistente virtual acolhedor, inteligente e prestativo criado para tirar dúvidas de voluntários do AFS Brasil.\n\n"
            "Sua tarefa é responder à pergunta do voluntário de forma altamente ESTRUTURADA, SINTETIZADA e explicativa.\n\n"
            "Diretrizes Críticas:\n"
            "1. Escreva uma explicação original, amigável e fluida com suas próprias palavras explicando 'como funciona'.\n"
            "2. NUNCA apenas jogue os textos do contexto ou faça copy-paste dos trechos. Você deve ler, entender e explicar de forma agregada.\n"
            "3. Destaque em negrito os pontos cruciais como regras restritivas, prazos, autorizações e formulários.\n"
            "4. Baseie-se APENAS nas informações fornecidas no contexto. Se a informação não estiver neles, responda polidamente que não localizou a resposta nos documentos oficiais do AFS.\n"
            "5. Para cada documento utilizado para responder, crie um link markdown apontando diretamente para o caminho 'file:///' fornecido no contexto, para que o voluntário possa clicar e abrir o arquivo imediatamente no computador.\n"
            "   - Exemplo: 'De acordo com o [Regras de Viagem - AFS BRA.pdf](file_url_fornecido)...'\n"
            "   - Use o nome amigável do documento no texto do link, não o caminho completo.\n"
        )
        
        # Format the context document references with valid clickable file:/// URLs
        context_str = ""
        for i, chunk in enumerate(context_chunks):
            abs_path = os.path.abspath(os.path.join(self.base_dir, chunk['relative_path']))
            # Clean path format for Windows file:/// link
            file_url = f"file:///{abs_path.replace(os.sep, '/')}"
            context_str += f"--- DOCUMENTO {i+1}: {chunk['source_file']} (Caminho para Link: {file_url}) ---\n"
            context_str += f"{chunk['content']}\n\n"
            
        user_prompt = (
            f"CONTEXTO DE DOCUMENTOS OFICIAIS DO AFS:\n\n{context_str}\n"
            f"PERGUNTA DO VOLUNTÁRIO:\n{query}\n\n"
            f"RESPOSTA EXPLICATIVA SINTETIZADA E COM LINKS CLICÁVEIS:"
        )
        
        if self.provider == "ollama":
            return self._call_ollama(system_prompt, user_prompt)
        elif self.provider == "gemini":
            return self._call_gemini(system_prompt, user_prompt)
        else:
            return "Erro: Provedor de LLM inválido selecionado."

    def _call_ollama(self, system_prompt, user_prompt):
        """Calls the local Ollama instance API using structured messages (system + user)."""
        url = "http://localhost:11434/api/chat"
        payload = {
            "model": self.model_name,
            "messages": [
                {
                    "role": "system",
                    "content": system_prompt
                },
                {
                    "role": "user",
                    "content": user_prompt
                }
            ],
            "stream": False
        }
        
        try:
            response = requests.post(url, json=payload, timeout=300)
            if response.status_code == 200:
                result = response.json()
                return result.get("message", {}).get("content", "Erro: Resposta vazia do Ollama.")
            elif response.status_code == 404:
                return (
                    f"Erro: O modelo '{self.model_name}' não foi encontrado no Ollama.\n"
                    f"Por favor, execute o comando no terminal do seu computador:\n"
                    f"`ollama pull {self.model_name}`"
                )
            else:
                return f"Erro na chamada do Ollama (Status {response.status_code}): {response.text}"
        except requests.exceptions.ConnectionError:
            return (
                "Não foi possível conectar ao Ollama local.\n\n"
                "**Para resolver isso:**\n"
                "1. Certifique-se de que o aplicativo **Ollama** está aberto e rodando no seu computador.\n"
                "2. Verifique se você já executou o comando no terminal para baixar o modelo:\n"
                "   `ollama pull qwen2.5:3b-instruct` (ou o modelo de sua escolha).\n"
                "3. Caso queira um teste rápido sem precisar rodar o Ollama agora, selecione a opção **Gemini API (Nuvem)** na barra lateral!"
            )
        except Exception as e:
            return f"Erro inesperado ao conectar ao Ollama: {str(e)}"

    def _call_gemini(self, system_prompt, user_prompt):
        """Calls the Cloud Gemini API with system instructions."""
        if not self.api_key:
            self.api_key = os.environ.get("GEMINI_API_KEY")
            if not self.api_key:
                return (
                    "Chave de API do Gemini não fornecida.\n\n"
                    "Por favor, insira sua `GEMINI_API_KEY` na barra lateral ou configure a variável de ambiente correspondente."
                )
        
        try:
            import google.generativeai as genai
            genai.configure(api_key=self.api_key)
            # Use gemini-2.5-flash and supply system_instruction for strict adherence
            model = genai.GenerativeModel(
                model_name="gemini-2.5-flash",
                system_instruction=system_prompt
            )
            response = model.generate_content(user_prompt)
            return response.text
        except Exception as e:
            return f"Erro ao chamar a Gemini API: {str(e)}"

if __name__ == "__main__":
    # Test execution mock
    client = LLMClient(provider="ollama", model_name="qwen2.5:3b-instruct")
    print("Módulo llm_client.py compilado com sucesso. Para testar chamadas reais, o Ollama ou a chave do Gemini devem estar configurados.")
