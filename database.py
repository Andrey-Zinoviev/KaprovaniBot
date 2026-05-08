import sqlite3
from datetime import datetime

class Database:
    def __init__(self, db_name="database.db"):
        self.conn = sqlite3.connect(db_name)
        self.conn.execute("PRAGMA foreign_keys = ON")
        # Включаем получение данных как словарей
        self.conn.row_factory = sqlite3.Row
        self.cursor = self.conn.cursor()
        self.create_tables()
        self._seed_initial_data()

    def _ensure_column(self, table_name, column_name, definition):
        columns = [row["name"] for row in self.cursor.execute(f"PRAGMA table_info({table_name})")]
        if column_name not in columns:
            self.cursor.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}")

    def create_tables(self):
        # Пользователи
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            full_name TEXT,
            joined_at DATETIME
        )''')

        # Группы (где создаются турниры)
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS groups (
            chat_id INTEGER PRIMARY KEY,
            title TEXT
        )''')
        self._ensure_column("groups", "chat_type", "TEXT")
        self._ensure_column("groups", "is_main", "INTEGER DEFAULT 0")

        # Справочник локаций
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS locations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            url TEXT
        )''')

        # Справочник форматов
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS formats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT
        )''')

        # ТАБЛИЦА ТУРНИРОВ (Вместо history)
        # status: 'active' (идет сбор), 'completed' (прошел), 'cancelled' (отменен)
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS tournaments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER,
            message_id INTEGER,
            event_date TEXT,
            event_time TEXT, -- Добавили время
            format TEXT,
            location TEXT,
            status TEXT DEFAULT 'active',
            created_at DATETIME
        )''')

        # ТАБЛИЦА УЧАСТНИКОВ (Кто куда записан)
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS participants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tournament_id INTEGER,
            user_id INTEGER,
            is_later INTEGER DEFAULT 0, -- 1 если "В следующий раз"
            has_car INTEGER DEFAULT 0,   -- 1 если на машине
            seats INTEGER DEFAULT 0,     -- кол-во свободных мест
            FOREIGN KEY (tournament_id) REFERENCES tournaments (id),
            FOREIGN KEY (user_id) REFERENCES users (user_id),
            UNIQUE(tournament_id, user_id) -- Один юзер - одна запись в турнире
        )''')
        
        self.conn.commit()

    def _seed_initial_data(self):
        self.cursor.execute("SELECT COUNT(*) FROM locations")
        if self.cursor.fetchone()[0] == 0:
            locations = [
                ('Пляж Капровани', 'https://maps.app.goo.gl/0'),
                ('Батуми (Orange)', 'https://maps.app.goo.gl/1'),
                ('Батуми (Main)', 'https://maps.app.goo.gl/2')
            ]
            self.cursor.executemany("INSERT INTO locations (name, url) VALUES (?, ?)", locations)

        self.cursor.execute("SELECT COUNT(*) FROM formats")
        if self.cursor.fetchone()[0] == 0:
            formats = [('King of the Beach'), ('2x2 Mixed'), ('Classic 2x2')]
            self.cursor.executemany("INSERT INTO formats (name) VALUES (?)", [(f,) for f in formats])
        
        self.conn.commit()

    # --- РАБОТА С ТУРНИРАМИ ---

    def create_tournament(self, chat_id, message_id, event_date, event_time, tournament_format, location):
        self.cursor.execute(
            "INSERT INTO tournaments (chat_id, message_id, event_date, event_time, format, location, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (chat_id, message_id, event_date, event_time, tournament_format, location, datetime.now())
        )
        self.conn.commit()
        return self.cursor.lastrowid

    def get_active_tournament(self, chat_id):
        """Возвращает последний активный турнир в группе"""
        self.cursor.execute(
            "SELECT * FROM tournaments WHERE chat_id = ? AND status = 'active' ORDER BY id DESC LIMIT 1",
            (chat_id,)
        )
        return self.cursor.fetchone()

    def set_tournament_status(self, tournament_id, status):
        """Меняет статус (например, на 'completed' или 'cancelled')"""
        self.cursor.execute(
            "UPDATE tournaments SET status = ? WHERE id = ?",
            (status, tournament_id)
        )
        self.conn.commit()

    # --- РАБОТА С УЧАСТНИКАМИ ---

    def add_or_update_participant(self, tournament_id, user_id, is_later=0, has_car=0, seats=0):
        """Добавляет или обновляет статус участия юзера"""
        self.cursor.execute('''
            INSERT INTO participants (tournament_id, user_id, is_later, has_car, seats)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(tournament_id, user_id) DO UPDATE SET
                is_later = excluded.is_later,
                has_car = excluded.has_car,
                seats = excluded.seats
        ''', (tournament_id, user_id, is_later, has_car, seats))
        self.conn.commit()

    def remove_participant(self, tournament_id, user_id):
        """Полностью удаляет юзера из турнира (минусование)"""
        self.cursor.execute(
            "DELETE FROM participants WHERE tournament_id = ? AND user_id = ?",
            (tournament_id, user_id)
        )
        self.conn.commit()

    def get_tournament_participants(self, tournament_id):
        """Возвращает всех участников турнира с их именами"""
        self.cursor.execute('''
            SELECT p.*, u.full_name, u.username 
            FROM participants p
            JOIN users u ON p.user_id = u.user_id
            WHERE p.tournament_id = ?
        ''', (tournament_id,))
        return self.cursor.fetchall()
    
    def get_stats_data(self):
        """Получает данные для графика: дата и количество участников (только завершенные)"""
        current_year = datetime.now().year
        self.cursor.execute('''
            SELECT t.event_date, COUNT(p.id) as count
            FROM tournaments t
            LEFT JOIN participants p ON t.id = p.tournament_id
            WHERE t.status = 'completed' 
              AND t.event_date LIKE ?
              AND (p.is_later = 0 OR p.is_later IS NULL)
            GROUP BY t.id
            ORDER BY t.event_date ASC
        ''', (f"{current_year}%",))
        return self.cursor.fetchall()

    def get_active_tournament_info(self):
        """Возвращает инфу о последнем активном турнире и счетчики"""
        self.cursor.execute('''
            SELECT t.id, t.event_date, t.event_time, t.format, t.location, t.chat_id, t.message_id,
            (SELECT COUNT(*) FROM participants WHERE tournament_id = t.id AND is_later = 0) as players,
            (SELECT COUNT(*) FROM participants WHERE tournament_id = t.id AND has_car = 1) as cars,
            (SELECT COUNT(*) FROM participants WHERE tournament_id = t.id AND is_later = 1) as laters
            FROM tournaments t
            WHERE t.status = 'active'
            ORDER BY t.id DESC LIMIT 1
        ''')
        return self.cursor.fetchone()

    def get_locations(self):
        self.cursor.execute("SELECT name, url FROM locations")
        return [dict(row) for row in self.cursor.fetchall()]

    def get_formats(self):
        self.cursor.execute("SELECT name FROM formats")
        return [f[0] for f in self.cursor.fetchall()]

    def get_all_groups(self):
        self.cursor.execute("SELECT chat_id, title, chat_type, is_main FROM groups ORDER BY is_main DESC, title ASC")
        return self.cursor.fetchall()

    def add_user(self, user_id, username, full_name):
        self.cursor.execute(
            """
            INSERT INTO users (user_id, username, full_name, joined_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                username = excluded.username,
                full_name = excluded.full_name
            """,
            (user_id, username, full_name, datetime.now())
        )
        self.conn.commit()

    def save_group(self, chat_id, title, chat_type=None):
        self.cursor.execute(
            """
            INSERT INTO groups (chat_id, title, chat_type)
            VALUES (?, ?, ?)
            ON CONFLICT(chat_id) DO UPDATE SET
                title = excluded.title,
                chat_type = COALESCE(excluded.chat_type, groups.chat_type)
            """,
            (chat_id, title, chat_type)
        )
        self.conn.commit()

    def set_main_channel(self, chat_id):
        self.cursor.execute("UPDATE groups SET is_main = 0")
        self.cursor.execute("UPDATE groups SET is_main = 1 WHERE chat_id = ?", (chat_id,))
        self.conn.commit()

    def get_main_channel(self):
        self.cursor.execute("SELECT chat_id, title, chat_type, is_main FROM groups WHERE is_main = 1 LIMIT 1")
        main = self.cursor.fetchone()
        if main:
            return main

        self.cursor.execute("SELECT chat_id, title, chat_type, is_main FROM groups ORDER BY title ASC")
        groups = self.cursor.fetchall()
        return groups[0] if len(groups) == 1 else None

    def auto_close_tournaments(self):
        """Находит активные турниры, время которых вышло, и закрывает их."""
        # Получаем все активные турниры
        self.cursor.execute("SELECT id, event_date, event_time FROM tournaments WHERE status = 'active'")
        active_tournaments = self.cursor.fetchall()
        
        now = datetime.now()
        
        for t in active_tournaments:
            try:
                raw_datetime = f"{t['event_date']} {t['event_time'] or '00:00'}"
                event_datetime = None
                for date_format in ("%Y-%m-%d %H:%M", "%d.%m.%Y %H:%M", "%d.%m %H:%M"):
                    try:
                        event_datetime = datetime.strptime(raw_datetime, date_format)
                        if date_format == "%d.%m %H:%M":
                            event_datetime = event_datetime.replace(year=now.year)
                        break
                    except ValueError:
                        continue

                if event_datetime is None:
                    raise ValueError(f"unknown date format: {raw_datetime}")
                
                if now > event_datetime:
                    self.set_tournament_status(t['id'], 'completed')
            except Exception as e:
                print(f"Ошибка парсинга даты для турнира {t['id']}: {e}")

db = Database()
