import json
import time
import requests
from bs4 import BeautifulSoup


def parse_steam_html(total_count=1000):
    print("Запуск парсинга Steam через Requests + BeautifulSoup...")
    games_list = []
    start = 0
    step = 50

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
    }

    # Чистый базовый адрес без каких-либо переменных
    base_url = "https://store.steampowered.com/search"

    while len(games_list) < total_count:
        query_params = {
            "category1": 998,  # Категория "Игры"
            "start": start,  # Сдвиг страницы (0, 50, 100...)
            "count": step,  # Количество на странице
        }

        print(f"Парсим страницу со сдвигом start={start}...")

        try:
            response = requests.get(
                base_url, headers=headers, params=query_params, timeout=15
            )
            if response.status_code != 200:
                print(
                    f"Ошибка получения страницы. Статус: {response.status_code}"
                )
                break

            soup = BeautifulSoup(response.text, "html.parser")

            search_results = soup.find(id="search_resultsRows")
            if not search_results:
                print("Элементы интерфейса не найдены.")
                break

            rows = search_results.find_all("a", class_="search_result_row")
            if not rows:
                print("Список игр пуст. Завершаем сбор.")
                break

            for row in rows:
                appid = row.get("data-ds-appid", "0")
                game_url = row.get("href", "")

                title_elem = row.find("span", class_="title")
                title = title_elem.text.strip() if title_elem else ""

                if not title:
                    continue

                price_elem = row.find(
                    "div", class_="discount_final_price"
                ) or row.find(class_="search_price")
                price_raw = price_elem.text.strip() if price_elem else "0"

                img_elem = row.find("img")
                image_url = img_elem.get("src", "") if img_elem else ""

                game_info = {
                    "remote_id": str(appid),
                    "title": title,
                    "price": price_raw,
                    "url": game_url,
                    "image_url": image_url,
                    "store": "Steam",
                }

                if game_info["title"] not in [g["title"] for g in games_list]:
                    games_list.append(game_info)

                if len(games_list) >= total_count:
                    break

            print(
                f"Успешно обработано позиций: {len(games_list)}/{total_count}"
            )
            start += step
            time.sleep(1.5)

        except Exception as e:
            print(f"Критическая ошибка парсинга HTML: {e}")
            break

    with open("./raw_games/raw_steam_games.json", "w", encoding="utf-8") as f:
        json.dump(games_list, f, ensure_ascii=False, indent=4)

    print(
        f"\nПобеда! Собрано {len(games_list)} игр в файл raw_steam_games.json."
    )


if __name__ == "__main__":
    parse_steam_html(1000)
