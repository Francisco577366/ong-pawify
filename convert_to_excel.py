#!/usr/bin/env python3
"""
Script para convertir el archivo JSON de protectoras detalladas a Excel.
Crea un archivo Excel con formato mejorado y estadísticas.
"""

import json
import pandas as pd
from datetime import datetime
import os

def convert_json_to_excel():
    """Convertir el archivo JSON a Excel con formato mejorado."""
    
    print("🚀 Iniciando conversión de JSON a Excel...")
    print("=" * 50)
    
    # Cargar el archivo JSON
    try:
        with open("protectoras_detalladas.json", "r", encoding="utf-8") as f:
            data = json.load(f)
        print(f"📄 Cargadas {len(data)} protectoras desde protectoras_detalladas.json")
    except FileNotFoundError:
        print("❌ No se encontró el archivo protectoras_detalladas.json")
        return
    except json.JSONDecodeError as e:
        print(f"❌ Error al parsear el JSON: {e}")
        return
    
    # Preparar los datos para Excel
    excel_data = []
    
    for protectora in data:
        # Extraer redes sociales como texto separado por comas
        social_media = protectora.get('social_media', {})
        social_media_text = []
        if social_media.get('facebook'):
            social_media_text.append(f"Facebook: {social_media['facebook']}")
        if social_media.get('instagram'):
            social_media_text.append(f"Instagram: {social_media['instagram']}")
        if social_media.get('twitter'):
            social_media_text.append(f"Twitter: {social_media['twitter']}")
        if social_media.get('youtube'):
            social_media_text.append(f"YouTube: {social_media['youtube']}")
        if social_media.get('tiktok'):
            social_media_text.append(f"TikTok: {social_media['tiktok']}")
        if social_media.get('linkedin'):
            social_media_text.append(f"LinkedIn: {social_media['linkedin']}")
        
        social_media_str = " | ".join(social_media_text) if social_media_text else ""
        
        # Crear fila para Excel
        row = {
            'Nombre de la Protectora': protectora.get('name', ''),
            'Website': protectora.get('website', ''),
            'Email': protectora.get('email', ''),
            'Teléfono': protectora.get('phone', ''),
            'Dirección': protectora.get('address', ''),
            'Ubicación': protectora.get('location', ''),
            'Descripción': protectora.get('description', ''),
            'Redes Sociales': social_media_str,
            'Información Adicional': json.dumps(protectora.get('additional_info', {}), ensure_ascii=False)
        }
        
        excel_data.append(row)
    
    # Crear DataFrame
    df = pd.DataFrame(excel_data)
    
    # Crear archivo Excel con formato
    filename = f"protectoras_detalladas_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    
    with pd.ExcelWriter(filename, engine='openpyxl') as writer:
        # Hoja principal con datos
        df.to_excel(writer, sheet_name='Protectoras', index=False)
        
        # Obtener el workbook y worksheet para formatear
        workbook = writer.book
        worksheet = writer.sheets['Protectoras']
        
        # Ajustar ancho de columnas
        for column in worksheet.columns:
            max_length = 0
            column_letter = column[0].column_letter
            
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            
            # Limitar el ancho máximo a 50 caracteres
            adjusted_width = min(max_length + 2, 50)
            worksheet.column_dimensions[column_letter].width = adjusted_width
        
        # Formatear encabezados
        from openpyxl.styles import Font, PatternFill, Alignment
        
        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
        header_alignment = Alignment(horizontal="center", vertical="center")
        
        for cell in worksheet[1]:
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
        
        # Crear hoja de estadísticas
        stats_data = []
        
        # Estadísticas generales
        total_protectoras = len(df)
        emails_found = len(df[df['Email'] != ''])
        phones_found = len(df[df['Teléfono'] != ''])
        addresses_found = len(df[df['Dirección'] != ''])
        descriptions_found = len(df[df['Descripción'] != ''])
        social_media_found = len(df[df['Redes Sociales'] != ''])
        
        stats_data.extend([
            ['ESTADÍSTICAS GENERALES', ''],
            ['Total de Protectoras', total_protectoras],
            ['Con Email', f"{emails_found} ({emails_found/total_protectoras*100:.1f}%)"],
            ['Con Teléfono', f"{phones_found} ({phones_found/total_protectoras*100:.1f}%)"],
            ['Con Dirección', f"{addresses_found} ({addresses_found/total_protectoras*100:.1f}%)"],
            ['Con Descripción', f"{descriptions_found} ({descriptions_found/total_protectoras*100:.1f}%)"],
            ['Con Redes Sociales', f"{social_media_found} ({social_media_found/total_protectoras*100:.1f}%)"],
            ['', ''],
        ])
        
        # Estadísticas de redes sociales
        facebook_count = len(df[df['Redes Sociales'].str.contains('Facebook', na=False)])
        instagram_count = len(df[df['Redes Sociales'].str.contains('Instagram', na=False)])
        twitter_count = len(df[df['Redes Sociales'].str.contains('Twitter', na=False)])
        youtube_count = len(df[df['Redes Sociales'].str.contains('YouTube', na=False)])
        tiktok_count = len(df[df['Redes Sociales'].str.contains('TikTok', na=False)])
        linkedin_count = len(df[df['Redes Sociales'].str.contains('LinkedIn', na=False)])
        
        stats_data.extend([
            ['ESTADÍSTICAS DE REDES SOCIALES', ''],
            ['Facebook', f"{facebook_count} ({facebook_count/total_protectoras*100:.1f}%)"],
            ['Instagram', f"{instagram_count} ({instagram_count/total_protectoras*100:.1f}%)"],
            ['Twitter', f"{twitter_count} ({twitter_count/total_protectoras*100:.1f}%)"],
            ['YouTube', f"{youtube_count} ({youtube_count/total_protectoras*100:.1f}%)"],
            ['TikTok', f"{tiktok_count} ({tiktok_count/total_protectoras*100:.1f}%)"],
            ['LinkedIn', f"{linkedin_count} ({linkedin_count/total_protectoras*100:.1f}%)"],
            ['', ''],
        ])
        
        # Información del archivo
        stats_data.extend([
            ['INFORMACIÓN DEL ARCHIVO', ''],
            ['Fecha de Creación', datetime.now().strftime('%d/%m/%Y %H:%M:%S')],
            ['Fuente de Datos', 'FAADA - Entidades y Asociaciones Protectoras'],
            ['Total de Registros', total_protectoras],
            ['Archivo Original', 'protectoras_detalladas.json'],
        ])
        
        # Crear DataFrame de estadísticas
        stats_df = pd.DataFrame(stats_data, columns=['Métrica', 'Valor'])
        stats_df.to_excel(writer, sheet_name='Estadísticas', index=False)
        
        # Formatear hoja de estadísticas
        stats_worksheet = writer.sheets['Estadísticas']
        
        # Ajustar ancho de columnas en estadísticas
        for column in stats_worksheet.columns:
            max_length = 0
            column_letter = column[0].column_letter
            
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            
            adjusted_width = min(max_length + 2, 40)
            stats_worksheet.column_dimensions[column_letter].width = adjusted_width
        
        # Formatear encabezados de estadísticas
        for cell in stats_worksheet[1]:
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
    
    print(f"✅ Archivo Excel creado: {filename}")
    print(f"📊 Estadísticas incluidas:")
    print(f"   📧 Emails: {emails_found}/{total_protectoras} ({emails_found/total_protectoras*100:.1f}%)")
    print(f"   📞 Teléfonos: {phones_found}/{total_protectoras} ({phones_found/total_protectoras*100:.1f}%)")
    print(f"   📱 Redes Sociales: {social_media_found}/{total_protectoras} ({social_media_found/total_protectoras*100:.1f}%)")
    print(f"   📝 Descripciones: {descriptions_found}/{total_protectoras} ({descriptions_found/total_protectoras*100:.1f}%)")
    
    return filename

if __name__ == "__main__":
    convert_json_to_excel()
