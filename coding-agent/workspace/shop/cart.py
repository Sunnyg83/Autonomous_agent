from shop.pricing import discounted_price


def cart_total(price, quantity, discount_rate):
    return discounted_price(price, discount_rate) * quantity
