from database import db
from datetime import datetime

def seed_data():
    # 1. Сначала добавим пару тестовых юзеров (если их еще нет)
    test_users = [
        (111, 'ivan_v', 'Иван Вихрев'),
        (222, 'masha_p', 'Мария Пляжная'),
        (333, 'denis_v', 'Денис Волейболов'),
        (444, 'pro_player', 'Алексей Про')
    ]
    for uid, username, name in test_users:
        db.add_user(uid, username, name)

    # 2. Добавляем прошедшие турниры (статус 'completed')
    # Формат даты: YYYY-MM-DD (так SQLite проще их сравнивать)
    past_tournaments = [
        {'date': '2026-02-15', 'format': 'Classic 2x2', 'players': [111, 222]},
        {'date': '2026-03-01', 'format': 'King of the Beach', 'players': [111, 222, 333]},
        {'date': '2026-03-15', 'format': '2x2 Mixed', 'players': [111, 222, 333, 444]},
        {'date': '2026-04-15', 'format': 'Classic 2x2', 'players': [111, 222]},
        {'date': '2026-05-15', 'format': '2x2 Mixed', 'players': [111, 222, 333, 444]},
        {'date': '2026-06-01', 'format': 'King of the Beach', 'players': [111, 222, 333]},
        {'date': '2026-07-15', 'format': '2x2 Mixed', 'players': [111, 222, 333, 444]},
        {'date': '2026-09-15', 'format': 'Classic 2x2', 'players': [111, 222]},
        {'date': '2026-10-01', 'format': 'King of the Beach', 'players': [111, 222, 333]},
    ]

    for t in past_tournaments:
        # Создаем турнир
        cursor = db.conn.cursor()
        cursor.execute(
            "INSERT INTO tournaments (chat_id, message_id, event_date, format, location, status, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (0, 0, t['date'], t['format'], 'Батуми (Main)', 'completed', datetime.now())
        )
        t_id = cursor.lastrowid
        
        # Закидываем в него участников
        for user_id in t['players']:
            db.add_or_update_participant(t_id, user_id, is_later=0, has_car=0)
    
    db.conn.commit()
    print("✅ База наполнена тестовыми данными!")

if __name__ == "__main__":
    seed_data()