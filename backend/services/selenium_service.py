from __future__ import annotations

import json
from html.parser import HTMLParser
from pathlib import Path
from textwrap import dedent
from typing import Any

from backend.services import parser_service

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CHECKOUT_FILE = "checkout.html"


class CheckoutParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.inputs: list[dict[str, str]] = []
        self.buttons: dict[str, dict[str, str]] = {}
        self.radio_groups: dict[str, list[dict[str, str]]] = {}
        self.current_article: list[str] = []
        self.product_buttons: dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_dict = {key: value for key, value in attrs if value is not None}
        if tag == "input":
            payload = {"tag": tag, **attr_dict}
            self.inputs.append(payload)
            input_type = (attr_dict.get("type") or "").lower()
            if input_type == "radio":
                name = attr_dict.get("name", "radio")
                self.radio_groups.setdefault(name, []).append(attr_dict)
        if tag == "button":
            button_id = attr_dict.get("id") or attr_dict.get("name")
            if button_id:
                self.buttons[button_id] = attr_dict.copy()
            if self.current_article:
                selector = f"article[data-product-id='{self.current_article[-1]}'] button"
                self.product_buttons[self.current_article[-1]] = selector
        if tag == "article" and attr_dict.get("data-product-id"):
            self.current_article.append(attr_dict["data-product-id"])

    def handle_endtag(self, tag: str) -> None:
        if tag == "article" and self.current_article:
            self.current_article.pop()


def _parse_checkout(filename: str) -> CheckoutParser:
    html_content = parser_service.parse_html(filename)
    parser = CheckoutParser()
    parser.feed(html_content)
    return parser


def _resolve_input_id(parser: CheckoutParser, candidates: tuple[str, ...], fallback: str) -> str:
    for field in parser.inputs:
        field_id = field.get("id") or field.get("name")
        if field_id and field_id in candidates:
            return field_id
    return fallback


def _resolve_radio_selector(parser: CheckoutParser, group_name: str, preferred_value: str, default: str) -> str:
    options = parser.radio_groups.get(group_name, [])
    fallback_value = options[0].get("value") if options else default
    target_value = preferred_value if any(opt.get("value") == preferred_value for opt in options) else fallback_value
    return f"input[name='{group_name}'][value='{target_value}']"


def _resolve_discount_button(parser: CheckoutParser) -> str:
    for button_id, attrs in parser.buttons.items():
        if "apply" in button_id.lower():
            return f"#{attrs.get('id', button_id)}"
    return "#apply-discount"


def _resolve_pay_button(parser: CheckoutParser) -> str:
    for button_id, attrs in parser.buttons.items():
        if "pay" in button_id.lower() or "submit" in button_id.lower():
            return f"#{attrs.get('id', button_id)}"
    return "#pay-now"


def generate_selenium_script(test_case: Any, filename: str = DEFAULT_CHECKOUT_FILE) -> str:
    if not isinstance(test_case, dict):
        test_case = json.loads(json.dumps(test_case))
    parser = _parse_checkout(filename)
    name_id = _resolve_input_id(parser, ("customer-name", "name"), "customer-name")
    email_id = _resolve_input_id(parser, ("customer-email", "email"), "customer-email")
    address_id = _resolve_input_id(parser, ("customer-address", "address"), "customer-address")
    discount_button = _resolve_discount_button(parser)
    pay_button = _resolve_pay_button(parser)
    shipping_selector = _resolve_radio_selector(parser, "shipping", "express", "standard")
    payment_selector = _resolve_radio_selector(parser, "payment", "card", "card")
    checkout_path = (PROJECT_ROOT / "html" / filename).resolve().as_uri()
    scenario = test_case.get("Scenario", "Checkout Scenario")
    steps = test_case.get("Steps", [])
    steps_comment = "\n".join(f"        # Step {idx + 1}: {step}" for idx, step in enumerate(steps)) or "        # No detailed steps"

    script = f'''"""Generated Selenium scenario for {scenario}"""
import json
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

CHECKOUT_PAGE = "{checkout_path}"


def test_checkout_flow():
    test_case = json.loads(json.dumps(test_case))
    driver = webdriver.Chrome()
    wait = WebDriverWait(driver, 20)
    try:
        driver.get(CHECKOUT_PAGE)
{steps_comment}
        driver.find_element(By.ID, "{name_id}").clear(); driver.find_element(By.ID, "{name_id}").send_keys("Jamie Doe")
        driver.find_element(By.ID, "{email_id}").clear(); driver.find_element(By.ID, "{email_id}").send_keys("jamie@example.com")
        driver.find_element(By.ID, "{address_id}").clear(); driver.find_element(By.ID, "{address_id}").send_keys("123 Ocean Drive")
        driver.find_element(By.CSS_SELECTOR, "{shipping_selector}").click()
        driver.find_element(By.CSS_SELECTOR, "{payment_selector}").click()
        discount_input = driver.find_element(By.ID, "discount-code")
        discount_input.clear(); discount_input.send_keys("SAVE15")
        driver.find_element(By.CSS_SELECTOR, "{discount_button}").click()
        driver.find_element(By.CSS_SELECTOR, "{pay_button}").click()
        success = wait.until(EC.visibility_of_element_located((By.ID, "success-banner")))
        assert success.is_displayed()
    finally:
        driver.quit()
'''
    return dedent(script)
