import json
import re
from datetime import datetime
import mysql.connector
from rapidfuzz import process, fuzz

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "1magine@passw0rd", # <-- Заменить пароль на ваш
    "database": "integration_games_db",
    "charset": "utf8mb4"
}

def normalize_title(title):
    text = title.lower()
    text = re.sub(r"[™®©]", "", text)
    text = re.sub(r"[^a-zа-я0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text

def parse_release_date(date_str):
    if not date_str:
        return None

    clean_d = str(date_str).strip()

    formats = [
        "%d %b, %Y",      # 21 Aug, 2012
        "%b %d, %Y",      # Aug 21, 2012
        "%d %B, %Y",      # 21 August, 2012
        "%B %d, %Y",      # August 21, 2012
        "%m/%d/%Y",       # 08/21/2012 (PS Store US)
        "%d.%m.%Y",       # 21.08.2012
        "%Y-%m-%d",       # 2012-08-21
    ]

    for fmt in formats:
        try:
            dt = datetime.strptime(clean_d, fmt)
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            continue
        
    return None

def parse_price(price_raw):
    if not price_raw:
        return 0.0, "RUB"

    p_str = str(price_raw).strip()
    p_lower = p_str.lower()

    if any(word in p_lower for word in ["free", "бесплатно", "даром"]):
        return 0.0, "USD" if "$" in p_str else "RUB"

    currency = "USD" if "$" in p_str else "RUB"
    numbers = re.findall(r"\d+(?:[.,]\d+)?", p_str.replace(" ", ""))

    if numbers:
        try:
            return float(numbers[-1].replace(",", ".")), currency
        except ValueError:
            pass
    return 0.0, currency

def get_or_create_developer(cursor, dev_name, dev_cache):
    if not dev_name:
        return None
    clean_name = dev_name.strip()
    if clean_name in dev_cache:
        return dev_cache[clean_name]

    cursor.execute("INSERT IGNORE INTO developers (name) VALUES (%s)", (clean_name,))
    cursor.execute("SELECT id FROM developers WHERE name = %s", (clean_name,))
    row = cursor.fetchone()
    if row:
        dev_cache[clean_name] = row[0]
        return row[0]

    return None

GENRE_MAPPING = {
    "Action": "Экшн",
    "Экшены": "Экшн",
    "Экшн": "Экшн",
    
    "Adventure": "Приключение",
    "Приключение": "Приключение",
    "Приключенческие игры": "Приключение",

    "Arcade": "Аркада",
    "Аркада": "Аркада",

    "Casual": "Казуальная",
    "Казуальные игры": "Казуальная",

    "Driving/Racing": "Вождение/Гонки",
    "Гонки": "Вождение/Гонки",

    "Educational": "Образовательная",
    "Обучающая": "Образовательная",

    "Fighting": "Файтинг",
    "Файтинг": "Файтинг",

    "FPP": "От первого лица",
    "От первого лица": "От первого лица",
    "От третьего лица": "От третьего лица",

    "Horror": "Хоррор",
    "Хоррор": "Хоррор",

    "Puzzle": "Головоломка",
    "Головоломка": "Головоломка",

    "Roguelike": "Роуг-лайк",

    "Role Playing Games": "Ролевая игра",
    "Ролевая игра": "Ролевая игра",
    "Ролевые игры": "Ролевая игра",

    "Sandbox": "Песочница",

    "Shooter": "Шутер",
    "Шутер": "Шутер",

    "Simulation": "Симуляция",
    "Simulator": "Симулятор",
    "Симулятор": "Симулятор",
    "Симуляторы": "Симулятор",

    "Sport": "Спорт",
    "Спорт": "Спорт",

    "Strategy": "Стратегия",
    "Стратегии": "Стратегия",
    "Стратегия": "Стратегия",

    "Survival": "Выживание",
    "Выживание": "Выживание",

    "Brain Training": "Тренировка мозга",
    "Exploration": "Исследовательская",
    "Family": "Семейная",
    "JRPG": "Японская ролевая игра",
    "Metroidvania": "Метроидвания",
    "Music/Rhythm": "Музыкальная/Ритм",
    "Open World": "Открытый мир",
    "Party": "Вечеринка",
    "Unique": "Уникальная",
    "Анимация и моделирование": "Анимация и моделирование",
    "Бесплатные": "Бесплатная",
    "В реальном времени": "В реальном времени",
    "Визуальные новеллы": "Визуальная новелла",
    "Виртуальная жизнь": "Виртуальная жизнь",
    "Внедорожники": "Внедорожники",
    "Детектив": "Детектив",
    "Драма": "Драма",
    "Инди": "Инди",
    "Историческая": "Историческая",
    "Карточная игра": "Карточная",
    "Квест": "Квест",
    "Комедия": "Комедия",
    "Менеджмент": "Менеджмент",
    "Мистика": "Мистика",
    "Многопользовательские игры": "Многопользовательская",
    "Пинбол": "Пинбол",
    "Платформер": "Платформер",
    "Пошаговая": "Пошаговая",
    "Про море": "Про море",
    "Работа со звуком": "Работа со звуком",
    "Ралли": "Ралли",
    "Ранний доступ": "Ранний доступ",
    "Современность": "Современность",
    "Создание видео": "Создание видео",
    "Сражения": "Сражения",
    "Стелс": "Стелс",
    "Строительство": "Строительство",
    "Тактическая": "Тактика",
    "Фантастика": "Фантастика",
    "Футбол": "Футбол",
    "Фэнтези": "Фэнтези",
    "Шпионаж": "Шпионаж",
    "Экономика": "Экономика",
}

def normalize_genre(raw_genre):
    clean = raw_genre.strip()
    return GENRE_MAPPING.get(clean)

def get_or_create_genre(cursor, genre_name, genre_cache):
    if not genre_name or not genre_name.strip():
        return None

    canonical_name = normalize_genre(genre_name)

    if canonical_name in genre_cache:
        return genre_cache[canonical_name]


    cursor.execute("INSERT IGNORE INTO genres (name) VALUES (%s)", (canonical_name,))
    cursor.execute("SELECT id FROM genres WHERE name = %s", (canonical_name,))
    row = cursor.fetchone()
    if row:
        genre_cache[canonical_name] = row[0]
        return row[0]
    return None

def extract_numbers(text):
    return set(re.findall(r"\b(?:\d+|ii|iii|iv|v|vi|vii|viii|ix|x)\b", text.lower()))


def is_year_compatible(date1_str, date2_str, max_diff=4):
    # Если хотя бы у одной игры дата неизвестна (None), не блокируем склейку
    if not date1_str or not date2_str:
        return True
    try:
        year1 = int(str(date1_str)[:4])
        year2 = int(str(date2_str)[:4])
        return abs(year1 - year2) <= max_diff
    except ValueError:
        return True


def run_etl():
    print("Запуск ETL-скрипта...")
    files = [
        "enriched_games/enriched_steam_games.json",
        "enriched_games/enriched_gog_games.json",
        "enriched_games/enriched_ps_games.json"
    ]
    all_items = []
    for fname in files:
        try:
            with open(fname, "r",  encoding="utf-8") as f:
                data = json.load(f)
                print(f"Из {fname} загружено {len(data)} записей")
                all_items.extend(data)
        except FileNotFoundError:
            print("Файл {fname} не обнаружен. Пропуск...")

    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor()

    cursor.execute("SET FOREIGN_KEY_CHECKS = 0;")
    for tbl in ["developers", "games", "genres", "game_genres", "offers"]:
        cursor.execute(f"TRUNCATE TABLE {tbl};")
    cursor.execute("SET FOREIGN_KEY_CHECKS = 1;")

    dev_cache = {}
    genre_cache = {}
    known_games = {}
    merged_count = 0

    for idx, item in enumerate(all_items, 1):
        raw_title = item.get("title", "").strip()
        if not raw_title:
            continue

        norm_title = normalize_title(raw_title)
        if not norm_title:
            continue

        dev_id = get_or_create_developer(cursor, item.get("developer", ""), dev_cache)
        parsed_date = parse_release_date(item.get("release_date", ""))
        genres = [str(g).strip() for g in item.get("genres", []) if str(g).strip()]

        matched_key = None
        if norm_title in known_games:
            matched_key = norm_title
        elif known_games:
            # Берём топ-5 самых похожих названий (порог схожести >= 88%)
            candidates = process.extract(
                norm_title,
                known_games.keys(),
                scorer=fuzz.ratio,
                score_cutoff=90,
                limit=5
            )
            current_nums = extract_numbers(norm_title)

            for cand_title, score, _ in candidates:
                cand_rec = known_games[cand_title]
                # 1. Должны совпадать номера частей (2 == 2, но 2 != 3)
                if current_nums != extract_numbers(cand_title):
                    continue
                # 2. Годы выхода не должны расходиться больше чем на 4 года
                if not is_year_compatible(parsed_date, cand_rec["date"]):
                    continue

                matched_key = cand_title
                break


        if matched_key:
            game_rec = known_games[matched_key]
            game_id = game_rec["id"]
            merged_count += 1

            updates = []
            params = []
            if not game_rec["dev_id"] and dev_id:
                game_rec["dev_id"] = dev_id
                updates.append("developer_id = %s")
                params.append(dev_id)
            if not game_rec["date"] and parsed_date:
                game_rec["date"] = parsed_date
                updates.append("release_date = %s")
                params.append(parsed_date)

            if updates:
                params.append(game_id)
                cursor.execute(f"UPDATE games SET {', '.join(updates)} WHERE id = %s", tuple(params))
        else:
            cursor.execute(
                "INSERT INTO games (title, normalized_title, release_date, developer_id) VALUES (%s, %s, %s, %s)",
                (raw_title, norm_title, parsed_date, dev_id),
            )
            game_id = cursor.lastrowid
            known_games[norm_title] = {
                "id": game_id,
                "dev_id": dev_id,
                "date": parsed_date,
            }

        for g_name in genres:
            g_id = get_or_create_genre(cursor, g_name, genre_cache)
            if g_id:
                cursor.execute(
                    "INSERT IGNORE INTO game_genres (game_id, genre_id) VALUES (%s, %s)",
                    (game_id, g_id),
                )
            
        price_raw = item.get("price", "0")
        price_num, currency = parse_price(price_raw)
        cursor.execute(
            """
            INSERT INTO offers
            (game_id, remote_id, store_name, price_raw, price_numeric, currency, url, image_url)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                game_id,
                str(item.get("remote_id", "0")),
                item.get("store", "Unknown"),
                str(price_raw),
                price_num,
                currency,
                item.get("url", ""),
                item.get("image_url", ""),
            ),
        )
        
        if idx % 500 == 0:
            print(f"Обработано {idx}/{len(all_items)}... (Найдено пересечений: {merged_count})")

    conn.commit()
    cursor.close()
    conn.close()

    print("\n=== ETL ЗАВЕРШЕН УСПЕШНО ===")
    print(f"Всего сырых записей: {len(all_items)}")
    print(f"Уникальных игр в games: {len(known_games)}")
    print(f"Уникальных студий в developers: {len(dev_cache)}")
    print(f"Уникальных жанров в genres: {len(genre_cache)}")
    print(f"Склеено дубликатов между магазинами: {merged_count}")


if __name__ == "__main__":
    run_etl()