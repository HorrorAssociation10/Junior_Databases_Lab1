import json
import os
import time
import requests
import re
from datetime import datetime
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
}

def enrich_steam_item(item):
    """Вытягивает разработчика, дату выхода и жанры со страницы игры Steam"""
    url = item.get("url", "")
    developer = ""
    release_date = ""
    genres = []

    if not url:
        return developer, release_date, genres

    try:
        # Передаем куки возрастного ограничения (birthtime), чтобы Steam не закрывал игры 18+
        cookies = {"birthtime": "568022401", "lastagecheckage": "1-January-1988"}
        res = requests.get(url, headers=HEADERS, cookies=cookies, timeout=12)
        if res.status_code == 200:
            soup = BeautifulSoup(res.text, "html.parser")

            # Разработчик
            dev_div = soup.find("div", id="developers_list")
            if dev_div:
                dev_a = dev_div.find("a")
                developer = dev_a.text.strip() if dev_a else ""

            # Дата выхода
            date_div = soup.find("div", class_="date")
            if date_div:
                release_date = date_div.text.strip()

            # Жанры
            details_block = soup.find("div", id="genresAndManufacturer")
            if details_block:
                genre_span = details_block.find("span")
                if genre_span:
                    genres = [a.text.strip() for a in genre_span.find_all("a") if a.text.strip()]
    except Exception:
        pass

    return developer, release_date, genres


def enrich_gog_item(item):
    """Вытягивает разработчика, дату выхода, жанры и обложку со страницы игры GOG"""
    url = item.get("url", "")
    developer = ""
    release_date = ""
    genres = []

    if not url:
        return developer, release_date, genres

    try:
        res = requests.get(url, headers=HEADERS, timeout=12)
        if res.status_code == 200:
            soup = BeautifulSoup(res.text, "html.parser")

            # В GOG детали лежат в строках таблицы table__row details__row
            rows = soup.find_all("div", class_="details__row")
            for row in rows:
                label_elem = row.find("div", class_="details__category")
                content_elem = row.find("div", class_="details__content")
                if not label_elem or not content_elem:
                    continue

                label = label_elem.text.strip().lower()
                if "жанр" in label or "genre" in label:
                    genres = [a.text.strip() for a in content_elem.find_all("a") if a.text.strip()]
                elif "компания" in label or "company" in label or "разработчик" in label:
                    links = content_elem.find_all("a")
                    developer = links[0].text.strip() if links else content_elem.text.strip()
                elif "дата выхода" in label or "release date" in label:
                    # Очищаем от лишних пробелов и шаблонов
                    raw_d = content_elem.text.strip()
                    match = re.search(r"(\d{4}-\d{2}-\d{2})", raw_d)
                    if match:
                        dt = datetime.strptime(match.group(1), "%Y-%m-%d")
                        release_date = dt.strftime("%d %b, %Y")
                    elif "{{" not in raw_d:
                        release_date = raw_d


            # Заодно добираем картинку из мета-тега og:image, если в каталоге она пропала
            if not item.get("image_url"):
                og_img = soup.find("meta", property="og:image")
                if og_img and og_img.get("content"):
                    item["image_url"] = og_img["content"]

    except Exception:
        pass

    return developer, release_date, genres


def process_file(input_file, output_file, store_type, limit=None):
    if not os.path.exists(input_file):
        print(f"Файл {input_file} не найден, пропускаем.")
        return

    with open(input_file, "r", encoding="utf-8") as f:
        raw_data = json.load(f)

    if limit:
        raw_data = raw_data[:limit]

    # Загружаем уже обогащенные данные, если скрипт перезапускается
    enriched_data = []
    processed_ids = set()
    if os.path.exists(output_file):
        with open(output_file, "r", encoding="utf-8") as f:
            enriched_data = json.load(f)
            processed_ids = {str(x["remote_id"]) for x in enriched_data}

    print(f"\n=== Обогащение {store_type}: всего {len(raw_data)}, уже готово {len(enriched_data)} ===")

    for idx, item in enumerate(raw_data, 1):
        rem_id = str(item.get("remote_id", ""))
        if rem_id in processed_ids:
            continue

        if store_type == "Steam":
            dev, rel_date, genres = enrich_steam_item(item)
            time.sleep(0.4)
        elif store_type == "GOG":
            dev, rel_date, genres = enrich_gog_item(item)
            time.sleep(0.4)
        else:
            dev, rel_date, genres = "", "", []

        # Формируем строгий контракт данных
        unified_item = {
            "remote_id": rem_id,
            "title": item.get("title", ""),
            "price": item.get("price", "0"),
            "url": item.get("url", ""),
            "image_url": item.get("image_url", ""),
            "store": item.get("store", store_type),
            "developer": dev,
            "release_date": rel_date,
            "genres": genres,
        }

        enriched_data.append(unified_item)
        processed_ids.add(rem_id)

        # Каждые 50 игр сохраняем прогресс на диск
        if len(enriched_data) % 50 == 0:
            with open(output_file, "w", encoding="utf-8") as f:
                json.dump(enriched_data, f, ensure_ascii=False, indent=4)
            print(f"[{store_type}] Обогащено: {len(enriched_data)}/{len(raw_data)} (последняя: {unified_item['title']} | {dev})")

    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(enriched_data, f, ensure_ascii=False, indent=4)
    print(f"Готово! Файл {output_file} сохранён ({len(enriched_data)} записей).")


def enrich_playstation(input_file, output_file, limit=None):
    """Для PlayStation используем Playwright, так как страницы карточек тоже на JS"""
    if not os.path.exists(input_file):
        return

    with open(input_file, "r", encoding="utf-8") as f:
        raw_data = json.load(f)

    if limit:
        raw_data = raw_data[:limit]

    enriched_data = []
    processed_ids = set()
    if os.path.exists(output_file):
        with open(output_file, "r", encoding="utf-8") as f:
            enriched_data = json.load(f)
            processed_ids = {str(x["remote_id"]) for x in enriched_data}

    print(f"\n=== Обогащение PlayStation: всего {len(raw_data)}, уже готово {len(enriched_data)} ===")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(locale="en-US")
        page = context.new_page()

        for item in raw_data:
            rem_id = str(item.get("remote_id", ""))
            if rem_id in processed_ids:
                continue

            url = item.get("url", "")
            dev, rel_date, genres = "", "", []

            if url:
                try:
                    page.goto(url)
                    # Ждем появления блока с информацией об игре
                    page.wait_for_selector("dd", timeout=7000)
                    soup = BeautifulSoup(page.content(), "html.parser")

                    # На странице PS Store метаданные лежат в парах тегов <dt> и <dd>
                    dl_tab = soup.find("dl", attrs={"data-qa": "gameInfo#releaseInformation"})

                    dts = dl_tab.find_all("dt")
                    for dt in dts:
                        label = dt.text.strip().lower()
                        dd = dt.find_next_sibling("dd")
                        if not dd:
                            continue
                        val = dd.text.strip()

                        if "publisher" in label or "developer" in label:
                            dev = val
                        elif "release" in label:
                            rel_date = val
                        elif "genre" in label:
                            genres = [g.strip() for g in val.split(",") if g.strip()]
                except Exception:
                    pass

            unified_item = {
                "remote_id": rem_id,
                "title": item.get("title", ""),
                "price": item.get("price", "0"),
                "url": url,
                "image_url": item.get("image_url", ""),
                "store": "PlayStation",
                "developer": dev,
                "release_date": rel_date,
                "genres": genres,
            }

            enriched_data.append(unified_item)
            processed_ids.add(rem_id)

            if len(enriched_data) % 25 == 0:
                with open(output_file, "w", encoding="utf-8") as f:
                    json.dump(enriched_data, f, ensure_ascii=False, indent=4)
                print(f"[PlayStation] Обогащено: {len(enriched_data)}/{len(raw_data)} (последняя: {unified_item['title']} | {dev})")

        browser.close()

    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(enriched_data, f, ensure_ascii=False, indent=4)
    print(f"Готово! Файл {output_file} сохранён ({len(enriched_data)} записей).")


if __name__ == "__main__":
    # Сначала прогоним по 100 игр (limit=100) для быстрой проверки, что всё парсится красиво!
    # Чтобы обогатить ВСЕ 1000+ игр, просто замени limit=100 на limit=None
    TEST_LIMIT = None

    process_file("raw_games/raw_steam_games.json", "enriched_games/enriched_steam_games.json", "Steam", limit=TEST_LIMIT)
    process_file("raw_games/raw_gog_games.json", "enriched_games/enriched_gog_games.json", "GOG", limit=TEST_LIMIT)
    enrich_playstation("raw_games/raw_ps_games.json", "enriched_games/enriched_ps_games.json", limit=TEST_LIMIT)
