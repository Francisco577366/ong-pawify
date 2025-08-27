#!/usr/bin/env python3
"""
Crawler para obtener información detallada de protectoras de animales en España.
Revisa las páginas web de las protectoras extraídas de FAADA para obtener:
- Correo electrónico
- Ubicación/dirección
- Número de teléfono
- Información adicional
"""

import asyncio
import json
import csv
import os
import re
from typing import List, Dict, Set
import aiohttp
from urllib.parse import quote_plus, urljoin
from bs4 import BeautifulSoup
import time

def is_valid_email(email: str) -> bool:
    """Función mejorada para validar emails y filtrar incorrectos - VERSIÓN MEJORADA."""
    email_lower = email.lower()
    
    # Lista de servicios/dominios a excluir (reducida para capturar más emails válidos)
    excluded_services = [
        'example.com', 'test.com', 'localhost', 'sentry-next.wixpress.com', 
        'sentry.io', 'sentry.wixpress.com', 'sentry-next', 'noreply',
        'no-reply', 'donotreply', 'do-not-reply', 'license@prestashop.com',
        'contact@prestashop.com', 'prestashop.com'
    ]
    
    # Verificar que no contenga servicios excluidos
    if any(service in email_lower for service in excluded_services):
        return False
    
    # Verificar que no sea una URL codificada
    if email_lower.startswith('?') or email_lower.startswith('http') or email_lower.startswith('www'):
        return False
    
    # Verificar que no contenga caracteres de URL problemáticos
    if '%' in email_lower:
        return False
    
    # Verificar que no sea un archivo de imagen
    if email_lower.endswith(('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.svg')):
        return False
    
    # Verificar que no sea un archivo de documento
    if email_lower.endswith(('.pdf', '.doc', '.docx', '.txt', '.html', '.htm')):
        return False
    
    # Verificar estructura básica de email
    if '@' not in email_lower or '.' not in email_lower.split('@')[1]:
        return False
    
    # Verificar que el dominio tenga al menos 2 caracteres
    domain = email_lower.split('@')[1]
    if len(domain) < 2:
        return False
    
    # Verificar que no contenga espacios
    if ' ' in email_lower:
        return False
    
    # Verificar que no contenga caracteres extraños
    if re.search(r'[<>{}[\]\\|]', email_lower):
        return False
    
    # Verificar que tenga longitud razonable
    if len(email_lower) < 5 or len(email_lower) > 100:
        return False
    
    # Verificar que no tenga puntos extra antes del @
    if email_lower.count('.') > 1 and email_lower.split('@')[0].endswith('.'):
        return False
    
    # Verificar que no sea un email genérico de sistema
    generic_patterns = [
        r'^[a-z]{1}@[a-z]{1}\.[a-z]{2,3}$',  # emails muy cortos
        r'^[a-z]+@[a-z]+\.(com|org|net)$',  # patrones muy genéricos
    ]
    
    for pattern in generic_patterns:
        if re.match(pattern, email_lower):
            return False
    
    return True

async def extract_contact_info_from_website(session: aiohttp.ClientSession, url: str, protectora_name: str) -> Dict:
    """Extraer información de contacto desde la página web de una protectora."""
    contact_info = {
        'name': protectora_name,
        'website': url,
        'email': '',
        'phone': '',
        'address': '',
        'location': '',
        'description': '',
        'social_media': {},
        'additional_info': {}
    }
    
    try:
        print(f"🔍 Revisando: {protectora_name} - {url}")
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        
        # Saltar páginas de Facebook ya que no funcionan
        if 'facebook.com' in url.lower():
            print("📘 Página de Facebook detectada, saltando...")
            return contact_info
        
        # Procesar página web normal
        async with session.get(url, headers=headers, timeout=30) as resp:
            if resp.status == 200:
                content = await resp.text()
                soup = BeautifulSoup(content, 'html.parser')
                
                print(f"📄 Contenido obtenido: {len(content)} caracteres")
                
                # Limpiar el contenido HTML para obtener solo texto
                # Remover scripts, styles y otros elementos no deseados
                for script in soup(["script", "style", "nav", "header", "footer", "aside"]):
                    script.decompose()
                
                # ESTRATEGIA MEJORADA: Buscar emails de contacto en secciones específicas
                print("🔍 ESTRATEGIA ENFOCADA EN CONTACTO: Buscando emails en secciones de contacto...")
                
                # Etapa 1: Buscar en enlaces mailto (más confiables)
                print("📧 Etapa 1: Buscando en enlaces mailto...")
                mailto_links = soup.find_all('a', href=re.compile(r'^mailto:'))
                valid_emails = []
                
                for link in mailto_links:
                    href = link.get('href', '')
                    if href.startswith('mailto:'):
                        email = href[7:]  # Remover 'mailto:'
                        if is_valid_email(email):
                            valid_emails.append(email.lower())
                            print(f"   ✅ Email válido en mailto: {email.lower()}")
                
                # Etapa 2: Buscar en secciones de contacto específicas
                if not valid_emails:
                    print("📧 Etapa 2: Buscando en secciones de contacto...")
                    contact_sections = soup.find_all(['div', 'section'], class_=re.compile(r'contact|contacto|info|about|quienes', re.IGNORECASE))
                    for section in contact_sections:
                        section_text = str(section)
                        email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
                        section_emails = re.findall(email_pattern, section_text)
                        for email in section_emails:
                            if is_valid_email(email):
                                valid_emails.append(email.lower())
                                print(f"   ✅ Email válido en sección de contacto: {email.lower()}")
                                break
                        if valid_emails:
                            break
                
                # Etapa 3: Buscar en enlaces de contacto
                if not valid_emails:
                    print("📧 Etapa 3: Buscando en enlaces de contacto...")
                    contact_links = soup.find_all('a', href=re.compile(r'contact|contacto|mail|email|correo', re.IGNORECASE))
                    for link in contact_links:
                        link_text = str(link)
                        email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
                        link_emails = re.findall(email_pattern, link_text)
                        for email in link_emails:
                            if is_valid_email(email):
                                valid_emails.append(email.lower())
                                print(f"   ✅ Email válido en enlace de contacto: {email.lower()}")
                                break
                        if valid_emails:
                            break
                
                # Etapa 4: Buscar en elementos con clases de contacto
                if not valid_emails:
                    print("📧 Etapa 4: Buscando en elementos con clases de contacto...")
                    contact_classes = ['contact', 'contacto', 'email', 'correo', 'mail', 'info']
                    for class_name in contact_classes:
                        elements = soup.find_all(class_=re.compile(class_name, re.IGNORECASE))
                        for element in elements:
                            element_text = str(element)
                            email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
                            class_emails = re.findall(email_pattern, element_text)
                            for email in class_emails:
                                if is_valid_email(email):
                                    valid_emails.append(email.lower())
                                    print(f"   ✅ Email válido en clase {class_name}: {email.lower()}")
                                    break
                            if valid_emails:
                                break
                        if valid_emails:
                            break
                
                # Etapa 5: Buscar en elementos con IDs de contacto
                if not valid_emails:
                    print("📧 Etapa 5: Buscando en elementos con IDs de contacto...")
                    contact_ids = ['contact', 'contacto', 'email', 'correo', 'mail', 'info']
                    for id_name in contact_ids:
                        elements = soup.find_all(id=re.compile(id_name, re.IGNORECASE))
                        for element in elements:
                            element_text = str(element)
                            email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
                            id_emails = re.findall(email_pattern, element_text)
                            for email in id_emails:
                                if is_valid_email(email):
                                    valid_emails.append(email.lower())
                                    print(f"   ✅ Email válido en ID {id_name}: {email.lower()}")
                                    break
                            if valid_emails:
                                break
                        if valid_emails:
                            break
                
                # Etapa 6: Buscar en pie de página (suele tener contacto)
                if not valid_emails:
                    print("📧 Etapa 6: Buscando en pie de página...")
                    footer_elements = soup.find_all(['footer', 'div'], class_=re.compile(r'footer|pie|bottom', re.IGNORECASE))
                    for footer in footer_elements:
                        footer_text = str(footer)
                        email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
                        footer_emails = re.findall(email_pattern, footer_text)
                        for email in footer_emails:
                            if is_valid_email(email):
                                valid_emails.append(email.lower())
                                print(f"   ✅ Email válido en pie de página: {email.lower()}")
                                break
                        if valid_emails:
                            break
                
                # Etapa 7: Búsqueda en texto limpio
                if not valid_emails:
                    print("📧 Etapa 7: Búsqueda en texto limpio...")
                    clean_text = soup.get_text(separator=' ', strip=True)
                    email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
                    clean_emails = re.findall(email_pattern, clean_text)
                    print(f"📧 Emails en texto limpio: {len(clean_emails)}")
                    
                    for email in clean_emails:
                        if is_valid_email(email):
                            valid_emails.append(email.lower())
                            print(f"   ✅ Email válido en texto limpio: {email.lower()}")
                            break
                
                # Etapa 8: Búsqueda en elementos con palabras clave de contacto
                if not valid_emails:
                    print("📧 Etapa 8: Búsqueda en elementos con palabras clave...")
                    contact_keywords = ['email', 'correo', 'contacto', 'contact', 'mail', 'e-mail', 'adopcion', 'adopción']
                    for keyword in contact_keywords:
                        contact_elements = soup.find_all(string=re.compile(keyword, re.IGNORECASE))
                        for element in contact_elements:
                            parent = element.parent
                            if parent:
                                parent_text = str(parent)
                                email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
                                parent_emails = re.findall(email_pattern, parent_text)
                                for email in parent_emails:
                                    if is_valid_email(email):
                                        valid_emails.append(email.lower())
                                        print(f"   ✅ Email válido en elemento con palabra clave '{keyword}': {email.lower()}")
                                        break
                            if valid_emails:
                                break
                        if valid_emails:
                            break
                
                # Etapa 9: Búsqueda en atributos de elementos
                if not valid_emails:
                    print("📧 Etapa 9: Búsqueda en atributos de elementos...")
                    for tag in soup.find_all():
                        for attr_name, attr_value in tag.attrs.items():
                            if isinstance(attr_value, str) and '@' in attr_value:
                                email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
                                attr_emails = re.findall(email_pattern, attr_value)
                                for email in attr_emails:
                                    if is_valid_email(email):
                                        valid_emails.append(email.lower())
                                        print(f"   ✅ Email válido en atributo {attr_name}: {email.lower()}")
                                        break
                        if valid_emails:
                            break
                
                # Etapa 10: Búsqueda en comentarios HTML
                if not valid_emails:
                    print("📧 Etapa 10: Búsqueda en comentarios HTML...")
                    comments = soup.find_all(string=lambda text: isinstance(text, str) and text.strip().startswith('<!--'))
                    for comment in comments:
                        email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
                        comment_emails = re.findall(email_pattern, comment)
                        for email in comment_emails:
                            if is_valid_email(email):
                                valid_emails.append(email.lower())
                                print(f"   ✅ Email válido en comentario HTML: {email.lower()}")
                                break
                        if valid_emails:
                            break
                
                # Etapa 11: Búsqueda en formularios de contacto
                if not valid_emails:
                    print("📧 Etapa 11: Búsqueda en formularios de contacto...")
                    form_elements = soup.find_all(['input', 'textarea'], attrs={'type': ['email', 'text']})
                    for element in form_elements:
                        placeholder = element.get('placeholder', '')
                        value = element.get('value', '')
                        if '@' in placeholder or '@' in value:
                            email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
                            form_emails = re.findall(email_pattern, placeholder + ' ' + value)
                            for email in form_emails:
                                if is_valid_email(email):
                                    valid_emails.append(email.lower())
                                    print(f"   ✅ Email válido en formulario: {email.lower()}")
                                    break
                        if valid_emails:
                            break
                
                # Etapa 12: Búsqueda general como último recurso
                if not valid_emails:
                    print("📧 Etapa 12: Búsqueda general como último recurso...")
                    email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
                    all_emails = re.findall(email_pattern, content)
                    
                    print(f"📧 Emails encontrados en HTML: {len(all_emails)}")
                    if all_emails:
                        print(f"   📧 Lista completa de emails: {all_emails}")
                    
                    for email in all_emails:
                        if is_valid_email(email):
                            valid_emails.append(email.lower())
                            print(f"   ✅ Email válido: {email.lower()}")
                            break
                

                
                # Tomar el primer email válido
                if valid_emails:
                    contact_info['email'] = valid_emails[0]
                    print(f"📧 Email seleccionado: {contact_info['email']}")
                else:
                    print("❌ No se encontraron emails válidos")
                
                # MEJORADO: Buscar teléfono con patrones más específicos
                print("📞 Buscando teléfonos...")
                clean_text = soup.get_text(separator=' ', strip=True)
                phone_patterns = [
                    r'(\+34\s?[6-9]\d{8})',  # Móvil español
                    r'(\+34\s?9\d{8})',       # Fijo español
                    r'([6-9]\d{8})',          # Móvil sin +34
                    r'(9\d{8})',              # Fijo sin +34
                    r'tel["\s]*:["\s]*([+\d\s\-\(\)]+)',
                    r'telefono["\s]*:["\s]*([+\d\s\-\(\)]+)',
                    r'phone["\s]*:["\s]*([+\d\s\-\(\)]+)',
                    r'tlf["\s]*:["\s]*([+\d\s\-\(\)]+)',
                    r'contacto["\s]*:["\s]*([+\d\s\-\(\)]+)',
                    r'(\d{3}\s?\d{3}\s?\d{3})',  # Patrón 9 dígitos con espacios
                    r'(\d{2}\s?\d{3}\s?\d{2}\s?\d{2})',  # Patrón 9 dígitos con espacios
                ]
                
                for pattern in phone_patterns:
                    matches = re.findall(pattern, clean_text, re.IGNORECASE)
                    if matches:
                        # Limpiar el teléfono
                        phone = re.sub(r'[^\d+]', '', matches[0])
                        if len(phone) >= 9 and len(phone) <= 12:  # Teléfono español 9-12 dígitos
                            contact_info['phone'] = phone
                            print(f"📞 Teléfono encontrado: {contact_info['phone']}")
                            break
                
                # NOTA: Búsqueda de direcciones eliminada por baja calidad de resultados
                
                # Buscar redes sociales
                print("📱 Buscando redes sociales...")
                social_links = soup.find_all('a', href=re.compile(r'facebook|twitter|instagram|youtube|linkedin|tiktok'))
                for link in social_links:
                    href = link.get('href', '')
                    platform = None
                    if 'facebook' in href:
                        platform = 'facebook'
                    elif 'twitter' in href or 'x.com' in href:
                        platform = 'twitter'
                    elif 'instagram' in href:
                        platform = 'instagram'
                    elif 'youtube' in href:
                        platform = 'youtube'
                    elif 'linkedin' in href:
                        platform = 'linkedin'
                    elif 'tiktok' in href:
                        platform = 'tiktok'
                    
                    if platform and platform not in contact_info['social_media']:
                        contact_info['social_media'][platform] = href
                        print(f"📱 {platform.capitalize()}: {href}")
                
                # MEJORADO: Buscar descripción con patrones más específicos
                print("📝 Buscando descripciones...")
                description_elements = soup.find_all(['p', 'div'], string=re.compile(r'protectora|refugio|asociación|fundación|ayudamos|rescate|adopción|animales|perros|gatos|voluntarios|donación', re.IGNORECASE))
                descriptions = []
                for element in description_elements:
                    text = element.get_text(strip=True)
                    # Filtrar textos útiles
                    if (len(text) > 30 and len(text) < 800 and 
                        not re.search(r'[{}"\']', text) and  # No contenga caracteres extraños
                        not re.search(r'css|javascript|html|script', text, re.IGNORECASE)):  # No sea código
                        descriptions.append(text)
                
                if descriptions:
                    contact_info['description'] = descriptions[0]  # Tomar la primera descripción
                    print(f"📝 Descripción encontrada: {contact_info['description'][:100]}...")
                
                print(f"✅ Información extraída para: {protectora_name}")
                
            else:
                print(f"❌ Error: Status {resp.status} al acceder a {url}")
                
    except Exception as e:
        print(f"❌ Error procesando {url}: {e}")
    
    return contact_info

async def main():
    """Función principal."""
    print("🚀 Iniciando Crawler de Detalles de Protectoras MEJORADO v8.0")
    print("=" * 60)
    print("🎯 Objetivo: Extraer información detallada de 350 protectoras")
    print("🎯 Meta: 16% de emails válidos")
    print("🔧 Mejoras: Filtros menos restrictivos + 12 etapas de búsqueda")
    print("🔧 Estrategia: Buscar en secciones de contacto + texto limpio + atributos")
    print("🔧 Eliminado: Búsqueda de direcciones (baja calidad)")
    print("🔧 Nuevas etapas: Palabras clave, comentarios HTML, formularios")
    print("=" * 60)
    
    # Cargar las protectoras extraídas anteriormente
    protectoras = []
    try:
        with open("protectoras_faada_espana.jsonl", "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    protectoras.append(json.loads(line))
        print(f"📄 Cargadas {len(protectoras)} protectoras desde protectoras_faada_espana.jsonl")
    except FileNotFoundError:
        print("❌ No se encontró el archivo protectoras_faada_espana.jsonl")
        return
    
    # Tomar las primeras 350 protectoras que tengan website
    protectoras_con_website = [p for p in protectoras if p.get('website')]
    protectoras_a_revisar = protectoras_con_website[:350]
    
    print(f"🔍 Revisando {len(protectoras_a_revisar)} protectoras con website...")
    
    detailed_results = []
    
    async with aiohttp.ClientSession() as session:
        for i, protectora in enumerate(protectoras_a_revisar, 1):
            print(f"\n{'='*50}")
            print(f"📋 Protectora {i}/{len(protectoras_a_revisar)}")
            print(f"{'='*50}")
            
            contact_info = await extract_contact_info_from_website(
                session, 
                protectora['website'], 
                protectora['name']
            )
            
            detailed_results.append(contact_info)
            
            # Esperar entre requests para ser respetuoso
            await asyncio.sleep(2)
    
    # Guardar resultados
    print(f"\n💾 Guardando información detallada de {len(detailed_results)} protectoras...")
    
    # Guardar como JSON
    with open("protectoras_detalladas.json", "w", encoding="utf-8") as f:
        json.dump(detailed_results, f, ensure_ascii=False, indent=2)
    
    # Guardar como CSV
    with open("protectoras_detalladas.csv", "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            'name', 'website', 'email', 'phone', 'address', 'location', 
            'description', 'social_media', 'additional_info'
        ])
        
        for result in detailed_results:
            writer.writerow([
                result.get('name', ''),
                result.get('website', ''),
                result.get('email', ''),
                result.get('phone', ''),
                result.get('address', ''),
                result.get('location', ''),
                result.get('description', ''),
                json.dumps(result.get('social_media', {}), ensure_ascii=False),
                json.dumps(result.get('additional_info', {}), ensure_ascii=False)
            ])
    
    print("✅ Archivos guardados:")
    print("   📄 protectoras_detalladas.json")
    print("   📄 protectoras_detalladas.csv")
    
    # Estadísticas
    emails_found = sum(1 for r in detailed_results if r.get('email'))
    phones_found = sum(1 for r in detailed_results if r.get('phone'))
    addresses_found = sum(1 for r in detailed_results if r.get('address'))
    descriptions_found = sum(1 for r in detailed_results if r.get('description'))
    
    print(f"\n📊 Estadísticas de {len(detailed_results)} protectoras revisadas:")
    print(f"   📧 Con email: {emails_found} ({emails_found/len(detailed_results)*100:.1f}%)")
    print(f"   📞 Con teléfono: {phones_found} ({phones_found/len(detailed_results)*100:.1f}%)")
    print(f"   📍 Con dirección: {addresses_found} ({addresses_found/len(detailed_results)*100:.1f}%)")
    print(f"   📝 Con descripción: {descriptions_found} ({descriptions_found/len(detailed_results)*100:.1f}%)")
    
    # Mostrar ejemplos
    if detailed_results:
        print(f"\n🎯 Ejemplos de información extraída:")
        for i, result in enumerate(detailed_results[:3]):
            print(f"\n   {i+1}. {result['name']}")
            print(f"      🌐 Website: {result.get('website', 'N/A')}")
            print(f"      📧 Email: {result.get('email', 'No encontrado')}")
            print(f"      📞 Teléfono: {result.get('phone', 'No encontrado')}")
            print(f"      📍 Dirección: {result.get('address', 'No encontrado')}")
            if result.get('description'):
                print(f"      📝 Descripción: {result['description'][:100]}...")

if __name__ == "__main__":
    asyncio.run(main())
