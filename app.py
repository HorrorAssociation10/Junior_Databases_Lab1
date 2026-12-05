from flask import Flask, render_template, request, abort
import mysql.connector

app = Flask(__name__)

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "1magine@passw0rd", # <-- Заменить пароль на ваш
    "database": "integration_games_db",
    "charset": "utf8mb4",
}


def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)


@app.route("/")
@app.route("/search")
def index():
    search_query = request.args.get("q", "").strip()
    store_filter = request.args.get("store", "").strip()
    only_merged = request.args.get("merged", "") == "1"

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT COUNT(*) AS cnt FROM games")
    total_games = cursor.fetchone()["cnt"]

    cursor.execute("SELECT COUNT(*) AS cnt FROM offers")
    total_offers = cursor.fetchone()["cnt"]

    sql = """
        SELECT 
            g.id, 
            g.title, 
            g.release_date, 
            d.name AS developer,
            COUNT(o.id) AS offers_count
        FROM games g
        LEFT JOIN developers d ON g.developer_id = d.id
        JOIN offers o ON g.id = o.game_id
        WHERE 1=1
    """
    params = []

    if search_query:
        sql += " AND (g.title LIKE %s OR d.name LIKE %s)"
        like_val = f"%{search_query}%"
        params.extend([like_val, like_val])

    if store_filter:
        sql += " AND g.id IN (SELECT game_id FROM offers WHERE store_name = %s)"
        params.append(store_filter)

    sql += " GROUP BY g.id, g.title, g.release_date, d.name"

    if only_merged:
        sql += " HAVING offers_count > 1"

    sql += " ORDER BY offers_count DESC, g.id ASC LIMIT 60"

    cursor.execute(sql, tuple(params))
    games = cursor.fetchall()

    if games:
        game_ids = [g["id"] for g in games]
        placeholders = ", ".join(["%s"] * len(game_ids))

        cursor.execute(
            f"SELECT * FROM offers WHERE game_id IN ({placeholders}) ORDER BY price_numeric ASC",
            tuple(game_ids),
        )
        all_offers = cursor.fetchall()

        offers_by_game = {}
        for off in all_offers:
            offers_by_game.setdefault(off["game_id"], []).append(off)

        for g in games:
            g_offers = offers_by_game.get(g["id"], [])
            g["cover"] = next((o["image_url"] for o in g_offers if o.get("image_url")), "")
            
            # Вычисляем минимальную цену для карточки в каталоге (согласно ТЗ)
            paid_offers = [o for o in g_offers if o["price_numeric"] > 0]
            if paid_offers:
                best = paid_offers[0]
                g["min_price"] = best["price_raw"]
            elif g_offers:
                g["min_price"] = "Бесплатно"
            else:
                g["min_price"] = "Нет данных"

    cursor.close()
    conn.close()

    return render_template(
        "index.html",
        games=games,
        total_games=total_games,
        total_offers=total_offers,
        merged_count=total_offers - total_games,
        search_query=search_query,
        store_filter=store_filter,
        only_merged=only_merged,
    )


@app.route("/product/<int:game_id>")
def product_detail(game_id):
    """Страница конкретного товара со всеми деталями и списком предложений"""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # 1. Получаем основную информацию об игре и студии
    cursor.execute(
        """
        SELECT g.id, g.title, g.release_date, d.name AS developer
        FROM games g
        LEFT JOIN developers d ON g.developer_id = d.id
        WHERE g.id = %s
        """,
        (game_id,),
    )
    game = cursor.fetchone()
    if not game:
        cursor.close()
        conn.close()
        abort(404)

    # 2. Получаем все предложения магазинов по этой игре
    cursor.execute(
        "SELECT * FROM offers WHERE game_id = %s ORDER BY price_numeric ASC",
        (game_id,),
    )
    offers = cursor.fetchall()

    # 3. Получаем все жанры игры
    cursor.execute(
        """
        SELECT gn.name 
        FROM game_genres gg 
        JOIN genres gn ON gg.genre_id = gn.id 
        WHERE gg.game_id = %s
        """,
        (game_id,),
    )
    genres = [row["name"] for row in cursor.fetchall()]

    cursor.close()
    conn.close()

    cover = next((o["image_url"] for o in offers if o.get("image_url")), "")

    return render_template(
        "product.html",
        game=game,
        offers=offers,
        genres=genres,
        cover=cover,
    )


if __name__ == "__main__":
    app.run(debug=True)
