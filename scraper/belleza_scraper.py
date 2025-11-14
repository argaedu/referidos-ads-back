# backend/scraper/belleza_scraper.py
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from sqlalchemy.orm import Session
from app.models import Category, Product, PriceHistory
from app.database import SessionLocal
import time
import os

def get_driver():
    """Configura y devuelve un driver de Chromium con opciones de Docker"""
    options = Options()
    options.add_argument("--headless")  # Ejecutar sin UI (necesario en Docker)
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-position=-32000,-32000") # Fuera de la vista (efecto de minimizado)

    # options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    # Usar chromium en lugar de chrome
    options.binary_location = "/usr/bin/chromium"  # Ruta correcta en Debian
    driver = webdriver.Chrome(options=options)
    driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
    return driver

def scrape_belleza_category():
    """Scraping de productos de la categoría 'Belleza'"""
    driver = get_driver()
    url = "https://www.exito.com/belleza"

    try:
        print("Navegando a la página de Belleza...")
        driver.get(url)

        # Esperar a que cargue el contenido
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "[data-testid='product-card']"))
        )

        print("Contenido cargado. Extrayendo productos...")

        # Extraer productos
        products = driver.find_elements(By.CSS_SELECTOR, "[data-testid='product-card']")

        scraped_data = []

        for i, product in enumerate(products[:5]):  # Limitar a 5 productos para probar
            try:
                name = product.find_element(By.CSS_SELECTOR, "h3").text
                price_element = product.find_element(By.CSS_SELECTOR, "[data-testid='price-current']")
                current_price = float(price_element.text.replace("$", "").replace(".", "").replace(",", "."))
                
                original_price = None
                try:
                    original_price_element = product.find_element(By.CSS_SELECTOR, "[data-testid='price-previous']")
                    original_price = float(original_price_element.text.replace("$", "").replace(".", "").replace(",", "."))
                except Exception as e:
                    print(f"  → No hay precio original: {e}")

                image_url = product.find_element(By.CSS_SELECTOR, "img").get_attribute("src")
                product_url = product.find_element(By.CSS_SELECTOR, "a").get_attribute("href")

                scraped_data.append({
                    "name": name,
                    "current_price": current_price,
                    "original_price": original_price,
                    "image_url": image_url,
                    "product_url": product_url
                })
                print(f"  Producto {i+1}: {name[:50]}...")

            except Exception as e:
                print(f"  → Error extrayendo producto {i+1}: {e}")
                continue

        return scraped_data

    except Exception as e:
        print(f"Error general en scraping: {e}")
        raise  # Re-lanzar para que FastAPI lo capture

    finally:
        driver.quit()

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
        existing_product = db.query(Product).filter(Product.product_url == data["product_url"]).first()
        if existing_product:
            print(f"Producto ya existe: {data['name']}")
            continue

        # Crear nuevo producto
        product = Product(
            name=data["name"],
            current_price=data["current_price"],
            original_price=data["original_price"],
            image_url=data["image_url"],
            category_id=category.id,
            product_url=data["product_url"],
            referral_url=f"{data['product_url']}?utm_source=clickam&utm_medium=referral&utm_campaign=demo"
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

def run_belleza_scraper():
    """Función principal que ejecuta scraping y guardado"""
    print("Iniciando scraper de Belleza...")
    products = scrape_belleza_category()
    print(f"Scrapeados {len(products)} productos")
    save_products_to_db(products)
    print("Scraper de Belleza finalizado")