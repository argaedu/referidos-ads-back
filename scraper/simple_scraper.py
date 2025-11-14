# backend/scraper/simple_scraper.py
from sqlalchemy.orm import Session
from app.models import Category, Product, PriceHistory
from app.database import SessionLocal

def run_simple_scraper():
    """Scraper simple que inserta productos de prueba sin Selenium"""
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

    # Insertar productos de prueba
    products_data = [
        {
            "name": "Crema Hidratante Facial 50ml",
            "current_price": 45900.0,
            "original_price": 59900.0,
            "image_url": "https://http2.mlstatic.com/D_NQ_NP_706944-MLA71300574757_032023-O.jpg",
            "product_url": "https://www.exito.com/crema-hidratante-facial-50ml",
            "referral_url": "https://www.exito.com/?utm_source=clickam&utm_medium=referral&utm_campaign=demo/1"
        },
        {
            "name": "Shampoo Anticaspa 400ml",
            "current_price": 25000.0,
            "original_price": 32000.0,
            "image_url": "https://http2.mlstatic.com/D_NQ_NP_706944-MLA71300574757_032023-O.jpg",
            "product_url": "https://www.exito.com/shampoo-anticaspa-400ml",
            "referral_url": "https://www.exito.com/?utm_source=clickam&utm_medium=referral&utm_campaign=demo/2"
        }
    ]

    for data in products_data:
        existing_product = db.query(Product).filter(Product.product_url == data["product_url"]).first()
        if existing_product:
            print(f"Producto ya existe: {data['name']}")
            continue

        product = Product(
            name=data["name"],
            current_price=data["current_price"],
            original_price=data["original_price"],
            image_url=data["image_url"],
            category_id=category.id,
            product_url=data["product_url"],
            referral_url=data["referral_url"]
        )
        db.add(product)
        db.commit()
        db.refresh(product)

        price_history = PriceHistory(
            product_id=product.id,
            price=product.current_price
        )
        db.add(price_history)
        db.commit()

        print(f"Producto guardado: {product.name}")

    db.close()