import os
import re
import pandas as pd
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

URL = "https://erzrf.ru"
HTML_FILE = "debug.html"


def clean_number(text: str) -> float | None:
    """Очищает строку от пробелов и превращает в число."""
    if not text:
        return None
    cleaned = re.sub(r"[^\d.,-]", "", text).replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return None


def get_value_after_label(tokens: list[str], label: str) -> float | None:
    """Находит нужную подпись в списке элементов карточки и берет следующее за ней число."""
    for i, token in enumerate(tokens):
        if label in token and i + 1 < len(tokens):
            return clean_number(tokens[i + 1])
    return None


def fetch_html(url: str) -> str | None:
    """Скачивает HTML через Playwright с обычным User-Agent."""
    print(f"Пробую скачать страницу: {url}")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        )
        page = context.new_page()
        response = page.goto(url, wait_until="domcontentloaded", timeout=60000)

        if response and response.status == 429:
            print("Сервер вернул 429 Too Many Requests. Подождите 10-15 минут или смените IP (например, раздайте интернет с телефона).")
            browser.close()
            return None

        page.wait_for_selector("li.developer", timeout=30000)
        page.wait_for_timeout(2000)
        html = page.content()
        browser.close()

    # Сохраняем копию на диск только если данные реально пришли
    if "li" in html and "developer" in html:
        with open(HTML_FILE, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"Свежий HTML сохранен в {HTML_FILE}")

    return html


def parse_erz():
    html = None

    # 1. Если на диске уже есть непустой debug.html — берем его, чтобы не дёргать сайт лишний раз
    if os.path.exists(HTML_FILE) and os.path.getsize(HTML_FILE) > 1000:
        print(f"Читаю данные из локального файла {HTML_FILE}...")
        with open(HTML_FILE, "r", encoding="utf-8") as f:
            html = f.read()
    else:
        html = fetch_html(URL)

    if not html:
        print("Нет данных для разбора. Скрипт остановлен.")
        return

    soup = BeautifulSoup(html, "html.parser")
    cards = soup.find_all("li", class_="developer")
    print(f"Найдено карточек застройщиков: {len(cards)}")

    if not cards:
        print("Карточки застройщиков не найдены. Возможно, в файле страница с ошибкой 429.")
        return

    developers = []

    for card in cards:
        tokens = list(card.stripped_strings)
        if not tokens:
            continue

        rank = int(clean_number(tokens[0])) if clean_number(tokens[0]) else None

        name_block = card.find("span", class_="developer-td-3")
        name = name_block.find("a").get_text(strip=True) if name_block and name_block.find("a") else None

        volume_sqm = get_value_after_label(tokens, "Строится, м²")
        delayed_sqm = get_value_after_label(tokens, "С переносом срока")
        delayed_pct = get_value_after_label(tokens, "%")
        avg_delay_months = get_value_after_label(tokens, "Уточнение срока")
        zhk_count = get_value_after_label(tokens, "ЖК")
        houses_count = get_value_after_label(tokens, "МД")
        region_share = get_value_after_label(tokens, "Доля в регионе")

        developers.append({
            "rank": rank,
            "developer_name": name,
            "construction_volume_sqm": volume_sqm,
            "delayed_volume_sqm": delayed_sqm,
            "delayed_pct": delayed_pct,
            "avg_delay_months": avg_delay_months,
            "zhk_count": int(zhk_count) if zhk_count is not None else None,
            "houses_count": int(houses_count) if houses_count is not None else None,
            "region_share_pct": region_share,
            "region": "Москва",
        })

    df = pd.DataFrame(developers).dropna(subset=["developer_name"])

    output_file = "erz_developers.csv"
    df.to_csv(output_file, index=False, encoding="utf-8-sig", sep=",")

    print(f"\nГотово! Сохранено застройщиков: {len(df)}")
    print(df.head(5))


if __name__ == "__main__":
    parse_erz()
