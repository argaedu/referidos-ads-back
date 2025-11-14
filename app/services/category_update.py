# backend/app/services/product_updater.py
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from sqlalchemy.orm import Session
from app.models import Category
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

def actualizar_categorias_productos():
    """
    Función principal que actualiza TODOS los productos guardados en la base de datos por categorias.
    """
    db: Session = SessionLocal()
    try:
        # Obtener todos los productos de la base de datos
        productos_db = db.query(Category).all()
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
