#!/usr/bin/env python3
"""
Crawler para obtener información de protectoras de animales en España usando Azure APIs.
Utiliza Azure Cognitive Services (Bing Search API) y Azure Maps API para encontrar protectoras reales.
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
from datetime import datetime

# Configuración de Azure APIs
AZURE_BING_SEARCH_KEY = os.getenv('AZURE_BING_SEARCH_KEY', '')
AZURE_MAPS_KEY = os.getenv('AZURE_MAPS_KEY', '')
AZURE_COGNITIVE_SERVICES_ENDPOINT = os.getenv('AZURE_COGNITIVE_SERVICES_ENDPOINT', '')

# Ciudades principales de España para buscar protectoras
SPANISH_CITIES = [
    "Madrid", "Barcelona", "Valencia", "Sevilla", "Zaragoza", "Málaga", "Murcia", 
    "Palma de Mallorca", "Las Palmas de Gran Canaria", "Bilbao", "Alicante", 
    "Córdoba", "Valladolid", "Vigo", "Gijón", "L'Hospitalet de Llobregat", 
    "A Coruña", "Vitoria-Gasteiz", "Granada", "Elche", "Tarrasa", "Oviedo", 
    "Badalona", "Cartagena", "Jerez de la Frontera", "Sabadell", "Móstoles", 
    "Alcalá de Henares", "Pamplona", "Fuenlabrada", "Almería", "Leganés", 
    "San Sebastián", "Santander", "Castellón de la Plana", "Burgos", "Albacete", 
    "Alcorcón", "Getafe", "Salamanca", "Logroño", "Huelva", "Marbella", "Lleida", 
    "Tarragona", "León", "Cádiz", "Jaén", "Girona", "Lugo", "Cáceres", "Toledo"
]

async def search_protectoras_azure_bing(city: str) -> List[Dict]:
    """Buscar protectoras usando Azure Bing Search API."""
    protectoras = []
    
    if not AZURE_BING_SEARCH_KEY or not AZURE_COGNITIVE_SERVICES_ENDPOINT:
        print(f"❌ No se configuró Azure Bing Search API para {city}")
        return protectoras
    
    search_terms = [
        f"protectora de animales {city}",
        f"refugio de animales {city}",
        f"asociación protectora de animales {city}",
        f"centro de acogida de animales {city}",
        f"perrera municipal {city}",
        f"albergue de animales {city}"
    ]
    
    headers = {
        'Ocp-Apim-Subscription-Key': AZURE_BING_SEARCH_KEY,
        'Accept': 'application/json'
    }
    
    for search_term in search_terms:
        try:
            url = f"{AZURE_COGNITIVE_SERVICES_ENDPOINT}/v7.0/search"
            params = {
                'q': search_term,
                'count': 10,
                'mkt': 'es-ES',
                'responseFilter': 'Webpages',
                'safeSearch': 'Moderate'
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, headers=headers) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        
                        if 'webPages' in data and 'value' in data['webPages']:
                            for webpage in data['webPages']['value']:
                                # Extraer información de la página web
                                website_url = webpage.get('url', '')
                                if website_url:
                                    protectora_info = await extract_protectora_info(website_url, city)
                                    if protectora_info:
                                        protectoras.append(protectora_info)
                                        print(f"✅ Extraída: {protectora_info['name']} en {city}")
                        
                        else:
                            print(f"📭 No se encontraron resultados para '{search_term}' en {city}")
                    
                    elif resp.status == 401:
                        print(f"❌ Error de autenticación en Azure Bing Search API para {city}")
                    elif resp.status == 429:
                        print(f"⚠️  Límite de rate excedido para {city}, esperando...")
                        await asyncio.sleep(60)  # Esperar 1 minuto
                    else:
                        print(f"❌ Error HTTP {resp.status} para {city}")
            
            # Esperar entre requests para respetar límites de API
            await asyncio.sleep(1)
            
        except Exception as e:
            print(f"❌ Error buscando en {city}: {e}")
    
    return protectoras

async def search_protectoras_azure_maps(city: str) -> List[Dict]:
    """Buscar protectoras usando Azure Maps API."""
    protectoras = []
    
    if not AZURE_MAPS_KEY:
        print(f"❌ No se configuró Azure Maps API para {city}")
        return protectoras
    
    search_terms = [
        f"protectora de animales {city}",
        f"refugio de animales {city}",
        f"asociación protectora de animales {city}",
        f"centro de acogida de animales {city}"
    ]
    
    for search_term in search_terms:
        try:
            # Buscar POIs (Points of Interest) usando Azure Maps Search API
            url = "https://atlas.microsoft.com/search/poi/json"
            params = {
                'api-version': '1.0',
                'query': search_term,
                'limit': 10,
                'countrySet': 'ES',
                'language': 'es-ES'
            }
            
            headers = {
                'subscription-key': AZURE_MAPS_KEY
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, headers=headers) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        
                        if 'results' in data:
                            for result in data['results']:
                                # Verificar que sea una protectora válida
                                if is_valid_protectora_azure(result):
                                    protectora = {
                                        'name': result.get('poi', {}).get('name', ''),
                                        'address': result.get('address', {}).get('freeformAddress', ''),
                                        'phone': result.get('poi', {}).get('phone', ''),
                                        'website': result.get('poi', {}).get('url', ''),
                                        'rating': result.get('poi', {}).get('rating', 0),
                                        'location': {
                                            'lat': result.get('position', {}).get('lat', 0),
                                            'lng': result.get('position', {}).get('lon', 0)
                                        },
                                        'categories': result.get('poi', {}).get('categorySet', []),
                                        'city': city,
                                        'source': 'Azure Maps API'
                                    }
                                    
                                    protectoras.append(protectora)
                                    print(f"✅ Encontrada: {protectora['name']} en {city}")
                        
                        else:
                            print(f"📭 No se encontraron resultados para '{search_term}' en {city}")
                    
                    elif resp.status == 401:
                        print(f"❌ Error de autenticación en Azure Maps API para {city}")
                    elif resp.status == 429:
                        print(f"⚠️  Límite de rate excedido para {city}, esperando...")
                        await asyncio.sleep(60)
                    else:
                        print(f"❌ Error HTTP {resp.status} para {city}")
            
            # Esperar entre requests
            await asyncio.sleep(1)
            
        except Exception as e:
            print(f"❌ Error en Azure Maps para {city}: {e}")
    
    return protectoras

def is_valid_protectora_azure(result: Dict) -> bool:
    """Verificar si es una protectora válida en Azure Maps."""
    poi = result.get('poi', {})
    name = poi.get('name', '').lower()
    categories = poi.get('categorySet', [])
    
    # Palabras clave que indican que es una protectora
    protectora_keywords = [
        'protectora', 'refugio', 'albergue', 'asociación', 'fundación', 
        'centro de acogida', 'perrera', 'sociedad protectora', 'amigos de los animales',
        'defensa animal', 'protección animal', 'rescate animal'
    ]
    
    # Categorías de Azure Maps que podrían ser protectoras
    protectora_categories = [
        'animal shelter', 'veterinary clinic', 'animal hospital', 'pet services',
        'animal welfare', 'charity', 'non-profit organization'
    ]
    
    # Verificar nombre
    name_match = any(keyword in name for keyword in protectora_keywords)
    
    # Verificar categorías
    category_match = any(
        any(cat.lower() in category.get('name', '').lower() for cat in protectora_categories)
        for category in categories
    )
    
    return name_match or category_match

async def extract_protectora_info(url: str, city: str) -> Dict:
    """Extraer información de la página web de una protectora."""
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers, timeout=30) as resp:
                if resp.status == 200:
                    content = await resp.text()
                    soup = BeautifulSoup(content, 'html.parser')
                    
                    # Extraer nombre del título o encabezados
                    title = soup.find('title')
                    name = title.get_text(strip=True) if title else ''
                    
                    # Buscar información de contacto
                    email = extract_email(soup)
                    phone = extract_phone(soup)
                    address = extract_address(soup)
                    
                    # Buscar redes sociales
                    social_media = extract_social_media(soup)
                    
                    return {
                        'name': name,
                        'website': url,
                        'email': email,
                        'phone': phone,
                        'address': address,
                        'social_media': social_media,
                        'city': city,
                        'source': 'Azure Bing Search + Web Scraping'
                    }
    
    except Exception as e:
        print(f"❌ Error extrayendo información de {url}: {e}")
    
    return None

def extract_email(soup: BeautifulSoup) -> str:
    """Extraer email de la página web."""
    # Buscar en enlaces mailto
    mailto_links = soup.find_all('a', href=re.compile(r'^mailto:'))
    for link in mailto_links:
        href = link.get('href', '')
        if href.startswith('mailto:'):
            return href[7:]  # Remover 'mailto:'
    
    # Buscar en el texto
    text = soup.get_text()
    email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
    emails = re.findall(email_pattern, text)
    
    for email in emails:
        if 'example.com' not in email and 'test.com' not in email:
            return email
    
    return ''

def extract_phone(soup: BeautifulSoup) -> str:
    """Extraer teléfono de la página web."""
    text = soup.get_text()
    phone_patterns = [
        r'(\+34\s?[6-9]\d{8})',  # Móvil español
        r'(\+34\s?9\d{8})',       # Fijo español
        r'([6-9]\d{8})',          # Móvil sin +34
        r'(9\d{8})'               # Fijo sin +34
    ]
    
    for pattern in phone_patterns:
        matches = re.findall(pattern, text)
        if matches:
            return matches[0]
    
    return ''

def extract_address(soup: BeautifulSoup) -> str:
    """Extraer dirección de la página web."""
    # Buscar en elementos con palabras clave de dirección
    address_keywords = ['dirección', 'address', 'ubicación', 'location', 'dir']
    
    for keyword in address_keywords:
        elements = soup.find_all(string=re.compile(keyword, re.IGNORECASE))
        for element in elements:
            parent = element.parent
            if parent:
                text = parent.get_text()
                # Buscar patrones de dirección española
                address_pattern = r'([A-Za-z\s]+,\s*\d+[A-Za-z\s]*,\s*\d{5}\s+[A-Za-z\s]+)'
                matches = re.findall(address_pattern, text)
                if matches:
                    return matches[0]
    
    return ''

def extract_social_media(soup: BeautifulSoup) -> Dict:
    """Extraer redes sociales de la página web."""
    social_media = {}
    
    # Buscar enlaces de redes sociales
    social_links = soup.find_all('a', href=re.compile(r'facebook|twitter|instagram|youtube|linkedin|tiktok'))
    
    for link in social_links:
        href = link.get('href', '')
        
        if 'facebook' in href:
            social_media['facebook'] = href
        elif 'twitter' in href or 'x.com' in href:
            social_media['twitter'] = href
        elif 'instagram' in href:
            social_media['instagram'] = href
        elif 'youtube' in href:
            social_media['youtube'] = href
        elif 'linkedin' in href:
            social_media['linkedin'] = href
        elif 'tiktok' in href:
            social_media['tiktok'] = href
    
    return social_media

async def main():
    """Función principal."""
    print("🚀 Iniciando Crawler de Protectoras con Azure APIs")
    print("=" * 60)
    print("🎯 Objetivo: Buscar protectoras en 50 ciudades principales de España")
    print("🔧 APIs: Azure Bing Search API + Azure Maps API")
    print("=" * 60)
    
    if not AZURE_BING_SEARCH_KEY and not AZURE_MAPS_KEY:
        print("❌ ERROR: No se configuraron las claves de API de Azure")
        print("📝 Configura las siguientes variables de entorno:")
        print("   - AZURE_BING_SEARCH_KEY")
        print("   - AZURE_MAPS_KEY")
        print("   - AZURE_COGNITIVE_SERVICES_ENDPOINT")
        return
    
    all_protectoras = []
    
    for i, city in enumerate(SPANISH_CITIES, 1):
        print(f"\n{'='*50}")
        print(f"🏙️  Ciudad {i}/{len(SPANISH_CITIES)}: {city}")
        print(f"{'='*50}")
        
        # Buscar con Azure Bing Search API
        if AZURE_BING_SEARCH_KEY:
            print(f"🔍 Buscando con Azure Bing Search API...")
            bing_protectoras = await search_protectoras_azure_bing(city)
            all_protectoras.extend(bing_protectoras)
        
        # Buscar con Azure Maps API
        if AZURE_MAPS_KEY:
            print(f"🔍 Buscando con Azure Maps API...")
            maps_protectoras = await search_protectoras_azure_maps(city)
            all_protectoras.extend(maps_protectoras)
        
        # Esperar entre ciudades
        await asyncio.sleep(2)
    
    # Eliminar duplicados basándose en nombre y ciudad
    unique_protectoras = []
    seen = set()
    
    for protectora in all_protectoras:
        key = (protectora['name'].lower(), protectora['city'].lower())
        if key not in seen:
            seen.add(key)
            unique_protectoras.append(protectora)
    
    print(f"\n💾 Guardando {len(unique_protectoras)} protectoras únicas...")
    
    # Guardar como JSON
    with open("protectoras_azure_espana.json", "w", encoding="utf-8") as f:
        json.dump(unique_protectoras, f, ensure_ascii=False, indent=2)
    
    # Guardar como CSV
    with open("protectoras_azure_espana.csv", "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            'name', 'address', 'phone', 'website', 'rating', 'location_lat', 
            'location_lng', 'categories', 'city', 'source', 'email', 'social_media'
        ])
        
        for protectora in unique_protectoras:
            writer.writerow([
                protectora.get('name', ''),
                protectora.get('address', ''),
                protectora.get('phone', ''),
                protectora.get('website', ''),
                protectora.get('rating', 0),
                protectora.get('location', {}).get('lat', 0),
                protectora.get('location', {}).get('lng', 0),
                json.dumps(protectora.get('categories', []), ensure_ascii=False),
                protectora.get('city', ''),
                protectora.get('source', ''),
                protectora.get('email', ''),
                json.dumps(protectora.get('social_media', {}), ensure_ascii=False)
            ])
    
    print("✅ Archivos guardados:")
    print("   📄 protectoras_azure_espana.json")
    print("   📄 protectoras_azure_espana.csv")
    
    # Estadísticas
    print(f"\n📊 Estadísticas de {len(unique_protectoras)} protectoras encontradas:")
    print(f"   🏙️  Ciudades cubiertas: {len(set(p['city'] for p in unique_protectoras))}")
    print(f"   📧 Con email: {sum(1 for p in unique_protectoras if p.get('email'))}")
    print(f"   📞 Con teléfono: {sum(1 for p in unique_protectoras if p.get('phone'))}")
    print(f"   🌐 Con website: {sum(1 for p in unique_protectoras if p.get('website'))}")
    print(f"   📱 Con redes sociales: {sum(1 for p in unique_protectoras if p.get('social_media'))}")

if __name__ == "__main__":
    asyncio.run(main())
