select * from offers;

SELECT gms.title, store_name, url, devs.name FROM offers 
LEFT JOIN games gms ON offers.game_id = gms.id
LEFT JOIN developers devs ON gms.developer_id = devs.id
WHERE gms.title = "Cyberpunk 2077";

SELECT gms.title, gnr.name FROM game_genres
JOIN games gms ON game_genres.game_id = gms.id
JOIN genres gnr ON game_genres.genre_id = gnr.id
WHERE gms.id = 970;

select * from games where id = 970;
