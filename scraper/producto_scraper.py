# scraper/producto_scraper.py
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from sqlalchemy.orm import Session
from app.models import Category, Product, PriceHistory
from app.database import SessionLocal
import json
from datetime import date
from sqlalchemy import func 

def get_driver():
    """Configura y devuelve un driver de Chromium con opciones de navegador"""
    options = Options()
    # options.add_argument("--headless")  # Quita esto si quieres ver el navegador
    options.add_argument("--headless")

    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-position=-32000,-32000") # Fuera de la vista (efecto de minimizado)

    # options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    # Opcional: Si tienes instalado Chromium en otra ruta, cámbiala aquí
    # options.binary_location = "/usr/bin/chromium"  # Solo en Linux
    driver = webdriver.Chrome(options=options)
    driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
    return driver

def scrape_producto_individual_con_selenium(url_producto: str):
    """
    Extrae información de un producto individual usando Selenium y ejecutando JavaScript
    para acceder al dataLayer.
    """
    driver = get_driver()
    try:
        print(f"Navegando a la página del producto: {url_producto}")
        driver.get(url_producto)

        # Esperar a que cargue el dataLayer (con un timeout más largo)
        WebDriverWait(driver, 15).until(
            lambda d: d.execute_script("return typeof window.dataLayer !== 'undefined' && Array.isArray(window.dataLayer) && window.dataLayer.length > 0;")
        )

        # Ejecutar JavaScript para obtener el dataLayer
        data_layer_js = driver.execute_script("return window.dataLayer;")
        # print("dataLayer obtenido con éxito:", data_layer_js)

        if not data_layer_js or len(data_layer_js) == 0:
            raise Exception("El dataLayer está vacío o no se pudo obtener")

        # Buscar el evento 'view_item' que contiene los datos del producto
        producto_data = None
        for event in data_layer_js:
            # Validar que 'ecommerce' exista y no sea None
            if isinstance(event, dict) and 'ecommerce' in event and event['ecommerce'] is not None:
                ecommerce = event['ecommerce']
                # Validar que 'items' exista y no sea None
                if 'items' in ecommerce and ecommerce['items'] is not None and isinstance(ecommerce['items'], list) and len(ecommerce['items']) > 0:
                    producto_data = ecommerce['items'][0]  # Tomamos el primer (y único) producto
                    break


        if not producto_data:
            raise Exception("No se encontró información del producto en el dataLayer")

        # # Extraer imagen por HTML (no dataLayer)
        # image_url_html = None
        # try:
        #     # Busca una imagen dentro de la tarjeta principal del producto
        #     # Ejemplo de selector común para la imagen principal
        #     # image_elem = driver.find_element(By.CSS_SELECTOR, "img[src]")
        #     image_elem = driver.find_element(By.CSS_SELECTOR, "button.ImgZoom_ContainerImage__0r4y9")
        #     image_url_html = image_elem.get_attribute("src") or image_elem.get_attribute("data-src")
        #     print(f"Imagen encontrada desde ImgZoom: {image_url_html}")
        #     # image_url_html = image_elem.get_attribute("src")
        #     # print("Elemento de imagen encontrado:",image_url_html)
        # except Exception as e:
        #     print(f"No se pudo extraer la imagen por HTML: {e}")



        # --- NUEVO: Extraer imagen desde el botón ImgZoom ---
        try:
            # Esperar a que el botón de zoom de imagen esté presente
            img_zoom_button = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "button.ImgZoom_ContainerImage__0r4y9"))
            )

            # Buscar la imagen dentro del botón
            img_element = img_zoom_button.find_element(By.CSS_SELECTOR, "img")
            image_url = img_element.get_attribute("src") or img_element.get_attribute("data-src")
            print(f"Imagen encontrada desde ImgZoom: {image_url}")

        except Exception as e:
            print(f"No se pudo encontrar la imagen en ImgZoom: {e}")
            # Fallback: intentar con otros selectores comunes de imagen
            fallback_selectors = [
                "img[src*='vtexassets.com']",  # Imágenes de VTEX
                "img[data-src*='vtexassets.com']",
                "img[src*='exitocol.vtexassets.com']",
                "img[data-src*='exitocol.vtexassets.com']",
                "img"  # Último recurso: cualquier imagen
            ]

            image_url = ""
            for sel in fallback_selectors:
                try:
                    img_element = driver.find_element(By.CSS_SELECTOR, sel)
                    image_url = img_element.get_attribute("src") or img_element.get_attribute("data-src")
                    if image_url:
                        print(f"Imagen encontrada con fallback selector '{sel}': {image_url}")
                        break
                except:
                    continue

            if not image_url:
                print("⚠️ No se encontró ninguna imagen en la página.")
                image_url = "" # O puedes dejarlo como None si tu modelo lo permite

        # --- Fin de la nueva lógica de imagen ---


        print(f"Producto encontrado: {producto_data['item_name']}")
        return {
            "name": producto_data.get("item_name", "Nombre no encontrado"),
            "price": float(producto_data.get("price", 0)),
            "category": producto_data.get("item_category", "Belleza"),
            "image_url":image_url,
            "product_url": url_producto,
        }

    except Exception as e:
        print(f"Error al extraer producto individual con Selenium: {e}")
        raise
    finally:
        driver.quit()

def save_producto_to_db(producto_data):
    """Guarda un producto scrapeado en la base de datos, actualizando precio si ya existe."""
    db: Session = SessionLocal()

    # Obtener o crear categoría
    category = db.query(Category).filter(Category.name == producto_data["category"]).first()
    if not category:
        category = Category(
            name=producto_data["category"],
            exito_category_url=f"https://www.exito.com/{producto_data['category'].lower()}",
            exito_list_url=None  # Puedes actualizar esto si tienes la URL de listado
        )
        db.add(category)
        db.commit()
        db.refresh(category)

    # Verificar si el producto ya existe
    existing_product = db.query(Product).filter(Product.product_url == producto_data["product_url"]).first()
    if existing_product:
        print(f"Producto ya existe: {producto_data['name']}. Actualizando precio...")
        # Actualizar precio actual
        existing_product.current_price = producto_data["price"]
        db.commit()
        db.refresh(existing_product)

        # Registrar precio histórico (mismo día o nuevo)
        from datetime import datetime
        today = date.today()

        # Buscar si ya existe un registro de precio para este producto hoy
        existing_history = db.query(PriceHistory).filter(
            PriceHistory.product_id == existing_product.id,
            func.date(PriceHistory.recorded_at) == today
        ).first()

        if existing_history:
            # Actualizar el precio del registro de hoy
            existing_history.price = producto_data["price"]
            print(f"Actualizado precio histórico de hoy para producto {existing_product.id}")
        else:
            # Crear nuevo registro de precio histórico
            price_history = PriceHistory(
                product_id=existing_product.id,
                price=producto_data["price"]
            )
            db.add(price_history)
            print(f"Nuevo registro histórico para producto {existing_product.id}")

        db.commit()
        db.close()
        return

    # Crear nuevo producto
    product = Product(
        name=producto_data["name"],
        current_price=producto_data["price"],
        original_price=None,
        image_url=producto_data["image_url"],
        category_id=category.id,
        product_url=producto_data["product_url"],
        referral_url=f"{producto_data['product_url']}?utm_source=clickam&utm_medium=referral&utm_campaign=andres99906/3466916"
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
    print(f"Producto nuevo guardado: {product.name}")

    db.close()

def run_producto_scraper(url_producto: str):
    """Función principal que ejecuta scraping y guardado de un producto"""
    print(f"Iniciando scraper del producto: {url_producto}")
    producto = scrape_producto_individual_con_selenium(url_producto)
    save_producto_to_db(producto)
    print("Scraper de producto individual finalizado")