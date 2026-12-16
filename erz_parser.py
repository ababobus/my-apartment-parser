import random
import re
import time
import pandas as pd
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

REGIONS = {
    "РФ": "https://erzrf.ru/top-zastroyshchikov/moskva?regionKey=0&topType=0&date=261201&region=moskva",
    "Москва": "https://erzrf.ru/top-zastroyshchikov/Moskva?regionKey=143443001&topType=0&date=261201&region=Moskva",
    "Московская область": "https://erzrf.ru/top-zastroyshchikov/Moskovskaya-oblast?regionKey=143449001&topType=0&date=261201&region=Moskovskaya-oblast",
    "Санкт-Петербург": "https://erzrf.ru/top-zastroyshchikov/Sankt-Peterburg?regionKey=144781001&topType=0&date=261201&region=Sankt-Peterburg",
    "Краснодарский край": "https://erzrf.ru/top-zastroyshchikov/Krasnodarskiy-kray?regionKey=143001001&topType=0&date=261201&region=Krasnodarskiy-kray",
    "Свердловская область": "https://erzrf.ru/top-zastroyshchikov/Sverdlovskaya-oblast?regionKey=144910001&topType=0&date=261201&region=Sverdlovskaya-oblast",
    "Республика Татарстан": "https://erzrf.ru/top-zastroyshchikov/Respublika-Tatarstan-Tatarstan?regionKey=145204001&topType=0&date=261201&region=Respublika-Tatarstan-Tatarstan",
}


def clean_number(text: str) -> float | None:
    if not text:
        return None
    cleaned = re.sub(r"[^\d.,-]", "", text).replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return None


def get_value_after_label(tokens: list[str], label: str) -> float | None:
    for i, token in enumerate(tokens):
        if label in token and i + 1 < len(tokens):
            return clean_number(tokens[i + 1])
    return None


def parse_cards_from_html(html: str, region_name: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.find_all("li", class_="developer")
    result = []

    for card in cards:
        tokens = list(card.stripped_strings)
        if not tokens:
            continue

        rank = int(clean_number(tokens[0])) if clean_number(tokens[0]) else None

        name_block = card.find("span", class_="developer-td-3")
        name = name_block.find("a").get_text(strip=True) if name_block and name_block.find("a") else None

        if not name:
            continue

        volume_sqm = get_value_after_label(tokens, "Строится, м²")
        delayed_sqm = get_value_after_label(tokens, "С переносом срока")
        delayed_pct = get_value_after_label(tokens, "%")
        avg_delay_months = get_value_after_label(tokens, "Уточнение срока")
        zhk_count = get_value_after_label(tokens, "ЖК")
        houses_count = get_value_after_label(tokens, "МД")
        region_share = get_value_after_label(tokens, "Доля в регионе")

        result.append({
            "region": region_name,
            "rank": rank,
            "developer_name": name,
            "construction_volume_sqm": volume_sqm,
            "delayed_volume_sqm": delayed_sqm,
            "delayed_pct": delayed_pct,
            "avg_delay_months": avg_delay_months,
            "zhk_count": int(zhk_count) if zhk_count is not None else None,
            "houses_count": int(houses_count) if houses_count is not None else None,
            "region_share_pct": region_share,
        })

    return result


def scrape_all_regions():
    all_developers = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        )
        page = context.new_page()

        for region_name, url in REGIONS.items():
            print(f"\n--- Собираю регион: {region_name} ({url}) ---")
            response = page.goto(url, wait_until="domcontentloaded", timeout=60000)

            if response and response.status == 429:
                print(f"Получен статус 429 (слишком много запросов) на регионе {region_name}. Останавливаю сбор.")
                break

            try:
                page.wait_for_selector("li.developer", timeout=30000)
            except Exception as e:
                print(f"Не дождался списка застройщиков для {region_name}: {e}")
                continue

            for _ in range(4):
                page.mouse.wheel(0, 3000)
                page.wait_for_timeout(1500)

            html = page.content()
            region_data = parse_cards_from_html(html, region_name)
            print(f"Собрано застройщиков по региону '{region_name}': {len(region_data)}")
            all_developers.extend(region_data)

            # Вежливая случайная пауза 6–10 секунд между регионами, чтобы не поймать 429
            pause = random.uniform(6.0, 10.0)
            print(f"Пауза {pause:.1f} сек. перед следующим регионом...")
            time.sleep(pause)

        browser.close()

    if not all_developers:
        print("\nНе удалось собрать ни одной записи.")
        return

    df = pd.DataFrame(all_developers)
    # Убираем случайные дубликаты внутри одного региона, если они возникли при прокрутке
    df = df.drop_duplicates(subset=["region", "developer_name"])

    output_file = "erz_developers_regions.csv"
    df.to_csv(output_file, index=False, encoding="utf-8-sig", sep=",")

    print(f"\nГотово! Всего уникальных строк: {len(df)}")
    print("Количество застройщиков по регионам:")
    print(df["region"].value_counts())


if __name__ == "__main__":
    scrape_all_regions()
