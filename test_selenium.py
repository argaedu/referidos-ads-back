# test_selenium.py
from selenium import webdriver
from selenium.webdriver import ChromeOptions

options = ChromeOptions()
options.add_argument("--headless")
options.add_argument("--no-sandbox")
options.add_argument("--disable-dev-shm-usage")
options.add_argument("--disable-gpu")
options.add_argument("--window-size=1920,1080")
options.binary_location = "/usr/bin/chromium"

driver = webdriver.Chrome(options=options)
driver.get("https://www.google.com")
print("Título de la página:", driver.title)
driver.quit()