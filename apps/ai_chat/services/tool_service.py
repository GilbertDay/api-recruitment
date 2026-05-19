def get_product_stock(name):
    products = {
        "bakpia coklat": 10,
        "bakpia keju": 0,
        "bakpia kacang hijau": 25
    }

    stock = products.get(name.lower())

    if stock is None:
        return {"status": "not_found"}

    return {
        "status": "found",
        "name": name,
        "stock": stock
    }