# bot.py
import sqlite3
import logging
import re
from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass
from enum import Enum
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

class UserState(Enum):
    START = "start"
    ASK_NAME = "ask_name"
    ASK_DISCORD = "ask_discord"
    ASK_TELEGRAM = "ask_telegram"
    ASK_STEAM = "ask_steam"
    MAIN_MENU = "main_menu"
    CHOOSING_GAME = "choosing_game"
    ENTERING_RANK = "entering_rank"
    ENTERING_ROLE = "entering_role"
    VIEWING_DATA = "viewing_data"
    FINDING_TEAMMATE = "finding_teammate"
    VIEWING_CONTACTS = "viewing_contacts"
    EDITING_CONTACTS = "editing_contacts"
    PROFILE_MANAGEMENT = "profile_management"
    EDITING_PROFILE = "editing_profile"
    DELETING_GAME = "deleting_game"
    EDITING_NAME = "editing_name"
    EDITING_DISCORD = "editing_discord"
    EDITING_TELEGRAM = "editing_telegram"
    EDITING_STEAM = "editing_steam"
    DONATE = "donate"
    YOOKASSA = "yookassa"

@dataclass
class User:
    user_id: int
    name: str = ""
    discord: str = ""
    telegram: str = ""
    steam: str = ""
    state: str = UserState.START.value
    temp_game: Optional[str] = None
    temp_rank: Optional[str] = None
    temp_role: Optional[str] = None

@dataclass
class GameProfile:
    user_id: int
    game_name: str
    rank: str = "не указан"
    role: str = "не указана"
    is_current: bool = False

class Database:
    def __init__(self, db_path: str = "bot_database.db"):
        self.db_path = db_path
        self._init_database()
    
    def _init_database(self):
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS users (
                        user_id INTEGER PRIMARY KEY,
                        name TEXT DEFAULT '',
                        discord TEXT DEFAULT '',
                        telegram TEXT DEFAULT '',
                        steam TEXT DEFAULT '',
                        state TEXT DEFAULT 'start',
                        temp_game TEXT,
                        temp_rank TEXT,
                        temp_role TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                ''')
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS game_profiles (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER NOT NULL,
                        game_name TEXT NOT NULL,
                        rank TEXT DEFAULT 'не указан',
                        role TEXT DEFAULT 'не указана',
                        is_current BOOLEAN DEFAULT 0,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                        UNIQUE(user_id, game_name)
                    )
                ''')
                cursor.execute('CREATE INDEX IF NOT EXISTS idx_user_state ON users(user_id, state)')
                cursor.execute('CREATE INDEX IF NOT EXISTS idx_game_profiles ON game_profiles(user_id, is_current)')
                conn.commit()
                logger.info("База данных успешно инициализирована")
        except Exception as e:
            logger.error(f"Ошибка инициализации базы данных: {e}")
            raise
    
    def get_user(self, user_id: int) -> Optional[User]:
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM users WHERE user_id = ?', (user_id,))
                row = cursor.fetchone()
                if row:
                    return User(
                        user_id=row['user_id'],
                        name=row['name'] or "",
                        discord=row['discord'] or "",
                        telegram=row['telegram'] or "",
                        steam=row['steam'] or "",
                        state=row['state'],
                        temp_game=row['temp_game'],
                        temp_rank=row['temp_rank'],
                        temp_role=row['temp_role']
                    )
                return None
        except Exception as e:
            logger.error(f"Ошибка получения пользователя {user_id}: {e}")
            return None
    
    def create_user(self, user_id: int, name: str = "") -> Optional[User]:
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR IGNORE INTO users (user_id, name, state) 
                    VALUES (?, ?, ?)
                ''', (user_id, name, UserState.START.value))
                if cursor.rowcount == 0:
                    cursor.execute('UPDATE users SET state = ? WHERE user_id = ?', 
                                 (UserState.START.value, user_id))
                conn.commit()
            return self.get_user(user_id)
        except Exception as e:
            logger.error(f"Ошибка создания пользователя {user_id}: {e}")
            return None
    
    def update_user(self, user: User):
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE users SET
                        name = ?,
                        discord = ?,
                        telegram = ?,
                        steam = ?,
                        state = ?,
                        temp_game = ?,
                        temp_rank = ?,
                        temp_role = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE user_id = ?
                ''', (
                    user.name, user.discord, user.telegram, user.steam,
                    user.state, user.temp_game, user.temp_rank, user.temp_role,
                    user.user_id
                ))
                conn.commit()
                logger.info(f"Пользователь {user.user_id} обновлен: имя={user.name}, discord={user.discord}")
        except Exception as e:
            logger.error(f"Ошибка обновления пользователя {user.user_id}: {e}")
    
    def update_user_state(self, user_id: int, state: str):
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('UPDATE users SET state = ? WHERE user_id = ?', (state, user_id))
                conn.commit()
        except Exception as e:
            logger.error(f"Ошибка обновления состояния пользователя {user_id}: {e}")
    
    def update_user_field(self, user_id: int, **kwargs):
        if not kwargs:
            return
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                set_clause = ", ".join([f"{key} = ?" for key in kwargs.keys()])
                values = list(kwargs.values()) + [user_id]
                cursor.execute(f'UPDATE users SET {set_clause} WHERE user_id = ?', values)
                conn.commit()
                logger.info(f"Обновлено поле пользователя {user_id}: {kwargs}")
        except Exception as e:
            logger.error(f"Ошибка обновления полей пользователя {user_id}: {e}")
    
    def clear_temp_data(self, user_id: int):
        self.update_user_field(
            user_id, 
            temp_game=None, 
            temp_rank=None, 
            temp_role=None
        )
    
    def get_game_profile(self, user_id: int, game_name: str) -> Optional[GameProfile]:
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM game_profiles 
                    WHERE user_id = ? AND game_name = ?
                ''', (user_id, game_name))
                row = cursor.fetchone()
                if row:
                    return GameProfile(
                        user_id=row['user_id'],
                        game_name=row['game_name'],
                        rank=row['rank'],
                        role=row['role'],
                        is_current=bool(row['is_current'])
                    )
                return None
        except Exception as e:
            logger.error(f"Ошибка получения профиля игры {game_name} для пользователя {user_id}: {e}")
            return None
    
    def get_current_profile(self, user_id: int) -> Optional[GameProfile]:
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM game_profiles 
                    WHERE user_id = ? AND is_current = 1
                ''', (user_id,))
                row = cursor.fetchone()
                if row:
                    return GameProfile(
                        user_id=row['user_id'],
                        game_name=row['game_name'],
                        rank=row['rank'],
                        role=row['role'],
                        is_current=bool(row['is_current'])
                    )
                return None
        except Exception as e:
            logger.error(f"Ошибка получения текущего профиля пользователя {user_id}: {e}")
            return None
    
    def get_all_profiles(self, user_id: int) -> List[GameProfile]:
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM game_profiles 
                    WHERE user_id = ? 
                    ORDER BY is_current DESC, updated_at DESC
                ''', (user_id,))
                return [
                    GameProfile(
                        user_id=row['user_id'],
                        game_name=row['game_name'],
                        rank=row['rank'],
                        role=row['role'],
                        is_current=bool(row['is_current'])
                    )
                    for row in cursor.fetchall()
                ]
        except Exception as e:
            logger.error(f"Ошибка получения всех профилей пользователя {user_id}: {e}")
            return []
    
    def save_game_profile(self, profile: GameProfile):
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                if profile.is_current:
                    cursor.execute('''
                        UPDATE game_profiles 
                        SET is_current = 0 
                        WHERE user_id = ? AND is_current = 1
                    ''', (profile.user_id,))
                cursor.execute('''
                    SELECT 1 FROM game_profiles 
                    WHERE user_id = ? AND game_name = ?
                ''', (profile.user_id, profile.game_name))
                if cursor.fetchone():
                    cursor.execute('''
                        UPDATE game_profiles SET
                            rank = ?,
                            role = ?,
                            is_current = ?,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE user_id = ? AND game_name = ?
                    ''', (
                        profile.rank, profile.role, 
                        1 if profile.is_current else 0,
                        profile.user_id, profile.game_name
                    ))
                else:
                    cursor.execute('''
                        INSERT INTO game_profiles 
                        (user_id, game_name, rank, role, is_current)
                        VALUES (?, ?, ?, ?, ?)
                    ''', (
                        profile.user_id, profile.game_name,
                        profile.rank, profile.role,
                        1 if profile.is_current else 0
                    ))
                conn.commit()
                logger.info(f"Профиль игры {profile.game_name} сохранен для пользователя {profile.user_id}")
        except Exception as e:
            logger.error(f"Ошибка сохранения профиля игры {profile.game_name}: {e}")
    
    def delete_game_profile(self, user_id: int, game_name: str) -> bool:
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    DELETE FROM game_profiles 
                    WHERE user_id = ? AND game_name = ?
                ''', (user_id, game_name))
                conn.commit()
                deleted = cursor.rowcount > 0
                if deleted:
                    logger.info(f"Игра {game_name} удалена у пользователя {user_id}")
                return deleted
        except Exception as e:
            logger.error(f"Ошибка удаления игры {game_name}: {e}")
            return False
    
    def set_current_game(self, user_id: int, game_name: str):
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE game_profiles 
                    SET is_current = 0 
                    WHERE user_id = ?
                ''', (user_id,))
                cursor.execute('''
                    UPDATE game_profiles 
                    SET is_current = 1, updated_at = CURRENT_TIMESTAMP
                    WHERE user_id = ? AND game_name = ?
                ''', (user_id, game_name))
                if cursor.rowcount == 0:
                    cursor.execute('''
                        INSERT INTO game_profiles 
                        (user_id, game_name, is_current)
                        VALUES (?, ?, 1)
                    ''', (user_id, game_name))
                conn.commit()
                logger.info(f"Текущая игра пользователя {user_id} установлена: {game_name}")
        except Exception as e:
            logger.error(f"Ошибка установки текущей игры {game_name}: {e}")
    
    def is_registration_complete(self, user_id: int) -> bool:
        user = self.get_user(user_id)
        if not user:
            return False
        # Steam теперь не обязателен
        return bool(user.name.strip() and user.discord.strip() and user.telegram.strip())

class Cache:
    def __init__(self):
        self.user_cache: Dict[int, User] = {}
        self.profiles_cache: Dict[int, List[GameProfile]] = {}
    
    def get_user(self, user_id: int) -> Optional[User]:
        return self.user_cache.get(user_id)
    
    def set_user(self, user: User):
        self.user_cache[user.user_id] = user
    
    def clear_user(self, user_id: int):
        self.user_cache.pop(user_id, None)
        self.profiles_cache.pop(user_id, None)
    
    def get_profiles(self, user_id: int) -> Optional[List[GameProfile]]:
        return self.profiles_cache.get(user_id)
    
    def set_profiles(self, user_id: int, profiles: List[GameProfile]):
        self.profiles_cache[user_id] = profiles
    
    def clear_all(self):
        self.user_cache.clear()
        self.profiles_cache.clear()

class MenuGenerator:
    POPULAR_GAMES = [
        "CS2", "Dota 2", "Standoff 2", "Valorant",
        "Mobile Legends", "PUBG Mobile", "Apex Legends", "Fortnite"
    ]
    
    GAME_RANKS = {
        "CS2": [
            "Silver I", "Silver II", "Silver III", "Silver IV", "Silver Elite", "Silver Elite Master", 
            "Gold Nova I", "Gold Nova II", "Gold Nova III", "Gold Nova Master",
            "Master Guardian I", "Master Guardian II", "Master Guardian Elite", "Distinguished Master Guardian",
            "Legendary Eagle", "Legendary Eagle Master", "Supreme Master First Class", "The Global Elite"
        ],
        "Dota 2": [
            "Рекрут", "Страж", "Рыцарь", "Герой", "Легенда", "Властелин", "Божество", "Титан"
        ],
        "Valorant": [
            "Iron 1", "Iron 2", "Iron 3", "Bronze 1", "Bronze 2", "Bronze 3",
            "Silver 1", "Silver 2", "Silver 3", "Gold 1", "Gold 2", "Gold 3",
            "Platinum 1", "Platinum 2", "Platinum 3", "Diamond 1", "Diamond 2", "Diamond 3", 
            "Ascendant 1", "Ascendant 2", "Ascendant 3", "Immortal 1", "Immortal 2", "Immortal 3", "Radiant"
        ],
        "Standoff 2": [
            "Bronze", "Silver", "Gold", "Phoenix", "Ranger", "Champion", "Master/Elite", "The Legend"
        ],
        "Mobile Legends": [
            "Воин 3", "Воин 2", "Воин 1", "Элита 3", "Элита 2", "Элита 1", "Мастер 4",
            "Мастер 3", "Мастер 2", "Мастер 1", "Грандмастер 5", "Грандмастер 4", "Грандмастер 3", "Грандмастер 2", "Грандмастер 1", 
            "Эпик 5", "Эпик 4", "Эпик 3", "Эпик 2", "Эпик 1", "Легенда 5", "Легенда 4", "Легенда 3", "Легенда 2", "Легенда 1", 
            "Мифик (0-24 звезды)", "Миф Честь (25-49 звезд)", 
            "Миф слава (50-99 звезд)", "Миф бессмертный (100+ звезд)"
        ],
        "PUBG Mobile": [
            "Бронза", "Серебро", "Золото", "Платина", "Алмаз", "Корона", "Ас", "Ас-мастер", "Ас-Доминатор", "Завоеватель"
        ],
        "Apex Legends": [
            "Бронза", "Серебро", "Золото", "Платина", "Алмаз", "Мастер", "Хищник"
        ],
        "Fortnite": [
            "Бронза 1", "Бронза 2", "Бронза 3", "Серебро 1", "Серебро 2", "Серебро 3",
            "Золото 1", "Золото 2", "Золото 3", "Платина 1", "Платина 2", "Платина 3",
            "Алмаз 1", "Алмаз 2", "Алмаз 3", "Элита", "Чемпион", "Нереальный"
        ]
    }
    
    @staticmethod
    def get_game_specific_roles(game_name: str) -> List[str]:
        """Возвращает список ролей для конкретной игры"""
        game_roles = {
            "CS2": ["IGL (Капитан)", "AWPer (Снайпер)", "Rifler", "Entry Fragger", "Support", "Lurker"],
            "Dota 2": ["Carry (Керри)", "Mid", "Offlane (тройка)", "Support 4", "Support 5"],
            "Valorant": ["Duelist", "Initiator", "Controller", "Sentinel"],
            "Standoff 2": ["IGL (Капитан)", "AWPer (Снайпер)", "Rifler", "Entry Fragger", "Support", "Lurker"],
            "Mobile Legends": ["Roaming (Роум)", "Jungling (Лесник)", "Mid lane (Мидер)", "Gold lane (Голдер)", "Exp lane (Эксповик)"],
            "PUBG Mobile": ["Leader", "Assaulter", "Sniper", "Support", "Scout"],
            "Apex Legends": ["Entry Fragger", "Support", "Anchor", "IGL"],
            "Fortnite": ["Builder", "Fragger", "Support", "Scout"]
        }
        return game_roles.get(game_name, ["Капитан", "Снайпер", "Поддержка", "Штурмовик"])
    
    @staticmethod
    def get_game_ranks_keyboard(game_name: str) -> List[List[str]]:
        """Возвращает клавиатуру с рангами для игры"""
        if game_name in MenuGenerator.GAME_RANKS:
            ranks = MenuGenerator.GAME_RANKS[game_name]
            keyboard = []
            # Разбиваем на строки по 2 ранга для лучшего отображения
            for i in range(0, len(ranks), 2):
                row = ranks[i:i+2]
                keyboard.append(row)
            keyboard.append(["↩️ Назад"])
            return keyboard
        else:
            return [["↩️ Назад"]]
    
    @staticmethod
    def generate_keyboard(buttons: List[List[str]]) -> List[List[str]]:
        return buttons
    
    @staticmethod
    def get_welcome_message():
        return {
            "text": "👋 Привет! Я бот для поиска тиммейтов.\n\nДавай познакомимся! Напиши свой ник?",
            "keyboard": [],
            "remove_keyboard": True
        }
    
    @staticmethod
    def get_ask_discord_message():
        return {
            "text": "✅ Отлично! Теперь напиши свой ник в Discord:\n\nПримеры:\n• e1ght\n• User#1234",
            "keyboard": []
        }
    
    @staticmethod
    def get_ask_telegram_message():
        return {
            "text": "✅ Принято! Теперь напиши свой юзернейм в Telegram:\n\nПример: @username\n\n(Обязательно начни с @)",
            "keyboard": []
        }
    
    @staticmethod
    def get_ask_steam_message():
        return {
            "text": "✅ Отлично! Теперь, если хочешь, можешь добавить ссылку на свой Steam профиль (не обязательно):\n\nПример: https://steamcommunity.com/id/username\n\nИли просто нажми кнопку '⏭ Пропустить'",
            "keyboard": MenuGenerator.generate_keyboard([["⏭ Пропустить"]])
        }
    
    @staticmethod
    def get_registration_complete_message(user: User):
        text = f"✅ Регистрация завершена!\n\n📋 Твои данные:\n• 👤 Имя: {user.name or 'не указано'}\n• 💬 Discord: {user.discord or 'не указан'}\n• ✈️ Telegram: {user.telegram or 'не указан'}"
        if user.steam:
            text += f"\n• 🎮 Steam: {user.steam}"
        text += "\n\nТеперь ты можешь использовать все функции бота!"
        return {
            "text": text,
            "keyboard": MenuGenerator.generate_keyboard([["🎮 Главное меню"]])
        }
    
    @staticmethod
    def get_main_menu():
        return {
            "text": "Главное меню\n\nВыберите действие:",
            "keyboard": MenuGenerator.generate_keyboard([
                ["📋 Мои данные", "📞 Мои контакты"],
                ["🎮 Выбрать игру", "👥 Найти тиммейта"],
                ["⚙️ Управление профилями"],
                ["💸 Поддержать проект"]
            ])
        }
    
    @staticmethod
    def get_my_data_message(user: User, current_profile: Optional[GameProfile] = None):
        text = "👤 *Твои данные:*\n\n"
        text += f"• 👤 Имя: {user.name or 'не указано'}\n"
        text += f"• 💬 Discord: {user.discord or 'не указан'}\n"
        text += f"• ✈️ Telegram: {user.telegram or 'не указан'}\n"
        if user.steam:
            text += f"• 🎮 Steam: {user.steam}\n"
        
        if current_profile:
            text += f"\n🎮 *Текущая игра:* {current_profile.game_name}\n"
            text += f"🏆 Ранг: {current_profile.rank}\n"
            text += f"🎯 Роль: {current_profile.role}\n"
        else:
            text += "\n⚠️ *Текущая игра не установлена*\nИспользуй '🎮 Выбрать игру' чтобы установить игру"
        
        return {
            "text": text,
            "keyboard": MenuGenerator.generate_keyboard([
                ["🎮 Выбрать игру", "👥 Найти тиммейта"],
                ["📞 Мои контакты", "⚙️ Управление профилями"],
                ["↩️ Главное меню"] 
            ])
        }
    
    @staticmethod
    def get_choose_game_message():
        games = MenuGenerator.POPULAR_GAMES
        buttons = []
        for i in range(0, len(games), 2):
            row = games[i:i+2]
            buttons.append(row)
        buttons.append(["↩️ Главное меню"])
        return {
            "text": "🎮 *Выбор игры*\n\nВыберите игру из списка:\n\n⚠️ Для корректного поиска тиммейтов используйте только игры из списка",
            "keyboard": MenuGenerator.generate_keyboard(buttons)
        }
    
    @staticmethod
    def get_enter_rank_message(game_name: str):
        if game_name in MenuGenerator.GAME_RANKS:
            return {
                "text": f"✅ Вы выбрали: *{game_name}*\n\nТеперь выберите ваш ранг из списка ниже:",
                "keyboard": MenuGenerator.get_game_ranks_keyboard(game_name)
            }
        else:
            return {
                "text": f"❌ Ошибка: игра '{game_name}' не найдена\n\nПожалуйста, выберите игру из списка:",
                "keyboard": MenuGenerator.generate_keyboard([["↩️ Назад"]])
            }
    
    @staticmethod
    def get_enter_role_message(game_name: str, rank: str):
        roles = MenuGenerator.get_game_specific_roles(game_name)
        
        keyboard = []
        # Создаем кнопки для ролей
        for i in range(0, len(roles), 2):
            row = roles[i:i+2]
            keyboard.append(row)
        keyboard.append(["↩️ Назад"])
        
        return {
            "text": f"✅ Ранг сохранен: *{rank}*\n\n🎮 Игра: {game_name}\n🏆 Ранг: {rank}\n\nТеперь выберите вашу роль из списка ниже:",
            "keyboard": MenuGenerator.generate_keyboard(keyboard)
        }
    
    @staticmethod
    def get_game_changed_message(profile: GameProfile):
        return {
            "text": f"✅ *Игра успешно изменена!*\n\n🎮 Текущая игра: {profile.game_name}\n🏆 Ранг: {profile.rank}\n🎯 Роль: {profile.role}\n\nТеперь вы можете искать тиммейтов для этой игры!",
            "keyboard": MenuGenerator.generate_keyboard([
                ["👥 Найти тиммейта", "📋 Мои данные"],
                ["🎮 Сменить игру", "↩️ Главное меню"]
            ])
        }
    
    @staticmethod
    def get_find_teammate_message(profile: GameProfile, teammates: List[Dict] = None):
        if not teammates:
            return {
                "text": f"🔍 *Поиск тиммейтов для {profile.game_name}*\n\nВаши данные:\n🏆 Ранг: {profile.rank}\n🎯 Роль: {profile.role}\n\nИщем подходящих игроков...",
                "keyboard": MenuGenerator.generate_keyboard([
                    ["🔎 Обновить поиск"],
                    ["🎮 Сменить игру", "📋 Мои данные"],
                    ["↩️ Главное меню"]
                ])
            }
        
        text = f"🔍 *Найдены тиммейты для {profile.game_name}*\n\n"
        text += f"🏆 Ваш ранг: {profile.rank}\n"
        text += f"🎯 Ваша роль: {profile.role}\n\n"
        text += "📋 *Подходящие игроки:*\n\n"
        
        for i, teammate in enumerate(teammates[:5], 1):
            text += f"{i}. 👤 {teammate['name']}\n"
            text += f"   🏆 Ранг: {teammate['rank']}\n"
            text += f"   🎯 Роль: {teammate['role']}\n"
            text += f"   💬 Discord: {teammate['discord']}\n"
            text += f"   ✈️ Telegram: {teammate['telegram']}\n"
            if teammate.get('steam'):
                text += f"   🎮 Steam: {teammate['steam']}\n\n"
            else:
                text += "\n"
        
        if len(teammates) > 5:
            text += f"📊 И еще {len(teammates) - 5} игроков...\n"
        
        return {
            "text": text,
            "keyboard": MenuGenerator.generate_keyboard([
                ["🔎 Обновить поиск"],
                ["🎮 Сменить игру", "📋 Мои данные"],
                ["↩️ Главное меню"]
            ])
        }
    
    @staticmethod
    def get_no_game_for_teammate_message():
        return {
            "text": "❌ У вас не установлена текущая игра.\n\nСначала выберите игру через '🎮 Выбрать игру'",
            "keyboard": MenuGenerator.generate_keyboard([
                ["🎮 Выбрать игру"],
                ["↩️ Главное меню"]
            ])
        }
    
    @staticmethod
    def get_contacts_message(user: User):
        text = f"📞 *Мои контакты*\n\n• 👤 Имя: {user.name or 'не указано'}\n• 💬 Discord: {user.discord or 'не указан'}\n• ✈️ Telegram: {user.telegram or 'не указан'}"
        if user.steam:
            text += f"\n• 🎮 Steam: {user.steam}"
        return {
            "text": text,
            "keyboard": MenuGenerator.generate_keyboard([
                ["✏️ Изменить контакты"],
                ["↩️ Главное меню"]
            ])
        }
    
    @staticmethod
    def get_edit_contacts_menu():
        return {
            "text": "✏️ *Изменение контактов*\n\nЧто вы хотите изменить?",
            "keyboard": MenuGenerator.generate_keyboard([
                ["📝 Изменить имя"],
                ["💬 Изменить Discord"],
                ["✈️ Изменить Telegram"],
                ["🎮 Изменить Steam"],
                ["↩️ Назад"]
            ])
        }
    
    @staticmethod
    def get_edit_name_message():
        return {
            "text": "📝 *Изменение имени*\n\nВведите ваше новое имя:\n\n✅ Имя должно быть от 2 до 20 символов\n✅ Может содержать буквы, цифры, пробелы, тире и подчеркивания\n\nПример: Андрей",
            "keyboard": MenuGenerator.generate_keyboard([["↩️ Назад"]])
        }
    
    @staticmethod
    def get_edit_discord_message():
        return {
            "text": "💬 *Изменение Discord*\n\nВведите ваш новый Discord ник:\n\n✅ Примеры правильных форматов:\n• e1ght (новый формат)\n• User#1234 (старый формат)\n\n✅ Допустимые символы: буквы, цифры, точки, подчеркивания",
            "keyboard": MenuGenerator.generate_keyboard([["↩️ Назад"]])
        }
    
    @staticmethod
    def get_edit_telegram_message():
        return {
            "text": "✈️ *Изменение Telegram*\n\nВведите ваш новый Telegram юзернейм:\n\n✅ Должно начинаться с @ и содержать от 5 до 32 символов\n✅ Допустимые символы: буквы, цифры, подчеркивания\n\nПример: @username",
            "keyboard": MenuGenerator.generate_keyboard([["↩️ Назад"]])
        }
    
    @staticmethod
    def get_edit_steam_message():
        return {
            "text": "🎮 *Изменение Steam профиля*\n\nВведите новую ссылку на ваш Steam профиль:\n\nПример: https://steamcommunity.com/id/username\n\nИли введите 'удалить' чтобы удалить текущий Steam профиль",
            "keyboard": MenuGenerator.generate_keyboard([["↩️ Назад"]])
        }
    
    @staticmethod
    def get_profile_management_message():
        return {
            "text": "⚙️ *Управление профилями*\n\nВыберите действие:",
            "keyboard": MenuGenerator.generate_keyboard([
                ["📝 Изменить текущий профиль"],
                ["🗑️ Удалить игру", "📋 Все мои профили"],
                ["↩️ Главное меню"]
            ])
        }
    
    @staticmethod
    def get_all_profiles_message(profiles: List[GameProfile]):
        if not profiles:
            return {
                "text": "📭 У вас нет сохраненных игровых профилей.\n\nДобавьте игру через меню '🎮 Выбрать игру'",
                "keyboard": MenuGenerator.generate_keyboard([
                    ["↩️ Назад"]
                ])
            }
        
        text = "📋 *Все ваши профили:*\n\n"
        for i, profile in enumerate(profiles, 1):
            current = " ✅" if profile.is_current else ""
            text += f"{i}. 🎮 *{profile.game_name}*{current}\n"
            text += f"   🏆 Ранг: {profile.rank}\n"
            text += f"   🎯 Роль: {profile.role}\n\n"
        
        return {
            "text": text,
            "keyboard": MenuGenerator.generate_keyboard([
                ["📝 Изменить текущий профиль"],
                ["🗑️ Удалить игру"],
                ["↩️ Назад"]
            ])
        }
    
    @staticmethod
    def get_edit_profile_message(profile: GameProfile):
        if profile.game_name in MenuGenerator.GAME_RANKS:
            keyboard = MenuGenerator.get_game_ranks_keyboard(profile.game_name)
        else:
            keyboard = [["↩️ Назад"]]
        
        return {
            "text": f"✏️ *Редактирование профиля для {profile.game_name}*\n\nТекущие данные:\n🏆 Ранг: {profile.rank}\n🎯 Роль: {profile.role}\n\nВыберите новый ранг из списка:",
            "keyboard": keyboard
        }
    
    @staticmethod
    def get_edit_role_message(profile: GameProfile):
        roles = MenuGenerator.get_game_specific_roles(profile.game_name)
        keyboard = []
        for i in range(0, len(roles), 2):
            row = roles[i:i+2]
            keyboard.append(row)
        keyboard.append(["↩️ Назад"])
        
        return {
            "text": f"✅ Ранг обновлен!\n\n🎮 Игра: {profile.game_name}\n🏆 Новый ранг: {profile.rank}\n\nТеперь выберите вашу роль из списка ниже:",
            "keyboard": MenuGenerator.generate_keyboard(keyboard)
        }
    
    @staticmethod
    def get_delete_game_message(profiles: List[GameProfile]):
        if not profiles:
            return {
                "text": "📭 У вас нет сохраненных игр для удаления.",
                "keyboard": MenuGenerator.generate_keyboard([["↩️ Назад"]])
            }
        
        text = "🗑️ *Удаление игры*\n\nВыберите игру для удаления:\n\n"
        for i, profile in enumerate(profiles, 1):
            current = " (текущая)" if profile.is_current else ""
            text += f"{i}. {profile.game_name}{current}\n"
        
        text += "\nОтправьте номер игры или название для удаления:"
        
        return {
            "text": text,
            "keyboard": MenuGenerator.generate_keyboard([["↩️ Назад"]])
        }
    
    # Ссылка на форму оплаты ЮКассы — замените на свою!
    YOOKASSA_URL = "https://yoomoney.ru/to/XXXXXXXXXX"

    @staticmethod
    def get_donate_message():
        return {
            "text": (
                "💸 Поддержать проект\n\n"
                "Этот бот создан с душой и работает бесплатно для всех игроков!\n\n"
                "Если тебе нравится проект — поддержи его развитие:\n\n"
                "━━━━━━━━━━━━━━━━━━━━\n"
                "💳 Тинькофф: 2200 7007 XXXX XXXX\n"
                "💳 СБП (по номеру телефона): +7 (999) XXX-XX-XX\n"
                "💎 USDT TRC-20:\nTXXXXXXXXXXXxxxxxxxxxxxxxxxxxxxxxxxxx\n"
                "━━━━━━━━━━━━━━━━━━━━\n\n"
                "Или оплати онлайн через ЮКассу — кнопка ниже!\n\n"
                "На любую сумму — это очень мотивирует! 🙏\n"
                "Спасибо, что играешь с нами ❤️"
            ),
            "keyboard": MenuGenerator.generate_keyboard([
                ["💛 Задонатить через ЮКассу"],
                ["↩️ Главное меню"]
            ])
        }

    @staticmethod
    def get_yookassa_message():
        return {
            "text": (
                "💛 Оплата через ЮКассу\n\n"
                "Перейди по ссылке — откроется форма оплаты.\n"
                "Сумму можно указать самостоятельно!\n\n"
                f"👉 {MenuGenerator.YOOKASSA_URL}\n\n"
                "После оплаты просто вернись в бот 🙌"
            ),
            "keyboard": MenuGenerator.generate_keyboard([
                ["↩️ Назад к донату"],
                ["↩️ Главное меню"]
            ])
        }

    @staticmethod
    def get_error_message():
        return {
            "text": "❌ Произошла ошибка. Пожалуйста, попробуйте еще раз.",
            "keyboard": MenuGenerator.generate_keyboard([["↩️ Главное меню"]])
        }

class BotHandler:
    def __init__(self):
        logger.info("Инициализация BotHandler...")
        try:
            self.db = Database()
            self.cache = Cache()
            self.menu = MenuGenerator()
            logger.info("BotHandler успешно инициализирован")
        except Exception as e:
            logger.error(f"Ошибка инициализации BotHandler: {e}")
            raise
    
    @staticmethod
    def validate_name(name: str) -> bool:
        """Проверяет формат имени"""
        name = name.strip()
        if not name or len(name) < 2 or len(name) > 20:
            return False
        # Имя может содержать буквы, цифры, пробелы, тире, подчеркивания
        pattern = r'^[a-zA-ZА-Яа-я0-9\s\-_]{2,20}$'
        return re.match(pattern, name) is not None
    
    @staticmethod
    def validate_discord(discord: str) -> bool:
        """Проверяет формат Discord username"""
        discord = discord.strip()
        if not discord or len(discord) > 32:
            return False
        
        # Новый формат (без #): username
        if re.match(r'^[a-zA-Z0-9_.]{2,32}$', discord):
            return True
        
        # Старый формат: username#1234
        if re.match(r'^[a-zA-Z0-9_.]{2,32}#[0-9]{4}$', discord):
            return True
        
        return False
    
    @staticmethod
    def validate_telegram(telegram: str) -> bool:
        """Проверяет формат Telegram username"""
        telegram = telegram.strip()
        if not telegram:
            return False
        
        # Telegram username начинается с @ и содержит буквы/цифры/подчеркивания
        pattern = r'^@[a-zA-Z0-9_]{5,32}$'
        return re.match(pattern, telegram) is not None
    
    @staticmethod
    def validate_steam(steam: str) -> bool:
        """Проверяет формат Steam ссылки"""
        steam = steam.strip()
        if not steam or steam.lower() == 'удалить':
            return True
        
        # Проверяем, является ли это ссылкой на Steam
        pattern = r'^(https?:\/\/)?(www\.)?steamcommunity\.com\/(id\/[a-zA-Z0-9_-]+|profiles\/[0-9]+)'
        return re.match(pattern, steam, re.IGNORECASE) is not None
    
    def process_message(self, user_id: int, message_text: str) -> Dict[str, Any]:
        try:
            logger.info(f"Обработка сообщения от {user_id}: '{message_text}'")
            
            # Проверяем наличие основных атрибутов
            if not hasattr(self, 'cache') or not hasattr(self, 'menu') or not hasattr(self, 'db'):
                logger.error("BotHandler не инициализирован правильно")
                return {"text": "❌ Внутренняя ошибка бота", "keyboard": []}
            
            # Обработка команды /start вне зависимости от состояния
            if message_text == "/start":
                return self._handle_start(user_id, message_text)
            
            # Проверяем навигационные команды
            if message_text in ["↩️ Главное меню", "Главное меню", "🎮 Главное меню"]:
                logger.info(f"Пользователь {user_id} запросил главное меню")
                return self._handle_back_to_main(user_id)
            
            if message_text == "↩️ Назад" or message_text == "Назад":
                logger.info(f"Пользователь {user_id} нажал 'Назад'")
                user = self.cache.get_user(user_id) or self.db.get_user(user_id)
                if user:
                    logger.info(f"Текущее состояние пользователя {user_id}: {user.state}")
                    return self._handle_back(user_id, user)
                else:
                    return self._handle_back_to_main(user_id)
        
            # Получаем пользователя
            user = self.cache.get_user(user_id) or self.db.get_user(user_id)
            
            # Если пользователя нет, начинаем регистрацию
            if not user:
                logger.info(f"Пользователь {user_id} не найден, начинаем регистрацию")
                return self._handle_start(user_id, "")
            
            logger.info(f"Текущее состояние пользователя {user_id}: {user.state}")
            
            # Проверяем, зарегистрирован ли пользователь
            if not self.db.is_registration_complete(user_id):
                logger.info(f"Пользователь {user_id} не завершил регистрацию, текущее состояние: {user.state}")
                # Если пользователь в процессе регистрации, продолжаем
                if user.state not in [UserState.ASK_NAME.value, UserState.ASK_DISCORD.value, 
                                      UserState.ASK_TELEGRAM.value, UserState.ASK_STEAM.value]:
                    logger.info(f"Пользователь {user_id} не в процессе регистрации, начинаем заново")
                    return self._handle_start(user_id, "")
            
            # Получаем обработчик для текущего состояния
            handler_method = self._get_state_handler(user.state)
            if not handler_method:
                logger.error(f"Нет обработчика для состояния: {user.state}")
                # Пытаемся вернуть пользователя в главное меню
                self.db.update_user_state(user_id, UserState.MAIN_MENU.value)
                return self.menu.get_main_menu()
            
            response = handler_method(user_id, user, message_text)
            return response
            
        except Exception as e:
            logger.error(f"Ошибка в process_message для пользователя {user_id}: {e}", exc_info=True)
            return self.menu.get_error_message()
    
    def _get_state_handler(self, state: str):
        handlers = {
            UserState.START.value: self._handle_start_state,
            UserState.ASK_NAME.value: self._handle_ask_name,
            UserState.ASK_DISCORD.value: self._handle_ask_discord,
            UserState.ASK_TELEGRAM.value: self._handle_ask_telegram,
            UserState.ASK_STEAM.value: self._handle_ask_steam,
            UserState.MAIN_MENU.value: self._handle_main_menu,
            UserState.CHOOSING_GAME.value: self._handle_choosing_game,
            UserState.ENTERING_RANK.value: self._handle_entering_rank,
            UserState.ENTERING_ROLE.value: self._handle_entering_role,
            UserState.VIEWING_DATA.value: self._handle_viewing_data,
            UserState.FINDING_TEAMMATE.value: self._handle_finding_teammate,
            UserState.VIEWING_CONTACTS.value: self._handle_viewing_contacts,
            UserState.EDITING_CONTACTS.value: self._handle_editing_contacts,
            UserState.PROFILE_MANAGEMENT.value: self._handle_profile_management,
            UserState.EDITING_PROFILE.value: self._handle_editing_profile,
            UserState.DELETING_GAME.value: self._handle_deleting_game,
            UserState.EDITING_NAME.value: self._handle_editing_name,
            UserState.EDITING_DISCORD.value: self._handle_editing_discord,
            UserState.EDITING_TELEGRAM.value: self._handle_editing_telegram,
            UserState.EDITING_STEAM.value: self._handle_editing_steam,
            UserState.DONATE.value: self._handle_donate,
            UserState.YOOKASSA.value: self._handle_yookassa,
        }
        return handlers.get(state)
    
    def _handle_start(self, user_id: int, message_text: str) -> Dict:
        try:
            # Создаем или получаем пользователя
            user = self.db.create_user(user_id)
            if not user:
                logger.error(f"Не удалось создать/получить пользователя {user_id}")
                return self.menu.get_error_message()
            
            # Начинаем регистрацию заново
            user.state = UserState.ASK_NAME.value
            self.db.update_user(user)
            self.cache.set_user(user)  # Сохраняем в кэш
            logger.info(f"Пользователь {user_id} переведен в состояние ASK_NAME")
            return self.menu.get_welcome_message()
        except Exception as e:
            logger.error(f"Ошибка в _handle_start для пользователя {user_id}: {e}", exc_info=True)
            return self.menu.get_error_message()
    
    def _handle_start_state(self, user_id: int, user: User, message_text: str) -> Dict:
        user.state = UserState.ASK_NAME.value
        self.db.update_user(user)
        self.cache.set_user(user)  # Сохраняем в кэш
        return self.menu.get_welcome_message()
    
    def _handle_ask_name(self, user_id: int, user: User, message_text: str) -> Dict:
        name = message_text.strip()
        
        if not self.validate_name(name):
            return {
                "text": "❌ Неверный формат имени!\n\n✅ Имя должно быть от 2 до 20 символов.\nМожет содержать буквы, цифры, пробелы, тире и подчеркивания.\n\nПример: Андрей\n\nВведите ваше имя:",
                "keyboard": []
            }
        
        user.name = name
        user.state = UserState.ASK_DISCORD.value
        self.db.update_user(user)
        self.cache.set_user(user)  # Сохраняем в кэш
        logger.info(f"Пользователь {user_id} ввел имя '{name}', переведен в состояние ASK_DISCORD")
        return self.menu.get_ask_discord_message()
    
    def _handle_ask_discord(self, user_id: int, user: User, message_text: str) -> Dict:
        discord = message_text.strip()
        
        if not self.validate_discord(discord):
            return {
                "text": "❌ Неверный формат Discord!\n\n✅ Примеры правильных форматов:\n• e1ght (новый формат)\n• User#1234 (старый формат)\n\n✅ Допустимые символы: буквы, цифры, точки, подчеркивания.\n\nВведите ваш Discord:",
                "keyboard": []
            }
        
        user.discord = discord
        user.state = UserState.ASK_TELEGRAM.value
        self.db.update_user(user)
        self.cache.set_user(user)  # Сохраняем в кэш
        logger.info(f"Пользователь {user_id} ввел Discord '{discord}', переведен в состояние ASK_TELEGRAM")
        return self.menu.get_ask_telegram_message()
    
    def _handle_ask_telegram(self, user_id: int, user: User, message_text: str) -> Dict:
        telegram = message_text.strip()
        
        if not self.validate_telegram(telegram):
            return {
                "text": "❌ Неверный формат Telegram!\n\n✅ Должно начинаться с @ и содержать от 5 до 32 символов (буквы, цифры, подчеркивания).\n\nПример: @username\n\nВведите ваш Telegram:",
                "keyboard": []
            }
        
        user.telegram = telegram if telegram.startswith('@') else '@' + telegram
        user.state = UserState.ASK_STEAM.value
        self.db.update_user(user)
        self.cache.set_user(user)  # Сохраняем в кэш
        logger.info(f"Пользователь {user_id} ввел Telegram '{user.telegram}', переведен в состояние ASK_STEAM")
        return self.menu.get_ask_steam_message()
    
    def _handle_ask_steam(self, user_id: int, user: User, message_text: str) -> Dict:
        if message_text == "⏭ Пропустить":
            user.steam = ""
            user.state = UserState.MAIN_MENU.value
            self.db.update_user(user)
            self.cache.set_user(user)  # Сохраняем в кэш
            logger.info(f"Пользователь {user_id} пропустил Steam, переведен в MAIN_MENU")
            return self.menu.get_registration_complete_message(user)
        
        steam = message_text.strip()
        
        if steam:
            if not self.validate_steam(steam):
                return {
                    "text": "❌ Неверный формат Steam ссылки!\n\n✅ Ссылка должна быть на Steam профиль.\n✅ Примеры:\n• https://steamcommunity.com/id/username\n• https://steamcommunity.com/profiles/123456789\n\nВведите ссылку на ваш Steam профиль или нажмите '⏭ Пропустить':",
                    "keyboard": self.menu.get_ask_steam_message()["keyboard"]
                }
            user.steam = steam
        
        user.state = UserState.MAIN_MENU.value
        self.db.update_user(user)
        self.cache.set_user(user)  # Сохраняем в кэш
        logger.info(f"Пользователь {user_id} завершил регистрацию, переведен в MAIN_MENU")
        return self.menu.get_registration_complete_message(user)
    
    def _handle_back_to_main(self, user_id: int) -> Dict:
        self.db.update_user_state(user_id, UserState.MAIN_MENU.value)
        self.db.clear_temp_data(user_id)
        self.cache.clear_user(user_id)
        return self.menu.get_main_menu()
    
    def _handle_back(self, user_id: int, user: User) -> Dict:
        back_handlers = {
            UserState.ENTERING_RANK.value: lambda: self._go_back_to_choose_game(user_id),
            UserState.ENTERING_ROLE.value: lambda: self._go_back_to_enter_rank(user_id, user),
            UserState.VIEWING_DATA.value: lambda: self._go_back_to_main_menu(user_id),
            UserState.FINDING_TEAMMATE.value: lambda: self._go_back_to_main_menu(user_id),
            UserState.VIEWING_CONTACTS.value: lambda: self._go_back_to_contacts(user_id),
            UserState.EDITING_CONTACTS.value: lambda: self._go_back_to_edit_contacts(user_id),
            UserState.EDITING_NAME.value: lambda: self._go_back_to_edit_contacts(user_id),
            UserState.EDITING_DISCORD.value: lambda: self._go_back_to_edit_contacts(user_id),
            UserState.EDITING_TELEGRAM.value: lambda: self._go_back_to_edit_contacts(user_id),
            UserState.EDITING_STEAM.value: lambda: self._go_back_to_edit_contacts(user_id),
            UserState.PROFILE_MANAGEMENT.value: lambda: self._go_back_to_main_menu(user_id),
            UserState.EDITING_PROFILE.value: lambda: self._go_back_to_profile_management(user_id),
            UserState.DELETING_GAME.value: lambda: self._go_back_to_profile_management(user_id),
        }
        
        handler = back_handlers.get(user.state, lambda: self._go_back_to_main_menu(user_id))
        return handler()
    
    def _go_back_to_choose_game(self, user_id: int) -> Dict:
        self.db.update_user_state(user_id, UserState.CHOOSING_GAME.value)
        self.db.update_user_field(user_id, temp_rank=None)
        self.cache.clear_user(user_id)
        return self.menu.get_choose_game_message()
    
    def _go_back_to_enter_rank(self, user_id: int, user: User) -> Dict:
        self.db.update_user_state(user_id, UserState.ENTERING_RANK.value)
        self.db.update_user_field(user_id, temp_role=None)
        self.cache.clear_user(user_id)
        game_name = user.temp_game or "неизвестная игра"
        return self.menu.get_enter_rank_message(game_name)
    
    def _go_back_to_contacts(self, user_id: int) -> Dict:
        self.db.update_user_state(user_id, UserState.VIEWING_CONTACTS.value)
        user = self.db.get_user(user_id)
        if user:
            self.cache.set_user(user)
        return self.menu.get_contacts_message(user) if user else self.menu.get_main_menu()
    
    def _go_back_to_edit_contacts(self, user_id: int) -> Dict:
        self.db.update_user_state(user_id, UserState.EDITING_CONTACTS.value)
        self.cache.clear_user(user_id)
        return self.menu.get_edit_contacts_menu()
    
    def _go_back_to_profile_management(self, user_id: int) -> Dict:
        self.db.update_user_state(user_id, UserState.PROFILE_MANAGEMENT.value)
        self.cache.clear_user(user_id)
        return self.menu.get_profile_management_message()
    
    def _go_back_to_main_menu(self, user_id: int) -> Dict:
        self.db.update_user_state(user_id, UserState.MAIN_MENU.value)
        self.cache.clear_user(user_id)
        return self.menu.get_main_menu()
    
    def _handle_main_menu(self, user_id: int, user: User, message_text: str) -> Dict:
        if not self.db.is_registration_complete(user_id):
            return self._handle_start(user_id, "")
        
        handlers = {
            "📋 Мои данные": self._show_my_data,
            "📞 Мои контакты": self._show_contacts,
            "👥 Найти тиммейта": self._find_teammate,
            "🎮 Выбрать игру": self._change_game,
            "⚙️ Управление профилями": self._manage_profiles,
            "💸 Поддержать проект": self._show_donate,
        }
        
        handler = handlers.get(message_text)
        if handler:
            return handler(user_id, user)
        
        return self.menu.get_main_menu()
    
    def _show_my_data(self, user_id: int, user: User) -> Dict:
        self.db.update_user_state(user_id, UserState.VIEWING_DATA.value)
        current_profile = self.db.get_current_profile(user_id)
        return self.menu.get_my_data_message(user, current_profile)
    
    def _find_teammate(self, user_id: int, user: User) -> Dict:
        current_profile = self.db.get_current_profile(user_id)
        
        if not current_profile:
            return self.menu.get_no_game_for_teammate_message()
        
        teammates = self._search_teammates(user_id, current_profile)
        self.db.update_user_state(user_id, UserState.FINDING_TEAMMATE.value)
        
        return self.menu.get_find_teammate_message(current_profile, teammates)
    
    def _search_teammates(self, user_id: int, current_profile: GameProfile) -> List[Dict]:
        try:
            with sqlite3.connect(self.db.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                
                cursor.execute('''
                    SELECT u.user_id, u.name, u.discord, u.telegram, u.steam,
                           gp.rank, gp.role
                    FROM users u
                    JOIN game_profiles gp ON u.user_id = gp.user_id
                    WHERE gp.game_name = ? 
                    AND u.user_id != ?
                    AND gp.is_current = 1
                    AND u.discord != ''
                    AND u.telegram != ''
                    ORDER BY u.updated_at DESC
                    LIMIT 10
                ''', (current_profile.game_name, user_id))
                
                rows = cursor.fetchall()
                return [
                    {
                        "user_id": row['user_id'],
                        "name": row['name'],
                        "discord": row['discord'],
                        "telegram": row['telegram'],
                        "steam": row['steam'] or "",
                        "rank": row['rank'],
                        "role": row['role']
                    }
                    for row in rows
                ]
        except Exception as e:
            logger.error(f"Ошибка поиска тиммейтов: {e}")
            return []
    
    def _change_game(self, user_id: int, user: User) -> Dict:
        self.db.update_user_state(user_id, UserState.CHOOSING_GAME.value)
        self.db.clear_temp_data(user_id)
        self.cache.clear_user(user_id)
        return self.menu.get_choose_game_message()
    
    def _show_contacts(self, user_id: int, user: User) -> Dict:
        self.db.update_user_state(user_id, UserState.VIEWING_CONTACTS.value)
        return self.menu.get_contacts_message(user)
    
    def _manage_profiles(self, user_id: int, user: User) -> Dict:
        self.db.update_user_state(user_id, UserState.PROFILE_MANAGEMENT.value)
        return self.menu.get_profile_management_message()

    def _show_donate(self, user_id: int, user: User) -> Dict:
        self.db.update_user_state(user_id, UserState.DONATE.value)
        return self.menu.get_donate_message()

    def _handle_donate(self, user_id: int, user: User, message_text: str) -> Dict:
        if message_text == "💛 Задонатить через ЮКассу":
            self.db.update_user_state(user_id, UserState.YOOKASSA.value)
            return self.menu.get_yookassa_message()
        return self._go_back_to_main_menu(user_id)

    def _handle_yookassa(self, user_id: int, user: User, message_text: str) -> Dict:
        if message_text == "↩️ Назад к донату":
            self.db.update_user_state(user_id, UserState.DONATE.value)
            return self.menu.get_donate_message()
        return self._go_back_to_main_menu(user_id)
    
    def _handle_choosing_game(self, user_id: int, user: User, message_text: str) -> Dict:
        if message_text in self.menu.POPULAR_GAMES:
            game_name = message_text
            user.temp_game = game_name
            user.state = UserState.ENTERING_RANK.value
            self.db.update_user(user)
            self.cache.set_user(user)
            return self.menu.get_enter_rank_message(game_name)
        else:
            return {
                "text": "❌ Пожалуйста, выберите игру ИЗ СПИСКА ниже:\n\nДля корректного поиска тиммейтов доступны только игры из списка.",
                "keyboard": self.menu.get_choose_game_message()["keyboard"]
            }
    
    def _handle_entering_rank(self, user_id: int, user: User, message_text: str) -> Dict:
        game_name = user.temp_game or "неизвестная игра"
        
        if game_name not in self.menu.POPULAR_GAMES:
            self.db.clear_temp_data(user_id)
            self.db.update_user_state(user_id, UserState.CHOOSING_GAME.value)
            return {
                "text": "❌ Ошибка: игра не найдена. Пожалуйста, выберите игру из списка:",
                "keyboard": self.menu.get_choose_game_message()["keyboard"]
            }
        
        if game_name in self.menu.GAME_RANKS:
            if message_text in self.menu.GAME_RANKS[game_name]:
                rank = message_text.strip()
                user.temp_rank = rank
                user.state = UserState.ENTERING_ROLE.value
                self.db.update_user(user)
                self.cache.set_user(user)
                return self.menu.get_enter_role_message(game_name, rank)
            else:
                return {
                    "text": f"❌ Пожалуйста, выберите ранг ИЗ СПИСКА для игры {game_name}.",
                    "keyboard": self.menu.get_game_ranks_keyboard(game_name)
                }
        else:
            # Для игр не из списка принимаем любой ранг
            rank = message_text.strip()
            user.temp_rank = rank
            user.state = UserState.ENTERING_ROLE.value
            self.db.update_user(user)
            self.cache.set_user(user)
            return self.menu.get_enter_role_message(game_name, rank)
    
    def _handle_entering_role(self, user_id: int, user: User, message_text: str) -> Dict:
        game_name = user.temp_game or "неизвестная игра"
        rank = user.temp_rank or "не указан"
        
        if game_name not in self.menu.POPULAR_GAMES:
            self.db.clear_temp_data(user_id)
            self.db.update_user_state(user_id, UserState.CHOOSING_GAME.value)
            return {
                "text": "❌ Ошибка: игра не найдена. Пожалуйста, выберите игру из списка:",
                "keyboard": self.menu.get_choose_game_message()["keyboard"]
            }
        
        roles = self.menu.get_game_specific_roles(game_name)
        if message_text in roles:
            role = message_text.strip()
        else:
            return {
                "text": f"❌ Пожалуйста, выберите роль ИЗ СПИСКА для игры {game_name}.",
                "keyboard": self.menu.get_enter_role_message(game_name, rank)["keyboard"]
            }
        
        profile = GameProfile(
            user_id=user_id,
            game_name=game_name,
            rank=rank,
            role=role,
            is_current=True
        )
        
        self.db.save_game_profile(profile)
        self.db.clear_temp_data(user_id)
        self.db.update_user_state(user_id, UserState.MAIN_MENU.value)
        self.cache.clear_user(user_id)
        return self.menu.get_game_changed_message(profile)
    
    def _handle_viewing_contacts(self, user_id: int, user: User, message_text: str) -> Dict:
        if message_text == "✏️ Изменить контакты":
            user.state = UserState.EDITING_CONTACTS.value
            self.db.update_user(user)
            self.cache.set_user(user)
            return self.menu.get_edit_contacts_menu()
        
        elif message_text == "↩️ Главное меню":
            return self._go_back_to_main_menu(user_id)
        
        return self.menu.get_contacts_message(user)
    
    def _handle_editing_contacts(self, user_id: int, user: User, message_text: str) -> Dict:
        logger.info(f"Обработка кнопки редактирования контактов: '{message_text}' от пользователя {user_id}")
        
        # Проверяем все возможные варианты текста кнопок
        if message_text == "📝 Изменить имя" or message_text == "Изменить имя" or message_text == "Имя":
            logger.info(f"Пользователь {user_id} нажал 'Изменить имя'")
            user.state = UserState.EDITING_NAME.value
            self.db.update_user(user)
            self.cache.set_user(user)
            return self.menu.get_edit_name_message()
        
        elif message_text == "💬 Изменить Discord" or message_text == "Изменить Discord" or message_text == "Discord":
            logger.info(f"Пользователь {user_id} нажал 'Изменить Discord'")
            user.state = UserState.EDITING_DISCORD.value
            self.db.update_user(user)
            self.cache.set_user(user)
            return self.menu.get_edit_discord_message()
        
        elif message_text == "✈️ Изменить Telegram" or message_text == "Изменить Telegram" or message_text == "Telegram":
            logger.info(f"Пользователь {user_id} нажал 'Изменить Telegram'")
            user.state = UserState.EDITING_TELEGRAM.value
            self.db.update_user(user)
            self.cache.set_user(user)
            return self.menu.get_edit_telegram_message()
        
        elif message_text == "🎮 Изменить Steam" or message_text == "Изменить Steam" or message_text == "Steam":
            logger.info(f"Пользователь {user_id} нажал 'Изменить Steam'")
            user.state = UserState.EDITING_STEAM.value
            self.db.update_user(user)
            self.cache.set_user(user)
            return self.menu.get_edit_steam_message()
        
        elif message_text == "↩️ Назад" or message_text == "Назад":
            logger.info(f"Пользователь {user_id} нажал 'Назад' в редактировании контактов")
            # Возвращаемся к просмотру контактов
            user.state = UserState.VIEWING_CONTACTS.value
            self.db.update_user(user)
            self.cache.set_user(user)
            return self.menu.get_contacts_message(user)
        
        else:
            logger.warning(f"Неизвестная команда в редактировании контактов: '{message_text}'")
            # Если получен какой-то другой текст, показываем меню редактирования снова
            return self.menu.get_edit_contacts_menu()
    
    def _handle_editing_name(self, user_id: int, user: User, message_text: str) -> Dict:
        if message_text == "↩️ Назад" or message_text == "Назад":
            # Возвращаемся в меню редактирования контактов
            user.state = UserState.EDITING_CONTACTS.value
            self.db.update_user(user)
            self.cache.set_user(user)
            return self.menu.get_edit_contacts_menu()
        
        name = message_text.strip()
        
        if not self.validate_name(name):
            return {
                "text": "❌ Неверный формат имени!\n\n✅ Имя должно быть от 2 до 20 символов.\nМожет содержать буквы, цифры, пробелы, тире и подчеркивания.\n\nПример: Андрей\n\nВведите ваше имя:",
                "keyboard": self.menu.generate_keyboard([["↩️ Назад"]])
            }
        
        user.name = name
        user.state = UserState.VIEWING_CONTACTS.value
        self.db.update_user(user)
        
        # Получаем и сохраняем обновленного пользователя в кэш
        updated_user = self.db.get_user(user_id)
        if updated_user:
            self.cache.set_user(updated_user)
    
        return {
            "text": f"✅ Имя успешно изменено на: {name}",
            "keyboard": self.menu.generate_keyboard([
                ["✏️ Изменить контакты"],
                ["↩️ Главное меню"]
            ])
        }
    
    def _handle_editing_discord(self, user_id: int, user: User, message_text: str) -> Dict:
        if message_text == "↩️ Назад" or message_text == "Назад":
            # Возвращаемся в меню редактирования контактов
            user.state = UserState.EDITING_CONTACTS.value
            self.db.update_user(user)
            self.cache.set_user(user)
            return self.menu.get_edit_contacts_menu()
        
        discord = message_text.strip()
        
        if not self.validate_discord(discord):
            return {
                "text": "❌ Неверный формат Discord!\n\n✅ Примеры правильных форматов:\n• e1ght (новый формат)\n• User#1234 (старый формат)\n\n✅ Допустимые символы: буквы, цифры, точки, подчеркивания.\n\nВведите ваш Discord:",
                "keyboard": self.menu.generate_keyboard([["↩️ Назад"]])
            }
        
        user.discord = discord
        user.state = UserState.VIEWING_CONTACTS.value
        self.db.update_user(user)
        
        # Получаем и сохраняем обновленного пользователя в кэш
        updated_user = self.db.get_user(user_id)
        if updated_user:
            self.cache.set_user(updated_user)
    
        return {
            "text": f"✅ Discord успешно изменен на: {discord}",
            "keyboard": self.menu.generate_keyboard([
                ["✏️ Изменить контакты"],
                ["↩️ Главное меню"]
            ])
        }
    
    def _handle_editing_telegram(self, user_id: int, user: User, message_text: str) -> Dict:
        if message_text == "↩️ Назад" or message_text == "Назад":
            # Возвращаемся в меню редактирования контактов
            user.state = UserState.EDITING_CONTACTS.value
            self.db.update_user(user)
            self.cache.set_user(user)
            return self.menu.get_edit_contacts_menu()
        
        telegram = message_text.strip()
        
        if not self.validate_telegram(telegram):
            return {
                "text": "❌ Неверный формат Telegram!\n\n✅ Должно начинаться с @ и содержать от 5 до 32 символов (буквы, цифры, подчеркивания).\n\nПример: @username\n\nВведите ваш Telegram:",
                "keyboard": self.menu.generate_keyboard([["↩️ Назад"]])
            }
        
        user.telegram = telegram if telegram.startswith('@') else '@' + telegram
        user.state = UserState.VIEWING_CONTACTS.value
        self.db.update_user(user)
        
        # Получаем и сохраняем обновленного пользователя в кэш
        updated_user = self.db.get_user(user_id)
        if updated_user:
            self.cache.set_user(updated_user)
    
        return {
            "text": f"✅ Telegram успешно изменен на: {user.telegram}",
            "keyboard": self.menu.generate_keyboard([
                ["✏️ Изменить контакты"],
                ["↩️ Главное меню"]
            ])
        }
    
    def _handle_editing_steam(self, user_id: int, user: User, message_text: str) -> Dict:
        if message_text == "↩️ Назад" or message_text == "Назад":
            # Возвращаемся в меню редактирования контактов
            user.state = UserState.EDITING_CONTACTS.value
            self.db.update_user(user)
            self.cache.set_user(user)
            return self.menu.get_edit_contacts_menu()
        
        steam = message_text.strip()
        
        if steam.lower() == "удалить":
            user.steam = ""
            user.state = UserState.VIEWING_CONTACTS.value
            self.db.update_user(user)
            
            # Получаем и сохраняем обновленного пользователя в кэш
            updated_user = self.db.get_user(user_id)
            if updated_user:
                self.cache.set_user(updated_user)
        
            return {
                "text": f"✅ Steam профиль удален.",
                "keyboard": self.menu.generate_keyboard([
                    ["✏️ Изменить контакты"],
                    ["↩️ Главное меню"]
                ])
            }
        
        if steam and not self.validate_steam(steam):
            return {
                "text": "❌ Неверный формат Steam ссылки!\n\n✅ Ссылка должна быть на Steam профиль.\n✅ Примеры:\n• https://steamcommunity.com/id/username\n• https://steamcommunity.com/profiles/123456789\n\nВведите ссылку на ваш Steam профиль или 'удалить' для удаления:",
                "keyboard": self.menu.generate_keyboard([["↩️ Назад"]])
            }
        
        user.steam = steam
        user.state = UserState.VIEWING_CONTACTS.value
        self.db.update_user(user)
        
        # Получаем и сохраняем обновленного пользователя в кэш
        updated_user = self.db.get_user(user_id)
        if updated_user:
            self.cache.set_user(updated_user)
    
        if steam:
            return {
                "text": f"✅ Steam профиль успешно изменен на: {steam}",
                "keyboard": self.menu.generate_keyboard([
                    ["✏️ Изменить контакты"],
                    ["↩️ Главное меню"]
                ])
            }
        else:
            return {
                "text": f"✅ Steam профиль удален.",
                "keyboard": self.menu.generate_keyboard([
                    ["✏️ Изменить контакты"],
                    ["↩️ Главное меню"]
                ])
            }
    
    def _handle_profile_management(self, user_id: int, user: User, message_text: str) -> Dict:
        handlers = {
            "📝 Изменить текущий профиль": self._edit_current_profile,
            "🗑️ Удалить игру": self._delete_game,
            "📋 Все мои профили": self._show_all_profiles,
        }
        
        handler = handlers.get(message_text)
        if handler:
            return handler(user_id, user)
        
        return self.menu.get_profile_management_message()
    
    def _edit_current_profile(self, user_id: int, user: User) -> Dict:
        current_profile = self.db.get_current_profile(user_id)
        
        if not current_profile:
            return {
                "text": "❌ У вас нет текущего профиля для редактирования.\n\nСначала выберите игру через '🎮 Выбрать игру'",
                "keyboard": self.menu.generate_keyboard([["↩️ Назад"]])
            }
        
        self.db.update_user_state(user_id, UserState.EDITING_PROFILE.value)
        self.db.update_user_field(user_id, temp_game=current_profile.game_name)
        return self.menu.get_edit_profile_message(current_profile)
    
    def _handle_editing_profile(self, user_id: int, user: User, message_text: str) -> Dict:
        if message_text == "↩️ Назад" or message_text == "Назад":
            self.db.update_user_state(user_id, UserState.PROFILE_MANAGEMENT.value)
            self.db.clear_temp_data(user_id)
            return self.menu.get_profile_management_message()
        
        game_name = user.temp_game
        if not game_name:
            current_profile = self.db.get_current_profile(user_id)
            if current_profile:
                game_name = current_profile.game_name
        
        if not game_name:
            self.db.update_user_state(user_id, UserState.PROFILE_MANAGEMENT.value)
            return self.menu.get_profile_management_message()
        
        current_profile = self.db.get_current_profile(user_id)
        if not current_profile:
            self.db.update_user_state(user_id, UserState.PROFILE_MANAGEMENT.value)
            return self.menu.get_profile_management_message()
        
        if game_name in self.menu.GAME_RANKS:
            if message_text in self.menu.GAME_RANKS[game_name]:
                current_profile.rank = message_text
                self.db.save_game_profile(current_profile)
                self.cache.clear_user(user_id)
                
                return self.menu.get_edit_role_message(current_profile)
        
        roles = self.menu.get_game_specific_roles(game_name)
        if message_text in roles:
            current_profile.role = message_text
            self.db.save_game_profile(current_profile)
            self.cache.clear_user(user_id)
            self.db.update_user_state(user_id, UserState.PROFILE_MANAGEMENT.value)
            
            return {
                "text": f"✅ Профиль для *{current_profile.game_name}* обновлен!\n\n🏆 Ранг: {current_profile.rank}\n🎯 Роль: {current_profile.role}",
                "keyboard": self.menu.generate_keyboard([
                    ["📋 Все мои профили"],
                    ["↩️ Назад"]
                ])
            }
        
        return {
            "text": f"❌ Пожалуйста, выберите ранг или роль из списка для игры {game_name}.",
            "keyboard": self.menu.get_edit_profile_message(current_profile)["keyboard"]
        }
    
    def _delete_game(self, user_id: int, user: User) -> Dict:
        profiles = self.db.get_all_profiles(user_id)
        
        if not profiles:
            return {
                "text": "📭 У вас нет сохраненных игр для удаления.",
                "keyboard": MenuGenerator.generate_keyboard([["↩️ Назад"]])
            }
        
        self.db.update_user_state(user_id, UserState.DELETING_GAME.value)
        return self.menu.get_delete_game_message(profiles)
    
    def _handle_deleting_game(self, user_id: int, user: User, message_text: str) -> Dict:
        if message_text == "↩️ Назад" or message_text == "Назад":
            self.db.update_user_state(user_id, UserState.PROFILE_MANAGEMENT.value)
            return self.menu.get_profile_management_message()
        
        try:
            profiles = self.db.get_all_profiles(user_id)
            
            if message_text.isdigit():
                index = int(message_text) - 1
                if 0 <= index < len(profiles):
                    game_to_delete = profiles[index].game_name
                else:
                    return self.menu.get_delete_game_message(profiles)
            else:
                game_to_delete = message_text.strip()
            
            success = self.db.delete_game_profile(user_id, game_to_delete)
            
            if success:
                self.cache.clear_user(user_id)
                self.db.update_user_state(user_id, UserState.PROFILE_MANAGEMENT.value)
                
                return {
                    "text": f"✅ Игра *{game_to_delete}* удалена из вашего профиля.",
                    "keyboard": self.menu.generate_keyboard([
                        ["📋 Все мои профили"],
                        ["↩️ Назад"]
                    ])
                }
            else:
                return self.menu.get_delete_game_message(profiles)
                
        except (ValueError, IndexError):
            return self.menu.get_delete_game_message(profiles)
    
    def _show_all_profiles(self, user_id: int, user: User) -> Dict:
        profiles = self.db.get_all_profiles(user_id)
        self.cache.set_profiles(user_id, profiles)
        return self.menu.get_all_profiles_message(profiles)
    
    def _handle_viewing_data(self, user_id: int, user: User, message_text: str) -> Dict:
        handlers = {
            "🎮 Выбрать игру": self._change_game,
            "👥 Найти тиммейта": self._find_teammate,
            "📞 Мои контакты": self._show_contacts,
            "⚙️ Управление профилями": self._manage_profiles,
            "↩️ Главное меню": lambda user_id, user: self._go_back_to_main_menu(user_id),
        }
        
        handler = handlers.get(message_text)
        if handler:
            return handler(user_id, user)
        
        current_profile = self.db.get_current_profile(user_id)
        return self.menu.get_my_data_message(user, current_profile)
    
    def _handle_finding_teammate(self, user_id: int, user: User, message_text: str) -> Dict:
        if message_text == "🔎 Обновить поиск":
            return self._find_teammate(user_id, user)
        
        handlers = {
            "🎮 Сменить игру": self._change_game,
            "📋 Мои данные": self._show_my_data,
            "↩️ Главное меню": lambda user_id, user: self._go_back_to_main_menu(user_id),
        }
        
        handler = handlers.get(message_text)
        if handler:
            return handler(user_id, user)
        
        current_profile = self.db.get_current_profile(user_id)
        if current_profile:
            teammates = self._search_teammates(user_id, current_profile)
            return self.menu.get_find_teammate_message(current_profile, teammates)
        
        return self.menu.get_main_menu()

# Создаем экземпляр бота
try:
    bot_handler = BotHandler()
    logger.info("Бот успешно создан и готов к работе")
except Exception as e:
    logger.error(f"Не удалось создать бота: {e}")
    bot_handler = None

# Обработчики для Telegram
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start"""
    if not bot_handler:
        await update.message.reply_text("❌ Бот не инициализирован. Пожалуйста, попробуйте позже.")
        return
    
    try:
        user_id = update.effective_user.id
        user_name = update.effective_user.username or update.effective_user.first_name
        
        logger.info(f"Команда /start от {user_id} (@{user_name})")
        
        response = bot_handler.process_message(user_id, "/start")
        
        if not response:
            await update.message.reply_text("❌ Произошла ошибка. Попробуйте позже.")
            return
        
        if response.get("remove_keyboard"):
            reply_markup = ReplyKeyboardRemove()
            await update.message.reply_text(
                response["text"],
                reply_markup=reply_markup,
                parse_mode="Markdown"
            )
        elif response.get("keyboard"):
            keyboard = response["keyboard"]
            reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
            await update.message.reply_text(
                response["text"],
                reply_markup=reply_markup,
                parse_mode="Markdown"
            )
        else:
            await update.message.reply_text(
                response["text"],
                parse_mode="Markdown"
            )
    except Exception as e:
        logger.error(f"Ошибка в start_command: {e}", exc_info=True)
        await update.message.reply_text("❌ Произошла ошибка. Попробуйте позже.")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик всех текстовых сообщений"""
    if not bot_handler:
        await update.message.reply_text("❌ Бот не инициализирован. Пожалуйста, попробуйте позже.")
        return
    
    try:
        user_id = update.effective_user.id
        message_text = update.message.text
        
        logger.info(f"Сообщение от {user_id}: {message_text}")
        
        response = bot_handler.process_message(user_id, message_text)
        
        if not response:
            await update.message.reply_text("❌ Произошла ошибка. Попробуйте позже.")
            return
        
        if response.get("remove_keyboard"):
            reply_markup = ReplyKeyboardRemove()
            await update.message.reply_text(
                response["text"],
                reply_markup=reply_markup,
                parse_mode="Markdown"
            )
        elif response.get("keyboard"):
            keyboard = response["keyboard"]
            reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
            await update.message.reply_text(
                response["text"],
                reply_markup=reply_markup,
                parse_mode="Markdown"
            )
        else:
            await update.message.reply_text(
                response["text"],
                parse_mode="Markdown"
            )
    except Exception as e:
        logger.error(f"Ошибка в handle_message: {e}", exc_info=True)
        await update.message.reply_text("❌ Произошла ошибка. Попробуйте позже.")

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик ошибок"""
    logger.error(f"Ошибка: {context.error}", exc_info=True)
    if update and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "❌ Произошла ошибка. Пожалуйста, попробуйте снова."
            )
        except:
            pass

def main():
    """Основная функция запуска бота"""
    # ЗАМЕНИТЕ ТОКЕН НА СВОЙ!
    TOKEN = "8500914780:AAFCcrDR0vhKEUKBaT6WSlXJ8AdNeUSemiY"  # Замените на ваш токен от @BotFather
    
    if not TOKEN or TOKEN == "8500914780:AAFCcrDR0vhKEUKBaT6WSlXJ8AdNeUSemiY": 
        logger.error("НЕПРАВИЛЬНЫЙ ТОКЕН! Замените на свой токен бота.")
        print("=" * 50)
        print("ОШИБКА: НЕПРАВИЛЬНЫЙ ТОКЕН!")
        print("Замените токен в коде на свой токен от @BotFather")
        print("=" * 50)
        return
    
    try:
        application = Application.builder().token(TOKEN).build()
        
        application.add_handler(CommandHandler("start", start))
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
        application.add_error_handler(error_handler)
        
        logger.info("Бот запущен...")
        print("=" * 50)
        print("Бот успешно запущен!")
        print("Нажмите Ctrl+C для остановки")
        print("=" * 50)
        application.run_polling(allowed_updates=Update.ALL_TYPES)
    except Exception as e:
        logger.error(f"Ошибка запуска бота: {e}")
        print("=" * 50)
        print(f"ОШИБКА ЗАПУСКА БОТА: {e}")
        print("Возможные причины:")
        print("1. Неправильный токен бота")
        print("2. Проблемы с интернет-соединением")
        print("3. Бот заблокирован")
        print("=" * 50)

if __name__ == "__main__":
    main()  