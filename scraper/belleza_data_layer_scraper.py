# backend/scraper/belleza_data_layer_scraper.py
import requests
from bs4 import BeautifulSoup
import json
import re
from sqlalchemy.orm import Session
from app.models import Category, Product, PriceHistory
from app.database import SessionLocal
import time
import random

time.sleep(2)  # Espera 2 segundos antes de hacer la petición

def get_random_headers():
    # Lista de User-Agents más comunes y actualizados
    user_agents = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Safari/605.1.15",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
        "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:109.0) Gecko/20100101 Firefox/117.0"
    ]
    return {
        "User-Agent": random.choice(user_agents), # ¡Rotación!
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
        "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Cache-Control": "max-age=0",
        "Referer": "https://www.google.com/" # ¡Simular que llegamos desde Google!
    }

def scrape_belleza_from_data_layer():
    """Extrae productos de la categoría 'Belleza' desde el dataLayer"""
    url = "https://www.exito.com/mercado?vendido-por=exito&category-1=mercado&facets=vendido-por%2Ccategory-1&sort=orders_desc&page=0"

    # Aumentar y hacer aleatorio el delay
    sleep_time = random.uniform(3, 8) 
    print(f"Esperando {sleep_time:.2f} segundos...")
    time.sleep(sleep_time)

    try:
        print("Navegando a la página de mercado con nuevos headers...")
        headers = get_random_headers() # ¡Usar headers aleatorios!
        response = requests.get(url, headers=headers)
        
        # ... (El resto del código de Beautiful Soup y dataLayer es correcto)
        
        print(f"-------------------------->. {response.status_code}") # Mostrar status code
        response.raise_for_status()
        
        # ... (resto del código para parsear dataLayer)
        
    except requests.exceptions.HTTPError as e:
        if e.response.status_code == 403:
            raise Exception("Error 403: Acceso denegado. El servidor bloqueó la solicitud. **Intenta con Playwright/Selenium o proxies si persiste.**")
        else:
            raise e
    except Exception as e:
        print(f"Error al extraer desde dataLayer: {e}")
        raise






def scrape_belleza_from_data_layer():
    """Extrae productos de la categoría 'Belleza' desde el dataLayer"""
    # url = "https://www.exito.com/belleza"
    url = "https://www.exito.com/mercado?vendido-por=exito&category-1=mercado&facets=vendido-por%2Ccategory-1&sort=orders_desc&page=0"
    # Headers más realistas para evitar el 403
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
        "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Cache-Control": "max-age=0",
    }

    try:
        print("Navegando a la página de mercado...")
        response = requests.get(url, headers=headers)
        print("-------------------------->.",response.status_code)
        response.raise_for_status()

        # Buscar el script que contiene el dataLayer
        soup = BeautifulSoup(response.text, 'html.parser')
        script_tags = soup.find_all('script', type='text/javascript')

        data_layer_json = None
        for script in script_tags:
            if 'dataLayer' in script.text:
                # Buscar el objeto dataLayer usando regex
                match = re.search(r'dataLayer\s*=\s*(\[.*?\]);', script.text, re.DOTALL)
                if match:
                    data_layer_str = match.group(1)
                    try:
                        data_layer_json = json.loads(data_layer_str)
                        break
                    except json.JSONDecodeError:
                        continue

        if not data_layer_json:
            raise Exception("No se encontró el dataLayer en la página")

        # Buscar el evento 'view_item_list' que contiene los productos
        products_data = []
        for event in data_layer_json:
            if 'ecommerce' in event and 'items' in event['ecommerce']:
                products_data = event['ecommerce']['items']
                break

        if not products_data:
            raise Exception("No se encontraron productos en el dataLayer")

        print(f"Scrapeados {len(products_data)} productos desde dataLayer")
        return products_data

    except requests.exceptions.HTTPError as e:
        if e.response.status_code == 403:
            raise Exception("Error 403: Acceso denegado. El servidor bloqueó la solicitud. Prueba con proxies o espera.")
        else:
            raise e
    except Exception as e:
        print(f"Error al extraer desde dataLayer: {e}")
        raise

def save_products_to_db(products_data):
    """Guarda productos scrapeados en la base de datos"""
    db: Session = SessionLocal()

    # Obtener o crear categoría "Belleza"
    category = db.query(Category).filter(Category.name == "Belleza").first()
    if not category:
        category = Category(
            name="Belleza",
            exito_category_url="https://www.exito.com/belleza"
        )
        db.add(category)
        db.commit()
        db.refresh(category)

    for data in products_data:
        # Verificar si el producto ya existe
        existing_product = db.query(Product).filter(Product.product_url == f"https://www.exito.com/p/{data['item_id']}").first()
        if existing_product:
            print(f"Producto ya existe: {data['item_name']}")
            continue

        # Crear nuevo producto
        product = Product(
            name=data["item_name"],
            current_price=float(data["price"]),
            original_price=None,  # No tenemos precio original en dataLayer
            image_url="",  # No tenemos imagen en dataLayer (podemos buscarla después)
            category_id=category.id,
            product_url=f"https://www.exito.com/p/{data['item_id']}",
            referral_url=f"https://www.exito.com/p/{data['item_id']}?utm_source=clickam&utm_medium=referral&utm_campaign=demo"
        )
        db.add(product)
        db.commit()
        db.refresh(product)

        # Registrar precio histórico
        price_history = PriceHistory(
            product_id=product.id,
            price=product.current_price
        )
        db.add(price_history)
        db.commit()

        print(f"Producto guardado: {product.name}")

    db.close()

def run_belleza_data_layer_scraper():
    """Función principal que ejecuta scraping y guardado"""
    print("Iniciando scraper de Belleza desde dataLayer...")
    products = scrape_belleza_from_data_layer()
    save_products_to_db(products)
    print("Scraper de Belleza desde dataLayer finalizado")