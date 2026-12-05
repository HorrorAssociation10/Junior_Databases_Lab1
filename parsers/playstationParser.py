import json
import time
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup


def parse_playstation_playwright(total_count=1050):
    print("Запуск парсинга PlayStation Store через браузерный движок Playwright...")
    games_list = []
    seen_ids = set()
    page_num = 1

    # Запускаем Playwright в синхронном режиме
    with sync_playwright() as p:
        # headless=True означает работу в фоне без всплывающего окна
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            locale="en-US"
        )
        page = context.new_page()

        while len(games_list) < total_count:
            url = f"https://store.playstation.com/en-us/pages/browse/{page_num}"
            print(f"Открываем страницу PS Store №{page_num}...")

            try:
                page.goto(url, timeout=30000)
                
                # Ждем максимум 15 секунд, пока JS отрисует на странице карточки игр
                page.wait_for_selector("div.psw-product-tile", timeout=15000)
                
                # Небольшая пауза, чтобы успели подгрузиться цены и картинки
                time.sleep(1.5)

                # Забираем полностью отрисованный браузером HTML-код
                html_content = page.content()
                soup = BeautifulSoup(html_content, "html.parser")

                tiles = soup.find_all("div", class_="psw-product-tile")
                if not tiles:
                    print("Карточки игр не появились. Завершаем.")
                    break

                added_on_page = 0
                for tile in tiles:
                    link_elem = tile.find("a", class_="psw-link")
                    if not link_elem:
                        continue

                    href = link_elem.get("href", "").strip()
                    game_url = f"https://store.playstation.com{href}" if href.startswith("/") else href

                    remote_id = ""
                    title = ""
                    price_raw = "0"

                    # Достаем данные из JSON-атрибута телеметрии
                    telemetry_str = link_elem.get("data-telemetry-meta", "")
                    if telemetry_str:
                        try:
                            meta = json.loads(telemetry_str)
                            remote_id = str(meta.get("id", "")).strip()
                            title = str(meta.get("name", "")).strip()
                            price_info = meta.get("price", {})
                            price_raw = str(
                                price_info.get("discount")
                                or price_info.get("base")
                                or "0"
                            ).strip()
                        except json.JSONDecodeError:
                            pass

                    # Страховка через обычные теги, если JSON пуст
                    if not remote_id and href:
                        remote_id = href.rstrip("/").split("/")[-1]

                    if not title:
                        name_elem = tile.find("span", id="product-name")
                        title = name_elem.text.strip() if name_elem else ""

                    if price_raw == "0":
                        price_elem = tile.find(
                            "span",
                            attrs={"data-qa": lambda x: x and x.endswith("#display-price")},
                        )
                        if price_elem:
                            price_raw = price_elem.text.strip()

                    if not remote_id or not title or remote_id in seen_ids:
                        continue

                    seen_ids.add(remote_id)

                    # Картинка обложки
                    image_url = ""
                    img_elem = tile.find("img")
                    if img_elem:
                        src = img_elem.get("src", "")
                        image_url = src.split("?")[0] if src else ""

                    game_info = {
                        "remote_id": remote_id,
                        "title": title,
                        "price": price_raw,
                        "url": game_url,
                        "image_url": image_url,
                        "store": "PlayStation",
                    }

                    games_list.append(game_info)
                    added_on_page += 1

                    if len(games_list) >= total_count:
                        break

                if added_on_page == 0:
                    print("Новых уникальных игр не найдено. Останавливаемся.")
                    break

                print(f"Уникальных игр PS Store собрано: {len(games_list)}/{total_count}")
                page_num += 1

            except Exception as e:
                print(f"Ошибка на странице {page_num}: {e}")
                break

        browser.close()

    with open("./raw_games/raw_ps_games.json", "w", encoding="utf-8") as f:
        json.dump(games_list, f, ensure_ascii=False, indent=4)

    print(f"\nПОБЕДА! Собрано {len(games_list)} игр PlayStation в файл raw_ps_games.json.")


if __name__ == "__main__":
    parse_playstation_playwright(1050)
