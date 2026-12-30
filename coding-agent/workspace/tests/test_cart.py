from shop.cart import cart_total


def test_cart_total():
    assert cart_total(10.0, 2, 0.10) == 18.0
