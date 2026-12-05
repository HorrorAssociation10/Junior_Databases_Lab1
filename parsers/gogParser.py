import json
import time
import requests
from bs4 import BeautifulSoup


def parse_gog_html(total_count=1100):
    print("Запуск парсинга GOG по HTML-разметке...")
    games_list = []
    seen_ids = set()
    page = 1

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
    }

    base_url = "https://gog.com/games"

    while len(games_list) < total_count:
        # Передаем номер страницы через безопасный словарь
        query_params = {
            "order": "desc:bestselling",
            "page": page,
        }

        print(f"Парсим страницу каталога GOG №{page}...")

        try:
            response = requests.get(
                base_url, headers=headers, params=query_params, timeout=15
            )
            if response.status_code != 200:
                print(f"Ошибка доступа к GOG. Статус: {response.status_code}")
                break

            soup = BeautifulSoup(response.text, "html.parser")

            tiles = soup.find_all("a", attrs={"selenium-id": "productTile"})

            if not tiles:
                print(
                    "Теги productTile не найдены в голом HTML! Сайт использует клиентский рендеринг (Angular)."
                )
                break

            for tile in tiles:
                remote_id = tile.get("data-product-id", "").strip()
                if not remote_id or remote_id in seen_ids:
                    continue

                game_url = tile.get("href", "").strip()

                title_elem = tile.find(attrs={"selenium-id": "productTitle"})
                title = title_elem.text.strip() if title_elem else ""

                if not title:
                    continue

                seen_ids.add(remote_id)

                price_elem = tile.find("span", class_="final-value")
                if price_elem:
                    # Очищаем неразрывные пробелы (\xa0) и символ рубля
                    price_raw = (
                        price_elem.text.replace("\xa0", " ").strip()
                    )
                else:
                    # Если игра бесплатная (ДАРОМ), там другой тег
                    price_raw = "0"

                image_url = ""
                source_elem = tile.find("source", attrs={"type": "image/jpeg"})
                if source_elem and source_elem.get("srcset"):
                    # В srcset лежит строка вида "url1, url2 2x", берем первую ссылку до запятой
                    image_url = source_elem["srcset"].split(",")[0].strip()

                game_info = {
                    "remote_id": remote_id,
                    "title": title,
                    "price": price_raw,
                    "url": game_url,
                    "image_url": image_url,
                    "store": "GOG",
                }

                games_list.append(game_info)

                if len(games_list) >= total_count:
                    break

            print(
                f"Успешно собрано уникальных позиций GOG: {len(games_list)}/{total_count}"
            )
            page += 1
            time.sleep(1.0)

        except Exception as e:
            print(f"Критическая ошибка парсинга GOG: {e}")
            break

    with open("./raw_games/raw_gog_games.json", "w", encoding="utf-8") as f:
        json.dump(games_list, f, ensure_ascii=False, indent=4)

    print(
        f"\nРабота завершена! Сохранено {len(games_list)} игр в raw_gog_games.json."
    )


if __name__ == "__main__":
    parse_gog_html(1100)
