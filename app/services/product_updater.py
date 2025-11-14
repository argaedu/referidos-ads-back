# backend/app/services/product_updater.py
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from sqlalchemy.orm import Session
from app.models import Product, PriceHistory
from app.database import SessionLocal
import json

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

def scrape_producto_individual_para_actualizacion(url_producto: str):
    """
    Scrapea *solo* la información de precio y nombre de un producto ya conocido.
    Devuelve un diccionario con la información actualizada.
    """
    driver = get_driver()
    try:
        # print(f"Actualizando datos del producto: {url_producto}")
        driver.get(url_producto)

        # Esperar a que cargue el dataLayer (con un timeout más largo)
        WebDriverWait(driver, 30).until(
            lambda d: d.execute_script("return typeof window.dataLayer !== 'undefined' && Array.isArray(window.dataLayer) && window.dataLayer.length > 0;")
        )

        # Ejecutar JavaScript para obtener el dataLayer
        data_layer_js = driver.execute_script("return window.dataLayer;")
        # print("dataLayer obtenido con éxito.")

        if not data_layer_js or len(data_layer_js) == 0:
            raise Exception("El dataLayer está vacío o no se pudo obtener")

        # Buscar el evento 'view_item' que contiene los datos del producto individual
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

        # print(f"Producto encontrado en dataLayer: {producto_data.get('item_name', 'Nombre no encontrado')}")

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




        # Devolver solo la información relevante para la actualización
        return {
            "name": producto_data.get("item_name", "Nombre no encontrado"),
            "current_price": float(producto_data.get("price", 0)),
            "original_price": float(producto_data.get("discount", 0)) if producto_data.get("discount") else None,
            "image_url":image_url,
            # Puedes agregar más campos aquí si es necesario, como categoría, marca, etc.
        }

    except Exception as e:
        print(f"Error al extraer producto individual para actualización: {e}")
        raise
    finally:
        driver.quit()

def actualizar_producto_en_db(db: Session, producto_id: int, nuevos_datos: dict):
    """
    Actualiza un producto específico en la base de datos con los nuevos datos.
    Registra el nuevo precio en la tabla de historial.
    """
    # Obtener el producto de la base de datos
    producto = db.query(Product).filter(Product.id == producto_id).first()
    if not producto:
        raise ValueError(f"Producto con ID {producto_id} no encontrado en la base de datos.")

    # Verificar si el precio ha cambiado
    precio_anterior = producto.current_price
    nuevo_precio = nuevos_datos.get("current_price")

    cambios = {}

    if producto.name != nuevos_datos.get("name"):
        producto.name = nuevos_datos["name"]
        cambios["name"] = {"anterior": producto.name, "nuevo": nuevos_datos["name"]}

    if producto.current_price != nuevo_precio:
        producto.current_price = nuevo_precio
        cambios["current_price"] = {"anterior": producto.current_price, "nuevo": nuevo_precio}

    if producto.original_price != nuevos_datos.get("original_price"):
        producto.original_price = nuevos_datos.get("original_price")
        cambios["original_price"] = {"anterior": producto.original_price, "nuevo": nuevos_datos.get("original_price")}

    if producto.image_url != nuevos_datos.get("image_url"):
        producto.image_url = nuevos_datos.get("image_url")
        cambios["image_url"] = {"anterior": producto.image_url, "nuevo": nuevos_datos.get("image_url")}

    # Si hay cambios, guardarlos y registrar el historial
    if cambios:
        db.commit()
        # print(f"✅ Producto {producto.id} actualizado. Cambios: {cambios}")

        # Registrar nuevo precio en el historial
        nuevo_registro_precio = PriceHistory(
            product_id=producto.id,
            price=nuevo_precio,
            recorded_at=datetime.utcnow() # Asumiendo que PriceHistory tiene este campo
        )
        db.add(nuevo_registro_precio)
        db.commit()
        # print(f"  ↳ Precio histórico registrado: {nuevo_precio}")
    else:
        print(f"  ↳ Producto {producto.id} no tuvo cambios en el precio.")


def actualizar_producto_individual(producto_id: int):
    """
    Función principal que actualiza un producto específico.
    """
    db: Session = SessionLocal()
    try:
        # Obtener el producto de la base de datos para obtener su URL
        producto_db = db.query(Product).filter(Product.id == producto_id).first()
        if not producto_db:
            raise ValueError(f"Producto con ID {producto_id} no encontrado en la base de datos.")

        url_producto = producto_db.product_url

        # Scrapear la información actualizada
        nuevos_datos = scrape_producto_individual_para_actualizacion(url_producto)

        # Actualizar la base de datos con los nuevos datos
        actualizar_producto_en_db(db, producto_id, nuevos_datos)

        return {"message": f"Producto {producto_id} actualizado exitosamente", "changes": nuevos_datos}

    except Exception as e:
        print(f"Error actualizando producto {producto_id}: {e}")
        db.rollback() # Revertir cambios en caso de error
        raise
    finally:
        db.close()


def actualizar_todos_los_productos():
    """
    Función principal que actualiza TODOS los productos guardados en la base de datos.
    """
    db: Session = SessionLocal()
    try:
        # Obtener todos los productos de la base de datos
        productos_db = db.query(Product).all()
        total_productos = len(productos_db)
        print(f"Iniciando scraping individual de {total_productos} productos...")
        resultados = []
        # for i, producto_info in enumerate(productos_con_url, 1):
        for i, producto in enumerate(productos_db,1):
            # --- INDICADOR DE PROGRESO ---
            print(f"[{i}/{total_productos}] Scraping producto: {producto.name}")
            # ------------------------------
            try:
                print(f"Intentando actualizar producto ID: {producto.id}")
                resultado = actualizar_producto_individual(producto.id)
                resultados.append(resultado)
            except Exception as e:
                print(f"❌ Error actualizando producto ID {producto.id}: {e}")
                resultados.append({"error": f"Producto {producto.id}: {str(e)}"})
                continue # Pasar al siguiente producto

        return {"message": f"Actualización de precios completada.", "results": resultados}

    except Exception as e:
        print(f"Error general en la actualización masiva: {e}")
        db.rollback()
        raise
    finally:
        db.close()
