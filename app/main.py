# app/main.py
from fastapi import FastAPI, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session
from .database import engine, get_db
from .models import Base, Category, Product, PriceHistory
from app.services.product_updater import actualizar_producto_individual, actualizar_todos_los_productos

# Crear las tablas en la base de datos si no existen
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Referidos Ads - API")

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

# Define los orígenes permitidos (donde se ejecuta tu frontend)
origins = [
    "http://localhost",
    "http://localhost:5173", # Asumiendo que tu frontend corre en el puerto 3000
    # Agrega cualquier otro dominio/puerto donde accedas al frontend
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"], # Permite todos los métodos (GET, POST, etc.)
    allow_headers=["*"], # Permite todas las cabeceras
)








@app.get("/health")
def health_check(db=Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception as e:
        db_status = f"error: {str(e)}"
    
    return {
        "status": "ok",
        "db": db_status
    }

# Endpoint para disparar el scraper de un producto individual
@app.post("/scrape/producto")
def scrape_producto_endpoint(url: str = Query(..., description="URL del producto a scrapear")):
    try:
        from scraper.producto_scraper import run_producto_scraper
        run_producto_scraper(url)
        return {"message": f"Scraper de producto ejecutado correctamente para: {url}"}
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error al ejecutar el scraper: {str(e)}"
        )

# Endpoint para disparar el scraper de un listado de productos
@app.post("/scrape/listado")
def scrape_listado_endpoint(url: str ):
    try:
        from scraper.listado_scraper import run_listado_scraper
        run_listado_scraper(url)
        return {"message": f"Scraper de listado ejecutado correctamente para: {url}"}
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error al ejecutar el scraper de listado: {str(e)}"
        )

# Endpoint para listar productos
@app.get("/products")
def get_products(skip: int = 0, limit: int = 20, db: Session = Depends(get_db)):
    products = db.query(Product).offset(skip).limit(limit).all()
    return [
        {
            "id": p.id,
            "name": p.name,
            "current_price": p.current_price,
            "original_price": p.original_price,
            "image_url": p.image_url,
            "product_url": p.product_url,
            "referral_url": p.referral_url,
            "category_id": p.category.name
        }
        for p in products
    ]




# --- NUEVOS ENDPOINTS ---

@app.put("/products/{product_id}/update")
def update_producto_endpoint(product_id: int):
    """
    Actualiza la información (nombre, precio, etc.) de un producto específico
    consultando su URL almacenada.
    """
    try:
        resultado = actualizar_producto_individual(product_id)
        return resultado
    except ValueError as ve:
        raise HTTPException(status_code=404, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al actualizar el producto: {str(e)}")


@app.post("/products/update-all")
def update_all_productos_endpoint():
    """
    Actualiza la información (nombre, precio, etc.) de todos los productos
    guardados en la base de datos consultando sus URLs almacenadas.
    """
    try:
        print(f"--- Iniciando actualización masiva de productos... ---")
        resultado = actualizar_todos_los_productos()
        return resultado
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al actualizar todos los productos: {str(e)}")

# Nuevo endpoint para obtener historial de precios de un producto
@app.get("/products/{product_id}/history")
def get_product_history(product_id: int, db: Session = Depends(get_db)):
    history = db.query(PriceHistory).filter(PriceHistory.product_id == product_id).order_by(PriceHistory.recorded_at.asc()).all()
    if not history:
        raise HTTPException(status_code=404, detail="No price history found for this product")
    return [
        {
            "id": h.id,
            "product_id": h.product_id,
            "price": h.price,
            "recorded_at": h.recorded_at.isoformat() if h.recorded_at else None
        }
        for h in history
    ]

@app.get("/categories")
def get_Categories(db: Session = Depends(get_db)):
    Categories = db.query(Category).all()
    return [
        {
            "id": c.id,
            "name": c.name,
            "exito_category_url": c.exito_category_url,
            "exito_list_url": c.exito_list_url,
            "created_at": c.created_at.isoformat() if c.created_at else None
        }
        for c in Categories
    ]