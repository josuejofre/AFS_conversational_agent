#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os
import re
import fitz  # PyMuPDF

# Expressões Regulares de Alta Precisão (conforme script original)
EMAIL_REGEX = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b')
# Corresponde a números de telefone que comecem com + e tenham dígitos, espaços ou traços, ou sequências numéricas longas
PHONE_REGEX = re.compile(r'\+?\d[\d\s\(\)-]{6,}\d')

def clean_phone(phone_str):
    """Remove caracteres não numéricos para verificar se o telefone é válido."""
    return re.sub(r'[\s\(\)-]', '', phone_str)

def extract_sensitive_data(doc):
    """
    Varre o documento página por página para detectar as seções estruturadas da ficha
    e extrair dinamicamente todos os dados confidenciais que precisam ser redigidos.
    Também identifica páginas contendo imagens de passaportes e documentos digitalizados.
    """
    student_emails = set()
    student_phones = set()
    student_addresses = set()
    
    parent_emails = set()
    parent_phones = set()
    parent_addresses = set()
    
    passport_numbers = set()
    passport_copy_pages = []
    document_scan_pages = []
    
    emergency_emails = set()
    emergency_phones = set()
    
    # Rastrear páginas estruturadas com informações do passaporte
    passport_info_pages = []
    
    for page_num in range(len(doc)):
        page = doc[page_num]
        text = page.get_text()
        text_lower = text.lower()
        blocks = page.get_text("blocks")
        
        # 1. Página de Informações Pessoais do Aluno ("About You")
        if "about you" in text_lower and "home street address" in text_lower:
            # E-mails na página do aluno
            student_emails.update(EMAIL_REGEX.findall(text))
            
            # Telefones na página do aluno
            found_phones = PHONE_REGEX.findall(text)
            for p in found_phones:
                if len(clean_phone(p)) >= 8:
                    student_phones.add(p.strip())
            
            # Endereço residencial do aluno
            for b in blocks:
                b_text = b[4].strip()
                lines = [l.strip() for l in b_text.split("\n") if l.strip()]
                for i, line in enumerate(lines):
                    if "home street address" in line.lower() and i + 1 < len(lines):
                        student_addresses.add(lines[i+1])
                        
        # 2. Página da Família ("Parent or Guardian")
        elif "parent or guardian" in text_lower and "family structure" in text_lower:
            # E-mails dos responsáveis
            parent_emails.update(EMAIL_REGEX.findall(text))
            
            # Telefones dos responsáveis
            found_phones = PHONE_REGEX.findall(text)
            for p in found_phones:
                if len(clean_phone(p)) >= 8:
                    parent_phones.add(p.strip())
            
            # Endereços dos responsáveis
            for b in blocks:
                b_text = b[4].strip()
                lines = [l.strip() for l in b_text.split("\n") if l.strip()]
                for i, line in enumerate(lines):
                    if "street address" in line.lower() and i + 1 < len(lines):
                        parent_addresses.add(lines[i+1])
                        
        # 3. Página de Informações do Passaporte ("Passport Information")
        elif "passport information" in text_lower and "passport number" in text_lower:
            passport_info_pages.append(page_num)
            # Número do passaporte
            for b in blocks:
                b_text = b[4].strip()
                lines = [l.strip() for l in b_text.split("\n") if l.strip()]
                for i, line in enumerate(lines):
                    if "passport number" in line.lower() and i + 1 < len(lines):
                        passport_numbers.add(lines[i+1])
                        
        # 4. Página de Contatos de Emergência ("Emergency Contact")
        elif "emergency contact" in text_lower and "relationship" in text_lower:
            # E-mails na seção de emergência
            emergency_emails.update(EMAIL_REGEX.findall(text))
            
            # Telefones na seção de emergência
            found_phones = PHONE_REGEX.findall(text)
            for p in found_phones:
                if len(clean_phone(p)) >= 8:
                    emergency_phones.add(p.strip())
                    
    # Etapa 2: Identificar páginas de passaporte e documentos digitalizados
    for page_num in range(len(doc)):
        page = doc[page_num]
        text = page.get_text()
        text_lower = text.lower()
        images = page.get_images()
        
        is_next_to_passport = any(page_num == p_info + 1 for p_info in passport_info_pages)
        
        # Regra 1: Página seguinte ao passaporte contendo imagem
        if is_next_to_passport and len(images) > 0 and len(text.strip()) < 800:
            passport_copy_pages.append(page_num)
            
        # Regra 2: Outros documentos digitalizados (baixa quantidade de texto, contém imagens, não é página de fotos do aluno)
        elif len(images) > 0:
            if len(text.strip()) < 120 and "your photos" not in text_lower and "photos" not in text_lower:
                document_scan_pages.append(page_num)
                
    # Consolidar todos os valores específicos a serem cobertos em todo o PDF
    values_to_redact = set()
    values_to_redact.update(student_emails)
    values_to_redact.update(student_phones)
    values_to_redact.update(student_addresses)
    values_to_redact.update(parent_emails)
    values_to_redact.update(parent_phones)
    values_to_redact.update(parent_addresses)
    values_to_redact.update(passport_numbers)
    values_to_redact.update(emergency_emails)
    values_to_redact.update(emergency_phones)
    
    # Limpar valores curtos ou nulos
    values_to_redact = {v.strip() for v in values_to_redact if len(v.strip()) > 2}
    
    return values_to_redact, passport_copy_pages, document_scan_pages

def anonymize_pdf(pdf_path, output_path):
    """
    Abre o PDF, extrai os dados, aplica as redações (tarjas pretas),
    salva o resultado e retorna informações detalhadas sobre a anonimização.
    """
    doc = fitz.open(pdf_path)
    
    # Etapa 1: Extrair os dados confidenciais específicos deste estudante
    values_to_redact, passport_copy_pages, document_scan_pages = extract_sensitive_data(doc)
    
    all_blacked_out_pages = set(passport_copy_pages + document_scan_pages)
    
    if not values_to_redact and not all_blacked_out_pages:
        doc.close()
        return {
            "success": False,
            "redact_count": 0,
            "redacted_values": [],
            "passport_pages": [],
            "document_pages": []
        }
        
    # Etapa 2: Aplicar tarjas pretas (Redações)
    redact_count = 0
    for page_num in range(len(doc)):
        page = doc[page_num]
        
        # Se for a página contendo a imagem escaneada do passaporte ou de outro documento, ocultamos ela inteira
        if page_num in all_blacked_out_pages:
            rect = page.rect
            page.add_redact_annot(rect, fill=(0, 0, 0))
            redact_count += 1
        else:
            # Buscar e cobrir cada dado sensível nesta página
            for val in values_to_redact:
                rects = page.search_for(val)
                if rects:
                    for rect in rects:
                        page.add_redact_annot(rect, fill=(0, 0, 0))
                        redact_count += 1
                        
        # Aplica as marcações de redação da página atual no fluxo físico do PDF
        page.apply_redactions()
        
    # Etapa 3: Salvar o novo arquivo PDF de forma otimizada
    doc.save(output_path, garbage=3, deflate=True)
    doc.close()
    
    # Classificar valores ocultados para exibição amigável
    classified_data = {
        "emails": sorted([v for v in values_to_redact if EMAIL_REGEX.match(v)]),
        "phones": sorted([v for v in values_to_redact if not EMAIL_REGEX.match(v) and any(c.isdigit() for c in v) and len(clean_phone(v)) >= 8]),
        "addresses_and_others": sorted([v for v in values_to_redact if not EMAIL_REGEX.match(v) and (not any(c.isdigit() for c in v) or len(clean_phone(v)) < 8)])
    }
    
    return {
        "success": True,
        "redact_count": redact_count,
        "redacted_values": list(values_to_redact),
        "classified_data": classified_data,
        "passport_pages": [p + 1 for p in passport_copy_pages],  # 1-based index
        "document_pages": [p + 1 for p in document_scan_pages]   # 1-based index
    }
