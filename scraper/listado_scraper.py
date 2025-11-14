# scraper/listado_scraper.py
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from sqlalchemy.orm import Session
from app.database import SessionLocal
from .producto_scraper import run_producto_scraper  # Importamos el scraper individual
import time
import json

def get_driver():
    """Configura y devuelve un driver de Chromium con opciones de navegador"""
    options = Options()
    # options.add_argument("--headless")  # Quita esto si quieres ver el navegador
    options.add_argument("--headless")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    # options.add_argument("--window-size=-1920,-1080")
    options.add_argument("--window-position=-32000,-32000") # Fuera de la vista (efecto de minimizado)

    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    # Opcional: Si tienes instalado Chromium en otra ruta, cámbiala aquí
    # options.binary_location = "/usr/bin/chromium"  # Solo en Linux
    driver = webdriver.Chrome(options=options)
    driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
    driver.execute_script("Object.defineProperty(navigator, 'webdriver',{get: () => undefined})")
    return driver

def scrape_listado_productos(url_listado: str):
    """
    Extrae URLs de productos desde una página de listado (como Mercado) usando HTML y dataLayer.
    """
    driver = get_driver()
    try:
        print(f"Navegando a la página de listado: {url_listado}")
        driver.get(url_listado)

        # Esperar a que cargue el dataLayer (con un timeout más largo)
        WebDriverWait(driver, 30).until(
            lambda d: d.execute_script("return typeof window.dataLayer !== 'undefined' && Array.isArray(window.dataLayer) && window.dataLayer.length > 0;")
        )

        # Ejecutar JavaScript para obtener el dataLayer
        data_layer_js = driver.execute_script("return window.dataLayer;")

        if not data_layer_js or len(data_layer_js) == 0:
            raise Exception("El dataLayer está vacío o no se pudo obtener")

        # Buscar el evento 'view_item_list' que contiene los datos del listado
        productos_data = None
        for event in data_layer_js:
            # Validar que 'ecommerce' exista y no sea None
            
            if isinstance(event, dict) and 'ecommerce' in event and event['ecommerce'] is not None:
                if event['event'] is not None and event['event'] == 'view_item_list':
                    # print(f"---------->event obtenido con éxito.-----> {(event['event'])}")
                    ecommerce = event['ecommerce']
                    # Validar que 'items' exista y no sea None
                    if 'items' in ecommerce and ecommerce['items'] is not None and isinstance(ecommerce['items'], list) and len(ecommerce['items']) > 0:
                        productos_data = ecommerce['items']  # Tomamos todos los productos del listado
                        break

        if not productos_data:
            raise Exception("No se encontró información del listado en el dataLayer")


        # --- NUEVO: Scrapear URLs desde el HTML ---
        print("Scrapeando URLs de productos desde el HTML...")

        # Intentar diferentes selectores posibles para tarjetas o enlaces de producto
        product_selectors = [
            # "[data-testid='product-link']",
            # "a[href*='/p/']",
            # "a[href*='producto']",
            # ".product-card",
            # "[data-testid='product-card']",
            # "a"
            "[class='productCard_productInfo__yn2lK']",
        ]

        product_elements = []
        for selector in product_selectors:
            try:
                elements = driver.find_elements(By.CSS_SELECTOR, selector)
                if elements:
                    print(f"✅ Encontrados {len(elements)} elementos con selector: {selector}")

                    # Obtener y mostrar los hrefs encontrados (puede contener None si el selector no es un <a>)
                    hrefs = [el.get_attribute('href') for el in elements]

                    product_elements = hrefs
                    break
            except Exception:
                continue
    

        product_elements = driver.find_elements(By.CLASS_NAME, "productCard_productInfo__yn2lK")        
        for product_element in product_elements:
            product_data = {}
            
            # 1. Extraer el enlace
            link_element = product_element.find_element(By.CSS_SELECTOR, "a[data-testid='product-link']")
            href = link_element.get_attribute("href")
            if href and not href.startswith("http"):
                href = "https://www.exito.com" + href
            product_data["url"] = href
            
            # 2. Extraer el nombre del producto
            name_elem = product_element.find_element(By.CSS_SELECTOR, "h3.styles_name__qQJiK")
            product_data["title_html"] = name_elem.text
            
            # 3. Extraer precios
            # Precio original (tachado)
            try:
                precio_original = product_element.find_element(By.CLASS_NAME, "priceSection_container-promotion_price-dashed__FJ7nI")
                product_data["precio_original"] = precio_original.text
            except:
                product_data["precio_original"] = None
            
            # Precio con descuento
            try:
                precio_descuento = product_element.find_element(By.CSS_SELECTOR, "[data-fs-price]")
                product_data["precio_descuento"] = precio_descuento.text
            except:
                product_data["precio_descuento"] = None
            
            # Precio otros
            try:
                precio_otros = product_element.find_element(By.CSS_SELECTOR, "[data-fs-container-price-otros]")
                product_data["precio_otros"] = precio_otros.text
            except:
                product_data["precio_otros"] = None
            

        
        # print(f"Productos encontrados en dataLayer: {len(productos_data)} ---- {len(product_elements)}")
        # print(f"Productos encontrados en dataLayer: {(product_data)}")
        if not product_elements:
            raise Exception("No se encontraron elementos de producto en el HTML")

        urls_productos_html = []
        for i, product_element in enumerate(product_elements):
            try:
                print(f"✅ Hrefs muestreados (primeros {i}): {product_element}")

                # Intentar diferentes selectores para el enlace del producto
                link_selectors = ["a[href*='/p/']", "a[href*='producto']", "a[data-testid='product-link']", "a"]
                product_url = None
                for sel in link_selectors:
                    try:
                        link_element = product_element.find_element(By.CSS_SELECTOR, sel)
                        href = link_element.get_attribute("href")
                        if href:
                            product_url = href
                            break
                    except Exception:
                        continue

                # Extraer título/nombre desde el HTML (ejemplo con la clase que indicas)
                product_name_html = None
                try:
                    name_elem = product_element.find_element(By.CSS_SELECTOR, "h3.styles_name__qQJiK")
                    product_name_html = name_elem.get_attribute("innerText") or name_elem.text or name_elem.get_attribute("innerHTML")
                except Exception:
                    try:
                        name_elem = product_element.find_element(By.CLASS_NAME, "styles_name__qQJiK")
                        product_name_html = name_elem.get_attribute("innerText") or name_elem.text
                    except Exception:
                        product_name_html = None

                if product_url:
                    # Aseguramos que la URL sea absoluta
                    if not product_url.startswith("http"):
                        product_url = "https://www.exito.com" + product_url
                    urls_productos_html.append({"url": product_url, "title_html": product_name_html})
                    print(f"  Producto HTML {i+1}: {product_url} | title_html: {product_name_html}")
                else:
                    print(f"  Producto HTML {i+1}: No se encontró URL | title_html: {product_name_html}")

            except Exception as e:
                print(f"  Error extrayendo URL del producto HTML {i+1}: {e}")
                continue

        print(f"Total URLs de productos scrapeadas del HTML: {len(urls_productos_html)}")

        # --- NUEVO: Relacionar URLs de HTML con productos del dataLayer ---
        # Suponemos que el orden en HTML coincide con el orden en dataLayer (aunque no siempre es cierto)
        # Si no coincide, podrías usar `item_id` o `item_name` para emparejarlos, pero es más complejo
        urls_finales = []
        for i, producto_data in enumerate(productos_data):
            url_producto = None
            title_html = None
            if i < len(urls_productos_html):
                html_entry = urls_productos_html[i]
                url_producto = html_entry.get("url")
                title_html = html_entry.get("title_html")
            else:
                print(f"⚠️ No se encontró URL HTML para producto dataLayer {i+1}: {producto_data.get('item_name', 'Sin nombre')}")
                continue # O podrías intentar construir la URL con item_id si es confiable

            if url_producto:
                urls_finales.append({
                    "url": url_producto,
                    "item_id": producto_data.get("item_id"),
                    "item_name": producto_data.get("item_name"),
                    "title_html": title_html
                })

        print(f"Total productos emparejados (dataLayer + HTML): {len(urls_finales)}")
        return urls_finales

    except Exception as e:
        print(f"Error al extraer listado de productos: {e}")
        raise
    finally:
        driver.quit()

def run_listado_scraper(url_listado: str):
    """
    Función principal que:
    1. Guarda la URL de listado en la categoría correspondiente.
    2. Scrapea la lista de productos de una URL de listado.
    3. Para cada producto encontrado, ejecuta el scraper individual.
    """
    print(f"Iniciando scraper de listado: {url_listado}")
    

    # Extraer nombre de categoría de la URL (esto es un ejemplo simple, puedes mejorar la lógica)
    from urllib.parse import urlparse, parse_qs
    parsed_url = urlparse(url_listado)
    path_parts = parsed_url.path.strip('/').split('/')
    category_name = path_parts[0].lower() if path_parts else "otro"

    # Guardar o actualizar la categoría con la URL de listado
    db: Session = SessionLocal()
    from app.models import Category
    category = db.query(Category).filter(Category.name == category_name).first()
    if not category:
        category = Category(
            name=category_name,
            exito_category_url=f"https://www.exito.com/{category_name}",
            exito_list_url=url_listado
        )
        db.add(category)
    else:
        category.exito_list_url = url_listado  # Actualizar URL de listado
    db.commit()
    db.refresh(category)  # Aseguramos que el ID esté disponible
    db.close()

    try:
        productos_con_url = scrape_listado_productos(url_listado)
    except Exception as e:
        print(f"Error scrapeando listado: {e}")
        raise

    total_productos = len(productos_con_url)
    print(f"Scrapeando {total_productos} productos individuales...")

    for producto_info in productos_con_url:
        url_producto = producto_info["url"]
        print(f"Scrapeando producto individual: {url_producto}")
        try:
            run_producto_scraper(url_producto)
            print(f"✅ Producto scrapeado exitosamente: {url_producto}")
            time.sleep(2)  # Pausa para no sobrecargar el servidor
        except Exception as e:
            print(f"❌ Error scrapeando producto: {url_producto} - {e}")
            continue

    print("Scraper de listado finalizado")

