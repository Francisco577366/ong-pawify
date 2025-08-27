#!/usr/bin/env python3
"""
Crawler para obtener información de protectoras de animales en España usando Google Cloud APIs.
Utiliza Google Places API y Google Custom Search API para encontrar protectoras reales.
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

# Configuración de Google Cloud APIs
GOOGLE_PLACES_API_KEY = os.getenv('GOOGLE_PLACES_API_KEY', '')
GOOGLE_CUSTOM_SEARCH_API_KEY = os.getenv('GOOGLE_CUSTOM_SEARCH_API_KEY', '')
GOOGLE_CUSTOM_SEARCH_ENGINE_ID = os.getenv('GOOGLE_CUSTOM_SEARCH_ENGINE_ID', '')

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

async def search_protectoras_google_places(city: str) -> List[Dict]:
    """Buscar protectoras usando Google Places API."""
    protectoras = []
    
    if not GOOGLE_PLACES_API_KEY:
        print(f"❌ No se configuró GOOGLE_PLACES_API_KEY para {city}")
        return protectoras
    
    search_terms = [
        f"protectora de animales {city}",
        f"refugio de animales {city}",
        f"asociación protectora de animales {city}",
        f"centro de acogida de animales {city}",
        f"perrera municipal {city}",
        f"albergue de animales {city}"
    ]
    
    for search_term in search_terms:
        try:
            url = "https://maps.googleapis.com/maps/api/place/textsearch/json"
            params = {
                'query': search_term,
                'key': GOOGLE_PLACES_API_KEY,
                'language': 'es',
                'region': 'es'
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        
                        if data.get('status') == 'OK':
                            for place in data.get('results', []):
                                protectora = {
                                    'name': place.get('name', ''),
                                    'address': place.get('formatted_address', ''),
                                    'phone': place.get('formatted_phone_number', ''),
                                    'website': place.get('website', ''),
                                    'rating': place.get('rating', 0),
                                    'place_id': place.get('place_id', ''),
                                    'location': {
                                        'lat': place.get('geometry', {}).get('location', {}).get('lat', 0),
                                        'lng': place.get('geometry', {}).get('location', {}).get('lng', 0)
                                    },
                                    'types': place.get('types', []),
                                    'city': city,
                                    'source': 'Google Places API'
                                }
                                
                                # Verificar que sea una protectora real
                                if is_valid_protectora(protectora):
                                    protectoras.append(protectora)
                                    print(f"✅ Encontrada: {protectora['name']} en {city}")
                        
                        elif data.get('status') == 'ZERO_RESULTS':
                            print(f"📭 No se encontraron resultados para '{search_term}' en {city}")
                        else:
                            print(f"❌ Error en Google Places API para {city}: {data.get('status')}")
                    
                    else:
                        print(f"❌ Error HTTP {resp.status} para {city}")
            
            # Esperar entre requests para respetar límites de API
            await asyncio.sleep(1)
            
        except Exception as e:
            print(f"❌ Error buscando en {city}: {e}")
    
    return protectoras

async def search_protectoras_google_custom_search(city: str) -> List[Dict]:
    """Buscar protectoras usando Google Custom Search API."""
    protectoras = []
    
    if not GOOGLE_CUSTOM_SEARCH_API_KEY or not GOOGLE_CUSTOM_SEARCH_ENGINE_ID:
        print(f"❌ No se configuraron las claves de Google Custom Search para {city}")
        return protectoras
    
    search_terms = [
        f"protectora de animales {city}",
        f"refugio de animales {city}",
        f"asociación protectora de animales {city}",
        f"centro de acogida de animales {city}"
    ]
    
    for search_term in search_terms:
        try:
            url = "https://www.googleapis.com/customsearch/v1"
            params = {
                'key': GOOGLE_CUSTOM_SEARCH_API_KEY,
                'cx': GOOGLE_CUSTOM_SEARCH_ENGINE_ID,
                'q': search_term,
                'num': 10,
                'lr': 'lang_es',
                'cr': 'countryES'
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        
                        if 'items' in data:
                            for item in data.get('items', []):
                                # Extraer información de la página web
                                website_url = item.get('link', '')
                                if website_url:
                                    protectora_info = await extract_protectora_info(website_url, city)
                                    if protectora_info:
                                        protectoras.append(protectora_info)
                                        print(f"✅ Extraída: {protectora_info['name']} en {city}")
                        
                        else:
                            print(f"📭 No se encontraron resultados para '{search_term}' en {city}")
                    
                    else:
                        print(f"❌ Error HTTP {resp.status} para {city}")
            
            # Esperar entre requests
            await asyncio.sleep(1)
            
        except Exception as e:
            print(f"❌ Error en Custom Search para {city}: {e}")
    
    return protectoras

def is_valid_protectora(protectora: Dict) -> bool:
    """Verificar si es una protectora válida."""
    name = protectora.get('name', '').lower()
    
    # Palabras clave que indican que es una protectora
    protectora_keywords = [
        'protectora', 'refugio', 'albergue', 'asociación', 'fundación', 
        'centro de acogida', 'perrera', 'sociedad protectora', 'amigos de los animales',
        'defensa animal', 'protección animal', 'rescate animal'
    ]
    
    # Verificar que el nombre contenga palabras clave de protectora
    return any(keyword in name for keyword in protectora_keywords)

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
                        'source': 'Google Custom Search + Web Scraping'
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
    print("🚀 Iniciando Crawler de Protectoras con Google Cloud APIs")
    print("=" * 60)
    print("🎯 Objetivo: Buscar protectoras en 50 ciudades principales de España")
    print("🔧 APIs: Google Places API + Google Custom Search API")
    print("=" * 60)
    
    if not GOOGLE_PLACES_API_KEY and not GOOGLE_CUSTOM_SEARCH_API_KEY:
        print("❌ ERROR: No se configuraron las claves de API de Google Cloud")
        print("📝 Configura las siguientes variables de entorno:")
        print("   - GOOGLE_PLACES_API_KEY")
        print("   - GOOGLE_CUSTOM_SEARCH_API_KEY")
        print("   - GOOGLE_CUSTOM_SEARCH_ENGINE_ID")
        return
    
    all_protectoras = []
    
    for i, city in enumerate(SPANISH_CITIES, 1):
        print(f"\n{'='*50}")
        print(f"🏙️  Ciudad {i}/{len(SPANISH_CITIES)}: {city}")
        print(f"{'='*50}")
        
        # Buscar con Google Places API
        if GOOGLE_PLACES_API_KEY:
            print(f"🔍 Buscando con Google Places API...")
            places_protectoras = await search_protectoras_google_places(city)
            all_protectoras.extend(places_protectoras)
        
        # Buscar con Google Custom Search API
        if GOOGLE_CUSTOM_SEARCH_API_KEY:
            print(f"🔍 Buscando con Google Custom Search API...")
            custom_protectoras = await search_protectoras_google_custom_search(city)
            all_protectoras.extend(custom_protectoras)
        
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
    with open("protectoras_google_cloud_espana.json", "w", encoding="utf-8") as f:
        json.dump(unique_protectoras, f, ensure_ascii=False, indent=2)
    
    # Guardar como CSV
    with open("protectoras_google_cloud_espana.csv", "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            'name', 'address', 'phone', 'website', 'rating', 'place_id',
            'latitude', 'longitude', 'types', 'city', 'source', 'email',
            'social_media'
        ])
        
        for protectora in unique_protectoras:
            writer.writerow([
                protectora.get('name', ''),
                protectora.get('address', ''),
                protectora.get('phone', ''),
                protectora.get('website', ''),
                protectora.get('rating', 0),
                protectora.get('place_id', ''),
                protectora.get('location', {}).get('lat', 0),
                protectora.get('location', {}).get('lng', 0),
                ','.join(protectora.get('types', [])),
                protectora.get('city', ''),
                protectora.get('source', ''),
                protectora.get('email', ''),
                json.dumps(protectora.get('social_media', {}), ensure_ascii=False)
            ])
    
    print("✅ Archivos guardados:")
    print("   📄 protectoras_google_cloud_espana.json")
    print("   📄 protectoras_google_cloud_espana.csv")
    
    # Estadísticas
    print(f"\n📊 Estadísticas de {len(unique_protectoras)} protectoras encontradas:")
    print(f"   🏙️  Ciudades cubiertas: {len(set(p['city'] for p in unique_protectoras))}")
    print(f"   📧 Con email: {sum(1 for p in unique_protectoras if p.get('email'))}")
    print(f"   📞 Con teléfono: {sum(1 for p in unique_protectoras if p.get('phone'))}")
    print(f"   🌐 Con website: {sum(1 for p in unique_protectoras if p.get('website'))}")
    print(f"   📱 Con redes sociales: {sum(1 for p in unique_protectoras if p.get('social_media'))}")

if __name__ == "__main__":
    asyncio.run(main())
