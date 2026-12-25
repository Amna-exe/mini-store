"""Selenium tests: use the store in a real browser, the way a customer would."""
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


def wait_for(browser, element_id):
    return WebDriverWait(browser, 10).until(
        EC.visibility_of_element_located((By.ID, element_id)))


def buy(browser, store_url, product_id, customer, quantity=1):
    browser.get(store_url)
    row = wait_for(browser, f"product-{product_id}")
    row.find_element(By.NAME, "customer").send_keys(customer)
    box = row.find_element(By.NAME, "quantity")
    box.clear()
    box.send_keys(str(quantity))
    row.find_element(By.TAG_NAME, "button").click()


def stock_of(browser, store_url, product_id):
    browser.get(store_url)
    row = wait_for(browser, f"product-{product_id}")
    return int(row.find_element(By.CLASS_NAME, "stock").text)


def test_home_page_lists_all_products(browser, store_url):
    browser.get(store_url)
    text = wait_for(browser, "products").text
    for name in ("Laptop", "Headphones", "Keyboard", "Rare Poster"):
        assert name in text


def test_customer_can_buy_a_product(browser, store_url):
    buy(browser, store_url, product_id=1, customer="Selenium Buyer", quantity=2)
    assert "placed" in wait_for(browser, "success").text
    newest_order = browser.find_element(By.CLASS_NAME, "order").text
    assert "Selenium Buyer" in newest_order
    assert "Laptop" in newest_order
    assert "$2400" in newest_order


def test_buying_reduces_the_stock(browser, store_url):
    before = stock_of(browser, store_url, product_id=3)
    buy(browser, store_url, product_id=3, customer="Stock Checker", quantity=5)
    wait_for(browser, "success")
    assert stock_of(browser, store_url, product_id=3) == before - 5


def test_out_of_stock_product_cannot_be_bought(browser, store_url):
    buy(browser, store_url, product_id=4, customer="Too Late")
    assert wait_for(browser, "error").text == "Not enough stock"


def test_name_is_required(browser, store_url):
    buy(browser, store_url, product_id=1, customer="")
    # The browser refuses to send the form, so we stay on the products page.
    assert browser.find_element(By.ID, "products").is_displayed()
    assert not browser.current_url.endswith("/orders")


def test_navigation_between_pages(browser, store_url):
    browser.get(store_url)
    wait_for(browser, "nav-orders").click()
    WebDriverWait(browser, 10).until(EC.url_contains("/orders"))
    wait_for(browser, "nav-products").click()
    assert wait_for(browser, "products").is_displayed()
