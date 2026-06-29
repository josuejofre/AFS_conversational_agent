#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os
import re
import fitz  # PyMuPDF

# Expressões Regulares de Alta Precisão
EMAIL_REGEX = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b')
# Corresponde a números de telefone que comecem com + e tenham dígitos, espaços ou traços, ou sequências numéricas longas
PHONE_REGEX = re.compile(r'\+?\d[\d\s\(\)-]{6,}\d')

# Opções padrão de anonimização (todas ativas por padrão)
DEFAULT_OPTIONS = {
    "student_emails":    True,
    "student_phones":    True,
    "student_addresses": True,
    "parent_emails":     True,
    "parent_phones":     True,
    "parent_addresses":  True,
    "emergency_contacts": True,
    "passport_numbers":  True,
    "document_pages":    True,
}


def clean_phone(phone_str):
    """Remove caracteres não numéricos para verificar se o telefone é válido."""
    return re.sub(r'[\s\(\)-]', '', phone_str)


def extract_sensitive_data(doc):
    """
    Varre o documento página por página para detectar as seções estruturadas da ficha
    e extrair dinamicamente todos os dados confidenciais categorizados.
    Também identifica páginas contendo imagens de passaportes e documentos digitalizados.

    Retorna um dicionário com os dados por categoria.
    """
    categories = {
        "student_emails":    set(),
        "student_phones":    set(),
        "student_addresses": set(),
        "parent_emails":     set(),
        "parent_phones":     set(),
        "parent_addresses":  set(),
        "emergency_emails":  set(),
        "emergency_phones":  set(),
        "passport_numbers":  set(),
    }

    passport_copy_pages = []
    document_scan_pages = []
    passport_info_pages = []

    for page_num in range(len(doc)):
        page = doc[page_num]
        text = page.get_text()
        text_lower = text.lower()
        blocks = page.get_text("blocks")

        # 1. Página de Informações Pessoais do Aluno ("About You")
        if "about you" in text_lower and "home street address" in text_lower:
            categories["student_emails"].update(EMAIL_REGEX.findall(text))

            for p in PHONE_REGEX.findall(text):
                if len(clean_phone(p)) >= 8:
                    categories["student_phones"].add(p.strip())

            for b in blocks:
                b_text = b[4].strip()
                lines = [l.strip() for l in b_text.split("\n") if l.strip()]
                for i, line in enumerate(lines):
                    if "home street address" in line.lower() and i + 1 < len(lines):
                        categories["student_addresses"].add(lines[i + 1])

        # 2. Página da Família ("Parent or Guardian")
        elif "parent or guardian" in text_lower and "family structure" in text_lower:
            categories["parent_emails"].update(EMAIL_REGEX.findall(text))

            for p in PHONE_REGEX.findall(text):
                if len(clean_phone(p)) >= 8:
                    categories["parent_phones"].add(p.strip())

            for b in blocks:
                b_text = b[4].strip()
                lines = [l.strip() for l in b_text.split("\n") if l.strip()]
                for i, line in enumerate(lines):
                    if "street address" in line.lower() and i + 1 < len(lines):
                        categories["parent_addresses"].add(lines[i + 1])

        # 3. Página de Informações do Passaporte ("Passport Information")
        elif "passport information" in text_lower and "passport number" in text_lower:
            passport_info_pages.append(page_num)
            for b in blocks:
                b_text = b[4].strip()
                lines = [l.strip() for l in b_text.split("\n") if l.strip()]
                for i, line in enumerate(lines):
                    if "passport number" in line.lower() and i + 1 < len(lines):
                        categories["passport_numbers"].add(lines[i + 1])

        # 4. Página de Contatos de Emergência ("Emergency Contact")
        elif "emergency contact" in text_lower and "relationship" in text_lower:
            categories["emergency_emails"].update(EMAIL_REGEX.findall(text))

            for p in PHONE_REGEX.findall(text):
                if len(clean_phone(p)) >= 8:
                    categories["emergency_phones"].add(p.strip())

    # Etapa 2: Identificar páginas de passaporte e documentos digitalizados
    for page_num in range(len(doc)):
        page = doc[page_num]
        text = page.get_text()
        text_lower = text.lower()
        images = page.get_images()

        is_next_to_passport = any(page_num == p_info + 1 for p_info in passport_info_pages)

        if is_next_to_passport and len(images) > 0 and len(text.strip()) < 800:
            passport_copy_pages.append(page_num)
        elif len(images) > 0:
            if len(text.strip()) < 120 and "your photos" not in text_lower and "photos" not in text_lower:
                document_scan_pages.append(page_num)

    # Limpar valores curtos ou nulos em cada categoria
    for key in categories:
        categories[key] = {v.strip() for v in categories[key] if len(v.strip()) > 2}

    return categories, passport_copy_pages, document_scan_pages


def extract_student_profile(doc):
    """
    Extrai informações públicas do estudante para geração do prompt do poster:
    nome, idade, data de nascimento, país de origem, interesses/hobbies.
    Retorna um dicionário com os dados encontrados.
    """
    profile = {
        "name":         "",
        "age":          "",
        "birth_date":   "",
        "country":      "",
        "interests":    [],
        "description":  "",
    }

    for page_num in range(len(doc)):
        page = doc[page_num]
        text = page.get_text()
        text_lower = text.lower()
        blocks = page.get_text("blocks")

        # Página principal do estudante
        if "about you" in text_lower:
            lines_all = [l.strip() for l in text.split("\n") if l.strip()]

            for i, line in enumerate(lines_all):
                # Nome geralmente aparece nas primeiras linhas
                if i < 5 and len(line.split()) >= 2 and line[0].isupper() and not any(
                    kw in line.lower() for kw in ["afs", "application", "about", "form", "page"]
                ):
                    if not profile["name"]:
                        profile["name"] = line

                # Data de nascimento / idade
                if "date of birth" in line.lower() or "birth date" in line.lower():
                    if i + 1 < len(lines_all):
                        profile["birth_date"] = lines_all[i + 1]

                # País de origem
                if "country of" in line.lower() or "nationality" in line.lower() or "citizenship" in line.lower():
                    if i + 1 < len(lines_all):
                        candidate = lines_all[i + 1]
                        if len(candidate) < 60:
                            profile["country"] = candidate

        # Página de interesses/hobbies
        if "hobbies" in text_lower or "interests" in text_lower or "activities" in text_lower:
            lines_all = [l.strip() for l in text.split("\n") if l.strip()]
            capture = False
            for line in lines_all:
                if any(kw in line.lower() for kw in ["hobbies", "interests", "activities", "sports", "passions"]):
                    capture = True
                    continue
                if capture and len(line) > 2 and len(line) < 120:
                    profile["interests"].append(line)
                if len(profile["interests"]) >= 8:
                    break

    return profile


def build_poster_prompt(profile: dict, student_name_override: str = "") -> str:
    """
    Gera um prompt detalhado (PT-BR) para criação de poster AFS no estilo do modelo,
    pronto para usar em Midjourney, DALL-E, Leonardo AI ou Gemini Imagen.
    """
    name = student_name_override.strip() or profile.get("name", "Estudante AFS") or "Estudante AFS"
    age = profile.get("age", "")
    birth_date = profile.get("birth_date", "")
    country = profile.get("country", "")
    interests = profile.get("interests", [])

    age_info = f"{age} anos" if age else (f"nascido(a) em {birth_date}" if birth_date else "")
    country_info = f"de {country}" if country else ""
    interests_info = ", ".join(interests[:6]) if interests else "música, leitura, esportes, arte e viagens"

    prompt = f"""Crie um poster/infográfico colorido e alegre no estilo AFS Intercultura Brasil, semelhante aos cartazes de divulgação de estudantes internacionais para captação de famílias hospedeiras.

ESTILO VISUAL:
- Layout de infográfico vertical (proporção 9:16), fundo branco ou creme claro
- Tipografia mista: título grande em negrito, subtítulos coloridos, texto de corpo pequeno
- Cores predominantes: azul royal, vermelho vivo e amarelo — cores da bandeira {country if country else 'do país de origem'}
- Elementos decorativos: estrelinhas, aviões em linha desenhados, bandeiras, emojis de coração e música
- Ilustração central: retrato desenhado (cartoon/ilustração digital) de jovem simpático(a)
- Estética: moderno, jovial, acolhedor, premium — estilo infográfico editorial

CONTEÚDO DO POSTER:
- Cabeçalho: logo "AFS" canto superior esquerdo, bandeira do país canto superior direito
- Título principal grande: "FAÇA PARTE DA FAMÍLIA DE {name.upper()}!"
- Subtítulo: "Ajude um(a) jovem {country_info} a viver uma experiência transformadora no Brasil!"
- Foto/ilustração: retrato jovem {country_info}{', ' + age_info if age_info else ''}, sorridente, expressão aberta e amigável
- Seção "QUEM É ELE/ELA?" — lista com traços de personalidade positivos
- Seção "INTERESSES" — ícones + textos: {interests_info}
- Seção "VALORES" — respeito, amizade, responsabilidade, abertura cultural
- Rodapé: "SEJA UMA FAMÍLIA HOSPEDEIRA AFS! — O mundo começa em casa." com campo para contato do comitê local

ESPECIFICAÇÕES TÉCNICAS:
- Resolução: alta (adequado para impressão e redes sociais)
- Formato: retrato (portrait), 9:16
- Estilo artístico: ilustração digital flat com sombras suaves, não fotorrealista

Referência de estilo: poster de captação de família hospedeira AFS Intercultura Brasil"""

    return prompt


def anonymize_pdf_selective(pdf_path, output_path, options: dict = None):
    """
    Abre o PDF, extrai os dados por categoria, aplica apenas as redações selecionadas
    via `options`, salva o resultado e retorna informações detalhadas.

    `options` é um dicionário com chaves booleanas. Use DEFAULT_OPTIONS como referência.
    """
    if options is None:
        options = DEFAULT_OPTIONS.copy()

    doc = fitz.open(pdf_path)

    # Extrair dados por categoria
    categories, passport_copy_pages, document_scan_pages = extract_sensitive_data(doc)

    # Extrair perfil do estudante para geração do prompt (antes de redigir)
    student_profile = extract_student_profile(doc)

    # Consolidar valores a serem redigidos com base nas opções selecionadas
    values_to_redact = set()

    if options.get("student_emails",    True):  values_to_redact.update(categories["student_emails"])
    if options.get("student_phones",    True):  values_to_redact.update(categories["student_phones"])
    if options.get("student_addresses", True):  values_to_redact.update(categories["student_addresses"])
    if options.get("parent_emails",     True):  values_to_redact.update(categories["parent_emails"])
    if options.get("parent_phones",     True):  values_to_redact.update(categories["parent_phones"])
    if options.get("parent_addresses",  True):  values_to_redact.update(categories["parent_addresses"])
    if options.get("emergency_contacts", True):
        values_to_redact.update(categories["emergency_emails"])
        values_to_redact.update(categories["emergency_phones"])
    if options.get("passport_numbers",  True):  values_to_redact.update(categories["passport_numbers"])

    # Páginas de documentos digitalizados
    pages_to_blackout = set()
    if options.get("document_pages", True):
        pages_to_blackout.update(passport_copy_pages)
        pages_to_blackout.update(document_scan_pages)

    # Limpar valores curtos
    values_to_redact = {v.strip() for v in values_to_redact if len(v.strip()) > 2}

    if not values_to_redact and not pages_to_blackout:
        doc.close()
        return {
            "success":         False,
            "redact_count":    0,
            "redacted_values": [],
            "passport_pages":  [],
            "document_pages":  [],
            "classified_data": {},
            "student_profile": student_profile,
        }

    # Aplicar tarjas pretas
    redact_count = 0
    for page_num in range(len(doc)):
        page = doc[page_num]

        if page_num in pages_to_blackout:
            rect = page.rect
            page.add_redact_annot(rect, fill=(0, 0, 0))
            redact_count += 1
        else:
            for val in values_to_redact:
                rects = page.search_for(val)
                if rects:
                    for rect in rects:
                        page.add_redact_annot(rect, fill=(0, 0, 0))
                        redact_count += 1

        page.apply_redactions()

    doc.save(output_path, garbage=3, deflate=True)
    doc.close()

    # Classificar valores ocultados para exibição amigável
    classified_data = {
        "emails":             sorted([v for v in values_to_redact if EMAIL_REGEX.match(v)]),
        "phones":             sorted([v for v in values_to_redact if not EMAIL_REGEX.match(v) and any(c.isdigit() for c in v) and len(clean_phone(v)) >= 8]),
        "addresses_and_others": sorted([v for v in values_to_redact if not EMAIL_REGEX.match(v) and (not any(c.isdigit() for c in v) or len(clean_phone(v)) < 8)]),
    }

    return {
        "success":         True,
        "redact_count":    redact_count,
        "redacted_values": list(values_to_redact),
        "classified_data": classified_data,
        "passport_pages":  [p + 1 for p in passport_copy_pages],
        "document_pages":  [p + 1 for p in document_scan_pages],
        "student_profile": student_profile,
    }


# Manter compatibilidade retroativa com a assinatura antiga
def anonymize_pdf(pdf_path, output_path):
    """Wrapper retrocompatível — usa todas as opções padrão ativas."""
    return anonymize_pdf_selective(pdf_path, output_path, options=DEFAULT_OPTIONS.copy())
