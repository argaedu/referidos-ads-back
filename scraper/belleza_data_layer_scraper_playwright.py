# backend/scraper/belleza_data_layer_scraper_playwright.py
import json
import re
import time
from playwright.sync_api import sync_playwright
# Importaciones de tu base de datos (mantener)
from app.models import Category, Product, PriceHistory
from app.database import SessionLocal
from sqlalchemy.orm import Session
# Ya no necesitamos requests ni bs4 para la navegación, Playwright lo hace

def scrape_belleza_from_data_layer():
    """Extrae productos desde el dataLayer usando Playwright."""
    url = "https://www.exito.com/mercado?vendido-por=exito&category-1=mercado&facets=vendido-por%2Ccategory-1&sort=orders_desc&page=0"
    data_layer_json = None

    # Inicializar Playwright
    with sync_playwright() as p:
        print("Iniciando navegador Playwright (¡Modo anti-bot activado!)...")
        # Usamos Chromium y configuramos el User-Agent
        browser = p.chromium.launch(headless=True) # Usa headless=False para ver el navegador
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = context.new_page()

        try:
            print(f"Navegando a {url}...")
            # Navegar y esperar hasta que la red esté inactiva (la página terminó de cargar)
            response = page.goto(url, wait_until="networkidle")
            
            print(f"-------------------------->. Status Code: {response.status}")
            
            if response.status == 403:
                # Playwright maneja los 403, pero si lo vemos es que el bloqueo es muy severo
                 raise Exception("Error 403: Acceso denegado con Playwright. Se requiere proxy.")

            # Obtener el contenido HTML de la página (ya renderizado)
            html_content = page.content()

            # Buscar el script que contiene el dataLayer
            # Ya no necesitamos BeautifulSoup, buscamos directamente en el HTML
            
            # Buscar el objeto dataLayer usando regex en el contenido renderizado
            match = re.search(r'dataLayer\s*=\s*(\[.*?\]);', html_content, re.DOTALL)
            
            if match:
                data_layer_str = match.group(1)
                try:
                    data_layer_json = json.loads(data_layer_str)
                except json.JSONDecodeError:
                    print("Advertencia: No se pudo decodificar el dataLayer como JSON.")
            
            if not data_layer_json:
                raise Exception("No se encontró el dataLayer en la página renderizada por Playwright.")

            # --- Lógica de Extracción del Producto (La mantuviste correcta) ---
            products_data = []
            for event in data_layer_json:
                if isinstance(event, dict) and 'ecommerce' in event and 'items' in event['ecommerce']:
                    products_data = event['ecommerce']['items']
                    break

            if not products_data:
                raise Exception("No se encontraron productos en el dataLayer del evento 'view_item_list'.")

            print(f"Scrapeados {len(products_data)} productos desde dataLayer.")
            return products_data

        except Exception as e:
            # Captura errores de navegación, timeout, etc.
            print(f"Error al extraer desde dataLayer: {e}")
            raise
        finally:
            browser.close() # ¡Siempre cerrar el navegador!

# Mantener las funciones de guardado en DB sin cambios, ya son correctas.
# def save_products_to_db(products_data): ...
# def run_belleza_data_layer_scraper(): ...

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
# Ejemplo de cómo se llamaría:
# if __name__ == "__main__":
#    products = scrape_belleza_from_data_layer()
#    # save_products_to_db(products)