from __future__ import annotations

import gzip
import html
import json
import logging
import os
import queue
import random
import re
import shutil
import threading
import time
import uuid
import zipfile
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote, urlsplit

import requests

try:
    from bs4 import BeautifulSoup
except Exception:
    BeautifulSoup = None

try:
    from FunPayAPI import types as fp_types
except Exception:
    fp_types = None

try:
    from tg_bot import CBT as _CBT
except Exception:
    _CBT = None

try:
    from telebot import types as tg_types
except Exception:
    tg_types = None


NAME = 'Auto SteamSMM'
VERSION = '1.0.0'
DESCRIPTION = (
    'Автоматическая продажа услуг SteamSMM: накрутка Steam, награды, '
    'похвала CS2, автореги, аренда аккаунтов, плащи Minecraft и Steam-подарки V2.'
)
CREDITS = '@tinechelovec'
UUID = 'a4e91c7d-3b52-4f88-9d21-7c6e4b10f3a9'

_CBT_PLUGIN_SETTINGS = getattr(_CBT, 'PLUGIN_SETTINGS', None) if _CBT else None
CBT_SETTINGS = f'{_CBT_PLUGIN_SETTINGS}:{UUID}:0' if _CBT_PLUGIN_SETTINGS is not None else ''
SETTINGS_PAGE = False

STEAMSMM_SITE_URL = 'https://steamsmm.ru/register?ref=lgtTgUBk'
STEAMSMM_DOCS_URL = 'https://steamsmm.ru/api/docs?lang=ru'
STEAMSMM_DEFAULT_BASE_URL = 'https://steamsmm.ru'
CS2_COMMEND_SERVER = '185.9.145.248:24673'
STEAM_GIFT_DEFAULT_SERVICE_ID = 394

CREATOR_URL = 'https://t.me/tinechelovec'
CHANNEL_URL = 'https://t.me/by_thc'
GROUP_URL = 'https://t.me/dev_thc_chat'
INSTRUCTION_URL = 'https://teletype.in/@tinechelovec/Auto-SteamSMM'
GITHUB_URL = 'https://github.com/tinechelovec/FPC-Auto-SteamSMM'
GITHUB_UPDATE_URL = os.getenv(
    'STEAMSMM_PLUGIN_UPDATE_URL',
    'https://raw.githubusercontent.com/tinechelovec/FPC-Auto-SteamSMM/main/Auto-SteamSMM.py',
).strip()

CB_PLUGINS_LIST_OPEN = f"{getattr(_CBT, 'PLUGINS_LIST', '44')}:0" if _CBT else '44:0'

logger = logging.getLogger('FPC.Auto-SteamSMM')
LP = '[SteamSMM]'

BASE_DIR = os.getcwd()
STORAGE_DIR = os.path.join('storage', 'plugins', 'steamsmm')
DATABASES_DIR = os.path.join(STORAGE_DIR, 'databases')
LOG_DIR = os.path.join(STORAGE_DIR, 'logs')
BACKUPS_DIR = os.path.join(STORAGE_DIR, 'backups')

CONFIG_FILE = os.path.join(STORAGE_DIR, 'settings.json')
BINDINGS_FILE = os.path.join(STORAGE_DIR, 'bindings.json')
PENDING_FILE = os.path.join(STORAGE_DIR, 'pending_orders.json')
PROCESSED_FILE = os.path.join(STORAGE_DIR, 'processed_orders.json')
ORDER_LOG_FILE = os.path.join(STORAGE_DIR, 'order_log.json')
STATS_FILE = os.path.join(STORAGE_DIR, 'stats.json')
AUTO_DISABLED_FILE = os.path.join(STORAGE_DIR, 'auto_disabled_lots.json')
DATABASES_META_FILE = os.path.join(STORAGE_DIR, 'databases.json')
RENTALS_FILE = os.path.join(STORAGE_DIR, 'rentals.json')
GIFTS_CACHE_FILE = os.path.join(STORAGE_DIR, 'gifts_catalog_cache.json')
COOLDOWN_FILE = os.path.join(STORAGE_DIR, 'funpay_cooldown.json')
LOG_FILE = os.path.join(LOG_DIR, 'plugin.log')


SERVICE_TYPES: Dict[str, Dict[str, Any]] = {
    'boost': {
        'label': 'Накрутка Steam',
        'icon': '📈',
        'uses_promo': True,
        'needs_buyer_input': True,
        'has_stock': False,
    },
    'reward_pack': {
        'label': 'Награды Steam',
        'icon': '🏆',
        'uses_promo': True,
        'needs_buyer_input': True,
        'has_stock': False,
    },
    'commend_cs2': {
        'label': 'Похвала CS2',
        'icon': '🎯',
        'uses_promo': False,
        'needs_buyer_input': True,
        'has_stock': False,
    },
    'autoreg': {
        'label': 'Автореги Steam',
        'icon': '👤',
        'uses_promo': False,
        'needs_buyer_input': False,
        'has_stock': True,
    },
    'rental': {
        'label': 'Аренда Steam',
        'icon': '🔑',
        'uses_promo': False,
        'needs_buyer_input': False,
        'has_stock': True,
    },
    'minecraft_cape': {
        'label': 'Плащи Minecraft',
        'icon': '🧥',
        'uses_promo': False,
        'needs_buyer_input': False,
        'has_stock': True,
    },
    'steam_gift': {
        'label': 'Steam Подарки V2',
        'icon': '🎁',
        'uses_promo': False,
        'needs_buyer_input': True,
        'has_stock': True,
    },
    'database': {
        'label': 'База аккаунтов',
        'icon': '🗃',
        'uses_promo': False,
        'needs_buyer_input': False,
        'has_stock': True,
    },
}

BOOST_ACTIONS: Dict[str, Dict[str, Any]] = {
    'comment': {
        'title': 'Комментарии +rep',
        'link_hint': 'ссылку на ваш профиль Steam с открытыми комментариями (например, https://steamcommunity.com/id/username)',
        'min_qty': 10,
        'max_qty': 2000,
    },
    'comment_rep': {
        'title': 'Комментарии -rep',
        'link_hint': 'ссылку на профиль Steam с открытыми комментариями (например, https://steamcommunity.com/id/username)',
        'min_qty': 10,
        'max_qty': 2000,
    },
    'comment_random': {
        'title': 'Случайные комментарии',
        'link_hint': 'ссылку на профиль Steam с открытыми комментариями (например, https://steamcommunity.com/id/username)',
        'min_qty': 10,
        'max_qty': 2000,
    },
    'comment_premium': {
        'title': 'Premium-комментарии с задержкой',
        'link_hint': 'ссылку на профиль Steam с открытыми комментариями (например, https://steamcommunity.com/id/username)',
        'min_qty': 10,
        'max_qty': 2000,
    },
    'like': {
        'title': 'Лайки Steam',
        'link_hint': 'ссылку на нужную страницу Steam Community (иллюстрация, скриншот, руководство, предмет Workshop)',
        'min_qty': 10,
        'max_qty': 2000,
    },
    'dis': {
        'title': 'Дизлайки Steam',
        'link_hint': 'ссылку на нужную страницу Steam Community',
        'min_qty': 10,
        'max_qty': 2000,
    },
    'subscribe': {
        'title': 'Участники группы Steam',
        'link_hint': 'ссылку на группу Steam (например, https://steamcommunity.com/groups/...)',
        'min_qty': 10,
        'max_qty': 2000,
    },
    'review': {
        'title': 'Лайки на обзор Steam',
        'link_hint': 'ссылку на обзор Steam (https://steamcommunity.com/.../recommended/...)',
        'min_qty': 10,
        'max_qty': 2000,
    },
    'favorite': {
        'title': 'Добавления в избранное Workshop',
        'link_hint': 'ссылку на предмет Workshop (https://steamcommunity.com/sharedfiles/filedetails/?id=...)',
        'min_qty': 10,
        'max_qty': 2000,
    },
    'workshop_subscribe': {
        'title': 'Подписчики Workshop',
        'link_hint': 'ссылку на профиль Workshop (https://steamcommunity.com/...)',
        'min_qty': 10,
        'max_qty': 2000,
    },
    'curator_subscribe': {
        'title': 'Подписчики куратора Steam',
        'link_hint': 'ссылку на страницу куратора Steam (https://store.steampowered.com/curator/... или steamcommunity.com)',
        'min_qty': 10,
        'max_qty': 2000,
    },
}

COMMENT_VARIANTS = {
    'plus': '+rep (положительные)',
    'minus': '-rep (отрицательные)',
    'random': 'Случайные',
}

GIFT_STATUS_LABELS: Dict[int, str] = {
    0: 'Создан (резерв)',
    2: 'Выполнен',
    5: 'Ошибка',
    7: 'Возврат',
    10: 'Выполняется',
}

DEFAULT_BUYER_MESSAGES: Dict[str, str] = {
    'payment_received': (
        '➖➖➖➖➖➖➖➖\n'
        '✅ Оплата по заказу #{order_id} получена! Запускаю выполнение…\n'
        '➖➖➖➖➖➖➖➖'
    ),
    'ask_steam_link': (
        '➖➖➖➖➖➖➖➖\n'
        '📝 Для выполнения заказа #{order_id} ({product_title}) отправьте {hint}\n'
        'Пришлите ссылку следующим сообщением в этот чат.\n'
        '➖➖➖➖➖➖➖➖'
    ),
    'ask_commend_info': (
        '➖➖➖➖➖➖➖➖\n'
        '🎯 Заказ #{order_id} ({product_title}) оплачен!\n\n'
        '1️⃣ Зайдите в CS2 и подключитесь к серверу через консоль:\n'
        'connect {server}\n'
        '2️⃣ Отправьте в этот чат ссылку на ваш профиль Steam или SteamID64.\n\n'
        '⚠️ Не выходите с сервера до завершения отправки похвал.\n'
        '➖➖➖➖➖➖➖➖'
    ),
    'commend_not_on_server': (
        '⏳ Вы пока не обнаружены на сервере CS2 ({server}).\n'
        'Зайдите в игру, откройте консоль и введите:\n'
        'connect {server}\n'
        'Как только зайдёте - заказ запустится автоматически (или напишите «+» в чат).'
    ),
    'commend_paused': (
        '⏸ Заказ #{order_id} на паузе - вы вышли с сервера CS2.\n'
        'Подключитесь снова: connect {server}\n'
        'Выполнение продолжится автоматически!'
    ),
    'ask_gift_link': (
        '➖➖➖➖➖➖➖➖\n'
        '🎁 Заказ #{order_id} ({product_title}) оплачен!\n'
        'Отправьте вашу ссылку для быстрого добавления в друзья Steam (Friend Link):\n'
        'Пример: https://s.team/p/abc-defg/12345678\n\n'
        'Где взять: Steam → Друзья → Добавить в друзья → «Создать приглашение».\n'
        '➖➖➖➖➖➖➖➖'
    ),
    'order_started': (
        '➖➖➖➖➖➖➖➖\n'
        '🚀 Заказ #{order_id} ({product_title}) принят в работу!\n'
        'Ожидайте завершения, я сообщу вам в чат сразу после выполнения.\n'
        '➖➖➖➖➖➖➖➖'
    ),
    'order_completed': (
        '➖➖➖➖➖➖➖➖\n'
        '✅ Заказ #{order_id} ({product_title}) успешно выполнен!\n'
        '🙏 Проверьте результат и подтвердите заказ:\n'
        '{order_url}\n'
        '⭐ Будем рады вашему отзыву!\n'
        '➖➖➖➖➖➖➖➖'
    ),
    'goods_header': '✅ Ваш товар по заказу #{order_id} ({product_title}):',
    'rental_header': (
        '🔑 Данные аренды по заказу #{order_id} ({product_title})\n'
        '⏱ Срок: {hours} ч. (до {ends_at})\n\n'
        '📲 Команды в этом чате:\n'
        '• !код - получить код Steam Guard\n'
        '• !аренда - проверить остаток времени\n\n'
        'Данные для входа:'
    ),
    'goods_footer': (
        '🙏 Проверьте товар и подтвердите заказ:\n'
        '{order_url}\n'
        '⭐ Будем рады отзыву!\n'
        '➖➖➖➖➖➖➖➖'
    ),
    'refund': (
        '➖➖➖➖➖➖➖➖\n'
        '😔 К сожалению, выполнить заказ #{order_id} не получилось.\n'
        '💸 Деньги возвращены. Приносим извинения!\n'
        '➖➖➖➖➖➖➖➖'
    ),
    'delay': (
        '➖➖➖➖➖➖➖➖\n'
        '⏳ Возникла задержка с выполнением заказа #{order_id}.\n'
        'Продавец уже уведомлён и решит вопрос в ближайшее время.\n'
        '➖➖➖➖➖➖➖➖'
    ),
    'buyer_target_error': (
        '➖➖➖➖➖➖➖➖\n'
        '⚠️ Не удалось запустить заказ #{order_id}: {reason}\n\n'
        'Откройте доступ (например, публичные комментарии в настройках приватности Steam) или отправьте в этот чат ссылку на другой профиль Steam - и я сразу повторю попытку!\n'
        '➖➖➖➖➖➖➖➖'
    ),
}

BUYER_MESSAGE_LABELS: Dict[str, str] = {
    'payment_received': 'Оплата получена',
    'ask_steam_link': 'Запрос ссылки Steam (накрутка/награды)',
    'ask_commend_info': 'Инструкция для похвалы CS2',
    'commend_not_on_server': 'Игрок не на сервере CS2',
    'commend_paused': 'Пауза похвалы CS2 (вышел с сервера)',
    'ask_gift_link': 'Запрос Friend Link (Steam Подарки)',
    'buyer_target_error': 'Ошибка профиля/ссылки (повторный запрос)',
    'order_started': 'Заказ запущен в работу',
    'order_completed': 'Заказ выполнен (накрутка/похвала/подарки)',
    'goods_header': 'Заголовок выдачи (автореги/плащи)',
    'rental_header': 'Заголовок выдачи аренды Steam',
    'goods_footer': 'После выдачи',
    'refund': 'Возврат денег',
    'delay': 'Задержка / ручная проверка',
}

DEFAULT_CONFIG: Dict[str, Any] = {
    'api_token': '',
    'base_url': STEAMSMM_DEFAULT_BASE_URL,
    'proxy': '',
    'plugin_enabled': True,
    'buyer_stock_command_enabled': True,
    'buyer_rental_commands_enabled': True,
    'auto_refund_enabled': False,
    'low_balance_threshold_rub': 200.0,
    'balance_check_interval_min': 10,
    'notifications_enabled': True,
    'notify_new_order': True,
    'notify_success': True,
    'notify_failure': True,
    'notify_errors': True,
    'notify_low_balance': True,
    'notify_out_of_stock': True,
    'buyer_messages': dict(DEFAULT_BUYER_MESSAGES),
    'lot_buyer_messages': {},
    'auto_lots_by_stock': True,
    'auto_lots_by_balance': True,
    'auto_reenable_api_lots': True,
    'fp_auto_sync_sec': 60,
    'max_order_qty': 2000,
    'loss_protection': True,
    'loss_min_margin_percent': 0.0,
    'match_by_title': False,
    'lot_cache': [],
    'ignored_lot_ids': [],
}

DEFAULT_STATS: Dict[str, Any] = {
    'total_orders': 0,
    'total_failed': 0,
    'total_qty': 0,
    'total_revenue_rub': 0.0,
    'total_cost_rub': 0.0,
    'items': {},
    'last_order_at': '',
}

_STORAGE_TYPES: Dict[str, type] = {
    'settings.json': dict,
    'bindings.json': dict,
    'pending_orders.json': dict,
    'processed_orders.json': dict,
    'order_log.json': list,
    'stats.json': dict,
    'auto_disabled_lots.json': dict,
    'rentals.json': dict,
    'databases.json': dict,
}


cardinal = None
bot = None
admin_chat_id: Optional[int] = None
smm_client: Optional['SteamSMMClient'] = None

_config: Dict[str, Any] = {}
_bindings: Dict[str, Dict[str, Any]] = {}
_pending: Dict[str, Dict[str, Any]] = {}
_processed: Dict[str, float] = {}
_seen: set = set()
_rejected: Dict[str, float] = {}
_auto_disabled: Dict[str, Any] = {}
_rentals: Dict[str, Dict[str, Any]] = {}

_config_lock = threading.RLock()
_bindings_lock = threading.RLock()
_orders_lock = threading.RLock()
_rentals_lock = threading.RLock()
_database_lock = threading.RLock()
_stats_lock = threading.RLock()
_maintenance_lock = threading.RLock()

_stop_event = globals().get('_stop_event') or threading.Event()
_runtime_lock = globals().get('_runtime_lock') or threading.RLock()
_runtime_generation = int(globals().get('_runtime_generation', 0) or 0)
_telegram_handlers_target = globals().get('_telegram_handlers_target', None)
_stock_sync_lock = globals().get('_stock_sync_lock') or threading.RLock()
_stock_sync_state: Dict[str, Any] = {}

_waiting: Dict[int, Dict[str, Any]] = {}
_active_workers: set = set()

_last_balance: Dict[str, Any] = {
    'ts': 0.0,
    'balance': None,
    'regular_balance': None,
    'promo_balance': None,
    'currency': 'RUB',
}
_low_balance_alerted = False
_oos_alerted: set = set()

_autoreg_cache: Dict[str, Any] = {'ts': 0.0, 'groups': [], 'items': []}
_rental_cache: Dict[str, Any] = {'ts': 0.0, 'items': []}
_cape_cache: Dict[str, Any] = {'ts': 0.0, 'items': []}
_gift_stock_cache: Dict[str, Any] = {'ts': 0.0, 'service_id': STEAM_GIFT_DEFAULT_SERVICE_ID, 'in_stock': 0, 'price': None, 'raw': {}}
_gift_apps_cache: Dict[str, Any] = {'ts': 0.0, 'items': [], 'loading': False}
_gift_apps_lock = threading.Lock()
_gift_search_results: Dict[int, List[Dict[str, Any]]] = {}

_lot_request_lock = threading.RLock()
_lot_retry_at = 0.0
_lot_next_at = 0.0
_stock_wake = threading.Event()
_event_queues: Dict[str, queue.Queue] = {}
_event_keys: set = set()
_event_lock = threading.Lock()
_last_lot_discovery_ts = 0.0
_last_lot_discovery_report: Dict[str, Any] = {'found': 0, 'errors': 0}

MSG_SEP = '➖➖➖➖➖➖➖➖'
BUYER_MSG_LIMIT = 900
BUYER_MSG_MAX_LINES = 15
PROCESSED_MAX_ITEMS = 5000
PROCESSED_RETENTION_SEC = 30 * 24 * 60 * 60
STOCK_SYNC_VERIFY_SEC = 300.0
PAGE_SIZE = 8
COMMEND_SERVER_WAIT_MAX_SEC = 12 * 60

TAG_RE = re.compile(r'\bsmm:(\d+)(?::[A-Za-z0-9_.-]+)?\b')
ORDER_PAID_RE = re.compile(r'оплатил(?:а)? заказ\s*#([A-Za-z0-9]+)')
STOCK_COMMAND_RE = re.compile(r'^[!/](?:сток|stock)(?:_|\s+)([0-9]{1,18})$', re.IGNORECASE)
STOCK_COMMAND_HELP_RE = re.compile(r'^[!/](?:сток|stock)_?$', re.IGNORECASE)
GUARD_COMMAND_RE = re.compile(r'^[!/](?:код|code|guard|гуард|steamguard)(?:\s+(\S+))?$', re.IGNORECASE)
RENTAL_STATUS_CMD_RE = re.compile(r'^[!/](?:аренда|rental|статус|status)(?:\s+(\S+))?$', re.IGNORECASE)
STEAM_URL_RE = re.compile(r'https?://(?:www\.)?(?:steamcommunity\.com|store\.steampowered\.com)/\S+', re.IGNORECASE)
STEAM_FRIEND_LINK_RE = re.compile(r'https?://s\.team/p/[A-Za-z0-9-]+(?:/[A-Za-z0-9_-]+)?', re.IGNORECASE)
STEAM_ID64_RE = re.compile(r'\b(7656119\d{10})\b')
INVISIBLE_RE = re.compile(r'[\u2061\u200b\u200c\u200d\ufeff]')
GOODS_INVISIBLE_RE = re.compile(r'[\u00ad\u034f\u061c\u180e\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]')

_cmd_dedup_lock = threading.Lock()
_cmd_dedup_seen: Dict[str, float] = {}


def _ensure_storage_layout() -> List[str]:
    errors = []
    for raw in (STORAGE_DIR, DATABASES_DIR, LOG_DIR, BACKUPS_DIR):
        try:
            Path(raw).mkdir(parents=True, exist_ok=True)
        except Exception as e:
            errors.append(f'{raw}: {e}')
    return errors


def _raw_json(path: Path, expected=None):
    try:
        with path.open('r', encoding='utf-8') as f:
            value = json.load(f)
        if expected is not None and not isinstance(value, expected):
            return None
        return value
    except Exception:
        return None


def _atomic_write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    with tmp.open('w', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    with tmp.open('r', encoding='utf-8') as f:
        json.load(f)
    os.replace(tmp, path)


def load_json(path: str, default: Any) -> Any:
    primary = Path(path)
    backup = Path(path + '.bak')
    primary_error = None
    if primary.exists():
        try:
            with primary.open('r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            primary_error = e
            logger.warning(f'{LP} load_json {primary.name}: {e}')
    if backup.exists():
        try:
            with backup.open('r', encoding='utf-8') as f:
                restored = json.load(f)
            if primary.exists() and primary_error is not None:
                stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
                corrupt = primary.with_name(primary.name + f'.corrupt.{stamp}')
                try:
                    os.replace(primary, corrupt)
                except Exception:
                    pass
            try:
                _atomic_write_json(primary, restored)
                logger.warning(f'{LP} {primary.name} restored from backup')
            except Exception as e:
                logger.warning(f'{LP} cannot restore {primary.name} from backup: {e}')
            return restored
        except Exception as e:
            logger.warning(f'{LP} load_json {backup.name}: {e}')
    return default


def save_json(path: str, data: Any) -> None:
    primary = Path(path)
    backup = Path(path + '.bak')
    try:
        if primary.exists():
            try:
                with primary.open('r', encoding='utf-8') as f:
                    json.load(f)
                backup.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(primary, backup)
            except Exception:
                pass
        _atomic_write_json(primary, data)
    except Exception as e:
        logger.error(f'{LP} save_json {primary.name}: {e}')


def _log_event(event: str, level: int = logging.INFO, **fields: Any) -> None:
    parts = [f'event={str(event or "event").replace(chr(10), " ")[:80]}']
    for key, value in fields.items():
        if value is None:
            continue
        name = str(key or 'field')[:60]
        if any(tok in name.lower() for tok in ('api_key', 'secret', 'token', 'password', 'accounts', 'keys', 'guard', 'credentials')):
            text = '***'
        else:
            text = str(value).replace('\r', ' ').replace('\n', ' ')[:240]
        parts.append(f'{name}={text}')
    logger.log(level, f'{LP} ' + ' '.join(parts))


def _close_file_logging(target_path: Optional[str] = None) -> None:
    target = os.path.normcase(str(Path(target_path or LOG_FILE).resolve())) if (target_path or LOG_FILE) else ''
    for handler in list(logger.handlers):
        if not isinstance(handler, logging.FileHandler):
            continue
        current = os.path.normcase(str(Path(getattr(handler, 'baseFilename', '') or '').resolve()))
        if target and current != target:
            continue
        try:
            handler.acquire()
            try:
                if getattr(handler, 'stream', None):
                    handler.flush()
                logger.removeHandler(handler)
                handler.close()
            finally:
                handler.release()
        except Exception:
            try:
                logger.removeHandler(handler)
                handler.close()
            except Exception:
                pass


def _configure_file_logging() -> None:
    try:
        if _ensure_storage_layout():
            return
        target = os.path.normcase(str(Path(LOG_FILE).resolve()))
        for handler in list(logger.handlers):
            if isinstance(handler, logging.FileHandler) and os.path.normcase(str(Path(getattr(handler, 'baseFilename', '') or '').resolve())) == target:
                return
        handler = logging.FileHandler(LOG_FILE, encoding='utf-8')
        handler.setFormatter(logging.Formatter('%(asctime)s [%(levelname)s] %(message)s'))
        logger.addHandler(handler)
    except Exception as e:
        logger.warning(f'{LP} file logging disabled: {e}')


def _now_str() -> str:
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def _esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ''))


def _fmt_rub(val: Any) -> str:
    if val is None:
        return '-'
    try:
        return f'{float(val):.2f} ₽'
    except Exception:
        return '-'


def _mask_key(key: Any) -> str:
    s = str(key or '').strip()
    if not s:
        return 'не задан'
    if len(s) <= 8:
        return '*' * len(s)
    return f'{s[:4]}…{s[-4:]}'


def _norm_title(s: str) -> str:
    return re.sub(r'\s+', ' ', INVISIBLE_RE.sub('', s or '')).strip().lower()


def _clean_text(s: str) -> str:
    return INVISIBLE_RE.sub('', s or '').strip()


def _clean_goods_value(s: Any) -> str:
    return GOODS_INVISIBLE_RE.sub('', str(s if s is not None else '')).strip()


def _parse_price(raw: Any) -> float:
    if raw is None:
        return 0.0
    if isinstance(raw, (int, float)):
        return float(raw)
    cleaned = re.sub(r'[^\d.,-]', '', str(raw)).replace(',', '.')
    try:
        return float(cleaned)
    except Exception:
        return 0.0


def _normalize_proxy_url(raw: Any) -> str:
    text = str(raw or '').strip()
    if not text:
        return ''
    if '://' in text:
        return text
    parts = text.split(':')
    if len(parts) == 2:
        return f'http://{parts[0]}:{parts[1]}'
    if len(parts) == 4:
        if parts[1].isdigit():
            return f'http://{quote(parts[2], safe="")}:{quote(parts[3], safe="")}@{parts[0]}:{parts[1]}'
        if parts[3].isdigit():
            return f'http://{quote(parts[0], safe="")}:{quote(parts[1], safe="")}@{parts[2]}:{parts[3]}'
    return f'http://{text}'


def _proxy_dict(raw: Any) -> Optional[Dict[str, str]]:
    url = _normalize_proxy_url(raw)
    if not url:
        return None
    return {'http': url, 'https': url}


def _mask_proxy_url(raw: Any) -> str:
    url = _normalize_proxy_url(raw)
    if not url:
        return 'не задан'
    try:
        parsed = urlsplit(url)
        host = parsed.hostname or ''
        port = f':{parsed.port}' if parsed.port else ''
        auth = f'{parsed.username}:***@' if parsed.username else ''
        return f'{parsed.scheme}://{auth}{host}{port}'
    except Exception:
        return re.sub(r':([^@:/]+)@', ':***@', url)


def _extract_steam_url(text: str) -> Optional[str]:
    clean = _clean_text(text)
    m = STEAM_URL_RE.search(clean)
    if m:
        return m.group(0).rstrip('.,;!?)>]}\'"\\')
    return None


def _extract_commend_target(text: str) -> Optional[str]:
    clean = _clean_text(text)
    m_url = re.search(r'https?://(?:www\.)?steamcommunity\.com/(?:id|profiles)/[A-Za-z0-9_.-]+/?', clean, re.IGNORECASE)
    if m_url:
        return m_url.group(0).rstrip('/\\')
    m_id = STEAM_ID64_RE.search(clean)
    if m_id:
        return m_id.group(1)
    return None


def _extract_friend_link(text: str) -> Optional[str]:
    clean = _clean_text(text)
    m = STEAM_FRIEND_LINK_RE.search(clean)
    if m:
        return m.group(0).rstrip('.,;!?)>]}\'"\\')
    return None


def cfg_get(key: str, default: Any = None) -> Any:
    with _config_lock:
        return _config.get(key, DEFAULT_CONFIG.get(key, default))


def cfg_set(key: str, value: Any) -> None:
    with _config_lock:
        _config[key] = value
        save_json(CONFIG_FILE, _config)


def _buyer_messages() -> Dict[str, str]:
    raw = cfg_get('buyer_messages')
    msgs = dict(DEFAULT_BUYER_MESSAGES)
    if isinstance(raw, dict):
        for k, v in raw.items():
            if k in msgs and isinstance(v, str):
                msgs[k] = v
    return msgs


def _all_lot_buyer_messages() -> Dict[str, Dict[str, str]]:
    raw = cfg_get('lot_buyer_messages')
    out: Dict[str, Dict[str, str]] = {}
    if isinstance(raw, dict):
        for lid, mp in raw.items():
            if not str(lid).isdigit() or not isinstance(mp, dict):
                continue
            clean = {str(k): str(v) for k, v in mp.items() if str(k) in DEFAULT_BUYER_MESSAGES and isinstance(v, str) and v.strip()}
            if clean:
                out[str(lid)] = clean
    return out


def _lot_buyer_messages(lot_id: str) -> Dict[str, str]:
    return dict(_all_lot_buyer_messages().get(str(lot_id), {}))


def _set_lot_buyer_message(lot_id: str, key: str, value: Optional[str]) -> None:
    if key not in DEFAULT_BUYER_MESSAGES:
        return
    lid = str(lot_id)
    all_mp = _all_lot_buyer_messages()
    cur = dict(all_mp.get(lid, {}))
    if value is None or not str(value).strip():
        cur.pop(key, None)
    else:
        cur[key] = str(value)
    if cur:
        all_mp[lid] = cur
    else:
        all_mp.pop(lid, None)
    cfg_set('lot_buyer_messages', all_mp)


def _reset_lot_buyer_messages(lot_id: str) -> None:
    lid = str(lot_id)
    all_mp = _all_lot_buyer_messages()
    if lid in all_mp:
        all_mp.pop(lid, None)
        cfg_set('lot_buyer_messages', all_mp)


def _lot_message_keys_for_binding(binding: Optional[Dict[str, Any]]) -> List[str]:
    if not isinstance(binding, dict):
        return list(BUYER_MESSAGE_LABELS.keys())
    st = str(binding.get('service_type') or '')
    if st in ('autoreg', 'minecraft_cape', 'database'):
        return ['payment_received', 'goods_header', 'goods_footer', 'refund', 'delay']
    if st == 'rental':
        return ['payment_received', 'rental_header', 'goods_footer', 'refund', 'delay']
    if st in ('boost', 'reward_pack'):
        return ['ask_steam_link', 'buyer_target_error', 'order_started', 'order_completed', 'refund', 'delay']
    if st == 'commend_cs2':
        return ['ask_commend_info', 'commend_not_on_server', 'commend_paused', 'buyer_target_error', 'order_started', 'order_completed', 'refund', 'delay']
    if st == 'steam_gift':
        return ['ask_gift_link', 'buyer_target_error', 'order_started', 'order_completed', 'refund', 'delay']
    return list(BUYER_MESSAGE_LABELS.keys())


def _buyer_message(key: str, lot_id: Optional[str] = None, **kwargs: Any) -> str:
    resolved_lot_id = str(lot_id or '').strip()
    if not resolved_lot_id and kwargs.get('order_id'):
        oid = str(kwargs['order_id'])
        with _orders_lock:
            od = _pending.get(oid)
            if isinstance(od, dict) and od.get('lot_id'):
                resolved_lot_id = str(od['lot_id'])
    tpl = ''
    if resolved_lot_id:
        tpl = _lot_buyer_messages(resolved_lot_id).get(key, '')
    if not tpl:
        tpl = _buyer_messages().get(key) or DEFAULT_BUYER_MESSAGES.get(key, '')
    safe_kwargs = {k: str(v if v is not None else '') for k, v in kwargs.items()}
    try:
        return tpl.format(**safe_kwargs)
    except Exception:
        res = tpl
        for k, v in safe_kwargs.items():
            res = res.replace('{' + k + '}', v)
        return res


def _reset_api_runtime() -> None:
    global smm_client, _low_balance_alerted
    smm_client = None
    _low_balance_alerted = False
    _last_balance.update({'ts': 0.0, 'balance': None, 'regular_balance': None, 'promo_balance': None})
    _autoreg_cache.update({'ts': 0.0, 'groups': [], 'items': []})
    _rental_cache.update({'ts': 0.0, 'items': []})
    _cape_cache.update({'ts': 0.0, 'items': []})
    _gift_stock_cache.update({'ts': 0.0})


def _service_meta(service_type: Any) -> Dict[str, Any]:
    st = str(service_type or 'boost').lower()
    return SERVICE_TYPES.get(st, SERVICE_TYPES['boost'])


def _service_icon(service_type: Any) -> str:
    return str(_service_meta(service_type).get('icon') or '📦')


def _service_label(service_type: Any) -> str:
    return str(_service_meta(service_type).get('label') or 'SteamSMM')


def _normalize_binding(raw: Any) -> Dict[str, Any]:
    b = dict(raw) if isinstance(raw, dict) else {}
    stype = str(b.get('service_type') or 'boost').lower()
    if stype not in SERVICE_TYPES:
        stype = 'boost'
    b['service_type'] = stype
    b['enabled'] = bool(b.get('enabled', True))
    b['lot_name'] = str(b.get('lot_name') or '')
    b['product_title'] = str(b.get('product_title') or '')
    try:
        b['qty_per_unit'] = max(1, int(b.get('qty_per_unit', 1) or 1))
    except Exception:
        b['qty_per_unit'] = 1

    if stype == 'boost':
        act = str(b.get('action_type') or 'comment').lower()
        if act not in BOOST_ACTIONS:
            act = 'comment'
        b['action_type'] = act
        b['qty_per_unit'] = max(10, min(2000, int(b['qty_per_unit'])))
        if act == 'comment_premium':
            var = str(b.get('comment_variant') or 'random').lower()
            b['comment_variant'] = var if var in COMMENT_VARIANTS else 'random'
            try:
                dmin = max(5, min(720, int(b.get('delay_min_minutes', 5) or 5)))
            except Exception:
                dmin = 5
            try:
                dmax = max(dmin, min(720, int(b.get('delay_max_minutes', 720) or 720)))
            except Exception:
                dmax = 720
            b['delay_min_minutes'] = dmin
            b['delay_max_minutes'] = dmax
        if not b['product_title']:
            b['product_title'] = BOOST_ACTIONS[act]['title']
    elif stype == 'reward_pack':
        b['action_type'] = 'reward_pack'
        b['qty_per_unit'] = max(1, min(2000, int(b['qty_per_unit'])))
        if not b['product_title']:
            b['product_title'] = 'Награды Steam'
    elif stype == 'commend_cs2':
        for k, default in (('friendly', 15), ('teacher', 15), ('leader', 15)):
            try:
                b[k] = max(0, min(7500, int(b.get(k, default) if b.get(k) is not None else default)))
            except Exception:
                b[k] = default
        if max(b['friendly'], b['teacher'], b['leader']) < 15:
            b['friendly'] = max(15, b['friendly'])
        b['qty_per_unit'] = 1
        if not b['product_title']:
            b['product_title'] = f"Похвала CS2 ({b['friendly']}/{b['teacher']}/{b['leader']})"
    elif stype == 'autoreg':
        try:
            b['category_id'] = int(b.get('category_id') or 0)
        except Exception:
            b['category_id'] = 0
        b['region'] = str(b.get('region') or '')
    elif stype == 'rental':
        try:
            b['product_id'] = int(b.get('product_id') or 0)
        except Exception:
            b['product_id'] = 0
        try:
            b['duration_hours'] = max(1, int(b.get('duration_hours', 24) or 24))
        except Exception:
            b['duration_hours'] = 24
        b['qty_per_unit'] = 1
    elif stype == 'minecraft_cape':
        b['cape_type'] = str(b.get('cape_type') or '').strip().lower()
        try:
            b['category_id'] = int(b.get('category_id') or 0)
        except Exception:
            b['category_id'] = 0
    elif stype == 'steam_gift':
        try:
            b['sub_id'] = int(b.get('sub_id') or 0)
        except Exception:
            b['sub_id'] = 0
        try:
            b['service_id'] = int(b.get('service_id') or STEAM_GIFT_DEFAULT_SERVICE_ID)
        except Exception:
            b['service_id'] = STEAM_GIFT_DEFAULT_SERVICE_ID
        b['region'] = str(b.get('region') or 'ru').strip().lower()
        b['gift_name'] = str(b.get('gift_name') or 'Подарок').strip() or 'Подарок'
        b['gift_description'] = str(b.get('gift_description') or '').strip()
        b['qty_per_unit'] = 1
    elif stype == 'database':
        b['database_id'] = str(b.get('database_id') or '').strip()
    try:
        tn = int(b.get('tag_num') or 0)
        if tn > 0:
            b['tag_num'] = tn
    except Exception:
        pass
    return b


def _next_tag_num_locked() -> int:
    used = set()
    for val in _bindings.values():
        if isinstance(val, dict):
            try:
                tn = int(val.get('tag_num') or 0)
                if tn > 0:
                    used.add(tn)
            except Exception:
                pass
    n = 1
    while n in used:
        n += 1
    return n


def _ensure_binding_tag_num(lot_id: str) -> int:
    lot_id = str(lot_id)
    with _bindings_lock:
        b = _bindings.get(lot_id)
        if not isinstance(b, dict):
            return 0
        try:
            tn = int(b.get('tag_num') or 0)
            if tn > 0:
                return tn
        except Exception:
            pass
        tn = _next_tag_num_locked()
        b['tag_num'] = tn
        _save_bindings()
        return tn


def _normalize_bindings(raw: Any) -> Dict[str, Dict[str, Any]]:
    if not isinstance(raw, dict):
        return {}
    out = {str(k): _normalize_binding(v) for k, v in raw.items() if str(k).isdigit()}
    used = {int(v['tag_num']) for v in out.values() if isinstance(v.get('tag_num'), int) and v['tag_num'] > 0}
    nxt = 1
    for v in out.values():
        if not (isinstance(v.get('tag_num'), int) and v['tag_num'] > 0):
            while nxt in used:
                nxt += 1
            v['tag_num'] = nxt
            used.add(nxt)
            nxt += 1
    return out


def _save_bindings() -> None:
    with _bindings_lock:
        save_json(BINDINGS_FILE, _bindings)


def _binding_tag_str(lot_id: str, binding: Optional[Dict[str, Any]] = None) -> str:
    tn = 0
    if isinstance(binding, dict):
        try:
            tn = int(binding.get('tag_num') or 0)
        except Exception:
            tn = 0
    if tn <= 0:
        tn = _ensure_binding_tag_num(str(lot_id))
    return f'smm:{tn}' if tn > 0 else f'smm:{lot_id}'


def _binding_tag_ref(binding: Dict[str, Any]) -> str:
    tn = binding.get('tag_num')
    if isinstance(tn, int) and tn > 0:
        return str(tn)
    st = str(binding.get('service_type') or 'boost')
    if st == 'boost':
        return f"boost-{binding.get('action_type', 'comment')}"
    if st == 'reward_pack':
        return 'reward'
    if st == 'commend_cs2':
        return f"cs2-{binding.get('friendly', 0)}-{binding.get('teacher', 0)}-{binding.get('leader', 0)}"
    if st == 'autoreg':
        return f"autoreg-{binding.get('category_id', 0)}"
    if st == 'rental':
        return f"rent-{binding.get('product_id', 0)}-{binding.get('duration_hours', 24)}h"
    if st == 'minecraft_cape':
        ref = binding.get('cape_type') or binding.get('category_id') or 'cape'
        return f'cape-{ref}'
    if st == 'steam_gift':
        return f"gift-{binding.get('sub_id', 0)}-{binding.get('region', 'ru')}"
    if st == 'database':
        return f"db-{binding.get('database_id', '0')}"
    return st


def _prune_processed_locked() -> None:
    now = time.time()
    cutoff = now - PROCESSED_RETENTION_SEC
    for k in [oid for oid, ts in list(_processed.items()) if float(ts or 0) < cutoff]:
        _processed.pop(k, None)
    if len(_processed) > PROCESSED_MAX_ITEMS:
        for k in sorted(_processed, key=lambda x: float(_processed.get(x) or 0))[:len(_processed) - PROCESSED_MAX_ITEMS]:
            _processed.pop(k, None)


def _order_error_hold(od: Optional[Dict[str, Any]]) -> bool:
    if not isinstance(od, dict):
        return False
    return bool(od.get('error_hold') or od.get('step') == 'manual_check')


def _save_orders_state() -> None:
    with _orders_lock:
        save_json(PENDING_FILE, _pending)
        save_json(PROCESSED_FILE, _processed)


def _save_rentals() -> None:
    with _rentals_lock:
        save_json(RENTALS_FILE, _rentals)


def _append_order_log(entry: Dict[str, Any]) -> None:
    with _orders_lock:
        log_rows = load_json(ORDER_LOG_FILE, [])
        if not isinstance(log_rows, list):
            log_rows = []
        log_rows.append(entry)
        if len(log_rows) > 500:
            log_rows = log_rows[-500:]
        save_json(ORDER_LOG_FILE, log_rows)


def _load_stats() -> Dict[str, Any]:
    with _stats_lock:
        st = load_json(STATS_FILE, dict(DEFAULT_STATS))
        if not isinstance(st, dict):
            st = dict(DEFAULT_STATS)
        for k, v in DEFAULT_STATS.items():
            st.setdefault(k, dict(v) if isinstance(v, dict) else v)
        return st


def _record_sale(item_key: str, title: str, qty: int, revenue_rub: float, cost_rub: float, service_type: str = 'boost') -> None:
    with _stats_lock:
        st = _load_stats()
        st['total_orders'] = int(st.get('total_orders', 0)) + 1
        st['total_qty'] = int(st.get('total_qty', 0)) + int(qty)
        st['total_revenue_rub'] = round(float(st.get('total_revenue_rub', 0.0)) + float(revenue_rub or 0.0), 2)
        st['total_cost_rub'] = round(float(st.get('total_cost_rub', 0.0)) + float(cost_rub or 0.0), 2)
        st['last_order_at'] = _now_str()
        items = st.setdefault('items', {})
        row = items.setdefault(str(item_key), {
            'title': title,
            'service_type': service_type,
            'orders': 0,
            'qty': 0,
            'revenue_rub': 0.0,
            'cost_rub': 0.0,
        })
        row['title'] = title or row.get('title', '')
        row['service_type'] = service_type
        row['orders'] = int(row.get('orders', 0)) + 1
        row['qty'] = int(row.get('qty', 0)) + int(qty)
        row['revenue_rub'] = round(float(row.get('revenue_rub', 0.0)) + float(revenue_rub or 0.0), 2)
        row['cost_rub'] = round(float(row.get('cost_rub', 0.0)) + float(cost_rub or 0.0), 2)
        save_json(STATS_FILE, st)


def _record_fail() -> None:
    with _stats_lock:
        st = _load_stats()
        st['total_failed'] = int(st.get('total_failed', 0)) + 1
        save_json(STATS_FILE, st)


def _save_auto_disabled() -> None:
    save_json(AUTO_DISABLED_FILE, _auto_disabled)


def _database_inventory_path(database_id: str) -> Path:
    safe = re.sub(r'[^a-zA-Z0-9_-]', '', str(database_id or ''))
    if not safe:
        raise ValueError('Некорректный ID базы')
    return Path(DATABASES_DIR) / f'{safe}.json'


def _load_databases_meta() -> Dict[str, Any]:
    with _database_lock:
        raw = load_json(DATABASES_META_FILE, {'schema': 1, 'databases': []})
        if not isinstance(raw, dict) or not isinstance(raw.get('databases'), list):
            raw = {'schema': 1, 'databases': []}
        clean = []
        for item in raw['databases']:
            if not isinstance(item, dict) or not str(item.get('id') or '').strip():
                continue
            row = dict(item)
            row['id'] = str(row['id']).strip()
            row['name'] = str(row.get('name') or f"База {row['id']}")[:80]
            row['category_id'] = int(row.get('category_id') or 0)
            row['product_title'] = str(row.get('product_title') or 'Ручная база')[:160]
            row['total_added'] = int(row.get('total_added') or 0)
            row['total_sold'] = int(row.get('total_sold') or 0)
            row['created_at'] = str(row.get('created_at') or _now_str())
            row['updated_at'] = str(row.get('updated_at') or row['created_at'])
            clean.append(row)
        normalized = {'schema': 1, 'databases': clean}
        if normalized != raw or not Path(DATABASES_META_FILE).exists():
            save_json(DATABASES_META_FILE, normalized)
        return normalized


def _save_databases_meta(value: Dict[str, Any]) -> None:
    with _database_lock:
        save_json(DATABASES_META_FILE, {'schema': 1, 'databases': list(value.get('databases', []))})


def _database_by_id(database_id: str) -> Optional[Dict[str, Any]]:
    for item in _load_databases_meta()['databases']:
        if str(item.get('id')) == str(database_id):
            return dict(item)
    return None


def _empty_database_inventory() -> Dict[str, Any]:
    return {'available': [], 'reserved': {}, 'history': []}


def _load_database_inventory(database_id: str) -> Dict[str, Any]:
    with _database_lock:
        path = _database_inventory_path(database_id)
        if not path.exists():
            return _empty_database_inventory()
        raw = _raw_json(path, dict)
        if raw is None:
            raw = _raw_json(Path(str(path) + '.bak'), dict)
        if raw is None:
            raise ValueError('Файл базы повреждён')
        available = raw.get('available') if isinstance(raw.get('available'), list) else []
        reserved = raw.get('reserved') if isinstance(raw.get('reserved'), dict) else {}
        history = raw.get('history') if isinstance(raw.get('history'), list) else []
        clean_reserved = {}
        for oid, vals in reserved.items():
            if isinstance(vals, list):
                clean_reserved[str(oid)] = [str(v) for v in vals if str(v)]
        return {
            'available': [str(v) for v in available if str(v)],
            'reserved': clean_reserved,
            'history': [x for x in history[-100:] if isinstance(x, dict)],
        }


def _save_database_inventory(database_id: str, value: Dict[str, Any]) -> None:
    with _database_lock:
        payload = {
            'available': [str(v) for v in value.get('available', []) if str(v)],
            'reserved': {str(k): [str(v) for v in vals if str(v)] for k, vals in (value.get('reserved') or {}).items() if isinstance(vals, list)},
            'history': [x for x in (value.get('history') or [])[-100:] if isinstance(x, dict)],
        }
        save_json(str(_database_inventory_path(database_id)), payload)


def _validate_database_name(name: str, ignore_id: str = '') -> str:
    clean = re.sub(r'\s+', ' ', str(name or '')).strip()[:80]
    if len(clean) < 2:
        raise ValueError('Название базы должно быть от 2 до 80 символов')
    for item in _load_databases_meta()['databases']:
        if str(item.get('id')) != str(ignore_id) and str(item.get('name', '')).casefold() == clean.casefold():
            raise ValueError('База с таким названием уже существует')
    return clean


def _create_database(name: str, category_id: int = 0, product_title: str = 'Ручная база') -> Dict[str, Any]:
    with _database_lock:
        clean = _validate_database_name(name)
        meta = _load_databases_meta()
        database_id = uuid.uuid4().hex[:12]
        now = _now_str()
        item = {
            'id': database_id,
            'name': clean,
            'category_id': max(0, int(category_id or 0)),
            'product_title': str(product_title or 'Ручная база')[:160],
            'created_at': now,
            'updated_at': now,
            'total_added': 0,
            'total_sold': 0,
        }
        _save_database_inventory(database_id, _empty_database_inventory())
        meta['databases'].append(item)
        _save_databases_meta(meta)
        return dict(item)


def _rename_database(database_id: str, name: str) -> Dict[str, Any]:
    with _database_lock:
        clean = _validate_database_name(name, database_id)
        meta = _load_databases_meta()
        for item in meta['databases']:
            if str(item.get('id')) == str(database_id):
                item['name'] = clean
                item['updated_at'] = _now_str()
                _save_databases_meta(meta)
                return dict(item)
    raise ValueError('База не найдена')


def _database_references(database_id: str) -> List[str]:
    with _bindings_lock:
        return [
            str(lot_id) for lot_id, b in _bindings.items()
            if str(b.get('service_type') or '') == 'database' and str(b.get('database_id') or '') == str(database_id)
        ]


def _database_stock(database_id: str) -> int:
    try:
        return len(_load_database_inventory(database_id).get('available', []))
    except Exception:
        return 0


def _database_reserved_count(database_id: str) -> int:
    try:
        inv = _load_database_inventory(database_id)
        return sum(len(v) for v in inv.get('reserved', {}).values())
    except Exception:
        return 0


def _clear_database_accounts(database_id: str) -> int:
    with _database_lock:
        inv = _load_database_inventory(database_id)
        removed = len(inv.get('available', []))
        inv['available'] = []
        inv['history'].append({'ts': _now_str(), 'event': 'clear_accounts', 'qty': removed})
        _save_database_inventory(database_id, inv)
        return removed


def _clear_database_history(database_id: str) -> None:
    with _database_lock:
        inv = _load_database_inventory(database_id)
        inv['history'] = []
        _save_database_inventory(database_id, inv)


def _delete_database(database_id: str) -> bool:
    refs = _database_references(database_id)
    if refs:
        raise ValueError('База используется лотами: ' + ', '.join(refs[:10]))
    reserved = _database_reserved_count(database_id)
    if reserved:
        raise ValueError(f'В базе есть зарезервированные аккаунты: {reserved}')
    with _orders_lock:
        pending_refs = [str(oid) for oid, od in _pending.items() if str(od.get('binding', {}).get('database_id') or '') == str(database_id)]
    if pending_refs:
        raise ValueError('База используется активными заказами: ' + ', '.join(pending_refs[:10]))
    with _database_lock:
        meta = _load_databases_meta()
        before = len(meta['databases'])
        meta['databases'] = [x for x in meta['databases'] if str(x.get('id')) != str(database_id)]
        if len(meta['databases']) == before:
            return False
        _save_databases_meta(meta)
        path = _database_inventory_path(database_id)
        for p in (path, Path(str(path) + '.bak')):
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
        return True


def _import_database_items(database_id: str, values: List[str], source: str = 'manual_text') -> Dict[str, Any]:
    db = _database_by_id(database_id)
    if not db:
        raise ValueError('База не найдена')
    with _database_lock:
        inv = _load_database_inventory(database_id)
        existing = set(inv.get('available', []))
        for rv in inv.get('reserved', {}).values():
            existing.update(str(v) for v in rv if str(v))
        added = []
        skipped = 0
        for raw in values:
            val = str(raw or '').strip().lstrip('\ufeff')
            if not val or val in existing:
                skipped += 1
                continue
            existing.add(val)
            added.append(val)
        if added:
            inv['available'].extend(added)
            inv['history'].append({'ts': _now_str(), 'event': 'import', 'source': str(source)[:40], 'qty': len(added), 'skipped': skipped})
            _save_database_inventory(database_id, inv)
            meta = _load_databases_meta()
            for item in meta['databases']:
                if str(item.get('id')) == str(database_id):
                    item['total_added'] = int(item.get('total_added') or 0) + len(added)
                    item['updated_at'] = _now_str()
                    break
            _save_databases_meta(meta)
        return {'ok': True, 'added': len(added), 'skipped': skipped, 'available': len(inv.get('available', []))}


def _reserve_database_items(database_id: str, order_id: str, qty: int) -> List[str]:
    if not _database_by_id(database_id):
        raise SteamSMMApiError('DATABASE_MISSING', 'Локальная база аккаунтов не найдена', 404)
    with _database_lock:
        inv = _load_database_inventory(database_id)
        key = str(order_id)
        if inv['reserved'].get(key):
            return list(inv['reserved'][key])
        need = max(1, int(qty))
        if len(inv['available']) < need:
            raise SteamSMMApiError('DATABASE_STOCK', f'В базе доступно {len(inv["available"])} шт., требуется {need} шт.', 409)
        vals = list(inv['available'][:need])
        inv['available'] = inv['available'][need:]
        inv['reserved'][key] = vals
        inv['history'].append({'ts': _now_str(), 'event': 'reserve', 'order_id': key, 'qty': len(vals)})
        _save_database_inventory(database_id, inv)
        return vals


def _commit_database_reservation(database_id: str, order_id: str) -> int:
    with _database_lock:
        inv = _load_database_inventory(database_id)
        vals = list(inv['reserved'].pop(str(order_id), []) or [])
        if not vals:
            return 0
        inv['history'].append({'ts': _now_str(), 'event': 'sold', 'order_id': str(order_id), 'qty': len(vals)})
        _save_database_inventory(database_id, inv)
        meta = _load_databases_meta()
        for item in meta['databases']:
            if str(item.get('id')) == str(database_id):
                item['total_sold'] = int(item.get('total_sold') or 0) + len(vals)
                item['updated_at'] = _now_str()
                break
        _save_databases_meta(meta)
        return len(vals)


def _release_database_reservation(database_id: str, order_id: str) -> int:
    with _database_lock:
        inv = _load_database_inventory(database_id)
        vals = list(inv['reserved'].pop(str(order_id), []) or [])
        if not vals:
            return 0
        inv['available'] = vals + list(inv.get('available', []))
        inv['history'].append({'ts': _now_str(), 'event': 'release', 'order_id': str(order_id), 'qty': len(vals)})
        _save_database_inventory(database_id, inv)
        return len(vals)


def _send_database_export(chat_id, database_id: str) -> bool:
    db = _database_by_id(database_id)
    if not db:
        return False
    values = _load_database_inventory(database_id).get('available', [])
    if not values:
        return False
    Path(BACKUPS_DIR).mkdir(parents=True, exist_ok=True)
    safe_name = re.sub(r'[^A-Za-z0-9_-]', '_', str(db.get('name') or 'database'))[:40] or 'database'
    path = Path(BACKUPS_DIR) / f'{safe_name}-{database_id}-{int(time.time() * 1000)}.txt'
    try:
        path.write_text('\n'.join(str(v) for v in values) + '\n', encoding='utf-8')
        return _send_document(chat_id, str(path), f"🗃 {_esc(db['name'])} · доступно {len(values)}")
    finally:
        try:
            path.unlink(missing_ok=True)
        except Exception:
            pass


def _replenish_database_from_autoreg(database_id: str, qty: int) -> Dict[str, Any]:
    db = _database_by_id(database_id)
    if not db:
        raise ValueError('База не найдена')
    cid = int(db.get('category_id') or 0)
    if cid <= 0:
        raise ValueError('К этой базе не привязана категория авторегов SteamSMM')
    client = _get_client()
    if not client:
        raise SteamSMMApiError('NO_API_KEY', 'API-ключ SteamSMM не задан', 401)
    res = client.autoreg_create(cid, max(1, int(qty)))
    accounts = res.get('accounts')
    if not isinstance(accounts, list) or not accounts:
        raw_txt = str(res.get('accounts_text') or '').strip()
        accounts = [ln.strip() for ln in raw_txt.splitlines() if ln.strip()]
    if not accounts:
        raise SteamSMMApiError('AUTOREG_FAILED', 'SteamSMM не вернул аккаунты', 200)
    imp = _import_database_items(database_id, accounts, source='steamsmm_api')
    cost = _parse_price(res.get('cost', res.get('total_cost', 0.0)))
    return {
        'added': imp['added'],
        'skipped': imp['skipped'],
        'available': imp['available'],
        'cost_rub': cost,
        'warning': str(res.get('warning') or ''),
    }


def _persistent_backup_files() -> List[Tuple[Path, str]]:
    base = Path(STORAGE_DIR)
    files: List[Tuple[Path, str]] = []
    for name in _STORAGE_TYPES:
        p = base / name
        if p.exists() and p.is_file():
            files.append((p, name))
    db_dir = Path(DATABASES_DIR)
    if db_dir.exists() and db_dir.is_dir():
        for p in sorted(db_dir.glob('*.json')):
            if p.is_file():
                files.append((p, f'databases/{p.name}'))
    return files


def _create_config_backup(prefix: str = 'backup') -> Path:
    with _maintenance_lock:
        _ensure_storage_layout()
        stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
        out = Path(BACKUPS_DIR) / f'steamsmm-{prefix}-{stamp}.zip'
        with zipfile.ZipFile(out, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
            for src, arcname in _persistent_backup_files():
                zf.write(src, arcname=arcname)
        return out


def _validate_backup_archive(archive_path: Path) -> List[str]:
    with zipfile.ZipFile(archive_path, 'r') as zf:
        names = [n for n in zf.namelist() if not n.endswith('/')]
        if not names:
            raise ValueError('Архив пуст')
        valid = []
        for name in names:
            if '..' in name or name.startswith('/') or name.startswith('\\'):
                raise ValueError(f'Небезопасный путь в архиве: {name}')
            if name in _STORAGE_TYPES:
                parsed = json.loads(zf.read(name).decode('utf-8'))
                if not isinstance(parsed, _STORAGE_TYPES[name]):
                    raise ValueError(f'Неверная структура файла {name}')
                valid.append(name)
            elif name.startswith('databases/') and name.endswith('.json') and name.count('/') == 1:
                parsed = json.loads(zf.read(name).decode('utf-8'))
                if not isinstance(parsed, dict):
                    raise ValueError(f'Неверная структура файла {name}')
                valid.append(name)
        if not valid:
            raise ValueError('В архиве не найдено файлов конфигурации SteamSMM')
        return valid


def _restore_backup_archive(archive_path: Path) -> Dict[str, Any]:
    global _config, _bindings, _pending, _processed, _rentals
    with _maintenance_lock:
        valid = _validate_backup_archive(archive_path)
        pre_backup = _create_config_backup('pre-import')
        restored = 0
        with zipfile.ZipFile(archive_path, 'r') as zf:
            for name in valid:
                data = json.loads(zf.read(name).decode('utf-8'))
                _atomic_write_json(Path(STORAGE_DIR) / name, data)
                restored += 1
        with _config_lock:
            cfg = load_json(CONFIG_FILE, {})
            _config = dict(DEFAULT_CONFIG)
            _config['buyer_messages'] = dict(DEFAULT_BUYER_MESSAGES)
            if isinstance(cfg, dict):
                _config.update({k: v for k, v in cfg.items() if k in DEFAULT_CONFIG})
                msgs = dict(DEFAULT_BUYER_MESSAGES)
                if isinstance(cfg.get('buyer_messages'), dict):
                    msgs.update({str(k): str(v) for k, v in cfg['buyer_messages'].items() if k in msgs})
                _config['buyer_messages'] = msgs
        with _bindings_lock:
            _bindings = _normalize_bindings(load_json(BINDINGS_FILE, {}))
        with _orders_lock:
            p = load_json(PENDING_FILE, {})
            _pending = p if isinstance(p, dict) else {}
            pr = load_json(PROCESSED_FILE, {})
            _processed = pr if isinstance(pr, dict) else {}
        with _rentals_lock:
            rt = load_json(RENTALS_FILE, {})
            _rentals = rt if isinstance(rt, dict) else {}
        ad = load_json(AUTO_DISABLED_FILE, {})
        _auto_disabled.clear()
        if isinstance(ad, dict):
            _auto_disabled.update(ad)
        _reset_api_runtime()
        return {'restored': restored, 'pre_backup': pre_backup.name}


def _check_restore_storage() -> List[str]:
    report = []
    defaults: Dict[str, Any] = {
        'settings.json': dict(DEFAULT_CONFIG),
        'bindings.json': {},
        'pending_orders.json': {},
        'processed_orders.json': {},
        'order_log.json': [],
        'stats.json': dict(DEFAULT_STATS),
        'auto_disabled_lots.json': {},
        'rentals.json': {},
        'databases.json': {'schema': 1, 'databases': []},
    }
    for name, expected in _STORAGE_TYPES.items():
        path = Path(STORAGE_DIR) / name
        if _raw_json(path, expected) is not None:
            report.append(f'✅ {name}')
        else:
            restored = _raw_json(Path(str(path) + '.bak'), expected)
            if restored is not None:
                _atomic_write_json(path, restored)
                report.append(f'♻️ {name} (восстановлен из .bak)')
            else:
                _atomic_write_json(path, defaults[name])
                report.append(f'🆕 {name} (пересоздан)')
    return report


class SteamSMMApiError(Exception):
    def __init__(self, code: str, message: str = '', http_status: int = 0, payload: Any = None):
        self.code = str(code or 'API_ERROR')
        self.message = str(message or code or 'Ошибка SteamSMM API')
        self.http_status = int(http_status or 0)
        self.payload = payload
        super().__init__(self.message)


class SteamSMMNetworkError(Exception):
    pass


ERROR_HUMAN: Dict[str, str] = {
    'NO_API_KEY': 'API-токен SteamSMM не задан в настройках плагина',
    'UNAUTHORIZED': 'API-токен SteamSMM отсутствует, недействителен или истёк (HTTP 401)',
    'INVALID_TOKEN': 'API-токен SteamSMM недействителен - проверьте или перевыпустите его в личном кабинете',
    'INSUFFICIENT_BALANCE': 'Недостаточно средств на подходящем балансе SteamSMM (HTTP 402)',
    'PRODUCT_NOT_FOUND': 'Товар / игра не найдены или недоступны в SteamSMM',
    'INVALID_DURATION': 'Неверный срок аренды (часы)',
    'NO_STOCK': 'Нет свободных аккаунтов / товара в наличии',
    'OUT_OF_STOCK': 'Товар закончился в SteamSMM или не хватает остатка',
    'IDEMPOTENCY_CONFLICT': 'Ключ идемпотентности уже использован с другими параметрами',
    'INVALID_IDEMPOTENCY_KEY': 'Некорректный ключ идемпотентности',
    'EXTENSION_IN_PROGRESS': 'Уже выполняется другое продление аренды',
    'EXTENSION_CONFLICT': 'Конфликт продления аренды - повторите запрос с тем же ключом',
    'EXTENSION_REJECTED': 'Продление аренды отклонено',
    'RENTAL_REJECTED': 'Аренда отклонена системой SteamSMM',
    'CREDENTIALS_UNAVAILABLE': 'Данные доступа к аренде недоступны или аренда завершена',
    'RENTAL_ENDED': 'Срок аренды завершён',
    'RATE_LIMITED': 'Слишком частые запросы (лимит Steam Guard / API) - подождите немного',
    'CONFLICT': 'Конфликт состояния (например, игрок не на сервере CS2 или уже есть активный заказ)',
    'NOT_FOUND': 'Заказ или товар не найден в SteamSMM (HTTP 404)',
    'BAD_REQUEST': 'Неверные параметры запроса к SteamSMM API (HTTP 400)',
    'SERVER_ERROR': 'Временная ошибка сервера SteamSMM (5xx) - повторите позже',
    'LOSS_BLOCK': 'Цена продажи на FunPay ниже закупки (защита от убытка)',
    'QTY_LIMIT': 'Превышен лимит количества в одном заказе',
    'ORDER_FAILED': 'Заказ завершился ошибкой на стороне SteamSMM',
    'ORDER_REFUNDED': 'Заказ отменён / возвращён на стороне SteamSMM',
    'DATABASE_STOCK': 'В локальной базе недостаточно аккаунтов',
    'DATABASE_MISSING': 'Локальная база аккаунтов не найдена или удалена',
}

REFUNDABLE_ERRORS = {
    'INSUFFICIENT_BALANCE', 'NO_STOCK', 'OUT_OF_STOCK', 'PRODUCT_NOT_FOUND',
    'LOSS_BLOCK', 'QTY_LIMIT', 'RENTAL_REJECTED', 'ORDER_FAILED', 'ORDER_REFUNDED',
    'DATABASE_STOCK', 'DATABASE_MISSING',
}


def _error_human(err: Exception) -> str:
    if isinstance(err, SteamSMMApiError):
        base = ERROR_HUMAN.get(err.code)
        if base:
            if err.message and err.message.lower() not in base.lower() and err.message != err.code:
                return f'{base}: {err.message}'
            return base
        return err.message or err.code
    return str(err)


class SteamSMMClient:
    def __init__(self, api_token: str, base_url: str = STEAMSMM_DEFAULT_BASE_URL, proxy: str = ''):
        self.api_token = str(api_token or '').strip()
        self.base_url = str(base_url or STEAMSMM_DEFAULT_BASE_URL).strip().rstrip('/')
        self.proxies = _proxy_dict(proxy)
        self.session = requests.Session()
        self.session.headers.update({
            'Accept': 'application/json',
            'User-Agent': f'FunPayCardinal-AutoSteamSMM/{VERSION}',
        })
        if self.api_token:
            self.session.headers['Authorization'] = f'Bearer {self.api_token}'

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        json_body: Optional[Dict[str, Any]] = None,
        timeout: Tuple[float, float] = (10.0, 35.0),
        allow_statuses: Tuple[int, ...] = (200, 201),
        stream_json: bool = False,
    ) -> Tuple[int, Any]:
        if not self.api_token:
            raise SteamSMMApiError('NO_API_KEY', 'API-токен не настроен', 401)
        url = f"{self.base_url}/{path.lstrip('/')}"
        headers = {'Accept': 'application/json', 'Authorization': f'Bearer {self.api_token}'}
        if json_body is not None:
            headers['Content-Type'] = 'application/json'
        if stream_json:
            headers['Accept-Encoding'] = 'gzip, deflate'

        try:
            resp = self.session.request(
                method.upper(),
                url,
                params=params,
                json=json_body,
                headers=headers,
                proxies=self.proxies,
                timeout=timeout,
                stream=stream_json,
            )
        except requests.RequestException as e:
            raise SteamSMMNetworkError(f'Сетевая ошибка SteamSMM: {e}') from e

        status = resp.status_code
        payload: Any = None
        raw_bytes = b''
        try:
            if stream_json:
                chunks = []
                for ch in resp.iter_content(chunk_size=131072):
                    if ch:
                        chunks.append(ch)
                raw_bytes = b''.join(chunks)
                if raw_bytes[:2] == b'\x1f\x8b':
                    raw_bytes = gzip.decompress(raw_bytes)
                text = raw_bytes.decode('utf-8', errors='replace')
                payload = json.loads(text) if text.strip() else {}
            else:
                text = resp.text or ''
                payload = resp.json() if text.strip() else {}
        except Exception as e:
            if status in allow_statuses:
                raise SteamSMMNetworkError(f'Некорректный JSON от SteamSMM (HTTP {status}): {e}') from e
            payload = {'status': 'error', 'message': (resp.text if not stream_json else raw_bytes[:300].decode('utf-8', errors='replace'))[:300]}

        if status not in allow_statuses:
            err_code = ''
            err_msg = ''
            if isinstance(payload, dict):
                err_code = str(payload.get('code') or payload.get('error_code') or '').strip().upper()
                err_msg = str(payload.get('message') or payload.get('error') or payload.get('detail') or '').strip()
            if not err_code:
                if status == 400:
                    err_code = 'BAD_REQUEST'
                elif status == 401:
                    err_code = 'UNAUTHORIZED'
                elif status == 402:
                    err_code = 'INSUFFICIENT_BALANCE'
                elif status == 404:
                    err_code = 'NOT_FOUND'
                elif status == 409:
                    err_code = 'CONFLICT'
                elif status == 429:
                    err_code = 'RATE_LIMITED'
                elif status >= 500:
                    err_code = 'SERVER_ERROR'
                else:
                    err_code = f'HTTP_{status}'
            if status >= 500:
                raise SteamSMMNetworkError(err_msg or f'Сервер SteamSMM вернул HTTP {status}')
            raise SteamSMMApiError(err_code, err_msg or f'HTTP {status}', status, payload)

        if isinstance(payload, dict) and str(payload.get('status') or '').lower() == 'error':
            err_code = str(payload.get('code') or 'API_ERROR').strip().upper()
            err_msg = str(payload.get('message') or payload.get('error') or err_code).strip()
            raise SteamSMMApiError(err_code, err_msg, status, payload)

        return status, payload

    @staticmethod
    def _unwrap(payload: Any) -> Dict[str, Any]:
        if isinstance(payload, dict):
            if isinstance(payload.get('data'), dict):
                return payload['data']
            return payload
        return {}


    def get_balance(self) -> Dict[str, Any]:
        _, payload = self._request('GET', '/api/user/balance')
        return self._unwrap(payload)

    def get_v2_balance(self) -> Dict[str, Any]:
        _, payload = self._request('GET', '/api/v2/check_balance')
        return self._unwrap(payload)

    def get_user_stats(self) -> Dict[str, Any]:
        _, payload = self._request('GET', '/api/user/stats')
        return self._unwrap(payload)

    def list_tokens(self) -> Any:
        _, payload = self._request('GET', '/api/token/list')
        if isinstance(payload, dict) and 'data' in payload:
            return payload['data']
        return payload

    def refresh_token(self, password: Optional[str] = None) -> Dict[str, Any]:
        body: Dict[str, Any] = {}
        if password:
            body['password'] = password
        _, payload = self._request('POST', '/api/token/refresh', json_body=body)
        return self._unwrap(payload)

    def get_order_status(self, order_id: str) -> Dict[str, Any]:
        _, payload = self._request('GET', f'/api/order/status/{quote(str(order_id), safe="")}')
        return self._unwrap(payload)

    def list_orders(self, page: int = 1, per_page: int = 20, status: Optional[str] = None) -> Dict[str, Any]:
        params: Dict[str, Any] = {'page': max(1, int(page)), 'per_page': max(1, min(50, int(per_page)))}
        if status:
            params['status'] = str(status)
        _, payload = self._request('GET', '/api/order/list', params=params)
        return self._unwrap(payload)


    def get_order_price(self, action_type: str, quantity: int) -> Dict[str, Any]:
        body = {'action_type': str(action_type), 'quantity': int(quantity)}
        _, payload = self._request('POST', '/api/order/price', json_body=body)
        return self._unwrap(payload)

    def create_order(
        self,
        action_type: str,
        quantity: int,
        target_link: str,
        *,
        comment_variant: Optional[str] = None,
        delay_min_minutes: Optional[int] = None,
        delay_max_minutes: Optional[int] = None,
    ) -> Dict[str, Any]:
        body: Dict[str, Any] = {
            'action_type': str(action_type),
            'quantity': int(quantity),
            'target_link': str(target_link),
        }
        if action_type == 'comment_premium':
            if comment_variant:
                body['comment_variant'] = str(comment_variant)
            if delay_min_minutes is not None:
                body['delay_min_minutes'] = int(delay_min_minutes)
            if delay_max_minutes is not None:
                body['delay_max_minutes'] = int(delay_max_minutes)
        _, payload = self._request('POST', '/api/order/create', json_body=body)
        data = self._unwrap(payload)
        if not data.get('order_id'):
            raise SteamSMMApiError('ORDER_CREATE_FAILED', 'API не вернул order_id', 200, payload)
        return data


    def commend_check(self, target: str) -> Dict[str, Any]:
        _, payload = self._request('POST', '/api/commend/check', json_body={'target': str(target)})
        return self._unwrap(payload)

    def commend_price(self, friendly: int = 0, teacher: int = 0, leader: int = 0) -> Dict[str, Any]:
        body = {'friendly': int(friendly), 'teacher': int(teacher), 'leader': int(leader)}
        _, payload = self._request('POST', '/api/commend/price', json_body=body)
        return self._unwrap(payload)

    def commend_create(self, target: str, friendly: int = 0, teacher: int = 0, leader: int = 0) -> Dict[str, Any]:
        body = {
            'target': str(target),
            'friendly': int(friendly),
            'teacher': int(teacher),
            'leader': int(leader),
        }
        _, payload = self._request('POST', '/api/commend/create', json_body=body)
        data = self._unwrap(payload)
        if not data.get('order_id'):
            raise SteamSMMApiError('COMMEND_CREATE_FAILED', 'API не вернул order_id', 200, payload)
        return data

    def commend_status(self, order_id: str, logs_limit: int = 30) -> Dict[str, Any]:
        params = {'logs_limit': max(1, min(200, int(logs_limit)))}
        _, payload = self._request('GET', f'/api/commend/{quote(str(order_id), safe="")}', params=params)
        return self._unwrap(payload)

    def commend_cancel(self, order_id: str) -> Dict[str, Any]:
        _, payload = self._request('DELETE', f'/api/commend/{quote(str(order_id), safe="")}')
        return self._unwrap(payload)


    def get_autoreg_products(self) -> Dict[str, Any]:
        _, payload = self._request('GET', '/api/autoreg/products')
        return self._unwrap(payload)

    def autoreg_price(self, category_id: int, quantity: int) -> Dict[str, Any]:
        body = {'category_id': int(category_id), 'quantity': int(quantity)}
        _, payload = self._request('POST', '/api/autoreg/price', json_body=body)
        return self._unwrap(payload)

    def autoreg_create(self, category_id: int, quantity: int) -> Dict[str, Any]:
        body = {'category_id': int(category_id), 'quantity': int(quantity)}
        _, payload = self._request('POST', '/api/autoreg/create', json_body=body, timeout=(10.0, 60.0))
        data = self._unwrap(payload)
        if not data.get('order_id') and not data.get('accounts') and not data.get('accounts_text'):
            raise SteamSMMApiError('AUTOREG_FAILED', 'API не вернул данные аккаунтов', 200, payload)
        return data


    def get_rental_products(self) -> Dict[str, Any]:
        _, payload = self._request('GET', '/api/rentals/products')
        return self._unwrap(payload)

    def rental_calculate_price(self, product_id: int, duration_hours: int) -> Dict[str, Any]:
        body = {'product_id': int(product_id), 'duration_hours': int(duration_hours)}
        _, payload = self._request('POST', '/api/rentals/calculate-price', json_body=body)
        return self._unwrap(payload)

    def rental_rent(self, product_id: int, duration_hours: int, idempotency_key: str) -> Dict[str, Any]:
        body = {
            'product_id': int(product_id),
            'duration_hours': int(duration_hours),
            'idempotency_key': str(idempotency_key),
        }
        status, payload = self._request('POST', '/api/rentals/rent', json_body=body, allow_statuses=(200, 201), timeout=(10.0, 45.0))
        data = self._unwrap(payload)
        data['_http_status'] = status
        return data

    def rental_extend(self, rental_id: Any, duration_hours: int, idempotency_key: str) -> Dict[str, Any]:
        body = {'duration_hours': int(duration_hours), 'idempotency_key': str(idempotency_key)}
        status, payload = self._request(
            'POST',
            f'/api/rentals/{quote(str(rental_id), safe="")}/extend',
            json_body=body,
            allow_statuses=(200, 201),
            timeout=(10.0, 45.0),
        )
        data = self._unwrap(payload)
        data['_http_status'] = status
        return data

    def rental_status(self, rental_id: Any) -> Dict[str, Any]:
        _, payload = self._request('GET', f'/api/rentals/{quote(str(rental_id), safe="")}/status')
        return self._unwrap(payload)

    def rental_credentials(self, rental_id: Any) -> Dict[str, Any]:
        _, payload = self._request('GET', f'/api/rentals/{quote(str(rental_id), safe="")}/credentials')
        return self._unwrap(payload)

    def rental_guard_code(self, rental_id: Any) -> Dict[str, Any]:
        _, payload = self._request('GET', f'/api/rentals/{quote(str(rental_id), safe="")}/guard-code')
        return self._unwrap(payload)


    def get_cape_products(self) -> Dict[str, Any]:
        _, payload = self._request('GET', '/api/minecraft/capes/products')
        return self._unwrap(payload)

    def cape_price(self, quantity: int, cape_type: Optional[str] = None, category_id: Optional[int] = None) -> Dict[str, Any]:
        body: Dict[str, Any] = {'quantity': int(quantity)}
        if cape_type:
            body['cape_type'] = str(cape_type)
        elif category_id:
            body['category_id'] = int(category_id)
        _, payload = self._request('POST', '/api/minecraft/capes/price', json_body=body)
        return self._unwrap(payload)

    def cape_create(self, quantity: int, cape_type: Optional[str] = None, category_id: Optional[int] = None) -> Dict[str, Any]:
        body: Dict[str, Any] = {'quantity': int(quantity)}
        if cape_type:
            body['cape_type'] = str(cape_type)
        elif category_id:
            body['category_id'] = int(category_id)
        _, payload = self._request('POST', '/api/minecraft/capes/create', json_body=body, timeout=(10.0, 60.0))
        data = self._unwrap(payload)
        if not data.get('keys') and not data.get('keys_text') and not data.get('order_id'):
            raise SteamSMMApiError('CAPE_CREATE_FAILED', 'API не вернул ключи плащей', 200, payload)
        return data


    def gift_stock(self) -> Dict[str, Any]:
        _, payload = self._request('GET', '/api/v2/stock')
        return self._unwrap(payload)

    def gift_get_apps(self) -> Any:
        _, payload = self._request('GET', '/api/v2/steam_gift/get_apps', timeout=(15.0, 120.0), stream_json=True)
        return payload

    def gift_price(self, sub_id: int, region: str) -> Dict[str, Any]:
        body = {'sub_id': int(sub_id), 'region': str(region).lower()}
        _, payload = self._request('POST', '/api/v2/order/price', json_body=body)
        return self._unwrap(payload)

    def gift_create_order(
        self,
        service_id: int,
        custom_id: str,
        region: str,
        sub_id: int,
        friend_link: str,
        gift_name: str = 'Подарок',
        gift_description: str = '',
    ) -> Dict[str, Any]:
        body = {
            'service_id': int(service_id),
            'custom_id': str(custom_id),
            'fields': [
                {'key': 'region', 'value': str(region).lower()},
                {'key': 'sub_id', 'value': int(sub_id)},
                {'key': 'friendLink', 'value': str(friend_link)},
                {'key': 'giftName', 'value': str(gift_name or 'Подарок')},
                {'key': 'giftDescription', 'value': str(gift_description or '')},
            ],
        }
        status, payload = self._request(
            'POST',
            '/api/v2/create_order',
            json_body=body,
            allow_statuses=(200, 201, 202),
            timeout=(10.0, 60.0),
        )
        data = self._unwrap(payload)
        data['_http_status'] = status
        return data

    def gift_pay_order(self, custom_id: str) -> Dict[str, Any]:
        status, payload = self._request(
            'POST',
            '/api/v2/pay_order',
            json_body={'custom_id': str(custom_id)},
            allow_statuses=(200, 201, 202),
            timeout=(10.0, 60.0),
        )
        data = self._unwrap(payload)
        data['_http_status'] = status
        return data

    def gift_order_info(self, custom_id: str) -> Dict[str, Any]:
        _, payload = self._request('GET', f'/api/v2/order_info/{quote(str(custom_id), safe="")}')
        return self._unwrap(payload)

    def gift_check_user(self, steam_id: str) -> Dict[str, Any]:
        _, payload = self._request('POST', '/api/v2/steam/check_user', json_body={'steam_id': str(steam_id)})
        return self._unwrap(payload)


def _get_client() -> Optional[SteamSMMClient]:
    global smm_client
    token = str(cfg_get('api_token') or '').strip()
    if not token:
        smm_client = None
        return None
    base_url = str(cfg_get('base_url') or STEAMSMM_DEFAULT_BASE_URL).strip().rstrip('/')
    proxy = str(cfg_get('proxy') or '').strip()
    if (
        smm_client is None
        or smm_client.api_token != token
        or smm_client.base_url != base_url
        or smm_client.proxies != _proxy_dict(proxy)
    ):
        smm_client = SteamSMMClient(token, base_url, proxy)
    return smm_client


def _refresh_balance() -> Dict[str, Any]:
    client = _get_client()
    if not client:
        raise SteamSMMApiError('NO_API_KEY', 'API-токен SteamSMM не задан', 401)
    data = client.get_balance()
    bal = _parse_price(data.get('balance'))
    reg = _parse_price(data.get('regular_balance', bal))
    promo = _parse_price(data.get('promo_balance', 0.0))
    cur = str(data.get('currency') or 'RUB')
    _last_balance.update({
        'ts': time.time(),
        'balance': bal,
        'regular_balance': reg,
        'promo_balance': promo,
        'currency': cur,
    })
    return dict(_last_balance)


def _normalize_autoreg_catalog(data: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    groups_out: List[Dict[str, Any]] = []
    items_out: List[Dict[str, Any]] = []
    raw_groups = data.get('groups')
    if isinstance(raw_groups, dict):
        group_iter = [(str(k), v) for k, v in raw_groups.items()]
    elif isinstance(raw_groups, list):
        group_iter = [(str(g.get('title') or g.get('name') or f'Группа {i+1}'), g) for i, g in enumerate(raw_groups) if isinstance(g, dict)]
    else:
        group_iter = []
        if isinstance(data.get('items'), list):
            group_iter = [('Автореги', {'items': data['items']})]

    for gname, gval in group_iter:
        raw_items = gval.get('items', []) if isinstance(gval, dict) else (gval if isinstance(gval, list) else [])
        title = str((gval.get('title') or gval.get('name') or gname) if isinstance(gval, dict) else gname)
        g_items: List[Dict[str, Any]] = []
        for it in raw_items:
            if not isinstance(it, dict):
                continue
            cid = int(it.get('category_id') or it.get('id') or 0)
            if cid <= 0:
                continue
            norm = {
                'category_id': cid,
                'title': str(it.get('title') or it.get('name') or f'Категория #{cid}').strip(),
                'region': str(it.get('region') or '').strip(),
                'description': str(it.get('description') or '').strip(),
                'stock': int(it.get('stock') or 0),
                'min_count': max(1, int(it.get('min_count') or 1)),
                'max_count': max(1, int(it.get('max_count') or 1000)),
                'price_per_item': _parse_price(it.get('price_per_item', it.get('price'))),
                'group': title,
            }
            g_items.append(norm)
            items_out.append(norm)
        if g_items:
            groups_out.append({'title': title, 'items': g_items})
    return groups_out, items_out


def _get_autoreg_catalog(max_age: float = 60.0) -> List[Dict[str, Any]]:
    if time.time() - float(_autoreg_cache.get('ts') or 0) < max_age and _autoreg_cache.get('items'):
        return list(_autoreg_cache['items'])
    client = _get_client()
    if not client:
        return list(_autoreg_cache.get('items') or [])
    data = client.get_autoreg_products()
    groups, items = _normalize_autoreg_catalog(data)
    _autoreg_cache.update({'ts': time.time(), 'groups': groups, 'items': items})
    return list(items)


def _autoreg_by_id(category_id: int, max_age: float = 60.0) -> Optional[Dict[str, Any]]:
    for it in _get_autoreg_catalog(max_age=max_age):
        if int(it.get('category_id') or 0) == int(category_id):
            return it
    return None


def _get_rental_catalog(max_age: float = 60.0, keep_on_error: bool = True) -> List[Dict[str, Any]]:
    if time.time() - float(_rental_cache.get('ts') or 0) < max_age and _rental_cache.get('items'):
        return list(_rental_cache['items'])
    client = _get_client()
    if not client:
        return list(_rental_cache.get('items') or [])
    try:
        data = client.get_rental_products()
        raw_prods = data.get('products') or data.get('items') or []
        items: List[Dict[str, Any]] = []
        for p in raw_prods:
            if not isinstance(p, dict):
                continue
            pid = int(p.get('id') or p.get('product_id') or 0)
            if pid <= 0:
                continue
            items.append({
                'id': pid,
                'title': str(p.get('title') or p.get('name') or p.get('game') or f'Игра #{pid}').strip(),
                'price_per_hour': _parse_price(p.get('price_per_hour', p.get('price'))),
                'available_accounts': int(p.get('available_accounts') or 0),
                'next_available_at': p.get('next_available_at'),
                'min_hours': int(p.get('min_hours') or 1),
                'max_hours': int(p.get('max_hours') or 720),
                'raw': p,
            })
        items.sort(key=lambda x: (-int(x['available_accounts'] > 0), x['title'].casefold()))
        _rental_cache.update({'ts': time.time(), 'items': items})
        return list(items)
    except Exception as e:
        logger.warning(f'{LP} get_rental_products error (keeping cached stock={len(_rental_cache.get("items") or [])}): {e}')
        if keep_on_error:
            return list(_rental_cache.get('items') or [])
        raise


def _rental_by_id(product_id: int, max_age: float = 60.0) -> Optional[Dict[str, Any]]:
    for it in _get_rental_catalog(max_age=max_age, keep_on_error=True):
        if int(it.get('id') or 0) == int(product_id):
            return it
    return None


def _get_cape_catalog(max_age: float = 60.0) -> List[Dict[str, Any]]:
    if time.time() - float(_cape_cache.get('ts') or 0) < max_age and _cape_cache.get('items'):
        return list(_cape_cache['items'])
    client = _get_client()
    if not client:
        return list(_cape_cache.get('items') or [])
    data = client.get_cape_products()
    raw_items = data.get('items') or data.get('products') or []
    items: List[Dict[str, Any]] = []
    for it in raw_items:
        if not isinstance(it, dict):
            continue
        cid = int(it.get('category_id') or it.get('id') or 0)
        ctype = str(it.get('cape_type') or '').strip().lower()
        items.append({
            'category_id': cid,
            'cape_type': ctype,
            'title': str(it.get('title') or it.get('name') or (f'Плащ {ctype}' if ctype else f'Плащ #{cid}')).strip(),
            'stock': int(it.get('stock') or 0),
            'min_count': max(1, int(it.get('min_count') or 1)),
            'max_count': max(1, int(it.get('max_count') or 100)),
            'price_per_item': _parse_price(it.get('price_per_item', it.get('price'))),
        })
    _cape_cache.update({'ts': time.time(), 'items': items})
    return list(items)


def _cape_by_binding(binding: Dict[str, Any], max_age: float = 60.0) -> Optional[Dict[str, Any]]:
    ctype = str(binding.get('cape_type') or '').strip().lower()
    cid = int(binding.get('category_id') or 0)
    for it in _get_cape_catalog(max_age=max_age):
        if ctype and str(it.get('cape_type') or '').lower() == ctype:
            return it
        if cid and int(it.get('category_id') or 0) == cid:
            return it
    return None


def _get_gift_stock(max_age: float = 120.0) -> Dict[str, Any]:
    if time.time() - float(_gift_stock_cache.get('ts') or 0) < max_age and _gift_stock_cache.get('ts'):
        return dict(_gift_stock_cache)
    client = _get_client()
    if not client:
        return dict(_gift_stock_cache)
    data = client.gift_stock()
    sid = int(data.get('service_id') or data.get('id') or STEAM_GIFT_DEFAULT_SERVICE_ID)
    in_stock = int(data.get('in_stock') or 0)
    price = _parse_price(data.get('price')) if data.get('price') is not None else None
    _gift_stock_cache.update({'ts': time.time(), 'service_id': sid, 'in_stock': in_stock, 'price': price, 'raw': data})
    return dict(_gift_stock_cache)


def _normalize_gift_apps(payload: Any) -> List[Dict[str, Any]]:
    raw_list = []
    if isinstance(payload, list):
        raw_list = payload
    elif isinstance(payload, dict):
        for key in ('data', 'apps', 'games', 'items', 'packages'):
            val = payload.get(key)
            if isinstance(val, list):
                raw_list = val
                break
            if isinstance(val, dict):
                for sub_k in ('apps', 'games', 'items', 'packages'):
                    if isinstance(val.get(sub_k), list):
                        raw_list = val[sub_k]
                        break
                if raw_list:
                    break
                if all(isinstance(v, dict) for v in val.values()):
                    raw_list = list(val.values())
                    break

    by_sub: Dict[int, Dict[str, Any]] = {}

    def _add_offer(sub_id: int, title: str, app_id: Any, region: str, price: Any) -> None:
        if sub_id <= 0:
            return
        reg = str(region or '').strip().lower()
        p = _parse_price(price)
        if not reg or p <= 0:
            return
        entry = by_sub.setdefault(sub_id, {
            'sub_id': sub_id,
            'app_id': int(app_id) if str(app_id or '').isdigit() else 0,
            'title': str(title or f'Sub #{sub_id}').strip()[:140],
            'regions': {},
        })
        if title and (not entry['title'] or entry['title'].startswith('Sub #')):
            entry['title'] = str(title).strip()[:140]
        prev = entry['regions'].get(reg)
        if prev is None or p < prev:
            entry['regions'][reg] = round(p, 2)

    for item in raw_list:
        if not isinstance(item, dict):
            continue
        game_title = str(item.get('name') or item.get('title') or item.get('app_name') or '').strip()
        app_id = item.get('app_id') or item.get('appid') or item.get('id') or 0

        pkgs = item.get('packages') or item.get('subs') or item.get('sub_ids') or item.get('offers')
        if isinstance(pkgs, list):
            for pkg in pkgs:
                if not isinstance(pkg, dict):
                    continue
                sid = int(pkg.get('sub_id') or pkg.get('id') or 0)
                pname = str(pkg.get('name') or pkg.get('title') or game_title or f'Sub #{sid}').strip()
                if game_title and pname and game_title.lower() not in pname.lower():
                    full_title = f'{game_title} - {pname}'
                else:
                    full_title = pname or game_title
                regs = pkg.get('regions') or pkg.get('prices')
                if isinstance(regs, dict):
                    for rcode, rval in regs.items():
                        rprice = rval.get('price') if isinstance(rval, dict) else rval
                        _add_offer(sid, full_title, app_id, str(rcode), rprice)
                elif isinstance(regs, list):
                    for ritem in regs:
                        if isinstance(ritem, dict):
                            rcode = ritem.get('region') or ritem.get('code') or ritem.get('country')
                            rprice = ritem.get('price') or ritem.get('price_rub') or ritem.get('amount')
                            _add_offer(sid, full_title, app_id, str(rcode or ''), rprice)
                elif pkg.get('region') and (pkg.get('price') is not None or pkg.get('price_rub') is not None):
                    _add_offer(sid, full_title, app_id, str(pkg['region']), pkg.get('price', pkg.get('price_rub')))
            continue

        sid = int(item.get('sub_id') or 0)
        if sid > 0:
            regs = item.get('regions') or item.get('prices')
            if isinstance(regs, dict):
                for rcode, rval in regs.items():
                    rprice = rval.get('price') if isinstance(rval, dict) else rval
                    _add_offer(sid, game_title, app_id, str(rcode), rprice)
            elif isinstance(regs, list):
                for ritem in regs:
                    if isinstance(ritem, dict):
                        rcode = ritem.get('region') or ritem.get('code') or ritem.get('country')
                        rprice = ritem.get('price') or ritem.get('price_rub') or ritem.get('amount')
                        _add_offer(sid, game_title, app_id, str(rcode or ''), rprice)
            elif item.get('region') and (item.get('price') is not None or item.get('price_rub') is not None):
                _add_offer(sid, game_title, app_id, str(item['region']), item.get('price', item.get('price_rub')))

    result = list(by_sub.values())
    result.sort(key=lambda x: x['title'].casefold())
    return result


def _get_gift_apps(max_age: float = 1800.0, force: bool = False) -> List[Dict[str, Any]]:
    with _gift_apps_lock:
        if not force and _gift_apps_cache.get('items') and (time.time() - float(_gift_apps_cache.get('ts') or 0) < max_age):
            return list(_gift_apps_cache['items'])
        if not force and not _gift_apps_cache.get('items'):
            disk = _raw_json(Path(GIFTS_CACHE_FILE), dict)
            if isinstance(disk, dict) and isinstance(disk.get('items'), list):
                ts = float(disk.get('ts') or 0)
                if disk['items'] and (time.time() - ts < max_age * 4):
                    _gift_apps_cache.update({'ts': ts, 'items': disk['items']})
                    return list(disk['items'])
        client = _get_client()
        if not client:
            return list(_gift_apps_cache.get('items') or [])
        payload = client.gift_get_apps()
        items = _normalize_gift_apps(payload)
        now = time.time()
        _gift_apps_cache.update({'ts': now, 'items': items})
        try:
            _atomic_write_json(Path(GIFTS_CACHE_FILE), {'ts': now, 'items': items})
        except Exception as e:
            logger.warning(f'{LP} save gift apps cache error: {e}')
        return list(items)


def _search_gift_apps(query: str, limit: int = 40) -> List[Dict[str, Any]]:
    q = str(query or '').strip().casefold()
    items = _get_gift_apps(max_age=3600.0)
    if not q:
        return items[:limit]
    if q.isdigit():
        num = int(q)
        exact = [it for it in items if int(it.get('sub_id') or 0) == num or int(it.get('app_id') or 0) == num]
        if exact:
            return exact[:limit]
    tokens = [t for t in re.split(r'\s+', q) if t]
    scored = []
    for it in items:
        title_l = str(it.get('title') or '').casefold()
        if all(t in title_l for t in tokens):
            starts = 0 if title_l.startswith(q) else 1
            scored.append((starts, len(title_l), it))
    scored.sort(key=lambda row: (row[0], row[1]))
    return [row[2] for row in scored[:limit]]


def _gift_app_by_sub_id(sub_id: int) -> Optional[Dict[str, Any]]:
    for it in _get_gift_apps(max_age=3600.0):
        if int(it.get('sub_id') or 0) == int(sub_id):
            return it
    return None


def _tg_send(chat_id, text: str, reply_markup=None) -> None:
    if not bot or not chat_id:
        return
    try:
        bot.send_message(int(chat_id), text, parse_mode='HTML', reply_markup=reply_markup, disable_web_page_preview=True)
    except Exception as e:
        logger.error(f'{LP} tg send error: {e}')


def _tg_edit(chat_id, message_id, text: str, reply_markup=None) -> None:
    if not bot or not chat_id:
        return
    if not message_id:
        _tg_send(chat_id, text, reply_markup)
        return
    try:
        bot.edit_message_text(text, int(chat_id), int(message_id), parse_mode='HTML', reply_markup=reply_markup, disable_web_page_preview=True)
    except Exception as e:
        if 'message is not modified' in str(e).lower():
            return
        _tg_send(chat_id, text, reply_markup)


def _send_document(chat_id, path: str, caption: str = '') -> bool:
    if not bot or not chat_id:
        return False
    try:
        with open(path, 'rb') as f:
            bot.send_document(int(chat_id), f, caption=caption[:1024] if caption else None, parse_mode='HTML')
        return True
    except Exception as e:
        logger.error(f'{LP} send_document error: {e}')
        return False


def _delete_user_message(message) -> bool:
    if not bot or message is None:
        return False
    chat_id = getattr(getattr(message, 'chat', None), 'id', None)
    message_id = getattr(message, 'message_id', None)
    if chat_id is None or message_id is None:
        return False
    try:
        bot.delete_message(int(chat_id), int(message_id))
        return True
    except Exception:
        return False


def _make_kb(rows: List[List[Tuple[str, str]]]):
    if not tg_types:
        return None
    kb = tg_types.InlineKeyboardMarkup()
    for row in rows:
        kb.row(*[tg_types.InlineKeyboardButton(text, callback_data=data) for text, data in row])
    return kb


def _is_authorized(user_id) -> bool:
    try:
        auth = getattr(getattr(cardinal, 'telegram', None), 'authorized_users', None)
        if isinstance(auth, dict):
            return user_id in auth or int(user_id) in auth
    except Exception:
        pass
    return True


NOTIFY_KEYS = {
    'new_order': 'notify_new_order',
    'success': 'notify_success',
    'failure': 'notify_failure',
    'error': 'notify_errors',
    'low_balance': 'notify_low_balance',
    'out_of_stock': 'notify_out_of_stock',
}


def _notify_admin(text: str, keyboard=None, etype: Optional[str] = None) -> None:
    if etype:
        if not cfg_get('notifications_enabled'):
            return
        key = NOTIFY_KEYS.get(etype)
        if key and not cfg_get(key):
            return
    if admin_chat_id:
        _tg_send(admin_chat_id, text, keyboard)


def _normalize_chat_id(raw: Any):
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return raw if raw > 0 else None
    text = str(raw).strip()
    if not text:
        return None
    if text.isdigit():
        val = int(text)
        return val if val > 0 else None
    return text


def _fp_send(chat_id, text: str, buyer_username: Optional[str] = None) -> bool:
    if cardinal is None:
        return False
    cid = _normalize_chat_id(chat_id)
    if cid is None and buyer_username:
        try:
            chat = cardinal.account.get_chat_by_name(buyer_username, True)
            if chat:
                cid = _normalize_chat_id(getattr(chat, 'id', None))
        except Exception as e:
            logger.error(f'{LP} get_chat_by_name({buyer_username}): {e}')
    if cid is None:
        logger.error(f'{LP} нет chat_id для отправки покупателю')
        return False
    for attempt in range(3):
        try:
            try:
                cardinal.account.send_message(cid, text, chat_name=buyer_username)
            except TypeError:
                cardinal.account.send_message(cid, text)
            return True
        except Exception as e:
            logger.warning(f'{LP} fp send attempt {attempt + 1}: {e}')
            time.sleep(2 * (attempt + 1))
    return False


def _fp_send_goods_without_marker(chat_id, text: str, buyer_username: Optional[str] = None) -> bool:
    if cardinal is None:
        return False
    clean = _clean_goods_value(text)
    if not clean:
        return False
    cid = _normalize_chat_id(chat_id)
    if cid is None and buyer_username:
        try:
            chat = cardinal.account.get_chat_by_name(buyer_username, True)
            if chat:
                cid = _normalize_chat_id(getattr(chat, 'id', None))
        except Exception as e:
            logger.error(f'{LP} get_chat_by_name({buyer_username}): {e}')
    if cid is None:
        logger.error(f'{LP} нет chat_id для отправки товара')
        return False

    account = cardinal.account
    if not callable(getattr(account, 'abuse_runner', None)):
        return _fp_send(cid, clean, buyer_username)

    for attempt in range(3):
        try:
            request = {
                'action': 'chat_message',
                'data': {'node': cid, 'last_message': -1, 'content': clean},
            }
            response = account.abuse_runner(chats_data={cid: buyer_username}, request=request)
            payload = response.json()
            reply = payload.get('response') if isinstance(payload, dict) else None
            if not isinstance(reply, dict) or not reply or reply.get('error') is not None:
                error = reply.get('error') if isinstance(reply, dict) else None
                raise RuntimeError(str(error or 'FunPay не подтвердил отправку товара'))

            runner = getattr(account, 'runner', None)
            msg_id = None
            if isinstance(cid, int) and runner is not None:
                for obj in payload.get('objects') or []:
                    if not isinstance(obj, dict) or obj.get('type') != 'chat_node':
                        continue
                    data = obj.get('data') or {}
                    node = data.get('node') or {}
                    if str(node.get('id')) != str(cid):
                        continue
                    msgs = data.get('messages') or []
                    if msgs and isinstance(msgs[-1], dict):
                        try:
                            msg_id = int(msgs[-1].get('id') or 0)
                        except (TypeError, ValueError):
                            msg_id = None
                    break
                if msg_id and callable(getattr(runner, 'mark_as_by_bot', None)):
                    try:
                        runner.mark_as_by_bot(cid, msg_id)
                    except Exception:
                        pass
            return True
        except Exception as e:
            logger.warning(f'{LP} goods send attempt {attempt + 1}: {e}')
            if attempt < 2:
                time.sleep(2 * (attempt + 1))
    return False


def _split_text_chunks(text: str, limit: int = BUYER_MSG_LIMIT) -> List[str]:
    clean = str(text or '').strip()
    if not clean:
        return []
    if len(clean) <= limit:
        return [clean]
    chunks: List[str] = []
    cur: List[str] = []
    cur_len = 0
    for line in clean.splitlines():
        if len(line) > limit:
            if cur:
                chunks.append('\n'.join(cur))
                cur, cur_len = [], 0
            for i in range(0, len(line), limit):
                chunks.append(line[i:i + limit])
            continue
        if cur and cur_len + len(line) + 1 > limit:
            chunks.append('\n'.join(cur))
            cur, cur_len = [], 0
        cur.append(line)
        cur_len += len(line) + 1
    if cur:
        chunks.append('\n'.join(cur))
    return chunks


def _send_goods(
    order_id: str,
    chat_id,
    buyer_username: Optional[str],
    values: List[str],
    product_title: str = '',
    qty: int = 0,
    header_override: Optional[str] = None,
) -> Dict[str, Any]:
    order_url = f'https://funpay.com/orders/{order_id}/'
    header = header_override if header_override is not None else _buyer_message(
        'goods_header', order_id=order_id, order_url=order_url, product_title=product_title, qty=qty
    )
    clean_values = [v for x in values if (v := _clean_goods_value(x))]

    chunks: List[str] = []
    cur: List[str] = []
    cur_len = 0
    for v in clean_values:
        if len(v) > BUYER_MSG_LIMIT:
            if cur:
                chunks.append('\n'.join(cur))
                cur, cur_len = [], 0
            chunks.extend(_split_text_chunks(v, BUYER_MSG_LIMIT))
            continue
        if cur and (cur_len + len(v) + 1 > BUYER_MSG_LIMIT or len(cur) >= BUYER_MSG_MAX_LINES):
            chunks.append('\n'.join(cur))
            cur, cur_len = [], 0
        cur.append(v)
        cur_len += len(v) + 1
    if cur:
        chunks.append('\n'.join(cur))

    header_sent = _fp_send(chat_id, header, buyer_username) if header.strip() else True
    results = []
    for ch in chunks if header_sent else []:
        sent = _fp_send_goods_without_marker(chat_id, ch, buyer_username)
        results.append(sent)
        if not sent:
            break
        if len(chunks) > 1:
            time.sleep(0.5)

    goods_sent = bool(results) and len(results) == len(chunks) and all(results)
    footer = _buyer_message('goods_footer', order_id=order_id, order_url=order_url, product_title=product_title, qty=qty)
    footer_sent = _fp_send(chat_id, footer, buyer_username) if (goods_sent and footer.strip()) else False
    return {
        'goods_sent': goods_sent,
        'header_sent': bool(header_sent),
        'footer_sent': bool(footer_sent),
        'goods_messages': len(chunks),
    }


def _try_refund(order_id: str) -> bool:
    try:
        cardinal.account.refund(str(order_id))
        logger.info(f'{LP} #{order_id} возврат выполнен')
        return True
    except Exception as e:
        logger.error(f'{LP} #{order_id} refund error: {e}')
        return False


class LotRequestDeferred(Exception):
    pass


def _load_lot_cooldown() -> None:
    global _lot_retry_at
    data = _raw_json(Path(COOLDOWN_FILE), dict)
    if isinstance(data, dict):
        try:
            _lot_retry_at = max(_lot_retry_at, float(data.get('retry_at') or 0.0))
        except Exception:
            pass


def _save_lot_cooldown(retry_at: float) -> None:
    try:
        _atomic_write_json(Path(COOLDOWN_FILE), {'retry_at': float(retry_at)})
    except Exception:
        pass


def _lot_call(fn, *args, **kwargs):
    global _lot_retry_at, _lot_next_at
    with _lot_request_lock:
        now = time.time()
        if now < _lot_retry_at:
            raise LotRequestDeferred(f'FunPay пауза до {int(_lot_retry_at - now)}с')
        if now < _lot_next_at:
            time.sleep(min(2.0, _lot_next_at - now))
        try:
            res = fn(*args, **kwargs)
            _lot_next_at = time.time() + 0.6
            return res
        except Exception as e:
            msg = str(e)
            if '429' in msg or 'Too Many Requests' in msg or '503' in msg:
                _lot_retry_at = time.time() + 45.0
                _save_lot_cooldown(_lot_retry_at)
                raise LotRequestDeferred(f'FunPay rate-limit: {msg[:80]}') from e
            raise


def _lot_account():
    class _LotAccount:
        def __getattr__(self, name):
            attr = getattr(cardinal.account, name)
            if callable(attr):
                return lambda *a, **kw: _lot_call(attr, *a, **kw)
            return attr
    return _LotAccount()


def _request_stock_check() -> None:
    _autoreg_cache['ts'] = 0.0
    _rental_cache['ts'] = 0.0
    _cape_cache['ts'] = 0.0
    _last_balance['ts'] = 0.0
    with _stock_sync_lock:
        _stock_sync_state.clear()
    _stock_wake.set()


def _get_lot_fields_safe(lot_id: str):
    try:
        return _lot_account().get_lot_fields(int(lot_id))
    except Exception as primary_error:
        if isinstance(primary_error, LotRequestDeferred):
            raise
        if BeautifulSoup is None or fp_types is None:
            raise
        try:
            response = _lot_account().method('get', f'lots/offerEdit?offer={int(lot_id)}', {}, {}, raise_not_200=True)
            parser = BeautifulSoup(response.content.decode(), 'lxml')
            form = parser.find('form', class_='form-offer-editor')
            if form is None:
                raise RuntimeError('FunPay не вернул форму редактирования лота')
            fields: Dict[str, str] = {}
            for field in form.find_all('input'):
                name = field.get('name')
                if not name:
                    continue
                if str(field.get('type') or '').lower() == 'checkbox':
                    if field.has_attr('checked'):
                        fields[str(name)] = 'on'
                    continue
                fields[str(name)] = str(field.get('value') or '')
            for field in form.find_all('textarea'):
                name = field.get('name')
                if name:
                    fields[str(name)] = str(field.text or '')
            for field in form.find_all('select'):
                name = field.get('name')
                if not name:
                    continue
                parent = field.find_parent(class_='form-group')
                classes = list(parent.get('class') or []) if parent is not None else []
                if 'hidden' in classes:
                    continue
                option = field.find('option', selected=True) or field.find('option')
                if option is not None:
                    fields[str(name)] = str(option.get('value') or '')
            fields.setdefault('offer_id', str(int(lot_id)))
            csrf = getattr(cardinal.account, 'csrf_token', None)
            if csrf and not fields.get('csrf_token'):
                fields['csrf_token'] = str(csrf)
            return fp_types.LotFields(int(lot_id), fields)
        except Exception as fallback_error:
            raise RuntimeError(f'{primary_error}; fallback: {fallback_error}') from fallback_error


def _save_lot_fields_safe(lot_fields: Any) -> None:
    csrf = getattr(getattr(cardinal, 'account', None), 'csrf_token', None)
    if csrf:
        try:
            lot_fields.csrf_token = csrf
        except Exception:
            pass
    renew = getattr(lot_fields, 'renew_fields', None)
    if callable(renew):
        renewed = renew()
        if renewed is not None:
            lot_fields = renewed
    try:
        _lot_account().save_lot(lot_fields, locale='ru')
    except TypeError:
        _lot_account().save_lot(lot_fields)


def _lot_field_title(fields: Any, lot_id: str) -> str:
    for key in ('title_ru', 'title_en', 'title', 'name', 'short_description'):
        value = getattr(fields, key, None)
        if value:
            return re.sub(r'\s+', ' ', str(value)).strip()[:120]
    return f'LOT {lot_id}'


def _parse_lot_ids(text: str) -> List[str]:
    ids: List[str] = []
    for tok in re.split(r'[\s,;]+', (text or '').strip()):
        if not tok:
            continue
        m = re.search(r'(?:id|offer)=(\d+)', tok)
        lot_id = m.group(1) if m else (tok if tok.isdigit() else None)
        if lot_id and lot_id not in ids:
            ids.append(lot_id)
    return ids


def _set_lot_active(lot_id: str, active: bool) -> bool:
    try:
        lf = _get_lot_fields_safe(str(lot_id))
        if bool(getattr(lf, 'active', None)) == active:
            return True
        lf.active = active
        _save_lot_fields_safe(lf)
        rows = _cached_funpay_lots()
        for row in rows:
            if str(row.get('lot_id')) == str(lot_id):
                row['active'] = active
        _save_funpay_lot_cache(rows)
        return True
    except LotRequestDeferred:
        return False
    except Exception as e:
        logger.warning(f'{LP} set_lot_active({lot_id}, {active}): {e}')
        return False


def _delete_lot_fp(lot_id: str) -> bool:
    try:
        lid_int = int(lot_id)
    except Exception:
        return False
    try:
        acc = _lot_account()
        if hasattr(cardinal.account, 'delete_lot'):
            acc.delete_lot(lid_int)
            return True
    except LotRequestDeferred:
        return False
    except Exception as e:
        logger.warning(f'{LP} delete_lot({lot_id}): {e}')
    try:
        csrf = getattr(getattr(cardinal, 'account', None), 'csrf_token', '') or ''
        if fp_types is not None and hasattr(fp_types, 'LotFields'):
            _save_lot_fields_safe(fp_types.LotFields(lid_int, {'csrf_token': csrf, 'offer_id': str(lid_int), 'deleted': '1'}))
            return True
    except Exception as e:
        logger.warning(f'{LP} delete_lot fallback({lot_id}): {e}')
    return False


def _short_fp_error(err: Exception) -> str:
    raw = str(err or '')
    m_json = re.search(r'Текст ответа:\s*(\{.*\})', raw, re.DOTALL)
    if m_json:
        try:
            data = json.loads(m_json.group(1).strip())
            errs = data.get('errors')
            if isinstance(errs, list) and errs:
                parts = [str(e[1] if isinstance(e, list) and len(e) > 1 else e) for e in errs[:2]]
                return '; '.join(parts)[:220]
            if data.get('error'):
                return str(data['error'])[:220]
        except Exception:
            pass
    first = raw.splitlines()[0] if raw else 'неизвестная ошибка FunPay'
    return first[:220]


def _sync_lot_tag(lot_id: str, tag: str) -> Tuple[Optional[str], bool, Optional[str]]:
    try:
        lf = _get_lot_fields_safe(str(lot_id))
    except Exception as e:
        return (None, False, f'не удалось прочитать лот: {_short_fp_error(e)}')
    title = (getattr(lf, 'title_ru', '') or getattr(lf, 'title_en', '') or '').strip()
    title_en = str(getattr(lf, 'title_en', '') or '').strip()
    changed = False
    try:
        desc_ru = str(getattr(lf, 'description_ru', '') or '')
        desc_en = str(getattr(lf, 'description_en', '') or '')

        def _put_tag(desc: str) -> str:
            base = TAG_RE.sub('', desc).rstrip()
            return base + ('\n\n' if base else '') + tag

        new_ru = _put_tag(desc_ru)
        if new_ru != desc_ru:
            lf.description_ru = new_ru
            changed = True

        if desc_en:
            new_en = _put_tag(desc_en)
            if new_en != desc_en:
                lf.description_en = new_en
                changed = True
        elif title_en and not desc_en:
            lf.description_en = new_ru
            changed = True

        if changed:
            try:
                _save_lot_fields_safe(lf)
            except Exception as save_err:
                err_txt = str(save_err)
                if 'fields[desc][en]' in err_txt or 'английского описания' in err_txt.lower():
                    lf.description_en = lf.description_ru
                    _save_lot_fields_safe(lf)
                elif 'fields[desc][ru]' in err_txt or 'русского описания' in err_txt.lower():
                    lf.description_ru = lf.description_en or new_ru
                    _save_lot_fields_safe(lf)
                else:
                    raise
    except Exception as e:
        return (title or None, False, f'тег не вписан: {_short_fp_error(e)}')
    return (title or None, changed, None)


def _apply_lot_sync(lot_id: str, binding: Dict[str, Any]) -> str:
    tag = _binding_tag_str(lot_id, binding)
    title, wrote, err = _sync_lot_tag(lot_id, tag)
    if title:
        with _bindings_lock:
            if lot_id in _bindings:
                _bindings[lot_id]['lot_name'] = title
                _save_bindings()
    parts = [f'🏷 Название: «{_esc(title)}»' if title else '⚠️ Название не прочиталось']
    if wrote:
        parts.append(f'✍️ Тег <code>{tag}</code> вписан в описание лота')
    elif not err:
        parts.append(f'✔️ Тег <code>{tag}</code> уже в описании')
    if err:
        parts.append(f'⚠️ {_esc(err)}\nВпишите тег <code>{tag}</code> в описание вручную')
    return '\n'.join(parts)


def _ignored_lot_ids() -> set:
    raw = cfg_get('ignored_lot_ids')
    if not isinstance(raw, (list, tuple, set)):
        return set()
    return {str(v) for v in raw if str(v).isdigit()}


def _is_lot_ignored(lot_id: str) -> bool:
    return str(lot_id) in _ignored_lot_ids()


def _set_lot_ignored(lot_id: str, ignored: bool) -> None:
    lot_id = str(lot_id)
    values = _ignored_lot_ids()
    if ignored:
        if lot_id.isdigit():
            values.add(lot_id)
    else:
        values.discard(lot_id)
    cfg_set('ignored_lot_ids', sorted(values, key=int))


def _cached_funpay_lots() -> List[Dict[str, Any]]:
    raw = cfg_get('lot_cache')
    ignored = _ignored_lot_ids()
    rows: Dict[str, Dict[str, Any]] = {}
    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, dict) and str(item.get('lot_id', '')).isdigit() and str(item.get('lot_id')) not in ignored:
                rows[str(item['lot_id'])] = dict(item)
    with _bindings_lock:
        for lot_id, binding in _bindings.items():
            if str(lot_id) in ignored:
                continue
            if str(lot_id) not in rows:
                rows[str(lot_id)] = {
                    'lot_id': str(lot_id),
                    'title': binding.get('lot_name') or f'LOT {lot_id}',
                    'active': bool(binding.get('enabled', True)),
                }
    return sorted(rows.values(), key=lambda x: (str(x.get('title', '')).casefold(), int(x.get('lot_id', 0))))


def _save_funpay_lot_cache(rows: List[Dict[str, Any]]) -> None:
    clean = []
    seen = set()
    ignored = _ignored_lot_ids()
    for item in rows:
        lot_id = str(item.get('lot_id') or '')
        if not lot_id.isdigit() or lot_id in seen or lot_id in ignored:
            continue
        seen.add(lot_id)
        clean.append({
            'lot_id': lot_id,
            'title': str(item.get('title') or f'LOT {lot_id}')[:120],
            'active': bool(item.get('active', True)),
        })
    cfg_set('lot_cache', clean)


def _cache_funpay_lot(item: Dict[str, Any]) -> None:
    lot_id = str(item.get('lot_id') or '')
    if _is_lot_ignored(lot_id):
        return
    rows = {str(x.get('lot_id')): dict(x) for x in _cached_funpay_lots()}
    rows[lot_id] = dict(item)
    _save_funpay_lot_cache(list(rows.values()))


def _remove_lot_from_plugin(lot_id: str) -> None:
    lot_id = str(lot_id)
    with _bindings_lock:
        _bindings.pop(lot_id, None)
        _save_bindings()
    _reset_lot_buyer_messages(lot_id)
    _auto_disabled.pop(lot_id, None)
    _save_auto_disabled()
    rows = [item for item in _cached_funpay_lots() if str(item.get('lot_id')) != lot_id]
    _save_funpay_lot_cache(rows)
    _set_lot_ignored(lot_id, True)


def _validate_funpay_lot(lot_id: str) -> Dict[str, Any]:
    if cardinal is None or not str(lot_id).isdigit():
        raise ValueError('Некорректный LOT ID')
    fields = _get_lot_fields_safe(str(lot_id))
    item = {
        'lot_id': str(lot_id),
        'title': _lot_field_title(fields, str(lot_id)),
        'active': bool(getattr(fields, 'active', True)),
    }
    _cache_funpay_lot(item)
    return item


def _parse_category_ids(text: str) -> List[int]:
    ids: List[int] = []
    for tok in re.split(r'[\s,;]+', (text or '').strip()):
        if not tok:
            continue
        m = re.search(r'/(?:lots|chips)/(\d+)', tok)
        raw = m.group(1) if m else (tok if tok.isdigit() else None)
        if raw and int(raw) > 0 and int(raw) not in ids:
            ids.append(int(raw))
    return ids


def _discover_funpay_lots(category_ids: Optional[List[int]] = None) -> Dict[str, Any]:
    global _last_lot_discovery_ts, _last_lot_discovery_report
    if cardinal is None:
        raise ValueError('Cardinal ещё не инициализирован')
    ids = set()
    objects: Dict[str, Any] = {}
    new_discovered_ids = set()
    account = _lot_account()

    if category_ids:
        target_cats = {int(c) for c in category_ids if int(c) > 0}
        target_subcats = set(target_cats)
        for cid in list(target_cats):
            try:
                cat_obj = account.get_category(cid)
                if cat_obj is not None:
                    for sub in getattr(cat_obj, 'subcategories', None) or []:
                        sid = getattr(sub, 'id', None)
                        if sid and int(sid) > 0:
                            target_subcats.add(int(sid))
            except Exception:
                pass

        for sid in sorted(target_subcats):
            try:
                lots_list = account.get_my_subcategory_lots(sid) or []
                for lot_obj in lots_list:
                    lid = getattr(lot_obj, 'id', None)
                    if lid is not None and str(lid).isdigit() and int(lid) > 0:
                        lid_s = str(int(lid))
                        ids.add(lid_s)
                        new_discovered_ids.add(lid_s)
                        objects[lid_s] = lot_obj
            except Exception as e:
                logger.warning(f'{LP} get_my_subcategory_lots({sid}): {e}')

        profile = getattr(cardinal, 'tg_profile', None) or getattr(cardinal, 'profile', None)
        if profile and callable(getattr(profile, 'get_sorted_lots', None)):
            try:
                by_sub = profile.get_sorted_lots(2) or {}
                for sub_obj, sub_lots in by_sub.items():
                    sid = getattr(sub_obj, 'id', sub_obj)
                    parent_id = getattr(getattr(sub_obj, 'category', None), 'id', None)
                    match = (
                        (str(sid).isdigit() and int(sid) in target_subcats)
                        or (parent_id is not None and str(parent_id).isdigit() and int(parent_id) in target_cats)
                    )
                    if not match:
                        continue
                    lot_iter = sub_lots.values() if isinstance(sub_lots, dict) else (sub_lots or [])
                    for lot_obj in lot_iter:
                        lid = getattr(lot_obj, 'id', None)
                        if lid is not None and str(lid).isdigit() and int(lid) > 0:
                            lid_s = str(int(lid))
                            ids.add(lid_s)
                            new_discovered_ids.add(lid_s)
                            objects.setdefault(lid_s, lot_obj)
            except Exception:
                pass

        for lid_s in new_discovered_ids:
            if _is_lot_ignored(lid_s):
                _set_lot_ignored(lid_s, False)
    else:
        def collect(value):
            if isinstance(value, dict):
                for key, child in value.items():
                    try:
                        key_id = int(getattr(key, 'id', key))
                        if key_id > 0:
                            ids.add(str(key_id))
                    except Exception:
                        pass
                    collect(child)
            elif isinstance(value, (list, tuple, set)):
                for child in value:
                    collect(child)
            else:
                try:
                    lot_id = int(getattr(value, 'id'))
                    if lot_id > 0:
                        ids.add(str(lot_id))
                        objects[str(lot_id)] = value
                except Exception:
                    pass

        try:
            updater = getattr(cardinal, 'update_lots_and_categories', None)
            if callable(updater):
                _lot_call(updater)
        except Exception:
            pass

        profile = getattr(cardinal, 'tg_profile', None) or getattr(cardinal, 'profile', None)
        if profile and callable(getattr(profile, 'get_sorted_lots', None)):
            for mode in (2, 1, 0, 3):
                try:
                    collect(profile.get_sorted_lots(mode) or {})
                except Exception:
                    pass
        try:
            for category in account.get_categories() or []:
                for subcategory in getattr(category, 'subcategories', None) or []:
                    collect(getattr(subcategory, 'lots', None) or [])
                collect(getattr(category, 'lots', None) or [])
        except Exception:
            pass

    for item in _cached_funpay_lots():
        lot_id = str(item.get('lot_id') or '')
        if lot_id.isdigit():
            ids.add(lot_id)
            objects.setdefault(
                lot_id,
                SimpleNamespace(id=int(lot_id), title_ru=item.get('title') or f'LOT {lot_id}', active=item.get('active', True)),
            )
    with _bindings_lock:
        ids.update(str(x) for x in _bindings.keys() if str(x).isdigit())

    found = []
    errors = 0
    ignored = _ignored_lot_ids()
    for lot_id in sorted(ids, key=int):
        if lot_id in ignored:
            continue
        obj = objects.get(lot_id)
        if obj is not None and (getattr(obj, 'title_ru', None) or getattr(obj, 'description', None)):
            found.append({
                'lot_id': lot_id,
                'title': _lot_field_title(obj, lot_id),
                'active': bool(getattr(obj, 'active', True)),
            })
            continue
        try:
            fields = account.get_lot_fields(int(lot_id))
            found.append({
                'lot_id': lot_id,
                'title': _lot_field_title(fields, lot_id),
                'active': bool(getattr(fields, 'active', True)),
            })
        except Exception:
            if obj is not None:
                found.append({
                    'lot_id': lot_id,
                    'title': _lot_field_title(obj, lot_id),
                    'active': bool(getattr(obj, 'active', True)),
                })
            else:
                errors += 1

    _save_funpay_lot_cache(found)
    report = {'found': len(found), 'matched': len(new_discovered_ids), 'errors': errors}
    _last_lot_discovery_ts = time.time()
    _last_lot_discovery_report = report
    return report


def _bulk_lot_ids() -> List[str]:
    ids = {str(item.get('lot_id')) for item in _cached_funpay_lots() if str(item.get('lot_id') or '').isdigit()}
    with _bindings_lock:
        ids.update(str(lot_id) for lot_id in _bindings if str(lot_id).isdigit() and not _is_lot_ignored(str(lot_id)))
    return sorted(ids, key=int)


def _bulk_forget_lots(lot_ids: List[str]) -> int:
    targets = {str(lot_id) for lot_id in lot_ids if str(lot_id).isdigit()}
    if not targets:
        return 0
    with _bindings_lock:
        for lot_id in targets:
            _bindings.pop(lot_id, None)
        _save_bindings()
    for lot_id in targets:
        _auto_disabled.pop(lot_id, None)
    _save_auto_disabled()
    rows = [item for item in _cached_funpay_lots() if str(item.get('lot_id')) not in targets]
    _save_funpay_lot_cache(rows)
    ignored = _ignored_lot_ids()
    ignored.update(targets)
    cfg_set('ignored_lot_ids', sorted(ignored, key=int))
    return len(targets)


def _configure_lot_binding(lot_id: str, payload: Dict[str, Any]) -> Tuple[Dict[str, Any], str]:
    lot_id = str(lot_id)
    _set_lot_ignored(lot_id, False)
    lot = next((x for x in _cached_funpay_lots() if str(x.get('lot_id')) == lot_id), None)
    with _bindings_lock:
        prev = _bindings.get(lot_id) or {}
        merged = dict(prev)
        merged.update(payload)
        merged['lot_name'] = merged.get('lot_name') or (lot.get('title') if lot else '') or f'LOT {lot_id}'
        merged.setdefault('enabled', True)
        if not (isinstance(merged.get('tag_num'), int) and merged['tag_num'] > 0):
            merged['tag_num'] = _next_tag_num_locked()
        binding = _normalize_binding(merged)
        _bindings[lot_id] = binding
        _save_bindings()
    sync_report = _apply_lot_sync(lot_id, binding)
    _request_stock_check()
    return binding, sync_report


def _configured_bindings() -> Dict[str, Dict[str, Any]]:
    with _bindings_lock:
        return {str(k): _normalize_binding(v) for k, v in _bindings.items() if isinstance(v, dict) and v.get('enabled', True)}


def _object_value(value: Any, key: str):
    if isinstance(value, dict):
        return value.get(key)
    return getattr(value, key, None)


def _lot_id_text(value: Any) -> Optional[str]:
    if value is None or isinstance(value, bool):
        return None
    try:
        text = str(value).strip()
    except Exception:
        return None
    return text if text.isdigit() and int(text) > 0 else None


def _direct_lot_id_candidates(value: Any, prefix: str) -> List[Tuple[str, str]]:
    result = []
    candidate = _lot_id_text(_object_value(value, 'lot_id'))
    if candidate:
        result.append((f'{prefix}.lot_id', candidate))
    lot = _object_value(value, 'lot')
    scalar = _lot_id_text(lot)
    if scalar:
        result.append((f'{prefix}.lot', scalar))
    else:
        nested = _lot_id_text(_object_value(lot, 'id'))
        if nested:
            result.append((f'{prefix}.lot.id', nested))
    return result


def _lot_id_candidates(value: Any, prefix: str, depth: int = 0, seen=None) -> List[Tuple[str, str]]:
    if value is None or depth > 3:
        return []
    if seen is None:
        seen = set()
    marker = id(value)
    if marker in seen:
        return []
    seen.add(marker)
    result = []
    for key in ('lot_id', 'offer_id'):
        candidate = _lot_id_text(_object_value(value, key))
        if candidate:
            result.append((f'{prefix}.{key}', candidate))
    for key in ('lot', 'offer', 'node', 'fields', 'data'):
        child = _object_value(value, key)
        if child is None:
            continue
        scalar = _lot_id_text(child)
        if scalar and key in ('lot', 'offer'):
            result.append((f'{prefix}.{key}', scalar))
            continue
        child_id = _lot_id_text(_object_value(child, 'id'))
        if child_id and key in ('lot', 'offer'):
            result.append((f'{prefix}.{key}.id', child_id))
        result.extend(_lot_id_candidates(child, f'{prefix}.{key}', depth + 1, seen))
    unique = []
    known = set()
    for pair in result:
        if pair not in known:
            known.add(pair)
            unique.append(pair)
    return unique


def _candidate_kind(source: str) -> str:
    path = str(source or '').lower()
    if path.endswith('.lot_id') or path.endswith('.lot') or path.endswith('.lot.id'):
        return 'lot'
    if path.endswith('.offer_id') or path.endswith('.offer') or path.endswith('.offer.id'):
        return 'offer'
    return ''


def _select_unambiguous_lot_candidate(candidates: List[Tuple[str, str]], oid: str, kind: str):
    unique = {}
    for source, lot_id in candidates:
        unique.setdefault(str(lot_id), source)
    if not unique or len(unique) != 1:
        return None
    lot_id, source = next(iter(unique.items()))
    return (lot_id, source)


def _order_texts(value: Any) -> List[str]:
    result = []
    for attr in ('full_description', 'description', 'short_description', 'title'):
        raw = _object_value(value, attr)
        if raw:
            text = _clean_text(str(raw))
            if text and text not in result:
                result.append(text)
    return result


def _strip_qty_suffix(text: str) -> str:
    return re.sub(r'(?:[,·|]\s*)?(?:x|×)?\s*\d+\s*(?:шт\.?|штука|штуки|штук|pcs?\.?|items?)$', '', _clean_text(text), flags=re.IGNORECASE).strip()


def _binding_exact_titles(bindings: Dict[str, Dict[str, Any]]) -> Dict[str, set]:
    result = {str(key): set() for key in bindings}
    cache = {str(item.get('lot_id')): str(item.get('title') or '') for item in _cached_funpay_lots() if isinstance(item, dict)}
    for key, binding in bindings.items():
        for raw in (binding.get('lot_name'), cache.get(str(key))):
            text = _strip_qty_suffix(str(raw or '')).casefold()
            if text:
                result[str(key)].add(text)
    return result


def _find_binding(order, event) -> Tuple[Optional[str], Optional[Dict[str, Any]], Any]:
    bindings = _configured_bindings()
    if not bindings:
        return (None, None, None)

    oid = str(_object_value(order, 'id') or '')
    direct_candidates = _direct_lot_id_candidates(order, 'order') + _direct_lot_id_candidates(event, 'event')
    full_order = None
    selected = _select_unambiguous_lot_candidate(direct_candidates, oid, 'direct_lot_id')
    all_candidates = list(direct_candidates)

    if selected is None and not direct_candidates:
        recursive = _lot_id_candidates(order, 'order') + _lot_id_candidates(event, 'event')
        lot_cands = [(s, lid) for s, lid in recursive if _candidate_kind(s) == 'lot']
        offer_cands = [(s, lid) for s, lid in recursive if _candidate_kind(s) == 'offer']
        all_candidates.extend(recursive)
        if lot_cands:
            selected = _select_unambiguous_lot_candidate(lot_cands, oid, 'nested_lot_id')
        elif offer_cands:
            selected = _select_unambiguous_lot_candidate(offer_cands, oid, 'offer_id')

        if not recursive and cardinal is not None and getattr(cardinal, 'account', None) is not None and oid:
            try:
                full_order = cardinal.account.get_order(oid)
                full_direct = _direct_lot_id_candidates(full_order, 'get_order')
                if full_direct:
                    all_candidates.extend(full_direct)
                    selected = _select_unambiguous_lot_candidate(full_direct, oid, 'get_order_lot_id')
                else:
                    full_rec = _lot_id_candidates(full_order, 'get_order')
                    all_candidates.extend(full_rec)
                    fl = [(s, lid) for s, lid in full_rec if _candidate_kind(s) == 'lot']
                    fo = [(s, lid) for s, lid in full_rec if _candidate_kind(s) == 'offer']
                    if fl:
                        selected = _select_unambiguous_lot_candidate(fl, oid, 'get_order_nested_lot_id')
                    elif fo:
                        selected = _select_unambiguous_lot_candidate(fo, oid, 'get_order_offer_id')
            except Exception as e:
                logger.warning(f'{LP} get_order({oid}) для матчинга: {e}')

    if selected is not None:
        lot_id, source = selected
        if lot_id in bindings:
            binding = bindings[lot_id]
            _log_event('binding_match', order_id=oid or '?', lot_id=lot_id, source=source, service=binding.get('service_type'))
            return (lot_id, binding, full_order)
        return (None, None, full_order)

    if all_candidates:
        return (None, None, full_order)

    texts = _order_texts(order)
    if full_order is not None:
        for t in _order_texts(full_order):
            if t not in texts:
                texts.append(t)

    narrowed_keys: Optional[set] = None
    for txt in texts:
        m = TAG_RE.search(txt or '')
        if not m:
            continue
        tag_num_str = m.group(1)
        if tag_num_str and tag_num_str in bindings:
            _log_event('binding_match', order_id=oid or '?', lot_id=tag_num_str, source='description_lot_tag')
            return (tag_num_str, bindings[tag_num_str], full_order)
        if tag_num_str and tag_num_str.isdigit():
            tnum = int(tag_num_str)
            matches = [(k, b) for k, b in bindings.items() if int(b.get('tag_num') or 0) == tnum]
            if len(matches) == 1:
                lot_id, binding = matches[0]
                _log_event('binding_match', order_id=oid or '?', lot_id=lot_id, source='description_tag_num')
                return (lot_id, binding, full_order)
            if len(matches) > 1:
                narrowed_keys = {k for k, _ in matches}

    pool = {k: bindings[k] for k in narrowed_keys} if narrowed_keys else bindings
    exact_titles = _binding_exact_titles(pool)
    for txt in texts:
        exact = _strip_qty_suffix(txt).casefold()
        if not exact:
            continue
        matches = [key for key, names in exact_titles.items() if exact in names]
        if len(matches) == 1:
            key = matches[0]
            _log_event('binding_match', order_id=oid or '?', lot_id=key, source='exact_title')
            return (key, pool[key], full_order)

    title = texts[0] if texts else ''
    if title and (cfg_get('match_by_title') or narrowed_keys):
        norm = _norm_title(title)
        matches = [k for k, b in pool.items() if b.get('lot_name') and _norm_title(b['lot_name']) == norm]
        if len(matches) == 1:
            key = matches[0]
            _log_event('binding_match', order_id=oid or '?', lot_id=key, source='normalized_title')
            return (key, pool[key], full_order)

    return (None, None, full_order)


def _binding_source_stock(binding: Dict[str, Any], max_age: float = 60.0) -> Tuple[bool, Optional[int]]:
    st = str(binding.get('service_type') or 'boost')
    if st in ('boost', 'reward_pack', 'commend_cs2'):
        return (True, None)
    if st == 'autoreg':
        item = _autoreg_by_id(int(binding.get('category_id') or 0), max_age=max_age)
        if not item:
            return (False, 0)
        stock = int(item.get('stock') or 0)
        need = max(1, int(binding.get('qty_per_unit') or 1))
        return (stock >= need, stock)
    if st == 'rental':
        item = _rental_by_id(int(binding.get('product_id') or 0), max_age=max_age)
        if not item:
            return (False, 0)
        avail = int(item.get('available_accounts') or 0)
        return (avail > 0, avail)
    if st == 'minecraft_cape':
        item = _cape_by_binding(binding, max_age=max_age)
        if not item:
            return (False, 0)
        stock = int(item.get('stock') or 0)
        need = max(1, int(binding.get('qty_per_unit') or 1))
        return (stock >= need, stock)
    if st == 'steam_gift':
        app = _gift_app_by_sub_id(int(binding.get('sub_id') or 0))
        reg = str(binding.get('region') or 'ru').lower()
        if app and reg in (app.get('regions') or {}):
            return (True, None)
        stock = _get_gift_stock(max_age=max_age)
        return (int(stock.get('in_stock') or 0) > 0, int(stock.get('in_stock') or 0))
    if st == 'database':
        db_id = str(binding.get('database_id') or '')
        if not db_id or not _database_by_id(db_id):
            return (False, 0)
        stock = _database_stock(db_id)
        need = max(1, int(binding.get('qty_per_unit') or 1))
        return (stock >= need, stock)
    return (True, None)


def _binding_estimated_unit_cost(binding: Dict[str, Any], amount: int = 1) -> Optional[float]:
    client = _get_client()
    if not client:
        return None
    st = str(binding.get('service_type') or 'boost')
    amount = max(1, int(amount))
    try:
        if st == 'boost':
            qty = max(10, int(binding.get('qty_per_unit') or 10) * amount)
            data = client.get_order_price(str(binding.get('action_type') or 'comment'), qty)
            return _parse_price(data.get('total_cost'))
        if st == 'reward_pack':
            qty = max(1, int(binding.get('qty_per_unit') or 1) * amount)
            data = client.get_order_price('reward_pack', qty)
            return _parse_price(data.get('total_cost'))
        if st == 'commend_cs2':
            f = int(binding.get('friendly') or 0) * amount
            t = int(binding.get('teacher') or 0) * amount
            l = int(binding.get('leader') or 0) * amount
            data = client.commend_price(f, t, l)
            return _parse_price(data.get('total_cost'))
        if st == 'autoreg':
            qty = max(1, int(binding.get('qty_per_unit') or 1) * amount)
            cid = _resolve_autoreg_category_id(binding)
            if cid <= 0:
                return None
            data = client.autoreg_price(cid, qty)
            return _parse_price(data.get('total_cost', data.get('total_price', data.get('price'))))
        if st == 'rental':
            hrs = max(1, int(binding.get('duration_hours') or 24) * amount)
            data = client.rental_calculate_price(int(binding.get('product_id') or 0), hrs)
            return _parse_price(data.get('total_cost', data.get('total_price', data.get('amount', data.get('price')))))
        if st == 'minecraft_cape':
            qty = max(1, int(binding.get('qty_per_unit') or 1) * amount)
            data = client.cape_price(qty, cape_type=binding.get('cape_type') or None, category_id=binding.get('category_id') or None)
            return _parse_price(data.get('total_cost', data.get('total_price', data.get('price'))))
        if st == 'steam_gift':
            data = client.gift_price(int(binding.get('sub_id') or 0), str(binding.get('region') or 'ru'))
            p = _parse_price(data.get('total_to_pay', data.get('total_cost', data.get('price'))))
            return p * amount if p else None
    except Exception:
        return None
    return None


def _resolve_autoreg_category_id(binding: Dict[str, Any]) -> int:
    cid = int(binding.get('category_id') or 0)
    items = _get_autoreg_catalog(max_age=15.0)
    if cid > 0 and any(int(x.get('category_id') or 0) == cid for x in items):
        return cid
    want_title = str(binding.get('product_title') or '').strip().casefold()
    want_reg = str(binding.get('region') or '').strip().casefold()
    for it in items:
        if want_title and str(it.get('title') or '').strip().casefold() == want_title:
            if not want_reg or str(it.get('region') or '').strip().casefold() == want_reg:
                return int(it['category_id'])
    return cid


def _check_loss_protection(order_price_rub: float, currency: str, cost_rub: float) -> None:
    if not cfg_get('loss_protection'):
        return
    if currency not in ('', 'rub', '₽') or order_price_rub <= 0 or cost_rub <= 0:
        return
    min_margin = max(0.0, float(cfg_get('loss_min_margin_percent') or 0.0))
    required = cost_rub * (1.0 + min_margin / 100.0)
    if order_price_rub < required:
        raise SteamSMMApiError(
            'LOSS_BLOCK',
            f'Продажа {order_price_rub:.2f} ₽ < минимум {required:.2f} ₽ (закупка {cost_rub:.2f} ₽, маржа {min_margin:.0f}%)',
            400,
        )


def _check_balance_for_service(service_type: str, cost_rub: float) -> None:
    if cost_rub <= 0:
        return
    bal = _refresh_balance()
    uses_promo = bool(_service_meta(service_type).get('uses_promo', False))
    avail = float(bal.get('balance') if uses_promo else bal.get('regular_balance') or 0.0)
    if avail + 1e-6 < cost_rub:
        bal_name = 'общем балансе' if uses_promo else 'обычном балансе (regular_balance)'
        raise SteamSMMApiError(
            'INSUFFICIENT_BALANCE',
            f'На {bal_name} {avail:.2f} ₽, а нужно {cost_rub:.2f} ₽',
            402,
        )


def _finish_order(oid: str, status: str, cost_rub: float = 0.0, extra: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    with _orders_lock:
        od = _pending.pop(oid, None)
        _processed[oid] = time.time()
        _prune_processed_locked()
        _save_orders_state()
    if od:
        entry = {
            'order_id': oid,
            'lot_id': od.get('lot_id', ''),
            'service_type': od.get('service_type', ''),
            'product_title': od.get('product_title', ''),
            'buyer': od.get('buyer', ''),
            'qty': od.get('qty', 1),
            'price_rub': od.get('price_rub', 0.0),
            'cost_rub': round(float(cost_rub or od.get('cost_rub') or 0.0), 2),
            'smm_order_id': od.get('smm_order_id') or od.get('gift_custom_id') or od.get('rental_id') or '',
            'status': status,
            'finished_at': _now_str(),
        }
        if extra:
            entry.update(extra)
        _append_order_log(entry)
    return od


def _manual_check(oid: str, reason: str) -> None:
    with _orders_lock:
        od = _pending.get(oid)
        if not od:
            return
        od['step'] = 'manual_check'
        od['error_hold'] = True
        od['error'] = str(reason)[:500]
        _save_orders_state()
    _log_event('order_manual_check', level=logging.WARNING, order_id=oid, reason=reason)
    _fp_send(od['chat_id'], _buyer_message('delay', order_id=oid, product_title=od.get('product_title', ''), reason=reason), od.get('buyer'))
    kb = _make_kb([
        [('🔄 Повторить выполнение', f'smm_ord_retry:{oid}')],
        [('✅ Отметить выполненным', f'smm_ord_done:{oid}'), ('💸 Возврат FunPay', f'smm_ord_refund:{oid}')],
        [('📋 К заказам', 'smm_orders')],
    ])
    _notify_admin(
        f"⚠️ <b>Заказ #{_esc(oid)} требует проверки</b>\n"
        f"📦 {_esc(od.get('product_title'))}\n"
        f"👤 {_esc(od.get('buyer'))}\n"
        f"❗ {_esc(reason[:300])}",
        keyboard=kb,
        etype='failure',
    )


def _fail_order(oid: str, err: Exception) -> None:
    with _orders_lock:
        od = _pending.get(oid)
        if not od:
            return
        chat_id = od.get('chat_id')
        buyer = od.get('buyer')
        title = od.get('product_title', '')
        code = getattr(err, 'code', 'ERROR')
    reason = _error_human(err)
    _record_fail()
    _log_event('order_failed', level=logging.ERROR, order_id=oid, code=code, reason=reason)

    can_refund = bool(cfg_get('auto_refund_enabled')) and code in REFUNDABLE_ERRORS
    if can_refund and _try_refund(oid):
        _finish_order(oid, 'REFUNDED', 0.0, {'error': reason})
        _fp_send(chat_id, _buyer_message('refund', order_id=oid, product_title=title, reason=reason), buyer)
        _notify_admin(
            f"💸 <b>Заказ #{_esc(oid)} - автовозврат</b>\n"
            f"📦 {_esc(title)}\n"
            f"👤 {_esc(buyer)}\n"
            f"❗ {_esc(reason[:300])}",
            etype='failure',
        )
        return

    _manual_check(oid, reason)


def _complete_order_success(oid: str, cost_rub: float, extra_info: str = '') -> None:
    od = _finish_order(oid, 'COMPLETED', cost_rub)
    if not od:
        return
    item_key = f"{od.get('service_type')}:{od.get('lot_id') or od.get('product_title')}"
    _record_sale(
        item_key,
        str(od.get('product_title') or ''),
        int(od.get('qty') or 1),
        float(od.get('price_rub') or 0.0) if od.get('currency') in ('', 'rub', '₽') else 0.0,
        float(cost_rub or 0.0),
        service_type=str(od.get('service_type') or 'boost'),
    )
    _request_stock_check()
    bal_txt = ''
    try:
        bal = _refresh_balance()
        bal_txt = f"\n💰 Баланс SteamSMM: {_fmt_rub(bal.get('balance'))} (осн. {_fmt_rub(bal.get('regular_balance'))})"
    except Exception:
        pass
    warn = ''
    price_rub = float(od.get('price_rub') or 0.0)
    if od.get('currency') in ('', 'rub', '₽') and price_rub > 0 and cost_rub > 0 and price_rub < cost_rub:
        warn = f'\n⚠️ <b>Продано дешевле закупки!</b> ({price_rub:.2f} ₽ &lt; {cost_rub:.2f} ₽)'
    _notify_admin(
        f"✅ <b>Заказ #{_esc(oid)} выполнен</b>\n"
        f"{_service_icon(od.get('service_type'))} {_esc(od.get('product_title'))} ×{od.get('qty')}\n"
        f"👤 {_esc(od.get('buyer'))}\n"
        f"💵 Продажа: {price_rub:.2f} {od.get('currency') or '₽'} | Закупка: {_fmt_rub(cost_rub)}"
        + (f'\nℹ️ {_esc(extra_info)}' if extra_info else '')
        + f'{bal_txt}{warn}',
        etype='success',
    )


def _format_rental_credentials(creds: Dict[str, Any]) -> List[str]:
    lines: List[str] = []
    login = creds.get('login') or creds.get('username') or creds.get('steam_login')
    password = creds.get('password') or creds.get('pass') or creds.get('steam_password')
    if login or password:
        lines.append(f'Логин: {login or "-"}')
        lines.append(f'Пароль: {password or "-"}')
    for extra_k, label in (('email', 'Почта'), ('email_password', 'Пароль почты'), ('note', 'Примечание'), ('credentials', 'Данные')):
        v = creds.get(extra_k)
        if v and str(v).strip():
            lines.append(f'{label}: {str(v).strip()}')
    if not lines:
        for k, v in creds.items():
            if not str(k).startswith('_') and v not in (None, ''):
                lines.append(f'{k}: {v}')
    return lines


def _fulfill_instant_order(oid: str, od: Dict[str, Any]) -> None:
    stype = str(od.get('service_type') or '')
    binding = dict(od.get('binding') or {})
    qty = max(1, int(od.get('qty') or 1))
    amount = max(1, int(od.get('amount') or 1))
    price_rub = float(od.get('price_rub') or 0.0)
    currency = str(od.get('currency') or '')

    if stype == 'database':
        db_id = str(binding.get('database_id') or '')
        values = _reserve_database_items(db_id, oid, qty)
        with _orders_lock:
            if oid in _pending:
                _pending[oid]['step'] = 'sending'
                _save_orders_state()
        delivery = _send_goods(oid, od['chat_id'], od['buyer'], values, od['product_title'], len(values))
        if not delivery.get('goods_sent'):
            with _orders_lock:
                if oid in _pending:
                    _pending[oid]['delivery_uncertain'] = True
                    _save_orders_state()
            _manual_check(oid, 'FunPay не подтвердил отправку аккаунтов из локальной базы. Резерв сохранён, проверьте вручную.')
            return
        _commit_database_reservation(db_id, oid)
        _complete_order_success(oid, 0.0, extra_info=f'База аккаунтов ({len(values)} шт.)')
        return

    client = _get_client()
    if not client:
        raise SteamSMMApiError('NO_API_KEY', 'API-токен SteamSMM не задан', 401)

    if stype == 'autoreg':
        cid = _resolve_autoreg_category_id(binding)
        if cid <= 0:
            raise SteamSMMApiError('PRODUCT_NOT_FOUND', 'Не указан category_id авторегов', 404)
        pinfo = client.autoreg_price(cid, qty)
        est_cost = _parse_price(pinfo.get('total_cost', pinfo.get('total_price', pinfo.get('price'))))
        _check_loss_protection(price_rub, currency, est_cost)
        _check_balance_for_service('autoreg', est_cost)

        res = client.autoreg_create(cid, qty)
        accounts = res.get('accounts')
        if not isinstance(accounts, list) or not accounts:
            raw_txt = str(res.get('accounts_text') or '').strip()
            accounts = [ln.strip() for ln in raw_txt.splitlines() if ln.strip()]
        if not accounts:
            raise SteamSMMApiError('AUTOREG_FAILED', 'SteamSMM не вернул список аккаунтов', 200)
        actual_cost = _parse_price(res.get('cost', res.get('total_cost', est_cost)))
        warning = str(res.get('warning') or '').strip()
        with _orders_lock:
            if oid in _pending:
                _pending[oid]['smm_order_id'] = str(res.get('order_id') or '')
                _pending[oid]['cost_rub'] = actual_cost
                _pending[oid]['step'] = 'sending'
                _save_orders_state()
        delivery = _send_goods(oid, od['chat_id'], od['buyer'], accounts, od['product_title'], len(accounts))
        if not delivery.get('goods_sent'):
            with _orders_lock:
                if oid in _pending:
                    _pending[oid]['delivery_uncertain'] = True
                    _save_orders_state()
            _manual_check(oid, 'FunPay не подтвердил отправку авторегов. Повторная покупка заблокирована.')
            return
        if warning:
            _fp_send(od['chat_id'], f'⚠️ Обратите внимание: выдано {len(accounts)} из {qty} шт. ({warning})', od['buyer'])
        _complete_order_success(oid, actual_cost, extra_info=warning)
        return

    if stype == 'minecraft_cape':
        ctype = str(binding.get('cape_type') or '').strip() or None
        cid = int(binding.get('category_id') or 0) or None
        pinfo = client.cape_price(qty, cape_type=ctype, category_id=cid)
        est_cost = _parse_price(pinfo.get('total_cost', pinfo.get('total_price', pinfo.get('price'))))
        _check_loss_protection(price_rub, currency, est_cost)
        _check_balance_for_service('minecraft_cape', est_cost)

        res = client.cape_create(qty, cape_type=ctype, category_id=cid)
        keys = res.get('keys')
        if not isinstance(keys, list) or not keys:
            raw_txt = str(res.get('keys_text') or '').strip()
            keys = [ln.strip() for ln in raw_txt.splitlines() if ln.strip()]
        if not keys:
            raise SteamSMMApiError('CAPE_CREATE_FAILED', 'SteamSMM не вернул ключи плащей', 200)
        actual_cost = _parse_price(res.get('cost', res.get('total_cost', est_cost)))
        with _orders_lock:
            if oid in _pending:
                _pending[oid]['smm_order_id'] = str(res.get('order_id') or '')
                _pending[oid]['cost_rub'] = actual_cost
                _pending[oid]['step'] = 'sending'
                _save_orders_state()
        delivery = _send_goods(oid, od['chat_id'], od['buyer'], keys, od['product_title'], len(keys))
        if not delivery.get('goods_sent'):
            with _orders_lock:
                if oid in _pending:
                    _pending[oid]['delivery_uncertain'] = True
                    _save_orders_state()
            _manual_check(oid, 'FunPay не подтвердил отправку ключей плащей. Повторная покупка заблокирована.')
            return
        _complete_order_success(oid, actual_cost)
        return

    if stype == 'rental':
        pid = int(binding.get('product_id') or 0)
        hours = max(1, int(binding.get('duration_hours') or 24) * amount)
        pinfo = client.rental_calculate_price(pid, hours)
        est_cost = _parse_price(pinfo.get('total_cost', pinfo.get('total_price', pinfo.get('amount', pinfo.get('price')))))
        _check_loss_protection(price_rub, currency, est_cost)
        _check_balance_for_service('rental', est_cost)

        with _orders_lock:
            cur = _pending.get(oid)
            if not cur:
                return
            idem_key = str(cur.get('rental_idempotency_key') or f'fpc-rent-{oid}')
            cur['rental_idempotency_key'] = idem_key
            cur['rental_hours'] = hours
            _save_orders_state()

        rent_res = client.rental_rent(pid, hours, idem_key)
        rental_id = str(rent_res.get('rental_id') or rent_res.get('id') or '')
        if not rental_id:
            raise SteamSMMApiError('RENTAL_REJECTED', 'API не вернул rental_id', 200)
        actual_cost = _parse_price(rent_res.get('amount', rent_res.get('total_cost', est_cost)))
        starts_at = str(rent_res.get('starts_at') or _now_str())
        ends_at = str(rent_res.get('ends_at') or '-')
        actual_hours = int(rent_res.get('hours') or hours)

        with _orders_lock:
            if oid in _pending:
                _pending[oid]['rental_id'] = rental_id
                _pending[oid]['cost_rub'] = actual_cost
                _pending[oid]['step'] = 'sending'
                _save_orders_state()

        creds = client.rental_credentials(rental_id)
        cred_lines = _format_rental_credentials(creds)
        if not cred_lines:
            raise SteamSMMApiError('CREDENTIALS_UNAVAILABLE', f'Не удалось получить данные аренды #{rental_id}', 200)

        with _rentals_lock:
            _rentals[rental_id] = {
                'rental_id': rental_id,
                'order_id': oid,
                'chat_id': od.get('chat_id'),
                'buyer': od.get('buyer', ''),
                'product_id': pid,
                'product_title': od.get('product_title', f'Игра #{pid}'),
                'hours': actual_hours,
                'starts_at': starts_at,
                'ends_at': ends_at,
                'status': str(rent_res.get('status') or 'active'),
                'created_at': _now_str(),
            }
            _save_rentals()

        header = _buyer_message(
            'rental_header',
            order_id=oid,
            product_title=od.get('product_title', ''),
            hours=actual_hours,
            ends_at=ends_at,
            rental_id=rental_id,
        )
        delivery = _send_goods(oid, od['chat_id'], od['buyer'], cred_lines, od['product_title'], actual_hours, header_override=header)
        if not delivery.get('goods_sent'):
            with _orders_lock:
                if oid in _pending:
                    _pending[oid]['delivery_uncertain'] = True
                    _save_orders_state()
            _manual_check(oid, f'Аренда #{rental_id} оплачена, но FunPay не подтвердил отправку данных. Выдайте вручную!')
            return
        _complete_order_success(oid, actual_cost, extra_info=f'rental_id={rental_id}, {actual_hours}ч (до {ends_at})')
        return


def _fulfill_interactive_order(oid: str, od: Dict[str, Any]) -> None:
    client = _get_client()
    if not client:
        raise SteamSMMApiError('NO_API_KEY', 'API-токен SteamSMM не задан', 401)
    stype = str(od.get('service_type') or '')
    binding = dict(od.get('binding') or {})
    qty = max(1, int(od.get('qty') or 1))
    amount = max(1, int(od.get('amount') or 1))
    price_rub = float(od.get('price_rub') or 0.0)
    currency = str(od.get('currency') or '')
    buyer_data = str(od.get('buyer_data') or '').strip()

    if stype in ('boost', 'reward_pack'):
        act = 'reward_pack' if stype == 'reward_pack' else str(binding.get('action_type') or 'comment')
        pinfo = client.get_order_price(act, qty)
        est_cost = _parse_price(pinfo.get('total_cost'))
        _check_loss_protection(price_rub, currency, est_cost)
        _check_balance_for_service(stype, est_cost)

        res = client.create_order(
            act,
            qty,
            buyer_data,
            comment_variant=binding.get('comment_variant') if act == 'comment_premium' else None,
            delay_min_minutes=binding.get('delay_min_minutes') if act == 'comment_premium' else None,
            delay_max_minutes=binding.get('delay_max_minutes') if act == 'comment_premium' else None,
        )
        smm_oid = str(res.get('order_id') or '')
        actual_cost = _parse_price(res.get('cost', est_cost))
        with _orders_lock:
            if oid in _pending:
                _pending[oid]['smm_order_id'] = smm_oid
                _pending[oid]['cost_rub'] = actual_cost
                _pending[oid]['step'] = 'smm_polling'
                _pending[oid]['next_poll_at'] = time.time() + 20.0
                _save_orders_state()
        _fp_send(
            od['chat_id'],
            _buyer_message('order_started', order_id=oid, product_title=od['product_title'], qty=qty, smm_order_id=smm_oid),
            od['buyer'],
        )
        _notify_admin(
            f"🚀 <b>Заказ #{_esc(oid)} запущен в SteamSMM</b>\n"
            f"{_service_icon(stype)} {_esc(od['product_title'])} ×{qty}\n"
            f"🆔 SteamSMM ID: <code>{_esc(smm_oid)}</code>\n"
            f"💰 Закупка: {_fmt_rub(actual_cost)}",
            etype='new_order',
        )
        return

    if stype == 'commend_cs2':
        check = client.commend_check(buyer_data)
        on_server = bool(check.get('on_server'))
        if not on_server:
            with _orders_lock:
                cur = _pending.get(oid)
                if cur:
                    first = not cur.get('commend_wait_notified')
                    cur['step'] = 'commend_wait_server'
                    cur['commend_wait_started_at'] = float(cur.get('commend_wait_started_at') or time.time())
                    cur['next_poll_at'] = time.time() + 12.0
                    cur['commend_wait_notified'] = True
                    _save_orders_state()
                else:
                    first = False
            if first:
                _fp_send(
                    od['chat_id'],
                    _buyer_message('commend_not_on_server', order_id=oid, server=CS2_COMMEND_SERVER, product_title=od['product_title']),
                    od['buyer'],
                )
            return

        friendly = int(binding.get('friendly') or 0) * amount
        teacher = int(binding.get('teacher') or 0) * amount
        leader = int(binding.get('leader') or 0) * amount
        max_val = max(friendly, teacher, leader)
        if max_val < 15 or max_val > 7500:
            raise SteamSMMApiError('QTY_LIMIT', f'Максимум похвал ({max_val}) вне допустимого диапазона 15-7500', 400)
        pinfo = client.commend_price(friendly, teacher, leader)
        est_cost = _parse_price(pinfo.get('total_cost'))
        _check_loss_protection(price_rub, currency, est_cost)
        _check_balance_for_service('commend_cs2', est_cost)

        res = client.commend_create(buyer_data, friendly, teacher, leader)
        smm_oid = str(res.get('order_id') or '')
        actual_cost = _parse_price(res.get('cost', res.get('total_cost', est_cost)))
        with _orders_lock:
            if oid in _pending:
                _pending[oid]['smm_order_id'] = smm_oid
                _pending[oid]['cost_rub'] = actual_cost
                _pending[oid]['step'] = 'commend_polling'
                _pending[oid]['next_poll_at'] = time.time() + 8.0
                _save_orders_state()
        _fp_send(
            od['chat_id'],
            _buyer_message('order_started', order_id=oid, product_title=od['product_title'], qty=max_val, smm_order_id=smm_oid)
            + '\n⚠️ Оставайтесь на сервере до полного завершения.',
            od['buyer'],
        )
        _notify_admin(
            f"🎯 <b>Похвала CS2 по заказу #{_esc(oid)} запущена</b>\n"
            f"📦 {friendly}/{teacher}/{leader} · <code>{_esc(smm_oid)}</code>\n"
            f"💰 Закупка: {_fmt_rub(actual_cost)}",
            etype='new_order',
        )
        return

    if stype == 'steam_gift':
        sub_id = int(binding.get('sub_id') or 0)
        region = str(binding.get('region') or 'ru').lower()
        service_id = int(binding.get('service_id') or _gift_stock_cache.get('service_id') or STEAM_GIFT_DEFAULT_SERVICE_ID)
        gift_name = str(binding.get('gift_name') or 'Подарок')
        gift_desc = str(binding.get('gift_description') or '')

        with _orders_lock:
            cur = _pending.get(oid)
            if not cur:
                return
            custom_id = str(cur.get('gift_custom_id') or uuid.uuid4())
            cur['gift_custom_id'] = custom_id
            already_created = bool(cur.get('gift_reserved'))
            already_paid = bool(cur.get('gift_pay_attempted'))
            _save_orders_state()

        if already_paid:
            with _orders_lock:
                if oid in _pending:
                    _pending[oid]['step'] = 'gift_polling'
                    _pending[oid]['next_poll_at'] = time.time() + 30.0
                    _save_orders_state()
            return

        if not already_created:
            try:
                pinfo = client.gift_price(sub_id, region)
                est = _parse_price(pinfo.get('total_to_pay', pinfo.get('total_cost', pinfo.get('price'))))
                if est > 0:
                    _check_loss_protection(price_rub, currency, est)
                    _check_balance_for_service('steam_gift', est)
            except SteamSMMApiError:
                raise
            except Exception:
                pass

            res = client.gift_create_order(
                service_id=service_id,
                custom_id=custom_id,
                region=region,
                sub_id=sub_id,
                friend_link=buyer_data,
                gift_name=gift_name,
                gift_description=gift_desc,
            )
            http_st = int(res.get('_http_status') or 201)
            st_txt = str(res.get('status') or '').lower()
            total_to_pay = _parse_price(res.get('total_to_pay', res.get('cost', res.get('price'))))

            with _orders_lock:
                if oid in _pending:
                    _pending[oid]['gift_reserved'] = True
                    if total_to_pay > 0:
                        _pending[oid]['cost_rub'] = total_to_pay
                    _save_orders_state()

            if http_st == 202 or st_txt == 'in_progress':
                with _orders_lock:
                    if oid in _pending:
                        _pending[oid]['step'] = 'gift_reserving'
                        _pending[oid]['next_poll_at'] = time.time() + 15.0
                        _save_orders_state()
                _fp_send(od['chat_id'], f'⏳ Создаю резерв подарка по заказу #{oid}, пожалуйста, подождите…', od['buyer'])
                return
        else:
            total_to_pay = float(od.get('cost_rub') or 0.0)

        _pay_reserved_gift_order(oid, custom_id, total_to_pay)


def _pay_reserved_gift_order(oid: str, custom_id: str, total_to_pay: float) -> None:
    client = _get_client()
    if not client:
        raise SteamSMMApiError('NO_API_KEY', 'API-токен SteamSMM не задан', 401)
    with _orders_lock:
        od = _pending.get(oid)
        if not od:
            return
        if od.get('gift_pay_attempted'):
            od['step'] = 'gift_polling'
            od['next_poll_at'] = time.time() + 30.0
            _save_orders_state()
            return
        price_rub = float(od.get('price_rub') or 0.0)
        currency = str(od.get('currency') or '')
        chat_id = od.get('chat_id')
        buyer = od.get('buyer')
        title = od.get('product_title', '')

    if total_to_pay > 0:
        _check_loss_protection(price_rub, currency, total_to_pay)
        _check_balance_for_service('steam_gift', total_to_pay)

    with _orders_lock:
        if oid in _pending:
            _pending[oid]['gift_pay_attempted'] = True
            if total_to_pay > 0:
                _pending[oid]['cost_rub'] = total_to_pay
            _save_orders_state()

    try:
        pay_res = client.gift_pay_order(custom_id)
    except SteamSMMNetworkError as e:
        logger.warning(f'{LP} #{oid} gift_pay_order network/timeout ({e}) -> switching to order_info polling')
        with _orders_lock:
            if oid in _pending:
                _pending[oid]['step'] = 'gift_polling'
                _pending[oid]['next_poll_at'] = time.time() + 30.0
                _save_orders_state()
        return

    pay_status = str(pay_res.get('status') or '').lower()
    if pay_status == 'insufficient':
        raise SteamSMMApiError('INSUFFICIENT_BALANCE', 'Недостаточно обычного баланса для оплаты Steam Подарка', 402)
    if pay_status in ('failed', 'refunded'):
        raise SteamSMMApiError('ORDER_FAILED' if pay_status == 'failed' else 'ORDER_REFUNDED', f'Оплата подарка вернула статус: {pay_status}', 400)
    if pay_status == 'completed':
        order_url = f'https://funpay.com/orders/{oid}/'
        _fp_send(chat_id, _buyer_message('order_completed', order_id=oid, order_url=order_url, product_title=title), buyer)
        _complete_order_success(oid, total_to_pay, extra_info=f'gift custom_id={custom_id}')
        return

    with _orders_lock:
        if oid in _pending:
            _pending[oid]['step'] = 'gift_polling'
            _pending[oid]['next_poll_at'] = time.time() + 35.0
            _save_orders_state()
    _fp_send(chat_id, _buyer_message('order_started', order_id=oid, product_title=title, smm_order_id=custom_id) + '\n📩 Примите заявку в друзья от бота Steam, чтобы получить подарок.', buyer)
    _notify_admin(
        f"🎁 <b>Steam Подарок #{_esc(oid)} оплачен и отправляется</b>\n"
        f"🎮 {_esc(title)}\n"
        f"🆔 <code>{_esc(custom_id)}</code>\n"
        f"💰 К оплате: {_fmt_rub(total_to_pay)}",
        etype='new_order',
    )


MAX_BUYER_TARGET_RETRIES = 6

_SELLER_ONLY_ERROR_CODES = {
    'NO_API_KEY', 'UNAUTHORIZED', 'INVALID_TOKEN', 'INSUFFICIENT_BALANCE',
    'LOSS_BLOCK', 'QTY_LIMIT', 'NO_STOCK', 'OUT_OF_STOCK', 'SERVER_ERROR',
    'DATABASE_STOCK', 'DATABASE_MISSING',
}

_BUYER_TARGET_KEYWORDS = (
    'comment', 'public', 'private', 'profile', 'target', 'link', 'url',
    'steam', 'friend', 'region', 'not found', 'invalid', 'group', 'review',
    'workshop', 'curator', 'already', 'on_server', 'server',
    'коммент', 'профил', 'приват', 'ссылк', 'закрыт', 'не найден', 'некоррект', 'регион',
)


def _is_buyer_target_error(err: SteamSMMApiError, od: Dict[str, Any]) -> bool:
    stype = str(od.get('service_type') or '')
    if not _service_meta(stype).get('needs_buyer_input'):
        return False
    if od.get('smm_order_id') or od.get('gift_pay_attempted'):
        return False
    if err.code in _SELLER_ONLY_ERROR_CODES:
        return False
    if int(od.get('target_retries') or 0) >= MAX_BUYER_TARGET_RETRIES:
        return False
    hay = f'{err.code} {err.message}'.lower()
    if any(kw in hay for kw in _BUYER_TARGET_KEYWORDS):
        return True
    return err.http_status in (400, 404, 409)


def _buyer_target_error_reason(err: SteamSMMApiError) -> str:
    msg = str(err.message or '').strip()
    low = msg.lower()
    if 'comment' in low and ('public' in low or 'accept' in low or 'closed' in low or 'disabled' in low):
        return 'у указанного профиля Steam закрыты публичные комментарии.'
    if 'private' in low or 'приват' in low:
        return 'указанный профиль Steam скрыт (приватный).'
    if 'friendlink' in low or 'friend link' in low or 's.team' in low:
        return 'указанная ссылка приглашения в друзья (Friend Link) недействительна.'
    if 'region' in low or 'регион' in low:
        return 'регион указанного аккаунта Steam не подходит для доставки подарка.'
    if 'not found' in low or 'не найден' in low:
        return 'указанный профиль или страница Steam не найдены.'
    if 'already' in low and ('active' in low or 'order' in low or 'running' in low):
        return 'для этого профиля уже выполняется активный заказ.'
    return msg or _error_human(err)


def _ask_buyer_retry_target(oid: str, err: SteamSMMApiError) -> None:
    reason = _buyer_target_error_reason(err)
    with _orders_lock:
        od = _pending.get(oid)
        if not od:
            return
        od['step'] = 'awaiting_buyer_data'
        od['buyer_data'] = ''
        od['error'] = ''
        od['error_hold'] = False
        od['target_retries'] = int(od.get('target_retries') or 0) + 1
        if str(od.get('service_type') or '') == 'steam_gift' and not od.get('gift_pay_attempted'):
            od['gift_custom_id'] = ''
            od['gift_reserved'] = False
        chat_id = od.get('chat_id')
        buyer = od.get('buyer')
        title = od.get('product_title', '')
        lot_id = od.get('lot_id')
        _save_orders_state()
    _log_event('buyer_target_retry', order_id=oid, reason=reason, code=err.code)
    _fp_send(
        chat_id,
        _buyer_message('buyer_target_error', lot_id=lot_id, order_id=oid, product_title=title, reason=reason),
        buyer,
    )


def _process_order_work(oid: str) -> None:
    with _orders_lock:
        od = _pending.get(oid)
        if not od:
            return
        od = dict(od)
        _pending[oid]['step'] = 'processing'
        _save_orders_state()

    stype = str(od.get('service_type') or '')
    needs_input = bool(_service_meta(stype).get('needs_buyer_input', False))
    try:
        if needs_input:
            _fulfill_interactive_order(oid, od)
        else:
            _fulfill_instant_order(oid, od)
    except SteamSMMNetworkError as e:
        _manual_check(oid, str(e))
    except SteamSMMApiError as e:
        if _is_buyer_target_error(e, od):
            _ask_buyer_retry_target(oid, e)
        else:
            _fail_order(oid, e)
    except Exception as e:
        logger.exception(f'{LP} #{oid} неожиданная ошибка выполнения: {e}')
        _notify_admin(f'⚠️ <b>Ошибка плагина в заказе #{_esc(oid)}</b>\n{_esc(str(e)[:300])}', etype='error')
        _manual_check(oid, str(e))


def process_order(oid: str, manual: bool = False) -> None:
    with _orders_lock:
        od = _pending.get(oid)
        if not od or oid in _active_workers or oid in _processed or od.get('delivery_uncertain'):
            return
        if _order_error_hold(od):
            if not manual:
                return
            od['error_hold'] = False
            od['error'] = ''
            od['step'] = 'processing'
            _save_orders_state()
        _active_workers.add(oid)
    try:
        _process_order_work(oid)
    except Exception as e:
        logger.exception(f'{LP} #{oid} ошибка process_order: {e}')
        _manual_check(oid, str(e))
    finally:
        with _orders_lock:
            _active_workers.discard(oid)


def _message_chat_id(event: Any, msg: Any = None):
    for obj in (msg, event):
        if obj is None:
            continue
        for attr in ('chat_id', 'chatId'):
            cid = _normalize_chat_id(getattr(obj, attr, None))
            if cid is not None:
                return cid
        chat = getattr(obj, 'chat', None)
        cid = _normalize_chat_id(getattr(chat, 'id', None))
        if cid is not None:
            return cid
    return None


def _is_own_message(msg: Any) -> bool:
    if cardinal is None or msg is None:
        return False
    try:
        my_id = getattr(cardinal.account, 'id', None)
        author_id = getattr(msg, 'author_id', None)
        if my_id is not None and author_id is not None and int(my_id) == int(author_id):
            return True
        my_name = str(getattr(cardinal.account, 'username', '') or '').strip().lower()
        author = str(getattr(msg, 'author', '') or '').strip().lower()
        if my_name and author and my_name == author:
            return True
        if getattr(msg, 'by_bot', False):
            return True
    except Exception:
        pass
    return False


def _pending_awaiting_for_chat(chat_id: Any, author: Optional[str] = None) -> Optional[str]:
    cid_str = str(chat_id) if chat_id is not None else ''
    author_low = str(author or '').strip().lower()
    if not cid_str and not author_low:
        return None
    with _orders_lock:
        for oid, od in _pending.items():
            if _order_error_hold(od):
                continue
            if str(od.get('step') or '') not in ('awaiting_buyer_data', 'commend_wait_server'):
                continue
            od_cid = str(od.get('chat_id') or '')
            od_buyer = str(od.get('buyer') or '').strip().lower()
            if (cid_str and od_cid == cid_str) or (author_low and od_buyer and od_buyer == author_low):
                return str(oid)
    return None


def _handle_buyer_reply(event: Any, msg: Any, text: str) -> bool:
    if msg is None or getattr(event, 'message', None) is None and getattr(msg, 'author', None) is None:
        return False
    if _is_own_message(msg):
        return False
    msg_author = str(getattr(msg, 'author', None) or '').strip()
    author_id = getattr(msg, 'author_id', None)
    if not msg_author or msg_author.lower() == 'funpay' or author_id == 0:
        return False

    chat_id = _message_chat_id(event, msg)
    oid = _pending_awaiting_for_chat(chat_id, msg_author)
    if not oid:
        return False

    clean = str(text or '').strip()
    if not clean or ORDER_PAID_RE.search(clean) or MSG_SEP in clean or clean.startswith('FunPay:'):
        return False
    msg_type = str(getattr(msg, 'type', '') or '').upper()
    if msg_type and 'NON_SYSTEM' not in msg_type and msg_type != 'MESSAGE':
        return False

    with _orders_lock:
        od = _pending.get(oid)
        if not od or _order_error_hold(od):
            return False
        step = str(od.get('step') or '')
        stype = str(od.get('service_type') or '')
        buyer = str(od.get('buyer') or '').strip()
        title = od.get('product_title', '')

    if buyer and msg_author.lower() != buyer.lower():
        return False

    if step == 'commend_wait_server':
        new_target = _extract_commend_target(clean)
        with _orders_lock:
            if oid in _pending:
                if new_target:
                    _pending[oid]['buyer_data'] = new_target
                _pending[oid]['commend_wait_notified'] = False
                _save_orders_state()
        _fp_send(chat_id, f'🔍 Проверяю наличие на сервере {CS2_COMMEND_SERVER} для заказа #{oid}…', buyer)
        threading.Thread(target=process_order, args=(oid,), daemon=True).start()
        return True

    if step != 'awaiting_buyer_data':
        return False

    extracted: Optional[str] = None
    if stype in ('boost', 'reward_pack'):
        extracted = _extract_steam_url(clean)
        if not extracted:
            _fp_send(
                chat_id,
                f'⚠️ Не увидел ссылку Steam в вашем сообщении для заказа #{oid}.\n'
                'Отправьте полную ссылку вида https://steamcommunity.com/...',
                buyer,
            )
            return True
    elif stype == 'commend_cs2':
        extracted = _extract_commend_target(clean)
        if not extracted:
            _fp_send(
                chat_id,
                f'⚠️ Для заказа #{oid} отправьте ссылку на профиль Steam (https://steamcommunity.com/id/...) или ваш SteamID64 (17 цифр, начинается на 7656119...).',
                buyer,
            )
            return True
    elif stype == 'steam_gift':
        extracted = _extract_friend_link(clean)
        if not extracted:
            _fp_send(
                chat_id,
                f'⚠️ Для отправки подарка по заказу #{oid} нужна ссылка приглашения в друзья Steam вида:\n'
                'https://s.team/p/abc-defg/12345678\n'
                'Её можно создать в Steam → Друзья → Добавить в друзья → «Создать приглашение».',
                buyer,
            )
            return True
    else:
        extracted = clean[:500]

    with _orders_lock:
        cur = _pending.get(oid)
        if not cur or str(cur.get('step') or '') != 'awaiting_buyer_data':
            return False
        if isinstance(chat_id, int) and chat_id > 0:
            cur['chat_id'] = chat_id
        cur['buyer_data'] = extracted
        cur['step'] = 'processing'
        _save_orders_state()

    _log_event('buyer_data_captured', order_id=oid, service=stype, chat_id=chat_id)
    _fp_send(chat_id, f'✅ Данные по заказу #{oid} ({title}) получены! Запускаю выполнение…', buyer)
    threading.Thread(target=process_order, args=(oid,), daemon=True).start()
    return True


def _cmd_dedup_claim(kind: str, chat_id: Any, text: str) -> bool:
    key = f'{kind}:{chat_id}:{text.strip().lower()}'
    now = time.time()
    with _cmd_dedup_lock:
        for k in [x for x, ts in list(_cmd_dedup_seen.items()) if now - ts > 12.0]:
            _cmd_dedup_seen.pop(k, None)
        if key in _cmd_dedup_seen:
            return False
        _cmd_dedup_seen[key] = now
        return True


def _find_buyer_rentals(chat_id: Any, buyer_username: Optional[str] = None) -> List[Dict[str, Any]]:
    cid_s = str(chat_id) if chat_id is not None else ''
    b_low = str(buyer_username or '').strip().lower()
    res = []
    with _rentals_lock:
        for r in _rentals.values():
            if not isinstance(r, dict):
                continue
            st = str(r.get('status') or 'active').lower()
            if st in ('ended', 'expired', 'cancelled', 'completed'):
                continue
            if cid_s and str(r.get('chat_id') or '') == cid_s:
                res.append(dict(r))
            elif b_low and str(r.get('buyer') or '').strip().lower() == b_low:
                res.append(dict(r))
    res.sort(key=lambda x: str(x.get('created_at') or ''), reverse=True)
    return res


def _handle_rental_buyer_command(event: Any, msg: Any, text: str) -> bool:
    if not cfg_get('buyer_rental_commands_enabled'):
        return False
    if _is_own_message(msg):
        return False
    clean = _clean_text(text)
    m_guard = GUARD_COMMAND_RE.fullmatch(clean)
    m_stat = RENTAL_STATUS_CMD_RE.fullmatch(clean)
    if not m_guard and not m_stat:
        return False

    chat_id = _message_chat_id(event, msg)
    buyer = str(getattr(msg, 'author', '') or '')
    if not _cmd_dedup_claim('rental_cmd', chat_id, clean):
        return True

    rentals = _find_buyer_rentals(chat_id, buyer)
    if not rentals:
        _fp_send(chat_id, 'ℹ️ У вас нет активной аренды аккаунта Steam в этом чате.', buyer)
        return True

    client = _get_client()
    if not client:
        _fp_send(chat_id, '⚠️ Сервис временно недоступен, обратитесь к продавцу.', buyer)
        return True

    target_arg = (m_guard.group(1) if m_guard else m_stat.group(1)) if (m_guard or m_stat) else None
    target = rentals[0]
    if target_arg:
        for r in rentals:
            if str(r.get('rental_id')) == str(target_arg) or str(r.get('order_id')) == str(target_arg):
                target = r
                break

    rid = str(target.get('rental_id') or '')
    if m_guard:
        try:
            data = client.rental_guard_code(rid)
            code = str(data.get('code') or data.get('guard_code') or '').strip()
            if code:
                _fp_send(chat_id, f'🔐 Код Steam Guard для аренды ({target.get("product_title", "")}):', buyer)
                _fp_send_goods_without_marker(chat_id, code, buyer)
            else:
                _fp_send(chat_id, '⏳ Код Steam Guard пока не получен. Попробуйте через 10-15 секунд.', buyer)
        except SteamSMMApiError as e:
            if e.code == 'RATE_LIMITED':
                _fp_send(chat_id, '⏱ Слишком частый запрос кода Steam Guard. Подождите 15-30 секунд и напишите !код снова.', buyer)
            elif e.code in ('RENTAL_ENDED', 'CREDENTIALS_UNAVAILABLE'):
                with _rentals_lock:
                    if rid in _rentals:
                        _rentals[rid]['status'] = 'ended'
                        _save_rentals()
                _fp_send(chat_id, '⌛ Срок вашей аренды уже завершён.', buyer)
            else:
                _fp_send(chat_id, f'⚠️ Не удалось получить код Steam Guard: {_error_human(e)}', buyer)
        except Exception:
            _fp_send(chat_id, '⚠️ Временная ошибка получения кода Steam Guard. Попробуйте через минуту.', buyer)
        return True

    try:
        st_data = client.rental_status(rid)
        st = str(st_data.get('status') or target.get('status') or 'active')
        starts = str(st_data.get('starts_at') or target.get('starts_at') or '-')
        ends = str(st_data.get('ends_at') or target.get('ends_at') or '-')
        with _rentals_lock:
            if rid in _rentals:
                _rentals[rid]['status'] = st
                _rentals[rid]['starts_at'] = starts
                _rentals[rid]['ends_at'] = ends
                _save_rentals()
        _fp_send(
            chat_id,
            f'🔑 Аренда: {target.get("product_title", "")}\n'
            f'📊 Статус: {st}\n'
            f'🕒 Начало: {starts}\n'
            f'⌛ Окончание: {ends}\n'
            'Для получения кода Steam Guard напишите: !код',
            buyer,
        )
    except Exception as e:
        _fp_send(chat_id, f'⚠️ Не удалось проверить статус аренды: {_error_human(e)}', buyer)
    return True


def _handle_stock_command(event: Any, msg: Any, text: str) -> bool:
    if not cfg_get('buyer_stock_command_enabled') or _is_own_message(msg):
        return False
    clean = _clean_text(text)
    m_lot = STOCK_COMMAND_RE.fullmatch(clean)
    m_help = STOCK_COMMAND_HELP_RE.fullmatch(clean)
    if not m_lot and not m_help:
        return False
    chat_id = _message_chat_id(event, msg)
    buyer = str(getattr(msg, 'author', '') or '')
    if not _cmd_dedup_claim('stock', chat_id, clean):
        return True
    if m_help:
        _fp_send(chat_id, '📦 Чтобы проверить наличие товара, отправьте: !сток_IDЛОТА (например, !сток_12345678)', buyer)
        return True
    lot_id = m_lot.group(1)
    with _bindings_lock:
        b = _bindings.get(str(lot_id))
    if not b:
        return False
    b = _normalize_binding(b)
    ok, stock = _binding_source_stock(b, max_age=20.0)
    if stock is None:
        st_txt = 'в наличии ✅' if ok else 'временно недоступно ❌'
    else:
        st_txt = f'в наличии {stock} шт. ✅' if ok else f'нет в наличии ({stock} шт.) ❌'
    _fp_send(chat_id, f'📦 Лот #{lot_id} ({b.get("product_title") or b.get("lot_name")}): {st_txt}', buyer)
    return True


def _handle_new_order_work(cardinal_obj, event, *args) -> None:
    global cardinal
    if cardinal is None:
        cardinal = cardinal_obj
    if not cfg_get('plugin_enabled'):
        return
    order = getattr(event, 'order', None) or event
    oid = str(getattr(order, 'id', '') or '')
    if not oid:
        return
    raw_status = getattr(order, 'status', None)
    status_txt = str(getattr(raw_status, 'name', None) or getattr(raw_status, 'value', None) or raw_status or '')
    if status_txt and status_txt.upper().split('.')[-1] != 'PAID':
        return
    with _orders_lock:
        if oid in _processed or oid in _pending or oid in _seen:
            return
        _seen.add(oid)

    try:
        lot_id, raw_binding, full_order = _find_binding(order, event)
        binding = _normalize_binding(raw_binding) if raw_binding else None
    except Exception as e:
        logger.error(f'{LP} #{oid} ошибка матчинга: {e}')
        lot_id, binding, full_order = (None, None, None)

    if not binding:
        with _orders_lock:
            _seen.discard(oid)
        return

    src = full_order or order
    amount = getattr(src, 'amount', None)
    if amount is None:
        amount = getattr(order, 'amount', None)
    try:
        amount = max(1, int(amount))
    except Exception:
        amount = 1

    stype = str(binding.get('service_type') or 'boost')
    if stype in ('boost', 'reward_pack', 'autoreg', 'minecraft_cape', 'database'):
        qty = max(1, int(binding.get('qty_per_unit') or 1)) * amount
    elif stype == 'rental':
        qty = max(1, int(binding.get('duration_hours') or 24)) * amount
    elif stype == 'commend_cs2':
        qty = max(int(binding.get('friendly') or 0), int(binding.get('teacher') or 0), int(binding.get('leader') or 0)) * amount
    else:
        qty = amount

    buyer = str(getattr(src, 'buyer_username', None) or getattr(order, 'buyer_username', None) or getattr(order, 'buyer', '') or '')
    chat_id = _normalize_chat_id(getattr(src, 'chat_id', None) or getattr(order, 'chat_id', None))
    if not isinstance(chat_id, int) and buyer:
        try:
            ch = cardinal.account.get_chat_by_name(buyer, True)
            if ch:
                resolved_cid = _normalize_chat_id(getattr(ch, 'id', None))
                if resolved_cid is not None:
                    chat_id = resolved_cid
        except Exception:
            pass

    raw_price = None
    for candidate_obj in (order, src):
        if candidate_obj is None:
            continue
        for attr in ('price', 'sum'):
            val = getattr(candidate_obj, attr, None)
            if val is not None and _parse_price(val) > 0:
                raw_price = val
                break
        if raw_price is not None:
            break
    price_rub = _parse_price(raw_price)
    cur_obj = getattr(order, 'currency', None) or getattr(src, 'currency', None) or ''
    currency = str(getattr(cur_obj, 'name', None) or getattr(cur_obj, 'value', None) or cur_obj or '').strip().lower()
    if currency in ('1', '₽', 'rur'):
        currency = 'rub'
    product_title = str(binding.get('product_title') or binding.get('lot_name') or _service_label(stype))

    max_qty = max(1, int(cfg_get('max_order_qty') or 2000))
    if stype in ('boost', 'reward_pack', 'autoreg', 'minecraft_cape') and qty > max_qty:
        with _orders_lock:
            _seen.discard(oid)
            _pending[oid] = {
                'order_id': oid, 'lot_id': lot_id, 'service_type': stype, 'binding': binding,
                'product_title': product_title, 'buyer': buyer, 'chat_id': chat_id,
                'amount': amount, 'qty': qty, 'price_rub': price_rub, 'currency': currency,
                'step': 'manual_check', 'error_hold': True, 'created_at': _now_str(),
            }
            _save_orders_state()
        _fail_order(oid, SteamSMMApiError('QTY_LIMIT', f'Запрошено {qty} шт., лимит плагина: {max_qty} шт.', 400))
        return

    needs_input = bool(_service_meta(stype).get('needs_buyer_input', False))
    od = {
        'order_id': oid,
        'lot_id': str(lot_id or ''),
        'service_type': stype,
        'binding': binding,
        'product_title': product_title,
        'buyer': buyer,
        'chat_id': chat_id,
        'amount': amount,
        'qty': qty,
        'price_rub': price_rub,
        'currency': currency,
        'step': 'awaiting_buyer_data' if needs_input else 'queued',
        'buyer_data': '',
        'smm_order_id': '',
        'cost_rub': 0.0,
        'error': '',
        'error_hold': False,
        'created_at': _now_str(),
        'created_ts': time.time(),
    }
    with _orders_lock:
        _pending[oid] = od
        _seen.discard(oid)
        _save_orders_state()

    _log_event('order_accepted', order_id=oid, lot_id=lot_id, service=stype, qty=qty, buyer=buyer)

    if needs_input:
        if stype == 'boost':
            act = str(binding.get('action_type') or 'comment')
            hint = BOOST_ACTIONS.get(act, {}).get('link_hint', 'ссылку на страницу Steam Community')
            msg_txt = _buyer_message('ask_steam_link', order_id=oid, product_title=product_title, qty=qty, hint=hint)
        elif stype == 'reward_pack':
            hint = 'ссылку на профиль или контент Steam (иллюстрация, обзор, руководство и т.д.)'
            msg_txt = _buyer_message('ask_steam_link', order_id=oid, product_title=product_title, qty=qty, hint=hint)
        elif stype == 'commend_cs2':
            msg_txt = _buyer_message('ask_commend_info', order_id=oid, product_title=product_title, server=CS2_COMMEND_SERVER)
        elif stype == 'steam_gift':
            msg_txt = _buyer_message('ask_gift_link', order_id=oid, product_title=product_title)
        else:
            msg_txt = _buyer_message('payment_received', order_id=oid, product_title=product_title)
        _fp_send(chat_id, msg_txt, buyer)
        _notify_admin(
            f"🛒 <b>Новый заказ #{_esc(oid)}</b>\n"
            f"{_service_icon(stype)} {_esc(product_title)} ×{qty}\n"
            f"👤 {_esc(buyer)} · {price_rub:.2f} {currency or '₽'}\n"
            "⏳ Ожидаем данные от покупателя в чате FunPay.",
            etype='new_order',
        )
    else:
        _fp_send(chat_id, _buyer_message('payment_received', order_id=oid, product_title=product_title, qty=qty), buyer)
        _notify_admin(
            f"🛒 <b>Новый заказ #{_esc(oid)}</b>\n"
            f"{_service_icon(stype)} {_esc(product_title)} ×{qty}\n"
            f"👤 {_esc(buyer)} · {price_rub:.2f} {currency or '₽'}\n"
            "⚡ Запущена мгновенная автовыдача…",
            etype='new_order',
        )
        threading.Thread(target=process_order, args=(oid,), daemon=True).start()


def _handle_new_message_work(cardinal_obj, event, *args) -> None:
    global cardinal
    if cardinal is None:
        cardinal = cardinal_obj
    if not cfg_get('plugin_enabled'):
        return
    msg = getattr(event, 'message', None) or event
    text = _clean_text(str(getattr(msg, 'content', None) or getattr(msg, 'text', None) or ''))
    if not text:
        return

    if _handle_rental_buyer_command(event, msg, text):
        return
    if _handle_stock_command(event, msg, text):
        return
    if _handle_buyer_reply(event, msg, text):
        return
    m = ORDER_PAID_RE.search(text)
    if m and cardinal is not None:
        oid = m.group(1)
        with _orders_lock:
            already = oid in _processed or oid in _pending or oid in _seen
        if not already:
            try:
                order = cardinal.account.get_order(oid)
                if order:
                    _handle_new_order_work(cardinal, SimpleNamespace(order=order))
            except Exception as e:
                logger.warning(f'{LP} fallback get_order({oid}): {e}')


def _poll_one_pending_order(oid: str) -> None:
    client = _get_client()
    if not client:
        return
    with _orders_lock:
        od = _pending.get(oid)
        if not od or _order_error_hold(od) or oid in _active_workers:
            return
        step = str(od.get('step') or '')
        now = time.time()
        if now < float(od.get('next_poll_at') or 0):
            return
        od_copy = dict(od)

    if step == 'commend_wait_server':
        started = float(od_copy.get('commend_wait_started_at') or now)
        if now - started > COMMEND_SERVER_WAIT_MAX_SEC:
            _manual_check(oid, f'Игрок не зашёл на сервер CS2 ({CS2_COMMEND_SERVER}) за 12 минут.')
            return
        try:
            check = client.commend_check(str(od_copy.get('buyer_data') or ''))
            if check.get('on_server'):
                threading.Thread(target=process_order, args=(oid,), daemon=True).start()
                return
        except Exception as e:
            logger.warning(f'{LP} #{oid} commend_check poll error: {e}')
        with _orders_lock:
            if oid in _pending:
                _pending[oid]['next_poll_at'] = time.time() + 14.0
        return

    if step == 'smm_polling':
        smm_oid = str(od_copy.get('smm_order_id') or '')
        if not smm_oid:
            return
        try:
            st_data = client.get_order_status(smm_oid)
            st = str(st_data.get('status') or '').lower()
            with _orders_lock:
                if oid in _pending:
                    _pending[oid]['smm_status'] = st
                    _pending[oid]['next_poll_at'] = time.time() + 25.0
            if st == 'completed':
                order_url = f'https://funpay.com/orders/{oid}/'
                _fp_send(od_copy['chat_id'], _buyer_message('order_completed', order_id=oid, order_url=order_url, product_title=od_copy['product_title']), od_copy['buyer'])
                _complete_order_success(oid, float(od_copy.get('cost_rub') or 0.0), extra_info=f'SteamSMM #{smm_oid}')
            elif st in ('failed', 'cancelled'):
                err_txt = str(st_data.get('error') or st_data.get('message') or f'Статус SteamSMM: {st}')
                _fail_order(oid, SteamSMMApiError('ORDER_FAILED' if st == 'failed' else 'ORDER_REFUNDED', err_txt, 400))
        except Exception as e:
            logger.warning(f'{LP} #{oid} order status poll error: {e}')
            with _orders_lock:
                if oid in _pending:
                    _pending[oid]['next_poll_at'] = time.time() + 30.0
        return

    if step == 'commend_polling':
        smm_oid = str(od_copy.get('smm_order_id') or '')
        if not smm_oid:
            return
        try:
            st_data = client.commend_status(smm_oid, logs_limit=20)
            st = str(st_data.get('status') or '').lower()
            with _orders_lock:
                if oid in _pending:
                    _pending[oid]['smm_status'] = st
                    _pending[oid]['commend_progress'] = st_data.get('progress')
                    _pending[oid]['next_poll_at'] = time.time() + 8.0
                    paused_notified = bool(_pending[oid].get('commend_paused_notified'))
                    if st == 'paused' and not paused_notified:
                        _pending[oid]['commend_paused_notified'] = True
                        send_pause = True
                    elif st in ('processing', 'running'):
                        _pending[oid]['commend_paused_notified'] = False
                        send_pause = False
                    else:
                        send_pause = False
                    _save_orders_state()
            if send_pause:
                _fp_send(
                    od_copy['chat_id'],
                    _buyer_message('commend_paused', order_id=oid, server=CS2_COMMEND_SERVER, product_title=od_copy['product_title']),
                    od_copy['buyer'],
                )
            if st in ('completed', 'done'):
                order_url = f'https://funpay.com/orders/{oid}/'
                _fp_send(od_copy['chat_id'], _buyer_message('order_completed', order_id=oid, order_url=order_url, product_title=od_copy['product_title']), od_copy['buyer'])
                _complete_order_success(oid, float(od_copy.get('cost_rub') or 0.0), extra_info=f'CS2 Commend #{smm_oid}')
            elif st in ('failed', 'cancelled', 'canceled'):
                err_txt = str(st_data.get('error') or st_data.get('message') or f'Статус похвалы: {st}')
                _fail_order(oid, SteamSMMApiError('ORDER_FAILED' if st == 'failed' else 'ORDER_REFUNDED', err_txt, 400))
        except Exception as e:
            logger.warning(f'{LP} #{oid} commend status poll error: {e}')
            with _orders_lock:
                if oid in _pending:
                    _pending[oid]['next_poll_at'] = time.time() + 12.0
        return

    if step == 'gift_reserving':
        cid = str(od_copy.get('gift_custom_id') or '')
        if not cid:
            return
        try:
            info = client.gift_order_info(cid)
            code = info.get('status')
            total_to_pay = _parse_price(info.get('total_to_pay', od_copy.get('cost_rub')))
            if str(code) in ('0', 'created'):
                _pay_reserved_gift_order(oid, cid, total_to_pay)
            elif str(code) in ('2', 'completed'):
                order_url = f'https://funpay.com/orders/{oid}/'
                _fp_send(od_copy['chat_id'], _buyer_message('order_completed', order_id=oid, order_url=order_url, product_title=od_copy['product_title']), od_copy['buyer'])
                _complete_order_success(oid, total_to_pay, extra_info=f'gift={cid}')
            elif str(code) in ('5', '7', 'failed', 'refunded'):
                _fail_order(oid, SteamSMMApiError('ORDER_FAILED', f'Резерв Steam Подарка завершился со статусом {code}', 400))
            else:
                with _orders_lock:
                    if oid in _pending:
                        _pending[oid]['next_poll_at'] = time.time() + 18.0
        except SteamSMMApiError as e:
            _fail_order(oid, e)
        except Exception as e:
            logger.warning(f'{LP} #{oid} gift reserve poll error: {e}')
            with _orders_lock:
                if oid in _pending:
                    _pending[oid]['next_poll_at'] = time.time() + 20.0
        return

    if step == 'gift_polling':
        cid = str(od_copy.get('gift_custom_id') or '')
        if not cid:
            return
        try:
            info = client.gift_order_info(cid)
            raw_st = info.get('status')
            st_int = int(raw_st) if str(raw_st).isdigit() else -1
            st_str = str(raw_st or '').lower()
            with _orders_lock:
                if oid in _pending:
                    _pending[oid]['smm_status'] = GIFT_STATUS_LABELS.get(st_int, str(raw_st))
                    _pending[oid]['next_poll_at'] = time.time() + 35.0
            if st_int == 2 or st_str == 'completed':
                order_url = f'https://funpay.com/orders/{oid}/'
                _fp_send(od_copy['chat_id'], _buyer_message('order_completed', order_id=oid, order_url=order_url, product_title=od_copy['product_title']), od_copy['buyer'])
                _complete_order_success(oid, float(od_copy.get('cost_rub') or 0.0), extra_info=f'Steam Gift {cid}')
            elif st_int == 7 or st_str == 'refunded':
                _fail_order(oid, SteamSMMApiError('ORDER_REFUNDED', 'Steam Подарок возвращён (статус 7)', 400))
            elif st_int == 5 or st_str == 'failed':
                err_txt = str(info.get('error') or info.get('message') or 'Ошибка доставки Steam Подарка (статус 5)')
                _fail_order(oid, SteamSMMApiError('ORDER_FAILED', err_txt, 400))
            elif st_int == 0 and not od_copy.get('gift_pay_attempted'):
                _pay_reserved_gift_order(oid, cid, _parse_price(info.get('total_to_pay', od_copy.get('cost_rub'))))
        except Exception as e:
            logger.warning(f'{LP} #{oid} gift order_info poll error: {e}')
            with _orders_lock:
                if oid in _pending:
                    _pending[oid]['next_poll_at'] = time.time() + 40.0


def _order_poll_loop(stop: threading.Event, generation: int) -> None:
    while not stop.is_set() and generation == _runtime_generation:
        try:
            if cfg_get('plugin_enabled') and _get_client():
                with _orders_lock:
                    oids = list(_pending.keys())
                for oid in oids:
                    if stop.is_set() or generation != _runtime_generation:
                        break
                    _poll_one_pending_order(oid)
        except Exception as e:
            logger.warning(f'{LP} order_poll_loop error: {e}')
        stop.wait(4.0)


def _balance_loop(stop: threading.Event, generation: int) -> None:
    global _low_balance_alerted
    while not stop.is_set() and generation == _runtime_generation:
        try:
            if cfg_get('plugin_enabled') and _get_client():
                bal = _refresh_balance()
                threshold = float(cfg_get('low_balance_threshold_rub') or 0.0)
                reg = float(bal.get('regular_balance') or 0.0)
                if threshold > 0 and reg < threshold:
                    if not _low_balance_alerted:
                        _low_balance_alerted = True
                        _notify_admin(
                            f"⚠️ <b>Низкий баланс SteamSMM</b>\n"
                            f"💰 Общий: {_fmt_rub(bal.get('balance'))}\n"
                            f"💵 Основной: {_fmt_rub(reg)} (порог: {_fmt_rub(threshold)})\n"
                            f"🎁 Промо: {_fmt_rub(bal.get('promo_balance'))}",
                            etype='low_balance',
                        )
                else:
                    _low_balance_alerted = False
        except Exception as e:
            logger.warning(f'{LP} balance_loop: {e}')
        interval = max(1, int(cfg_get('balance_check_interval_min') or 10)) * 60
        stop.wait(interval)


def _stock_check_once() -> None:
    if not cfg_get('plugin_enabled') or cardinal is None:
        return
    by_stock = bool(cfg_get('auto_lots_by_stock'))
    by_bal = bool(cfg_get('auto_lots_by_balance'))
    reenable = bool(cfg_get('auto_reenable_api_lots'))
    if not by_stock and not by_bal:
        return

    bindings = _configured_bindings()
    if not bindings:
        return

    has_client = _get_client() is not None
    bal_data = None
    if by_bal and has_client:
        try:
            bal_data = _refresh_balance()
        except Exception:
            bal_data = dict(_last_balance)

    for lot_id, b in bindings.items():
        stype = str(b.get('service_type') or 'boost')
        if stype != 'database' and not has_client:
            continue
        should_disable = False
        reason = ''

        if by_stock and _service_meta(stype).get('has_stock'):
            try:
                ok, stock = _binding_source_stock(b, max_age=45.0)
                if not ok:
                    should_disable = True
                    reason = f'нет стока ({stock})'
            except Exception:
                pass

        if not should_disable and stype != 'database' and by_bal and bal_data and bal_data.get('balance') is not None:
            est = _binding_estimated_unit_cost(b, 1)
            if est and est > 0:
                uses_promo = bool(_service_meta(stype).get('uses_promo'))
                avail = float(bal_data.get('balance') if uses_promo else bal_data.get('regular_balance') or 0.0)
                if avail + 1e-6 < est:
                    should_disable = True
                    reason = f'недостаточно баланса ({avail:.2f} ₽ < {est:.2f} ₽)'

        if should_disable:
            if lot_id not in _auto_disabled:
                if _set_lot_active(lot_id, False):
                    _auto_disabled[lot_id] = {'reason': reason, 'at': _now_str()}
                    _save_auto_disabled()
                    if lot_id not in _oos_alerted:
                        _oos_alerted.add(lot_id)
                        _notify_admin(
                            f"🔌 <b>Лот #{_esc(lot_id)} отключён</b>\n"
                            f"📦 {_esc(b.get('product_title') or b.get('lot_name'))}\n"
                            f"Причина: {_esc(reason)}",
                            etype='out_of_stock',
                        )
        elif reenable and lot_id in _auto_disabled:
            if _set_lot_active(lot_id, True):
                _auto_disabled.pop(lot_id, None)
                _save_auto_disabled()
                _oos_alerted.discard(lot_id)
                _notify_admin(
                    f"🟢 <b>Лот #{_esc(lot_id)} снова включён</b>\n"
                    f"📦 {_esc(b.get('product_title') or b.get('lot_name'))}",
                    etype='out_of_stock',
                )


def _stock_loop(stop: threading.Event, generation: int) -> None:
    while not stop.is_set() and generation == _runtime_generation:
        try:
            _stock_check_once()
        except Exception as e:
            logger.warning(f'{LP} stock_loop: {e}')
        interval = max(20, int(cfg_get('fp_auto_sync_sec') or 60))
        _stock_wake.wait(interval)
        _stock_wake.clear()


def _recover_pending_orders_after_restart() -> None:
    time.sleep(3.0)
    with _orders_lock:
        items = list(_pending.items())
    for oid, od in items:
        if _order_error_hold(od) or od.get('delivery_uncertain'):
            continue
        step = str(od.get('step') or '')
        if step == 'queued':
            threading.Thread(target=process_order, args=(oid,), daemon=True).start()
        elif step == 'processing' and od.get('service_type') in ('boost', 'reward_pack', 'commend_cs2', 'steam_gift'):
            if od.get('smm_order_id'):
                with _orders_lock:
                    if oid in _pending:
                        _pending[oid]['step'] = 'commend_polling' if od.get('service_type') == 'commend_cs2' else 'smm_polling'
                        _save_orders_state()
            elif od.get('gift_pay_attempted') and od.get('gift_custom_id'):
                with _orders_lock:
                    if oid in _pending:
                        _pending[oid]['step'] = 'gift_polling'
                        _save_orders_state()


def start_background_loops(stop: threading.Event, generation: int) -> None:
    threading.Thread(target=_order_poll_loop, args=(stop, generation), daemon=True, name=f'smm-poll-{generation}').start()
    threading.Thread(target=_balance_loop, args=(stop, generation), daemon=True, name=f'smm-bal-{generation}').start()
    threading.Thread(target=_stock_loop, args=(stop, generation), daemon=True, name=f'smm-stock-{generation}').start()


def _onoff(key: str) -> str:
    return 'ВКЛ' if cfg_get(key) else 'ВЫКЛ'


def _plugin_home(chat_id, message_id=None) -> None:
    _waiting.pop(int(chat_id), None)
    text = (
        f'🧩 <b>Плагин:</b> {_esc(NAME)}\n'
        f'📦 <b>Версия:</b> {VERSION}\n'
        f'👤 <b>Автор:</b> <a href="{CREATOR_URL}">{CREDITS}</a>\n\n'
        'Выберите раздел ниже.'
    )
    kb = _make_kb([
        [('⚙️ Настройки', 'smm_main'), ('ℹ️ Информация', 'smm_info')],
        [('⬆️ Обновить плагин', 'smm_update'), ('🗑 Удалить', 'smm_delete_ask')],
        [('🔙 К списку плагинов', CB_PLUGINS_LIST_OPEN)],
    ])
    _tg_edit(chat_id, message_id, text, kb) if message_id else _tg_send(chat_id, text, kb)


def _plugin_info(chat_id, message_id=None) -> None:
    _waiting.pop(int(chat_id), None)
    text = (
        'ℹ️ <b>Информация</b>\n\n'
        f'Официальные ссылки {_esc(NAME)}:\n\n'
        '• <b>Инструкция</b> - подробное руководство по настройке и запуску.\n'
        '• <b>Чат</b> - помощь и общение разработчиков.\n'
        '• <b>Канал</b> - новости и анонсы обновлений.'
    )
    if tg_types:
        kb = tg_types.InlineKeyboardMarkup()
        kb.row(tg_types.InlineKeyboardButton('📖 Инструкция', url=INSTRUCTION_URL))
        kb.row(
            tg_types.InlineKeyboardButton('💬 Чат', url=GROUP_URL),
            tg_types.InlineKeyboardButton('📢 Канал', url=CHANNEL_URL),
        )
        kb.row(tg_types.InlineKeyboardButton('👤 Мой Telegram', url=CREATOR_URL))
        kb.row(tg_types.InlineKeyboardButton('◀️ Назад', callback_data='smm_home'))
    else:
        kb = None
    _tg_edit(chat_id, message_id, text, kb) if message_id else _tg_send(chat_id, text, kb)


def _plugin_update_menu(chat_id, message_id=None) -> None:
    _waiting.pop(int(chat_id), None)
    text = (
        f'⬆️ <b>Обновление {_esc(NAME)}</b>\n\n'
        f'Текущая версия: <b>{VERSION}</b>'
    )
    kb = _make_kb([
        [('📥 Обновить локально', 'smm_update_local')],
        [('🌐 Обновить онлайн', 'smm_update_online')],
        [('◀️ Назад', 'smm_home')],
    ])
    _tg_edit(chat_id, message_id, text, kb) if message_id else _tg_send(chat_id, text, kb)


def _online_update_worker(chat_id, message_id=None) -> None:
    _tg_edit(chat_id, message_id, '⏳ <b>Проверка обновлений на GitHub...</b>', _make_kb([[('◀️ Назад', 'smm_update')]]))
    try:
        resp = requests.get(GITHUB_UPDATE_URL, headers={'User-Agent': f'Auto-SteamSMM/{VERSION}'}, timeout=(10, 25))
        if resp.status_code != 200 or not resp.content:
            _tg_edit(
                chat_id,
                message_id,
                f'⚠️ Не удалось загрузить обновление с GitHub (код {resp.status_code}).\nРепозиторий: {_esc(GITHUB_URL)}',
                _make_kb([[('◀️ Назад', 'smm_update')]]),
            )
            return
        source = resp.content.decode('utf-8-sig', errors='replace')
        remote_version = _plugin_version_from_source(source)
        if not remote_version:
            _tg_edit(chat_id, message_id, '❌ В файле на GitHub не найдено поле VERSION.', _make_kb([[('◀️ Назад', 'smm_update')]]))
            return
        if _plugin_version_key(remote_version) <= _plugin_version_key(VERSION):
            _tg_edit(
                chat_id,
                message_id,
                f'✅ <b>У вас уже установлена актуальная версия {VERSION}.</b>',
                _make_kb([[('◀️ Назад', 'smm_update')]]),
            )
            return
        res = _install_local_update(resp.content)
        if res.get('ok'):
            text = (
                f"✅ <b>Онлайн-обновление установлено: v{_esc(res['version'])}!</b>\n\n"
                f"Резервная копия: <code>{_esc(res['backup'])}</code>.\n"
                'Выполните <code>/restart</code> для применения.'
            )
            _tg_edit(chat_id, message_id, text, _make_kb([[('◀️ В меню', 'smm_home')]]))
        else:
            _tg_edit(chat_id, message_id, f"❌ Ошибка обновления: {_esc(res.get('error'))}", _make_kb([[('◀️ Назад', 'smm_update')]]))
    except Exception as e:
        _tg_edit(chat_id, message_id, f'❌ Ошибка обновления: {_esc(e)}', _make_kb([[('◀️ Назад', 'smm_update')]]))


def _plugin_version_key(value: Any) -> Tuple[int, int, int, int]:
    nums = [int(x) for x in re.findall(r'\d+', str(value or ''))[:4]]
    nums.extend([0] * (4 - len(nums)))
    return tuple(nums[:4])


def _plugin_version_from_source(source: str) -> Optional[str]:
    m = re.search(r'(?m)^\s*VERSION\s*=\s*[\"\']([^\"\']+)[\"\']', source or '')
    return m.group(1).strip() if m else None


def _install_local_update(payload: bytes) -> Dict[str, Any]:
    if not payload or len(payload) < 1000:
        return {'ok': False, 'error': 'файл обновления слишком маленький'}
    if len(payload) > 5 * 1024 * 1024:
        return {'ok': False, 'error': 'файл обновления слишком большой'}
    try:
        source = payload.decode('utf-8-sig')
    except UnicodeDecodeError:
        return {'ok': False, 'error': 'файл обновления должен быть в UTF-8'}
    for marker in (UUID, 'BIND_TO_PRE_INIT', 'BIND_TO_NEW_ORDER', 'BIND_TO_NEW_MESSAGE'):
        if marker not in source:
            return {'ok': False, 'error': 'файл не похож на этот плагин или UUID не совпадает'}
    new_version = _plugin_version_from_source(source)
    if not new_version:
        return {'ok': False, 'error': 'в обновлении не найдена VERSION'}
    plugin_file = Path(__file__).resolve()
    temporary = plugin_file.with_name(plugin_file.name + '.update.tmp')
    backup = plugin_file.with_name(plugin_file.name + '.pre-update.bak')
    try:
        compile(source, str(plugin_file), 'exec')
        with temporary.open('wb') as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        shutil.copy2(plugin_file, backup)
        os.replace(temporary, plugin_file)
        return {'ok': True, 'version': new_version, 'backup': backup.name}
    except Exception as e:
        try:
            if temporary.exists():
                temporary.unlink()
        except Exception:
            pass
        return {'ok': False, 'error': str(e)[:300]}


def _plugin_delete_confirm(chat_id, message_id=None) -> None:
    text = (
        f'⚠️ <b>Удаление {_esc(NAME)}</b>\n\n'
        f'Будут удалены файл плагина и его данные из <code>{STORAGE_DIR}</code>.\n\n'
        'Это действие необратимо. Продолжить?'
    )
    kb = _make_kb([[('✅ Да, удалить', 'smm_delete_yes'), ('❌ Нет', 'smm_home')]])
    _tg_edit(chat_id, message_id, text, kb) if message_id else _tg_send(chat_id, text, kb)


def _delete_plugin_from_disk(chat_id, message_id=None) -> None:
    errors = []
    on_delete()
    plugin_file = Path(__file__).resolve()
    data_dir = Path(STORAGE_DIR).resolve()
    expected_dir = (Path(BASE_DIR) / 'storage' / 'plugins' / 'steamsmm').resolve()
    try:
        if data_dir != expected_dir:
            raise RuntimeError('небезопасный путь данных')
        if data_dir.exists():
            shutil.rmtree(data_dir)
    except Exception as e:
        errors.append(f'данные: {e}')
    try:
        for path in (
            plugin_file.with_name(plugin_file.name + '.pre-update.bak'),
            plugin_file.with_name(plugin_file.name + '.update.tmp'),
            plugin_file,
        ):
            if path.exists() and path.parent == plugin_file.parent:
                path.unlink()
    except Exception as e:
        errors.append(f'файл: {e}')
    kb = _make_kb([[('🔙 К списку плагинов', CB_PLUGINS_LIST_OPEN)]])
    text = (
        '✅ <b>Плагин удалён.</b>\n\nВыполните <code>/restart</code>.'
        if not errors
        else '⚠️ <b>Удаление выполнено частично.</b>\n\n' + '\n'.join(errors)
    )
    _tg_edit(chat_id, message_id, text, kb) if message_id else _tg_send(chat_id, text, kb)


def _menu_main(chat_id, message_id=None, live_balance: bool = False) -> None:
    _waiting.pop(int(chat_id), None)
    token = str(cfg_get('api_token') or '').strip()
    if not token:
        api_status = '⚪️ Токен не задан'
    elif live_balance or not _last_balance.get('ts'):
        try:
            _refresh_balance()
            api_status = f"🟢 Подключён · <code>{_fmt_rub(_last_balance.get('balance'))}</code>"
        except Exception:
            api_status = '🔴 Ошибка подключения'
    elif _last_balance.get('balance') is not None:
        api_status = f"🟢 Подключён · <code>{_fmt_rub(_last_balance.get('balance'))}</code>"
    else:
        api_status = '🟢 Токен задан'

    plugin_state = '🟢 Включено' if cfg_get('plugin_enabled') else '🔴 Выключено'
    with _bindings_lock:
        total_lots = len(_bindings)
        active_lots = sum(1 for b in _bindings.values() if b.get('enabled', True))

    text = (
        '⚙️ <b>Панель настроек</b>\n\n'
        f'• Плагин: <b>{plugin_state}</b>\n'
        f'• SteamSMM API: <b>{api_status}</b>\n'
        f'• Лоты: <b>🟢 Активных: {active_lots} / Всего: {total_lots} шт.</b>\n\n'
        'Выберите раздел:'
    )
    kb = _make_kb([
        [('🏪 Аккаунт SteamSMM', 'smm_acc')],
        [('⚙️ Настройки плагина', 'smm_pset')],
        [(f'🔗 Настройки лотов · {total_lots}', 'smm_lots')],
        [('📊 Статистика', 'smm_stats')],
        [('◀️ Назад', 'smm_home')],
    ])
    _tg_edit(chat_id, message_id, text, kb) if message_id else _tg_send(chat_id, text, kb)


def _menu_account(chat_id, message_id=None, refresh: bool = False) -> None:
    _waiting.pop(int(chat_id), None)
    token = str(cfg_get('api_token') or '').strip()
    proxy = str(cfg_get('proxy') or '').strip()
    err_txt = ''
    if refresh and token:
        try:
            _refresh_balance()
        except Exception as e:
            err_txt = f'\n⚠️ <i>{_esc(_error_human(e))}</i>'

    text = (
        f'🏪 <b>Аккаунт <a href="{STEAMSMM_SITE_URL}">SteamSMM</a></b>\n\n'
        f'🔑 API-ключ: <b>{_esc(_mask_key(token))}</b>\n'
        f'🛡 Прокси: <b>{_esc(_mask_proxy_url(proxy))}</b>\n\n'
        f'💰 Общий баланс: <b>{_fmt_rub(_last_balance.get("balance"))}</b>\n'
        f'🎁 Промо (только накрутка): <b>{_fmt_rub(_last_balance.get("promo_balance"))}</b>'
        f'{err_txt}'
    )
    if tg_types:
        kb = tg_types.InlineKeyboardMarkup()
        if not token:
            kb.row(tg_types.InlineKeyboardButton('🔑 Добавить ключ', callback_data='smm_tok_set'))
        else:
            kb.row(
                tg_types.InlineKeyboardButton('✏️ Изменить ключ', callback_data='smm_tok_set'),
                tg_types.InlineKeyboardButton('🗑 Удалить ключ', callback_data='smm_tok_del_ask'),
            )
            kb.row(tg_types.InlineKeyboardButton('🔄 Проверить баланс', callback_data='smm_acc_ref'))
        if not proxy:
            kb.row(tg_types.InlineKeyboardButton('🛡 Добавить прокси', callback_data='smm_proxy_set'))
        else:
            kb.row(
                tg_types.InlineKeyboardButton('🛡 Изменить прокси', callback_data='smm_proxy_set'),
                tg_types.InlineKeyboardButton('🗑 Удалить прокси', callback_data='smm_proxy_del'),
            )
        kb.row(tg_types.InlineKeyboardButton('◀️ Назад', callback_data='smm_main'))
    else:
        kb = None
    _tg_edit(chat_id, message_id, text, kb) if message_id else _tg_send(chat_id, text, kb)


def _menu_token_confirm(chat_id, message_id=None) -> None:
    _waiting.pop(int(chat_id), None)
    text = (
        '🔑 <b>Подключение API-ключа</b>\n\n'
        'Вы уже получили API-ключ в личном кабинете сервиса?'
    )
    if tg_types:
        kb = tg_types.InlineKeyboardMarkup()
        kb.row(tg_types.InlineKeyboardButton('🌐 Открыть SteamSMM', url=STEAMSMM_SITE_URL))
        kb.row(tg_types.InlineKeyboardButton('✅ Да, ввести ключ', callback_data='smm_tok_input'))
        kb.row(tg_types.InlineKeyboardButton('◀️ Назад', callback_data='smm_acc'))
    else:
        kb = None
    _tg_edit(chat_id, message_id, text, kb) if message_id else _tg_send(chat_id, text, kb)


def _menu_health(chat_id, message_id=None) -> None:
    client = _get_client()
    if not client:
        _tg_edit(chat_id, message_id, '❌ API-токен не задан.', _make_kb([[('🔙 Назад', 'smm_acc')]]))
        return
    lines = ['🩺 <b>Диагностика SteamSMM API</b>', '']
    checks = [
        ('Баланс (/api/user/balance)', lambda: client.get_balance()),
        ('Баланс V2 (/api/v2/check_balance)', lambda: client.get_v2_balance()),
        ('Автореги (/api/autoreg/products)', lambda: f"{len(_get_autoreg_catalog(0.0))} поз."),
        ('Аренда (/api/rentals/products)', lambda: f"{len(_get_rental_catalog(0.0, keep_on_error=False))} игр"),
        ('Плащи MC (/api/minecraft/capes/products)', lambda: f"{len(_get_cape_catalog(0.0))} поз."),
        ('Подарки V2 (/api/v2/stock)', lambda: f"in_stock={_get_gift_stock(0.0).get('in_stock')}"),
    ]
    for label, fn in checks:
        t0 = time.time()
        try:
            res = fn()
            ms = int((time.time() - t0) * 1000)
            extra = f' ({res})' if isinstance(res, str) else ''
            lines.append(f'🟢 {label}: <b>OK</b>{extra} · {ms} мс')
        except Exception as e:
            lines.append(f'🔴 {label}: {_esc(_error_human(e)[:90])}')
    kb = _make_kb([[('🔄 Повторить', 'smm_health')], [('🔙 Назад', 'smm_acc')]])
    _tg_edit(chat_id, message_id, '\n'.join(lines), kb)


def _menu_api_stats(chat_id, message_id=None) -> None:
    client = _get_client()
    if not client:
        _tg_edit(chat_id, message_id, '❌ API-токен не задан.', _make_kb([[('🔙 Назад', 'smm_acc')]]))
        return
    try:
        st = client.get_user_stats()
        lines = ['📊 <b>Статистика аккаунта SteamSMM</b>', '']
        for k, v in st.items():
            if not str(k).startswith('_'):
                lines.append(f'• <code>{_esc(k)}</code>: <b>{_esc(v)}</b>')
        text = '\n'.join(lines) if len(lines) > 2 else 'Нет данных.'
    except Exception as e:
        text = f'❌ Ошибка получения статистики: {_esc(_error_human(e))}'
    _tg_edit(chat_id, message_id, text[:3900], _make_kb([[('🔄 Обновить', 'smm_api_stats')], [('🔙 Назад', 'smm_acc')]]))


def _menu_api_orders(chat_id, message_id=None, page: int = 1) -> None:
    client = _get_client()
    if not client:
        _tg_edit(chat_id, message_id, '❌ API-токен не задан.', _make_kb([[('🔙 Назад', 'smm_acc')]]))
        return
    page = max(1, int(page))
    try:
        data = client.list_orders(page=page, per_page=10)
        orders = data.get('orders') or []
        pag = data.get('pagination') or {}
        pages = int(pag.get('pages') or 1)
        total = int(pag.get('total') or len(orders))
        lines = [f'📜 <b>Заказы SteamSMM API</b> (стр. {page}/{pages}, всего {total})', '']
        if not orders:
            lines.append('Заказов пока нет.')
        for o in orders[:10]:
            oid = o.get('order_id') or o.get('id') or '?'
            act = o.get('action_type') or o.get('type') or '-'
            st = o.get('status') or '-'
            cost = _fmt_rub(o.get('cost', o.get('total_cost')))
            qty = o.get('quantity') or ''
            qty_s = f' ×{qty}' if qty else ''
            lines.append(f'• <code>{_esc(oid)}</code> · {_esc(act)}{qty_s} · <b>{_esc(st)}</b> · {cost}')
        rows = []
        nav = []
        if pag.get('has_prev') or page > 1:
            nav.append(('⬅️', f'smm_api_orders:{page - 1}'))
        nav.append((f'{page}/{pages}', 'smm_noop'))
        if pag.get('has_next') or page < pages:
            nav.append(('➡️', f'smm_api_orders:{page + 1}'))
        if len(nav) > 1:
            rows.append(nav)
        rows.append([('🔄 Обновить', f'smm_api_orders:{page}'), ('🔙 Назад', 'smm_acc')])
        _tg_edit(chat_id, message_id, '\n'.join(lines)[:3900], _make_kb(rows))
    except Exception as e:
        _tg_edit(chat_id, message_id, f'❌ Ошибка загрузки заказов: {_esc(_error_human(e))}', _make_kb([[('🔙 Назад', 'smm_acc')]]))


def _menu_token_list(chat_id, message_id=None) -> None:
    client = _get_client()
    if not client:
        _tg_edit(chat_id, message_id, '❌ API-токен не задан.', _make_kb([[('🔙 Назад', 'smm_acc')]]))
        return
    try:
        raw = client.list_tokens()
        tokens = raw.get('tokens', raw) if isinstance(raw, dict) else raw
        lines = ['🔐 <b>Ваши API-ключи SteamSMM</b>', '']
        if isinstance(tokens, list) and tokens:
            for idx, tk in enumerate(tokens[:15], 1):
                if isinstance(tk, dict):
                    name = tk.get('name') or tk.get('label') or f'Ключ #{idx}'
                    created = tk.get('created_at') or ''
                    last_used = tk.get('last_used_at') or ''
                    lines.append(f'<b>{idx}.</b> {_esc(name)} · создан: <code>{_esc(created)}</code>' + (f' · исп.: <code>{_esc(last_used)}</code>' if last_used else ''))
                else:
                    lines.append(f'<b>{idx}.</b> <code>{_esc(tk)}</code>')
        else:
            lines.append('Список ключей пуст.')
        text = '\n'.join(lines)
    except Exception as e:
        text = f'❌ Ошибка: {_esc(_error_human(e))}'
    _tg_edit(chat_id, message_id, text[:3900], _make_kb([[('🔙 Назад', 'smm_acc')]]))


def _autodeact_enabled() -> bool:
    return bool(cfg_get('auto_lots_by_stock') or cfg_get('auto_lots_by_balance'))


def _menu_plugin_settings(chat_id, message_id=None) -> None:
    try:
        db_cnt = len(_load_databases_meta()['databases'])
    except Exception:
        db_cnt = 0
    autodeact_txt = 'ВКЛ' if _autodeact_enabled() else 'ВЫКЛ'
    text = (
        '⚙️ <b>Настройки плагина</b>\n\n'
        f'• Состояние: <b>{"🟢 включён" if cfg_get("plugin_enabled") else "🔴 выключен"}</b>\n'
        f'• Автовозврат: <b>{_onoff("auto_refund_enabled")}</b>\n'
        f'• Автодеактивация: <b>{autodeact_txt}</b>\n'
        f'• Автовключение после пополнения: <b>{_onoff("auto_reenable_api_lots")}</b>\n'
        f'• Защита от убытка: <b>{_onoff("loss_protection")}</b>\n'
        f'• Уведомления: <b>{_onoff("notifications_enabled")}</b>\n'
        f'• Баз аккаунтов: <b>{db_cnt}</b>\n\n'
        'Выберите категорию:'
    )
    kb = _make_kb([
        [(f'🧩 Плагин: {"🟢 ВКЛ" if cfg_get("plugin_enabled") else "🔴 ВЫКЛ"}', 'smm_ptgl:plugin_enabled')],
        [('📦 Заказы и выдача', 'smm_oset')],
        [('🔔 Уведомления', 'smm_notif')],
        [('🛡 Безопасность', 'smm_safety')],
        [('🗃 Базы аккаунтов', 'smm_dbs')],
        [('🧰 Обслуживание', 'smm_maint')],
        [('◀️ Назад', 'smm_main')],
    ])
    _tg_edit(chat_id, message_id, text, kb) if message_id else _tg_send(chat_id, text, kb)


def _menu_order_settings(chat_id, message_id=None) -> None:
    autodeact_txt = 'ВКЛ' if _autodeact_enabled() else 'ВЫКЛ'
    text = (
        '📦 <b>Заказы и выдача</b>\n\n'
        f'↩️ Автовозврат при отказе: <b>{_onoff("auto_refund_enabled")}</b>\n'
        f'🔌 Автодеактивация лотов (без стока/баланса): <b>{autodeact_txt}</b>\n'
        f'🔄 Включать после пополнения: <b>{_onoff("auto_reenable_api_lots")}</b>\n'
        f'🔑 Команды аренды (<code>!код</code> / <code>!аренда</code>): <b>{_onoff("buyer_rental_commands_enabled")}</b>\n'
        f'📦 Команда <code>!сток_IDЛОТА</code>: <b>{_onoff("buyer_stock_command_enabled")}</b>'
    )
    kb = _make_kb([
        [(f'↩️ Автовозврат: {_onoff("auto_refund_enabled")}', 'smm_otgl:auto_refund_enabled')],
        [(f'🔌 Автодеактивация: {autodeact_txt}', 'smm_otgl_autodeact')],
        [(f'🔄 Включать после пополнения: {_onoff("auto_reenable_api_lots")}', 'smm_otgl:auto_reenable_api_lots')],
        [(f'🔑 Команды !код / !аренда: {_onoff("buyer_rental_commands_enabled")}', 'smm_otgl:buyer_rental_commands_enabled')],
        [(f'📦 Команда !сток_IDЛОТА: {_onoff("buyer_stock_command_enabled")}', 'smm_otgl:buyer_stock_command_enabled')],
        [('💬 Сообщения покупателю', 'smm_msgs')],
        [('◀️ Назад', 'smm_pset')],
    ])
    _tg_edit(chat_id, message_id, text, kb) if message_id else _tg_send(chat_id, text, kb)


def _menu_notifications(chat_id, message_id=None) -> None:
    text = (
        '🔔 <b>Уведомления</b>\n\n'
        f'Все уведомления: <b>{_onoff("notifications_enabled")}</b>\n'
        f'Порог низкого баланса: <b>{_fmt_rub(cfg_get("low_balance_threshold_rub"))}</b>\n'
        f'Проверка баланса: <b>раз в {int(cfg_get("balance_check_interval_min") or 10)} мин.</b>'
    )
    kb = _make_kb([
        [(f'🔔 Все уведомления: {_onoff("notifications_enabled")}', 'smm_ntgl:notifications_enabled')],
        [(f'🛒 Новый заказ: {_onoff("notify_new_order")}', 'smm_ntgl:notify_new_order')],
        [(f'✅ Заказ выполнен: {_onoff("notify_success")}', 'smm_ntgl:notify_success')],
        [(f'❌ Ошибка / отмена: {_onoff("notify_failure")}', 'smm_ntgl:notify_failure')],
        [(f'⚠️ Ошибки плагина: {_onoff("notify_errors")}', 'smm_ntgl:notify_errors')],
        [(f'💰 Низкий баланс: {_onoff("notify_low_balance")}', 'smm_ntgl:notify_low_balance')],
        [(f'📦 Сток / отключение лотов: {_onoff("notify_out_of_stock")}', 'smm_ntgl:notify_out_of_stock')],
        [('💰 Порог баланса', 'smm_set_lowbal'), ('⏱ Интервал проверки', 'smm_set_balint')],
        [('🔙 Назад', 'smm_pset')],
    ])
    _tg_edit(chat_id, message_id, text, kb) if message_id else _tg_send(chat_id, text, kb)


def _menu_safety(chat_id, message_id=None) -> None:
    text = (
        '🛡 <b>Безопасность</b>\n\n'
        f'Защита от убытка: <b>{_onoff("loss_protection")}</b>\n'
        f'Минимальная маржа: <b>{float(cfg_get("loss_min_margin_percent") or 0):.0f}%</b>\n'
        f'Матчинг по названию лота (fallback): <b>{_onoff("match_by_title")}</b>'
    )
    kb = _make_kb([
        [(f'🛡 Защита от убытка: {_onoff("loss_protection")}', 'smm_stgl:loss_protection')],
        [('📉 Минимальная маржа (%)', 'smm_set_margin')],
        [(f'🏷 Матчинг по названию: {_onoff("match_by_title")}', 'smm_stgl:match_by_title')],
        [('🔙 Назад', 'smm_pset')],
    ])
    _tg_edit(chat_id, message_id, text, kb) if message_id else _tg_send(chat_id, text, kb)


def _menu_buyer_messages(chat_id, message_id=None) -> None:
    text = (
        '💬 <b>Сообщения покупателю</b>\n\n'
        'Выберите шаблон для редактирования.\n'
        'Переменные: <code>{order_id}</code>, <code>{order_url}</code>, <code>{product_title}</code>, '
        '<code>{qty}</code>, <code>{hint}</code>, <code>{server}</code>, <code>{hours}</code>, <code>{ends_at}</code>, <code>{reason}</code>.'
    )
    rows = [[(f'✏️ {label}', f'smm_msg_edit:{key}')] for key, label in BUYER_MESSAGE_LABELS.items()]
    rows.extend([[('♻️ Сбросить все шаблоны', 'smm_msgs_reset')], [('🔙 Назад', 'smm_oset')]])
    _tg_edit(chat_id, message_id, text, _make_kb(rows)) if message_id else _tg_send(chat_id, text, _make_kb(rows))


def _menu_maintenance(chat_id, message_id=None) -> None:
    log_size = Path(LOG_FILE).stat().st_size if Path(LOG_FILE).exists() else 0
    backups = len(list(Path(BACKUPS_DIR).glob('*.zip')))
    text = (
        '🧰 <b>Обслуживание</b>\n\n'
        f'📄 Лог: <code>{log_size} байт</code>\n'
        f'💾 Резервных копий: <code>{backups}</code>\n'
        f'📂 Папка данных: <code>{STORAGE_DIR}</code>'
    )
    kb = _make_kb([
        [('📄 Логи', 'smm_logs')],
        [('💾 Конфиг и резервные копии', 'smm_cfg')],
        [('🔙 Назад', 'smm_pset')],
    ])
    _tg_edit(chat_id, message_id, text, kb) if message_id else _tg_send(chat_id, text, kb)


def _menu_logs(chat_id, message_id=None) -> None:
    path = Path(LOG_FILE)
    tail = 'Лог пока пуст.'
    if path.exists() and path.is_file():
        try:
            lines = path.read_text(encoding='utf-8', errors='replace').splitlines()[-20:]
            tail = '\n'.join(lines)[-2800:] or 'Лог пока пуст.'
        except Exception as e:
            tail = f'Не удалось прочитать лог: {e}'
    text = f'📄 <b>Логи плагина</b>\n\nПоследние записи:\n<code>{_esc(tail)}</code>'
    kb = _make_kb([
        [('📥 Скачать лог', 'smm_logs_dl')],
        [('🗑 Очистить лог', 'smm_logs_clr_ask')],
        [('🔙 Назад', 'smm_maint')],
    ])
    _tg_edit(chat_id, message_id, text, kb) if message_id else _tg_send(chat_id, text, kb)


def _menu_config(chat_id, message_id=None) -> None:
    backups = sorted(Path(BACKUPS_DIR).glob('*.zip'), reverse=True)
    latest = backups[0].name if backups else 'нет'
    text = (
        '💾 <b>Конфиг и резервные копии</b>\n\n'
        f'Последняя копия: <code>{_esc(latest)}</code>\n\n'
        '⚠️ Архив содержит API-токен SteamSMM. Не передавайте его третьим лицам.'
    )
    kb = _make_kb([
        [('📦 Создать резервную копию', 'smm_bak_create')],
        [('📤 Экспортировать конфиг (.zip)', 'smm_bak_exp')],
        [('📥 Импортировать конфиг (.zip)', 'smm_bak_imp')],
        [('🩺 Проверить / восстановить файлы', 'smm_stor_chk')],
        [('🔙 Назад', 'smm_maint')],
    ])
    _tg_edit(chat_id, message_id, text, kb) if message_id else _tg_send(chat_id, text, kb)


def _menu_databases(chat_id, message_id=None) -> None:
    _waiting.pop(int(chat_id), None)
    meta = _load_databases_meta()
    rows = []
    lines = [
        '🗃 <b>Базы аккаунтов</b>',
        '',
        'Базы аккаунтов можно пополнять текстом, файлом .txt или закупкой авторегов через SteamSMM API.',
        '',
    ]
    for db in meta['databases']:
        available = _database_stock(db['id'])
        reserved = _database_reserved_count(db['id'])
        lines.append(f"• <b>{_esc(db['name'])}</b> - {_esc(db['product_title'])}: {available} доступно, {reserved} в резерве")
        rows.append([(f"🗃 {db['name'][:26]} · {available} шт.", f"smm_db:{db['id']}")])
    if not meta['databases']:
        lines.append('Баз пока нет.')
    rows.append([('➕ Создать базу', 'smm_db_create')])
    rows.append([('◀️ Назад', 'smm_pset')])
    _tg_edit(chat_id, message_id, '\n'.join(lines)[:3900], _make_kb(rows)) if message_id else _tg_send(chat_id, '\n'.join(lines)[:3900], _make_kb(rows))


def _menu_database_create_source(chat_id, message_id=None) -> None:
    text = (
        '➕ <b>Создание базы аккаунтов</b>\n\n'
        'Выберите тип базы:\n'
        '• <b>Ручная база</b> - пополнение текстом или .txt файлом (подходит для любых аккаунтов и ключей).\n'
        '• <b>С привязкой к авторегам SteamSMM</b> - можно пополнять как вручную, так и прямой закупкой через API.'
    )
    kb = _make_kb([
        [('📝 Ручная база', 'smm_db_new_manual')],
        [('👤 База авторегов SteamSMM', 'smm_db_new_ar:0')],
        [('◀️ Назад', 'smm_dbs')],
    ])
    _tg_edit(chat_id, message_id, text, kb)


def _menu_database_create_autoreg(chat_id, message_id=None, page: int = 0) -> None:
    try:
        items = _get_autoreg_catalog(max_age=30.0)
    except Exception as e:
        _tg_edit(chat_id, message_id, f'❌ Не удалось загрузить каталог авторегов: {_esc(_error_human(e))}', _make_kb([[('◀️ Назад', 'smm_db_create')]]))
        return
    pages = max(1, (len(items) + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(0, min(int(page), pages - 1))
    text = f'👤 <b>Выберите категорию авторегов для базы</b> (стр. {page + 1}/{pages}):'
    rows = []
    for it in items[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]:
        reg = f" [{it['region']}]" if it.get('region') else ''
        lbl = f"{it['title'][:22]}{reg} · {it['price_per_item']:.2f}₽"
        rows.append([(lbl[:60], f"smm_db_new_arp:{it['category_id']}")])
    if not items:
        rows.append([('- Каталог пуст -', 'smm_noop')])
    if pages > 1:
        nav = []
        if page > 0:
            nav.append(('⬅️', f'smm_db_new_ar:{page - 1}'))
        nav.append((f'{page + 1}/{pages}', 'smm_noop'))
        if page < pages - 1:
            nav.append(('➡️', f'smm_db_new_ar:{page + 1}'))
        rows.append(nav)
    rows.append([('◀️ Назад', 'smm_db_create')])
    _tg_edit(chat_id, message_id, text, _make_kb(rows))


def _menu_database_detail(chat_id, message_id, database_id: str) -> None:
    _waiting.pop(int(chat_id), None)
    db = _database_by_id(database_id)
    if not db:
        _menu_databases(chat_id, message_id)
        return
    available = _database_stock(database_id)
    reserved = _database_reserved_count(database_id)
    refs = _database_references(database_id)
    cid = int(db.get('category_id') or 0)
    cid_line = f'\nID категории SteamSMM: <code>{cid}</code>' if cid > 0 else ''
    text = (
        f"🗃 <b>{_esc(db['name'])}</b>\n\n"
        f"📦 Тип: <b>{_esc(db['product_title'])}</b>{cid_line}\n"
        f"✅ Доступно: <b>{available}</b>\n"
        f"⏳ В резерве: <b>{reserved}</b>\n"
        f"➕ Всего добавлено: <b>{db['total_added']}</b>\n"
        f"🛒 Продано из базы: <b>{db['total_sold']}</b>\n"
        f"🔗 Используют лоты: <b>{len(refs)}</b>"
    )
    rows = [[('👁 Просмотреть аккаунты', f'smm_db_view:{database_id}:available:0')]]
    if cid > 0:
        rows.append([('🛒 Пополнить через SteamSMM API', f'smm_db_buy:{database_id}')])
    rows.extend([
        [('📝 Добавить текстом', f'smm_db_imp_txt:{database_id}'), ('📎 Загрузить .txt', f'smm_db_imp_file:{database_id}')],
        [('✏️ Переименовать', f'smm_db_ren:{database_id}')],
        [('🧹 Очистить аккаунты', f'smm_db_clr_ask:{database_id}'), ('🧾 Очистить историю', f'smm_db_hcl_ask:{database_id}')],
        [('🗑 Удалить базу', f'smm_db_del_ask:{database_id}')],
        [('◀️ К базам', 'smm_dbs')],
    ])
    _tg_edit(chat_id, message_id, text, _make_kb(rows)) if message_id else _tg_send(chat_id, text, _make_kb(rows))


def _menu_database_items(chat_id, message_id, database_id: str, section: str = 'available', page: int = 0) -> None:
    db = _database_by_id(database_id)
    if not db:
        _menu_databases(chat_id, message_id)
        return
    inv = _load_database_inventory(database_id)
    rows_data = []
    if section == 'reserved':
        for order_id, values in inv.get('reserved', {}).items():
            for v in values:
                rows_data.append((_clean_goods_value(v), str(order_id)))
    else:
        section = 'available'
        rows_data = [(_clean_goods_value(v), '') for v in inv.get('available', [])]

    per_page = 10
    pages = max(1, (len(rows_data) + per_page - 1) // per_page)
    page = max(0, min(int(page), pages - 1))
    start_idx = page * per_page
    shown = rows_data[start_idx:start_idx + per_page]
    label = 'Доступные' if section == 'available' else 'В резерве'
    first_n = start_idx + 1 if shown else 0
    last_n = start_idx + len(shown)

    lines = [
        f"👁 <b>{_esc(db['name'])}</b>",
        f'{label}: <b>{len(rows_data)}</b>',
        f'Показаны: <b>{first_n}-{last_n}</b> из <b>{len(rows_data)}</b>',
        '',
    ]
    if shown:
        for idx, (val, oid) in enumerate(shown, start=start_idx + 1):
            suffix = f' · заказ <code>{_esc(oid)}</code>' if oid else ''
            lines.append(f'<b>{idx}.</b> <code>{_esc(val[:120])}</code>{suffix}')
    else:
        lines.append('Записей нет.')

    rows = [[('✅ Доступные', f'smm_db_view:{database_id}:available:0'), ('⏳ Резерв', f'smm_db_view:{database_id}:reserved:0')]]
    if section == 'available' and rows_data:
        rows.append([('📥 Скачать доступные .txt', f'smm_db_exp:{database_id}')])
    nav = []
    if page > 0:
        nav.append(('⬅️ Назад', f'smm_db_view:{database_id}:{section}:{page - 1}'))
    if page < pages - 1:
        nav.append(('Вперёд ➡️', f'smm_db_view:{database_id}:{section}:{page + 1}'))
    if nav:
        rows.append(nav)
    rows.append([('◀️ К базе', f'smm_db:{database_id}')])
    _tg_edit(chat_id, message_id, '\n'.join(lines)[:3900], _make_kb(rows))


def _menu_database_delete_confirm(chat_id, message_id, database_id: str) -> None:
    db = _database_by_id(database_id)
    if not db:
        _menu_databases(chat_id, message_id)
        return
    refs = _database_references(database_id)
    if refs:
        text = f"❌ Базу <b>{_esc(db['name'])}</b> нельзя удалить: её используют лоты <code>{', '.join(refs[:10])}</code>."
        kb = _make_kb([[('◀️ Назад', f'smm_db:{database_id}')]])
    else:
        text = (
            f"⚠️ <b>Удалить базу «{_esc(db['name'])}»?</b>\n\n"
            f'Будут безвозвратно удалены все {_database_stock(database_id)} доступных аккаунтов этой базы.'
        )
        kb = _make_kb([[('✅ Да, удалить', f'smm_db_del:{database_id}'), ('❌ Отмена', f'smm_db:{database_id}')]])
    _tg_edit(chat_id, message_id, text, kb)


def _menu_lot_database_pick(chat_id, message_id, lot_id: str) -> None:
    meta = _load_databases_meta()
    text = f'🗃 <b>Выберите базу аккаунтов для лота #{_esc(lot_id)}</b>:'
    rows = []
    for db in meta['databases']:
        avail = _database_stock(db['id'])
        rows.append([(f"🗃 {db['name'][:26]} · {avail} шт.", f"smm_ldb_pick:{lot_id}:{db['id']}")])
    if not meta['databases']:
        text += '\n\n<i>Баз пока нет. Создайте базу в «Настройки плагина → Базы аккаунтов».</i>'
        rows.append([('➕ Создать базу аккаунтов', 'smm_db_create')])
    rows.append([('◀️ Назад', f'smm_ltype:{lot_id}')])
    _tg_edit(chat_id, message_id, text, _make_kb(rows))


def _menu_lot_settings(chat_id, message_id=None, page: int = 0, section: str = 'all') -> None:
    lots = _cached_funpay_lots()
    with _bindings_lock:
        mappings = {str(k): _normalize_binding(v) for k, v in _bindings.items()}
    section = str(section or 'all').lower()
    if section not in ('all', 'bound', 'unbound'):
        section = 'all'

    bound_cnt = sum(1 for l in lots if str(l.get('lot_id')) in mappings)
    active_cnt = sum(1 for l in lots if l.get('active', True))
    unbound_cnt = len(lots) - bound_cnt

    if section == 'bound':
        visible = [l for l in lots if str(l.get('lot_id')) in mappings]
        sec_label = '✅ Привязанные'
    elif section == 'unbound':
        visible = [l for l in lots if str(l.get('lot_id')) not in mappings]
        sec_label = '➕ Без привязки'
    else:
        visible = list(lots)
        sec_label = '📋 Все лоты'

    pages = max(1, (len(visible) + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(0, min(int(page), pages - 1))

    text = (
        '🔗 <b>Настройки лотов FunPay</b>\n\n'
        f'📦 Всего лотов: <b>{len(lots)}</b> · 🟢 Активных: <b>{active_cnt}</b>\n'
        f'🔗 Привязано: <b>{bound_cnt}</b> · ➕ Новых: <b>{unbound_cnt}</b>\n'
        f'📂 Раздел: <b>{sec_label}</b> (стр. {page + 1}/{pages})\n\n'
        'Нажмите на лот, чтобы привязать услугу SteamSMM:'
    )
    rows = [
        [('🔄 Найти лоты', 'smm_lot_disc'), ('➕ Добавить LOT ID', 'smm_lot_add')],
        [('⚙️ Массовые действия', 'smm_lot_gen')],
        [
            (f'{"✅ " if section == "all" else ""}Все ({len(lots)})', 'smm_lot_sec:all:0'),
            (f'{"✅ " if section == "bound" else ""}Привязаны ({bound_cnt})', 'smm_lot_sec:bound:0'),
            (f'{"✅ " if section == "unbound" else ""}Новые ({unbound_cnt})', 'smm_lot_sec:unbound:0'),
        ],
    ]
    for lot in visible[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]:
        lot_id = str(lot.get('lot_id'))
        state = '🟢' if lot.get('active', True) else '🔴'
        b = mappings.get(lot_id)
        if b:
            ic = _service_icon(b.get('service_type'))
            title = str(lot.get('title') or f'LOT {lot_id}')[:26]
            btn_txt = f'{state} {ic} {title}'
        else:
            title = str(lot.get('title') or f'LOT {lot_id}')[:26]
            btn_txt = f'{state} ➕ {title} · {lot_id}'
        rows.append([(btn_txt, f'smm_lot:{lot_id}')])
    if not visible:
        rows.append([('- В этом разделе лотов нет -', 'smm_noop')])
    if pages > 1:
        nav = []
        if page > 0:
            nav.append(('⬅️', f'smm_lot_sec:{section}:{page - 1}'))
        nav.append((f'{page + 1}/{pages}', 'smm_noop'))
        if page < pages - 1:
            nav.append(('➡️', f'smm_lot_sec:{section}:{page + 1}'))
        rows.append(nav)
    rows.append([('📦 Каталоги и цены SteamSMM', 'smm_cats')])
    rows.append([('◀️ Назад', 'smm_main')])
    _tg_edit(chat_id, message_id, text, _make_kb(rows)) if message_id else _tg_send(chat_id, text, _make_kb(rows))


def _menu_lot_general(chat_id, message_id=None) -> None:
    lot_ids = _bulk_lot_ids()
    text = (
        '⚙️ <b>Массовые действия с лотами</b>\n\n'
        f'Лотов в списке плагина: <b>{len(lot_ids)}</b>\n\n'
        'Можно включить/выключить все лоты на FunPay или очистить список в плагине.'
    )
    kb = _make_kb([
        [('🟢 Включить все на FunPay', 'smm_bulk_on'), ('🔴 Выключить все', 'smm_bulk_off')],
        [('🧹 Убрать все из плагина', 'smm_bulk_forget_ask')],
        [('🔙 К лотам', 'smm_lots')],
    ])
    _tg_edit(chat_id, message_id, text, kb)


def _menu_lot_detail(chat_id, message_id, lot_id: str) -> None:
    lot_id = str(lot_id)
    if _is_lot_ignored(lot_id):
        _tg_edit(chat_id, message_id, f'ℹ️ Лот <code>{lot_id}</code> скрыт. Нажмите «Добавить LOT ID», чтобы вернуть.', _make_kb([[('🔙 К лотам', 'smm_lots')]]))
        return
    lot = next((x for x in _cached_funpay_lots() if str(x.get('lot_id')) == lot_id), None)
    if not lot:
        try:
            lot = _validate_funpay_lot(lot_id)
        except Exception as e:
            _tg_edit(chat_id, message_id, f'❌ Лот {lot_id} не найден: {_esc(e)}', _make_kb([[('🔙 К лотам', 'smm_lots')]]))
            return

    with _bindings_lock:
        raw = _bindings.get(lot_id)
    b = _normalize_binding(raw) if raw else None
    lot_active = bool(lot.get('active', True))

    lines = [
        f"🏷 <b>{_esc(lot.get('title'))}</b>",
        f'LOT ID: <code>{lot_id}</code>',
        f"FunPay: <b>{'🟢 включён' if lot_active else '🔴 выключен'}</b>",
        '',
    ]

    state_label = '🟢 Лот: ВКЛ' if lot_active else '🔴 Лот: ВЫКЛ'
    rows: List[List[Tuple[str, str]]] = [
        [(state_label, f"smm_lfp:{lot_id}:{'0' if lot_active else '1'}")],
    ]

    if b:
        st = str(b.get('service_type') or 'boost')
        tag = _binding_tag_str(lot_id, b)
        prod_title = str(b.get('product_title') or 'не выбран')
        mode_lbl = f'{_service_icon(st)} {_service_label(st)}'

        if st == 'database':
            db = _database_by_id(str(b.get('database_id') or ''))
            db_name = db['name'] if db else 'не найдена'
            db_stock = _database_stock(db['id']) if db else 0
            source_txt = f"🗃 {_esc(db_name)} - {_esc(db['product_title'])}" if db else '🗃 база не найдена'
            lines.extend([
                'Режим: <b>🗃 Выдавать из базы</b>',
                f'Источник: <b>{source_txt}</b>',
                f"За 1 единицу заказа: <b>×{b.get('qty_per_unit', 1)}</b>",
                f'Доступно по источнику: <b>{db_stock}</b>',
                f'Тег: <code>{tag}</code>',
            ])
            rows.append([('🚚 Режим: из базы данных', f'smm_ltype:{lot_id}')])
            rows.append([(f'🗃 База данных: {db_name[:28]}', f'smm_lset:{lot_id}:database')])
            rows.append([('🔢 Количество за покупку', f'smm_lqty:{lot_id}')])

        elif st == 'autoreg':
            ar = _autoreg_by_id(int(b.get('category_id') or 0), max_age=120.0)
            ar_stock = f"{ar['stock']}" if ar else '-'
            lines.extend([
                f'Режим: <b>{mode_lbl}</b>',
                f'Источник: <b>👤 {_esc(prod_title)}</b>',
                f"За 1 единицу заказа: <b>×{b.get('qty_per_unit', 1)}</b>",
                f'Доступно по источнику: <b>{ar_stock}</b>',
                f'Тег: <code>{tag}</code>',
            ])
            rows.append([('🚚 Режим: Автореги Steam', f'smm_ltype:{lot_id}')])
            rows.append([(f'👤 Товар: {prod_title[:30]}', f'smm_lset:{lot_id}:autoreg')])
            rows.append([('🔢 Количество за покупку', f'smm_lqty:{lot_id}')])

        elif st == 'boost':
            act = str(b.get('action_type') or 'comment')
            act_title = BOOST_ACTIONS.get(act, {}).get('title', act)
            lines.extend([
                f'Режим: <b>{mode_lbl}</b>',
                f'Услуга: <b>📈 {_esc(act_title)}</b>',
                f"За 1 единицу заказа: <b>×{b.get('qty_per_unit', 10)}</b>",
            ])
            if act == 'comment_premium':
                var_lbl = COMMENT_VARIANTS.get(b.get('comment_variant', 'random'), 'random')
                lines.append(f"Вариант: <b>{_esc(var_lbl)}</b> · Задержка: <b>{b.get('delay_min_minutes')}-{b.get('delay_max_minutes')} мин.</b>")
            lines.append(f'Тег: <code>{tag}</code>')
            rows.append([('🚚 Режим: Накрутка Steam', f'smm_ltype:{lot_id}')])
            rows.append([(f'📈 Услуга: {act_title[:30]}', f'smm_lset:{lot_id}:boost')])
            rows.append([('🔢 Количество за покупку', f'smm_lqty:{lot_id}')])
            if act == 'comment_premium':
                rows.append([
                    ('💬 +rep', f'smm_lprem_v:{lot_id}:plus'),
                    ('💬 -rep', f'smm_lprem_v:{lot_id}:minus'),
                    ('🎲 Random', f'smm_lprem_v:{lot_id}:random'),
                ])
                rows.append([('⏱ Задержка мин-макс (мин)', f'smm_lprem_d:{lot_id}')])

        elif st == 'reward_pack':
            lines.extend([
                f'Режим: <b>{mode_lbl}</b>',
                f"Наград за 1 единицу заказа: <b>×{b.get('qty_per_unit', 1)}</b>",
                f'Тег: <code>{tag}</code>',
            ])
            rows.append([('🚚 Режим: Награды Steam', f'smm_ltype:{lot_id}')])
            rows.append([('🔢 Количество за покупку', f'smm_lqty:{lot_id}')])

        elif st == 'commend_cs2':
            f_c, t_c, l_c = b.get('friendly', 0), b.get('teacher', 0), b.get('leader', 0)
            lines.extend([
                f'Режим: <b>{mode_lbl}</b>',
                f'Похвалы за 1 ед.: <b>{f_c} / {t_c} / {l_c}</b>',
                f'Сервер CS2: <code>{CS2_COMMEND_SERVER}</code>',
                f'Тег: <code>{tag}</code>',
            ])
            rows.append([('🚚 Режим: Похвала CS2', f'smm_ltype:{lot_id}')])
            rows.append([(f'🎯 Похвалы: {f_c}/{t_c}/{l_c}', f'smm_lcs2:{lot_id}')])

        elif st == 'rental':
            rt = _rental_by_id(int(b.get('product_id') or 0), max_age=120.0)
            rt_avail = f"{rt['available_accounts']}" if rt else '-'
            hrs = int(b.get('duration_hours') or 24)
            lines.extend([
                f'Режим: <b>{mode_lbl}</b>',
                f'Игра: <b>🔑 {_esc(prod_title)}</b>',
                f'Срок за 1 единицу заказа: <b>{hrs} ч.</b>',
                f'Свободно аккаунтов: <b>{rt_avail}</b>',
                f'Тег: <code>{tag}</code>',
            ])
            rows.append([('🚚 Режим: Аренда Steam', f'smm_ltype:{lot_id}')])
            rows.append([(f'🔑 Игра: {prod_title[:30]}', f'smm_lset:{lot_id}:rental')])
            rows.append([(f'⏱ Срок аренды: {hrs} ч.', f'smm_lrent_h:{lot_id}')])

        elif st == 'minecraft_cape':
            cp = _cape_by_binding(b, max_age=120.0)
            cp_stock = f"{cp['stock']}" if cp else '-'
            lines.extend([
                f'Режим: <b>{mode_lbl}</b>',
                f'Товар: <b>🧥 {_esc(prod_title)}</b>',
                f"За 1 единицу заказа: <b>×{b.get('qty_per_unit', 1)}</b>",
                f'Доступно по источнику: <b>{cp_stock}</b>',
                f'Тег: <code>{tag}</code>',
            ])
            rows.append([('🚚 Режим: Плащи Minecraft', f'smm_ltype:{lot_id}')])
            rows.append([(f'🧥 Плащ: {prod_title[:30]}', f'smm_lset:{lot_id}:minecraft_cape')])
            rows.append([('🔢 Количество за покупку', f'smm_lqty:{lot_id}')])

        elif st == 'steam_gift':
            lines.extend([
                f'Режим: <b>{mode_lbl}</b>',
                f'Игра: <b>🎁 {_esc(prod_title)}</b>',
                f"Регион: <b>{_esc(b.get('region', 'ru').upper())}</b> · sub_id: <code>{b.get('sub_id')}</code>",
                f"Подпись подарка: <b>{_esc(b.get('gift_name', 'Подарок'))}</b>",
                f'Тег: <code>{tag}</code>',
            ])
            rows.append([('🚚 Режим: Steam Подарки V2', f'smm_ltype:{lot_id}')])
            rows.append([(f'🎁 Игра: {prod_title[:30]}', f'smm_lset:{lot_id}:steam_gift')])
            rows.append([('✏️ Подпись подарка', f'smm_lgift_meta:{lot_id}')])

        if lot_id in _auto_disabled:
            lines.append(f"⚠️ Автоотключён: {_esc(_auto_disabled[lot_id].get('reason', ''))}")

        rows.append([(f"⚡ Автовыдача: {'🟢 ВКЛ' if b.get('enabled', True) else '🔴 ВЫКЛ'}", f'smm_ltgl:{lot_id}')])
        rows.append([('💬 Сообщения покупателю', f'smm_lmsgs:{lot_id}')])
    else:
        lines.append('Лот ещё не настроен в плагине. Сначала выберите режим выдачи.')
        rows.append([('🚚 Режим: не выбран', f'smm_ltype:{lot_id}')])
        rows.append([('💬 Сообщения покупателю', f'smm_lmsgs:{lot_id}')])

    rows.append([('🗑 Удалить лот', f'smm_ldel_menu:{lot_id}')])
    rows.append([('🔙 К лотам', 'smm_lots')])
    _tg_edit(chat_id, message_id, '\n'.join(lines), _make_kb(rows))


def _menu_lot_buyer_messages(chat_id, message_id, lot_id: str) -> None:
    lot_id = str(lot_id)
    with _bindings_lock:
        raw = _bindings.get(lot_id)
    b = _normalize_binding(raw) if raw else None
    overrides = _lot_buyer_messages(lot_id)
    keys = _lot_message_keys_for_binding(b)
    lot = next((x for x in _cached_funpay_lots() if str(x.get('lot_id')) == lot_id), None)
    lot_title = str((lot or {}).get('title') or f'LOT {lot_id}')
    text = (
        f'💬 <b>Сообщения для лота #{_esc(lot_id)}</b>\n'
        f'🏷 {_esc(lot_title)}\n\n'
        'Изменения действуют <b>только для этого лота</b>.\n'
        f'Своих шаблонов задано: <b>{len(overrides)}</b>\n'
        'Переменные: <code>{order_id}</code>, <code>{order_url}</code>, <code>{product_title}</code>, '
        '<code>{qty}</code>, <code>{hint}</code>, <code>{server}</code>, <code>{hours}</code>, <code>{ends_at}</code>, <code>{reason}</code>.'
    )
    rows = []
    for key in keys:
        label = BUYER_MESSAGE_LABELS.get(key, key)
        mark = '✅ ' if key in overrides else ''
        rows.append([(f'✏️ {mark}{label}', f'smm_lmsg_edit:{lot_id}:{key}')])
    if overrides:
        rows.append([('♻️ Сбросить сообщения этого лота к общим', f'smm_lmsgs_reset:{lot_id}')])
    rows.append([('◀️ К лоту', f'smm_lot:{lot_id}')])
    _tg_edit(chat_id, message_id, text, _make_kb(rows))


def _menu_lot_delete_menu(chat_id, message_id, lot_id: str) -> None:
    lot_id = str(lot_id)
    text = (
        f'🗑 <b>Удаление лота #{_esc(lot_id)}</b>\n\n'
        'Выберите, откуда удалить этот лот:'
    )
    kb = _make_kb([
        [('🧩 Только из плагина', f'smm_lrem:{lot_id}')],
        [('💥 Из плагина и с FunPay', f'smm_ldel_fp_ask:{lot_id}')],
        [('❌ Отмена', f'smm_lot:{lot_id}')],
    ])
    _tg_edit(chat_id, message_id, text, kb)


def _menu_lot_type_pick(chat_id, message_id, lot_id: str) -> None:
    text = (
        f'🎯 <b>Выбор услуги SteamSMM для лота #{_esc(lot_id)}</b>\n\n'
        'Выберите категорию услуги:'
    )
    kb = _make_kb([
        [('📈 Накрутка Steam', f'smm_lset:{lot_id}:boost'), ('🏆 Награды Steam', f'smm_lset:{lot_id}:reward_pack')],
        [('🎯 Похвала CS2', f'smm_lset:{lot_id}:commend_cs2'), ('👤 Автореги Steam', f'smm_lset:{lot_id}:autoreg')],
        [('🔑 Аренда Steam', f'smm_lset:{lot_id}:rental'), ('🧥 Плащи Minecraft', f'smm_lset:{lot_id}:minecraft_cape')],
        [('🎁 Steam Подарки V2', f'smm_lset:{lot_id}:steam_gift'), ('🗃 База аккаунтов', f'smm_lset:{lot_id}:database')],
        [('◀️ К лоту', f'smm_lot:{lot_id}')],
    ])
    _tg_edit(chat_id, message_id, text, kb)


def _menu_lot_boost_pick(chat_id, message_id, lot_id: str) -> None:
    text = f'📈 <b>Накрутка Steam - выберите тип услуги</b> (лот #{_esc(lot_id)}):'
    rows = []
    items = list(BOOST_ACTIONS.items())
    for i in range(0, len(items), 2):
        row = []
        for code, meta in items[i:i + 2]:
            row.append((meta['title'][:26], f'smm_lboost:{lot_id}:{code}'))
        rows.append(row)
    rows.append([('🔙 Назад', f'smm_ltype:{lot_id}')])
    _tg_edit(chat_id, message_id, text, _make_kb(rows))


def _menu_lot_autoreg_pick(chat_id, message_id, lot_id: str, page: int = 0) -> None:
    try:
        items = _get_autoreg_catalog(max_age=30.0)
    except Exception as e:
        _tg_edit(chat_id, message_id, f'❌ Не удалось загрузить каталог авторегов: {_esc(_error_human(e))}', _make_kb([[('🔙 Назад', f'smm_ltype:{lot_id}')]]))
        return
    pages = max(1, (len(items) + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(0, min(int(page), pages - 1))
    text = f'👤 <b>Автореги Steam</b> (лот #{_esc(lot_id)}, стр. {page + 1}/{pages}):\nВыберите категорию:'
    rows = []
    for it in items[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]:
        reg = f" [{it['region']}]" if it.get('region') else ''
        lbl = f"{it['title'][:20]}{reg} · {it['price_per_item']:.2f}₽ · {it['stock']}шт"
        rows.append([(lbl[:60], f"smm_lautoreg_pick:{lot_id}:{it['category_id']}")])
    if not items:
        rows.append([('- Каталог пуст -', 'smm_noop')])
    if pages > 1:
        nav = []
        if page > 0:
            nav.append(('⬅️', f'smm_lautoreg:{lot_id}:{page - 1}'))
        nav.append((f'{page + 1}/{pages}', 'smm_noop'))
        if page < pages - 1:
            nav.append(('➡️', f'smm_lautoreg:{lot_id}:{page + 1}'))
        rows.append(nav)
    rows.append([('🔙 Назад', f'smm_ltype:{lot_id}')])
    _tg_edit(chat_id, message_id, text, _make_kb(rows))


def _menu_lot_rental_pick(chat_id, message_id, lot_id: str, page: int = 0, query: str = '') -> None:
    try:
        items = _get_rental_catalog(max_age=30.0)
    except Exception as e:
        _tg_edit(chat_id, message_id, f'❌ Не удалось загрузить каталог аренды: {_esc(_error_human(e))}', _make_kb([[('🔙 Назад', f'smm_ltype:{lot_id}')]]))
        return
    if query:
        ql = query.casefold()
        items = [x for x in items if ql in str(x.get('title') or '').casefold() or str(x.get('id')) == query.strip()]
    pages = max(1, (len(items) + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(0, min(int(page), pages - 1))
    q_info = f' · поиск: «{_esc(query)}»' if query else ''
    text = f'🔑 <b>Аренда аккаунтов Steam</b> (лот #{_esc(lot_id)}, стр. {page + 1}/{pages}{q_info}):'
    rows = [[('🔍 Поиск игры по названию/ID', f'smm_lrental_search:{lot_id}')]]
    for it in items[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]:
        st_ic = '🟢' if int(it.get('available_accounts') or 0) > 0 else '🔴'
        lbl = f"{st_ic} {it['title'][:22]} · {it['price_per_hour']:.2f}₽/ч ({it['available_accounts']})"
        rows.append([(lbl[:60], f"smm_lrental_pick:{lot_id}:{it['id']}")])
    if not items:
        rows.append([('- Игры не найдены -', 'smm_noop')])
    if pages > 1 and not query:
        nav = []
        if page > 0:
            nav.append(('⬅️', f'smm_lrental:{lot_id}:{page - 1}'))
        nav.append((f'{page + 1}/{pages}', 'smm_noop'))
        if page < pages - 1:
            nav.append(('➡️', f'smm_lrental:{lot_id}:{page + 1}'))
        rows.append(nav)
    rows.append([('🔙 Назад', f'smm_ltype:{lot_id}')])
    _tg_edit(chat_id, message_id, text, _make_kb(rows))


def _menu_lot_cape_pick(chat_id, message_id, lot_id: str) -> None:
    try:
        items = _get_cape_catalog(max_age=30.0)
    except Exception as e:
        items = [
            {'category_id': 0, 'cape_type': 'home', 'title': 'Minecraft Cape: Home', 'stock': 0, 'price_per_item': 0.0},
            {'category_id': 0, 'cape_type': 'builder', 'title': 'Minecraft Cape: Builder', 'stock': 0, 'price_per_item': 0.0},
        ]
        logger.warning(f'{LP} cape catalog fallback: {e}')
    text = f'🧥 <b>Плащи Minecraft</b> (лот #{_esc(lot_id)}):\nВыберите плащ:'
    rows = []
    for idx, it in enumerate(items[:20]):
        lbl = f"{it['title'][:26]} · {it['price_per_item']:.2f}₽ · {it['stock']}шт"
        rows.append([(lbl[:60], f'smm_lcape_pick:{lot_id}:{idx}')])
    rows.append([('🔙 Назад', f'smm_ltype:{lot_id}')])
    _tg_edit(chat_id, message_id, text, _make_kb(rows))


def _menu_lot_gift_results(chat_id, message_id, lot_id: str, results: List[Dict[str, Any]], query: str) -> None:
    _gift_search_results[int(chat_id)] = results[:25]
    lines = [
        f'🎁 <b>Steam Подарки V2 - результаты поиска</b> (лот #{_esc(lot_id)})',
        f'Запрос: <code>{_esc(query)}</code> · Найдено: <b>{len(results)}</b>',
        '',
        'Выберите игру / пакет:',
    ]
    rows = [[('🔍 Новый поиск', f'smm_lgift_search:{lot_id}')]]
    for idx, it in enumerate(results[:12]):
        regs = it.get('regions') or {}
        min_p = min(regs.values()) if regs else 0.0
        lbl = f"{it['title'][:28]} (sub:{it['sub_id']}) · от {min_p:.0f}₽"
        rows.append([(lbl[:60], f'smm_lgift_pick:{lot_id}:{idx}')])
    if not results:
        rows.append([('- Ничего не найдено -', 'smm_noop')])
    rows.append([('🔙 Назад', f'smm_ltype:{lot_id}')])
    _tg_edit(chat_id, message_id, '\n'.join(lines), _make_kb(rows)) if message_id else _tg_send(chat_id, '\n'.join(lines), _make_kb(rows))


def _menu_lot_gift_regions(chat_id, message_id, lot_id: str, item: Dict[str, Any]) -> None:
    sub_id = int(item.get('sub_id') or 0)
    regs = item.get('regions') or {}
    lines = [
        f"🎁 <b>{_esc(item.get('title'))}</b>",
        f'sub_id: <code>{sub_id}</code> · Лот #{_esc(lot_id)}',
        '',
        'Выберите регион подарка (ориентировочная цена из каталога):',
    ]
    rows = []
    reg_items = sorted(regs.items(), key=lambda kv: kv[1])
    for i in range(0, len(reg_items), 2):
        row = []
        for rcode, rprice in reg_items[i:i + 2]:
            row.append((f'{rcode.upper()} · {rprice:.2f}₽', f'smm_lgift_reg:{lot_id}:{sub_id}:{rcode}'))
        rows.append(row)
    if not reg_items:
        for rcode in ('ru', 'kz', 'ua', 'tr'):
            rows.append([(rcode.upper(), f'smm_lgift_reg:{lot_id}:{sub_id}:{rcode}')])
    rows.append([('🔍 Другой поиск', f'smm_lgift_search:{lot_id}'), ('🔙 К лоту', f'smm_lot:{lot_id}')])
    _tg_edit(chat_id, message_id, '\n'.join(lines), _make_kb(rows))


def _run_lot_readiness_check(chat_id, message_id, lot_id: str) -> None:
    with _bindings_lock:
        raw = _bindings.get(str(lot_id))
    if not raw:
        _tg_edit(chat_id, message_id, '❌ Лот не привязан.', _make_kb([[('🔙 К лоту', f'smm_lot:{lot_id}')]]))
        return
    b = _normalize_binding(raw)
    stype = str(b.get('service_type') or 'boost')
    lines = [f'🩺 <b>Проверка готовности лота #{_esc(lot_id)}</b>', '']

    bal_data = None
    est = None
    if stype == 'database':
        db = _database_by_id(str(b.get('database_id') or ''))
        if db:
            lines.append(f"🟢 Источник: база <b>{_esc(db['name'])}</b>")
        else:
            lines.append('🔴 Локальная база не найдена!')
    else:
        try:
            bal_data = _refresh_balance()
            uses_promo = bool(_service_meta(stype).get('uses_promo'))
            avail = float(bal_data.get('balance') if uses_promo else bal_data.get('regular_balance') or 0.0)
            lines.append(f'🟢 API подключён · Доступный баланс: <b>{_fmt_rub(avail)}</b>')
        except Exception as e:
            lines.append(f'🔴 API: {_esc(_error_human(e))}')

        est = _binding_estimated_unit_cost(b, 1)
        if est is not None:
            lines.append(f'💰 Закупка (1 ед. лота): <b>{_fmt_rub(est)}</b>')
            if bal_data:
                uses_promo = bool(_service_meta(stype).get('uses_promo'))
                avail = float(bal_data.get('balance') if uses_promo else bal_data.get('regular_balance') or 0.0)
                lines.append('🟢 Баланса хватает' if avail + 1e-6 >= est else f'🔴 Не хватает баланса ({_fmt_rub(avail)} < {_fmt_rub(est)})')
        else:
            lines.append('⚠️ Не удалось рассчитать цену закупки через API')

    if _service_meta(stype).get('has_stock'):
        try:
            ok, st = _binding_source_stock(b, max_age=5.0)
            lines.append(f"{'🟢' if ok else '🔴'} Наличие: <b>{'∞' if st is None else f'{st} шт.'}</b>")
        except Exception as e:
            lines.append(f'⚠️ Сток не проверен: {_esc(e)}')

    try:
        lf = _get_lot_fields_safe(str(lot_id))
        fp_price = _parse_price(getattr(lf, 'price', None))
        fp_active = bool(getattr(lf, 'active', True))
        desc = (getattr(lf, 'description_ru', '') or '') + ' ' + (getattr(lf, 'description_en', '') or '')
        tag = _binding_tag_str(lot_id, b)
        lines.append(f"{'🟢' if fp_active else '🔴'} FunPay статус: <b>{'Активен' if fp_active else 'Выключен'}</b> · Цена: <b>{_fmt_rub(fp_price)}</b>")
        lines.append(f"{'🟢' if tag in desc else '⚠️'} Тег <code>{tag}</code>: {'вписан' if tag in desc else 'отсутствует (нажмите «Вписать тег»)'}")
        if est and fp_price > 0:
            diff = fp_price - est
            pct = (diff / est * 100.0) if est > 0 else 0.0
            ic = '🟢' if diff >= 0 else '🔴'
            lines.append(f'{ic} Маржа: <b>{diff:+.2f} ₽ ({pct:+.1f}%)</b>')
    except Exception as e:
        lines.append(f'⚠️ FunPay поля: {_esc(e)}')

    kb = _make_kb([[('🔄 Проверить снова', f'smm_lchk:{lot_id}')], [('🔙 К лоту', f'smm_lot:{lot_id}')]])
    _tg_edit(chat_id, message_id, '\n'.join(lines), kb)


def _menu_catalogs(chat_id, message_id=None) -> None:
    text = (
        '📦 <b>Каталоги и цены SteamSMM</b>\n\n'
        'Просмотр актуальных остатков, цен и расчёт стоимости по всем разделам API:'
    )
    kb = _make_kb([
        [('📈 Накрутка и Награды (цены)', 'smm_cat_boost'), ('🎯 Калькулятор CS2', 'smm_cat_cs2')],
        [('👤 Каталог авторегов', 'smm_cat_ar:0'), ('🔑 Каталог аренды', 'smm_cat_rent:0')],
        [('🧥 Плащи Minecraft', 'smm_cat_cape'), ('🎁 Steam Подарки V2', 'smm_cat_gift')],
        [('◀️ Назад', 'smm_lots')],
    ])
    _tg_edit(chat_id, message_id, text, kb) if message_id else _tg_send(chat_id, text, kb)


def _menu_cat_boost(chat_id, message_id=None) -> None:
    client = _get_client()
    if not client:
        _tg_edit(chat_id, message_id, '❌ API-токен не задан.', _make_kb([[('🔙 Назад', 'smm_cats')]]))
        return
    lines = ['📈 <b>Прайс накрутки (за 100 шт.) и наград (за 10 шт.)</b>', '']
    for code, meta in BOOST_ACTIONS.items():
        try:
            d = client.get_order_price(code, 100)
            lines.append(f"• <b>{_esc(meta['title'])}</b> (<code>{code}</code>): {_fmt_rub(d.get('price_per_item'))}/шт · 100шт = <b>{_fmt_rub(d.get('total_cost'))}</b>")
        except Exception as e:
            lines.append(f"• {_esc(meta['title'])} (<code>{code}</code>): <i>{_esc(str(e)[:40])}</i>")
    try:
        d = client.get_order_price('reward_pack', 10)
        lines.append(f"\n🏆 <b>Награды Steam</b> (<code>reward_pack</code>): {_fmt_rub(d.get('price_per_item'))}/шт · 10шт = <b>{_fmt_rub(d.get('total_cost'))}</b>")
    except Exception as e:
        lines.append(f'\n🏆 Награды Steam: <i>{_esc(str(e)[:40])}</i>')
    _tg_edit(chat_id, message_id, '\n'.join(lines)[:3900], _make_kb([[('🔄 Обновить', 'smm_cat_boost')], [('🔙 Назад', 'smm_cats')]]))


def _menu_cat_autoreg(chat_id, message_id=None, page: int = 0) -> None:
    try:
        items = _get_autoreg_catalog(max_age=20.0)
    except Exception as e:
        _tg_edit(chat_id, message_id, f'❌ Ошибка: {_esc(_error_human(e))}', _make_kb([[('🔙 Назад', 'smm_cats')]]))
        return
    pages = max(1, (len(items) + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(0, min(int(page), pages - 1))
    lines = [f'👤 <b>Автореги Steam</b> (стр. {page + 1}/{pages}, всего {len(items)})', '']
    for it in items[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]:
        reg = f" [{it['region']}]" if it.get('region') else ''
        lines.append(
            f"• <b>{_esc(it['title'])}</b>{_esc(reg)}\n"
            f"  ID: <code>{it['category_id']}</code> · Цена: <b>{_fmt_rub(it['price_per_item'])}</b> · Сток: <b>{it['stock']}</b> (от {it['min_count']} до {it['max_count']})"
        )
    if not items:
        lines.append('Каталог пуст.')
    rows = []
    if pages > 1:
        nav = []
        if page > 0:
            nav.append(('⬅️', f'smm_cat_ar:{page - 1}'))
        nav.append((f'{page + 1}/{pages}', 'smm_noop'))
        if page < pages - 1:
            nav.append(('➡️', f'smm_cat_ar:{page + 1}'))
        rows.append(nav)
    rows.append([('🔄 Обновить', f'smm_cat_ar:{page}'), ('🔙 Назад', 'smm_cats')])
    _tg_edit(chat_id, message_id, '\n'.join(lines)[:3900], _make_kb(rows))


def _menu_cat_rental(chat_id, message_id=None, page: int = 0) -> None:
    try:
        items = _get_rental_catalog(max_age=20.0)
    except Exception as e:
        _tg_edit(chat_id, message_id, f'❌ Ошибка: {_esc(_error_human(e))}', _make_kb([[('🔙 Назад', 'smm_cats')]]))
        return
    pages = max(1, (len(items) + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(0, min(int(page), pages - 1))
    avail_games = sum(1 for x in items if int(x.get('available_accounts') or 0) > 0)
    lines = [f'🔑 <b>Аренда Steam</b> (стр. {page + 1}/{pages}, доступно игр: {avail_games}/{len(items)})', '']
    for it in items[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]:
        st = '🟢' if int(it.get('available_accounts') or 0) > 0 else '🔴'
        nxt = f" · след.: {it['next_available_at']}" if it.get('next_available_at') else ''
        lines.append(
            f"{st} <b>{_esc(it['title'])}</b> (ID <code>{it['id']}</code>)\n"
            f"  {_fmt_rub(it['price_per_hour'])}/ч · Свободно: <b>{it['available_accounts']}</b>{_esc(nxt)}"
        )
    rows = []
    if pages > 1:
        nav = []
        if page > 0:
            nav.append(('⬅️', f'smm_cat_rent:{page - 1}'))
        nav.append((f'{page + 1}/{pages}', 'smm_noop'))
        if page < pages - 1:
            nav.append(('➡️', f'smm_cat_rent:{page + 1}'))
        rows.append(nav)
    rows.append([('🔄 Обновить', f'smm_cat_rent:{page}'), ('🔙 Назад', 'smm_cats')])
    _tg_edit(chat_id, message_id, '\n'.join(lines)[:3900], _make_kb(rows))


def _menu_cat_cape(chat_id, message_id=None) -> None:
    try:
        items = _get_cape_catalog(max_age=10.0)
    except Exception as e:
        _tg_edit(chat_id, message_id, f'❌ Ошибка: {_esc(_error_human(e))}', _make_kb([[('🔙 Назад', 'smm_cats')]]))
        return
    lines = ['🧥 <b>Плащи Minecraft</b>', '']
    for it in items:
        lines.append(
            f"• <b>{_esc(it['title'])}</b> (<code>{_esc(it.get('cape_type') or it.get('category_id'))}</code>)\n"
            f"  Цена: <b>{_fmt_rub(it['price_per_item'])}</b> · Остаток: <b>{it['stock']}</b> (от {it['min_count']} до {it['max_count']})"
        )
    if not items:
        lines.append('Нет доступных плащей.')
    _tg_edit(chat_id, message_id, '\n'.join(lines)[:3900], _make_kb([[('🔄 Обновить', 'smm_cat_cape')], [('🔙 Назад', 'smm_cats')]]))


def _menu_cat_gift(chat_id, message_id=None) -> None:
    stock_info = {}
    err = ''
    try:
        stock_info = _get_gift_stock(max_age=60.0)
    except Exception as e:
        err = f'\n⚠️ {_esc(_error_human(e))}'
    cached_cnt = len(_gift_apps_cache.get('items') or [])
    cached_ts = float(_gift_apps_cache.get('ts') or 0)
    age_s = f'{int((time.time() - cached_ts) / 60)} мин назад' if cached_ts else 'не загружен'
    text = (
        '🎁 <b>Steam Подарки API V2</b>\n\n'
        f"• service_id: <code>{stock_info.get('service_id', STEAM_GIFT_DEFAULT_SERVICE_ID)}</code>\n"
        f"• Предложений в наличии (in_stock): <b>{stock_info.get('in_stock', '-')}</b>\n"
        f"• Мин. цена: <b>{_fmt_rub(stock_info.get('price'))}</b>\n"
        f'• Кеш каталога игр: <b>{cached_cnt} пакетов</b> ({age_s})'
        f'{err}\n\n'
        'Каталог большой (gzip JSON), загружайте его кнопкой синхронизации и ищите игры по названию или sub_id.'
    )
    kb = _make_kb([
        [('🔍 Поиск игры в каталоге', 'smm_cat_gift_q')],
        [('🔄 Синхронизировать каталог get_apps', 'smm_cat_gift_sync')],
        [('🔙 Назад', 'smm_cats')],
    ])
    _tg_edit(chat_id, message_id, text, kb) if message_id else _tg_send(chat_id, text, kb)


def _menu_rentals(chat_id, message_id=None, page: int = 0) -> None:
    with _rentals_lock:
        all_r = sorted(_rentals.values(), key=lambda x: str(x.get('created_at') or ''), reverse=True)
    pages = max(1, (len(all_r) + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(0, min(int(page), pages - 1))
    lines = [f'🔑 <b>Аренды аккаунтов Steam</b> (стр. {page + 1}/{pages}, всего {len(all_r)})', '']
    rows = []
    for r in all_r[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]:
        rid = str(r.get('rental_id') or '')
        st = str(r.get('status') or 'active')
        ic = '🟢' if st.lower() not in ('ended', 'expired', 'cancelled', 'completed') else '⚪️'
        lbl = f"{ic} #{rid} · {str(r.get('product_title') or '')[:18]} · {r.get('buyer', '')[:12]}"
        rows.append([(lbl[:60], f'smm_rent:{rid}')])
    if not all_r:
        lines.append('Аренд пока нет.')
    if pages > 1:
        nav = []
        if page > 0:
            nav.append(('⬅️', f'smm_rents:{page - 1}'))
        nav.append((f'{page + 1}/{pages}', 'smm_noop'))
        if page < pages - 1:
            nav.append(('➡️', f'smm_rents:{page + 1}'))
        rows.append(nav)
    rows.append([('◀️ Назад', 'smm_oset')])
    _tg_edit(chat_id, message_id, '\n'.join(lines), _make_kb(rows)) if message_id else _tg_send(chat_id, '\n'.join(lines), _make_kb(rows))


def _menu_rental_detail(chat_id, message_id, rental_id: str, extra_msg: str = '') -> None:
    with _rentals_lock:
        r = dict(_rentals.get(str(rental_id)) or {})
    if not r:
        _menu_rentals(chat_id, message_id, 0)
        return
    text = (
        f"🔑 <b>Аренда #{_esc(rental_id)}</b>\n\n"
        f"🎮 Игра: <b>{_esc(r.get('product_title'))}</b> (ID <code>{r.get('product_id')}</code>)\n"
        f"🛒 Заказ FunPay: <code>#{_esc(r.get('order_id'))}</code>\n"
        f"👤 Покупатель: <b>{_esc(r.get('buyer'))}</b>\n"
        f"📊 Статус: <b>{_esc(r.get('status'))}</b>\n"
        f"🕒 Начало: <code>{_esc(r.get('starts_at'))}</code>\n"
        f"⌛ Окончание: <code>{_esc(r.get('ends_at'))}</code>"
        + (f'\n\n{extra_msg}' if extra_msg else '')
    )
    kb = _make_kb([
        [('🔄 Проверить статус', f'smm_rent_st:{rental_id}'), ('🔐 Код Steam Guard', f'smm_rent_code:{rental_id}')],
        [('➕ +6ч', f'smm_rent_ext:{rental_id}:6'), ('➕ +12ч', f'smm_rent_ext:{rental_id}:12'), ('➕ +24ч', f'smm_rent_ext:{rental_id}:24')],
        [('⏱ Продлить на свой срок', f'smm_rent_ext_c:{rental_id}')],
        [('🔙 К арендам', 'smm_rents:0')],
    ])
    _tg_edit(chat_id, message_id, text, kb) if message_id else _tg_send(chat_id, text, kb)


def _menu_orders(chat_id, message_id=None) -> None:
    with _orders_lock:
        pending_list = list(_pending.values())
    history = load_json(ORDER_LOG_FILE, [])
    if not isinstance(history, list):
        history = []

    lines = ['📜 <b>Заказы плагина</b>', '']
    rows = []
    if pending_list:
        lines.append(f'<b>⏳ Активные / на проверке ({len(pending_list)}):</b>')
        for od in pending_list[:10]:
            oid = str(od.get('order_id') or '')
            ic = '⚠️' if _order_error_hold(od) else '⏳'
            lines.append(f"{ic} <code>#{_esc(oid)}</code> · {_service_icon(od.get('service_type'))} {_esc(str(od.get('product_title') or '')[:28])} · <i>{_esc(od.get('step'))}</i>")
            rows.append([(f"{ic} #{oid} · {str(od.get('product_title') or '')[:24]}", f'smm_ord:{oid}')])
    else:
        lines.append('Активных заказов нет.')

    if history:
        lines.append('\n<b>✅ Последние завершённые:</b>')
        for h in reversed(history[-8:]):
            ic = '✅' if h.get('status') == 'COMPLETED' else '💸'
            lines.append(
                f"{ic} <code>#{_esc(h.get('order_id'))}</code> · {_esc(str(h.get('product_title') or '')[:24])} · "
                f"{_fmt_rub(h.get('cost_rub'))} · {_esc(h.get('finished_at'))}"
            )
    rows.append([('🔄 Обновить', 'smm_orders'), ('◀️ Назад', 'smm_oset')])
    _tg_edit(chat_id, message_id, '\n'.join(lines)[:3900], _make_kb(rows)) if message_id else _tg_send(chat_id, '\n'.join(lines)[:3900], _make_kb(rows))


def _menu_order_detail(chat_id, message_id, oid: str, extra_msg: str = '') -> None:
    with _orders_lock:
        od = dict(_pending.get(str(oid)) or {})
    if not od:
        _menu_orders(chat_id, message_id)
        return
    stype = str(od.get('service_type') or '')
    text = (
        f"📋 <b>Заказ #{_esc(oid)}</b>\n\n"
        f"{_service_icon(stype)} Услуга: <b>{_esc(od.get('product_title'))}</b> ×{od.get('qty')}\n"
        f"👤 Покупатель: <b>{_esc(od.get('buyer'))}</b>\n"
        f"💵 Продажа: <b>{float(od.get('price_rub') or 0):.2f} {_esc(od.get('currency') or '₽')}</b> · Закупка: <b>{_fmt_rub(od.get('cost_rub'))}</b>\n"
        f"📌 Этап: <code>{_esc(od.get('step'))}</code>\n"
        f"🌐 Статус SteamSMM: <code>{_esc(od.get('smm_status') or '-')}</code>\n"
        f"🆔 SteamSMM ID: <code>{_esc(od.get('smm_order_id') or od.get('gift_custom_id') or od.get('rental_id') or '-')}</code>\n"
        f"🔗 Данные покупателя: <code>{_esc(str(od.get('buyer_data') or '-')[:120])}</code>"
    )
    if od.get('error'):
        text += f"\n\n❗ <b>Ошибка:</b> {_esc(od.get('error'))}"
    if extra_msg:
        text += f'\n\n{extra_msg}'

    rows = [
        [('🔍 Проверить статус в SteamSMM', f'smm_ord_chk:{oid}')],
        [('🔄 Повторить выполнение', f'smm_ord_retry:{oid}')],
    ]
    if stype == 'commend_cs2' and od.get('smm_order_id'):
        rows.append([('🛑 Отменить похвалу CS2 (возврат остатка)', f'smm_ord_cancel_cs2:{oid}')])
    rows.append([('✅ Закрыть как выполненный', f'smm_ord_done:{oid}'), ('💸 Возврат FunPay', f'smm_ord_refund:{oid}')])
    rows.append([('🔙 К заказам', 'smm_orders')])
    _tg_edit(chat_id, message_id, text[:3900], _make_kb(rows)) if message_id else _tg_send(chat_id, text[:3900], _make_kb(rows))


def _menu_stats(chat_id, message_id=None) -> None:
    st = _load_stats()
    rev = float(st.get('total_revenue_rub') or 0.0)
    cost = float(st.get('total_cost_rub') or 0.0)
    profit = rev - cost
    lines = [
        '📊 <b>Статистика Auto SteamSMM</b>',
        '',
        f"✅ Выполнено заказов: <b>{st.get('total_orders', 0)}</b>",
        f"❌ Неуспешных / отмен: <b>{st.get('total_failed', 0)}</b>",
        f"💵 Выручка (RUB): <b>{_fmt_rub(rev)}</b>",
        f"💸 Закупка SteamSMM: <b>{_fmt_rub(cost)}</b>",
        f"📈 Прибыль (грязная): <b>{profit:+.2f} ₽</b>",
        f"🕒 Последний заказ: <code>{_esc(st.get('last_order_at') or '-')}</code>",
    ]
    items = st.get('items') or {}
    if items:
        lines.append('\n<b>Топ услуг:</b>')
        top = sorted(items.values(), key=lambda x: int(x.get('orders') or 0), reverse=True)[:7]
        for row in top:
            ic = _service_icon(row.get('service_type'))
            p = float(row.get('revenue_rub') or 0) - float(row.get('cost_rub') or 0)
            lines.append(f"{ic} {_esc(str(row.get('title') or '')[:26])}: {row.get('orders', 0)} зак. · {p:+.2f} ₽")
    kb = _make_kb([
        [('🗑 Сбросить статистику', 'smm_stats_reset_ask')],
        [('◀️ Назад', 'smm_main')],
    ])
    _tg_edit(chat_id, message_id, '\n'.join(lines)[:3900], kb) if message_id else _tg_send(chat_id, '\n'.join(lines)[:3900], kb)


def _set_wait(chat_id: int, action: str, prompt: str, back_cb: str = 'smm_main', message_id=None, **extra: Any) -> None:
    st = {'action': action, 'back_cb': back_cb, 'ts': time.time()}
    st.update(extra)
    _waiting[int(chat_id)] = st
    kb = _make_kb([[('❌ Отмена', 'smm_cancel_wait')]])
    _tg_edit(chat_id, message_id, prompt, kb) if message_id else _tg_send(chat_id, prompt, kb)


def _bulk_toggle_lots_worker(chat_id: int, active: bool) -> None:
    lot_ids = _bulk_lot_ids()
    ok = 0
    fail = 0
    for lid in lot_ids:
        if _set_lot_active(lid, active):
            ok += 1
        else:
            fail += 1
    label = 'включено' if active else 'выключено'
    _tg_send(chat_id, f'✅ Массовая операция завершена: {label} <b>{ok}</b>, ошибок: <b>{fail}</b>.')
    _menu_lot_settings(chat_id, None)


def _extend_rental_action(chat_id: int, message_id, rid: str, hours: int) -> None:
    client = _get_client()
    if not client:
        _menu_rental_detail(chat_id, message_id, rid, '❌ API-токен не задан.')
        return
    idem_key = f'fpc-ext-{rid}-{int(time.time())}-{uuid.uuid4().hex[:6]}'
    try:
        res = client.rental_extend(rid, hours, idem_key)
        with _rentals_lock:
            if rid in _rentals:
                if res.get('ends_at'):
                    _rentals[rid]['ends_at'] = str(res['ends_at'])
                if res.get('status'):
                    _rentals[rid]['status'] = str(res['status'])
                _rentals[rid]['hours'] = int(_rentals[rid].get('hours') or 0) + hours
                _save_rentals()
        cost = _fmt_rub(res.get('amount', res.get('cost', res.get('total_cost'))))
        _menu_rental_detail(chat_id, message_id, rid, f'✅ Продлено на <b>{hours} ч.</b> (списано {cost})')
    except Exception as e:
        _menu_rental_detail(chat_id, message_id, rid, f'❌ Ошибка продления: {_esc(_error_human(e))}')


def _cb_router(call) -> None:
    global admin_chat_id
    data = str(getattr(call, 'data', '') or '')
    user_id = getattr(getattr(call, 'from_user', None), 'id', None)
    chat_id = getattr(getattr(getattr(call, 'message', None), 'chat', None), 'id', None)
    mid = getattr(getattr(call, 'message', None), 'message_id', None)
    if not chat_id or not _is_authorized(user_id):
        try:
            bot.answer_callback_query(call.id, 'Нет доступа', show_alert=True)
        except Exception:
            pass
        return
    if admin_chat_id is None:
        admin_chat_id = chat_id

    try:
        bot.answer_callback_query(call.id)
    except Exception:
        pass

    if data == 'smm_noop':
        return
    if data == 'smm_cancel_wait':
        st = _waiting.pop(int(chat_id), None) or {}
        back = str(st.get('back_cb') or 'smm_main')
        call_fake = SimpleNamespace(id=call.id, data=back, from_user=call.from_user, message=call.message)
        _cb_router(call_fake)
        return

    if data == 'smm_home':
        _plugin_home(chat_id, mid)
        return
    if data == 'smm_info':
        _plugin_info(chat_id, mid)
        return
    if data == 'smm_update':
        _plugin_update_menu(chat_id, mid)
        return
    if data == 'smm_update_local':
        _set_wait(chat_id, 'update_local', '📥 Отправьте файл обновления плагина <code>Auto-SteamSMM.py</code> документом (.py):', 'smm_update', mid)
        return
    if data == 'smm_update_online':
        threading.Thread(target=_online_update_worker, args=(chat_id, mid), daemon=True).start()
        return
    if data == 'smm_delete_ask':
        _plugin_delete_confirm(chat_id, mid)
        return
    if data == 'smm_delete_yes':
        _delete_plugin_from_disk(chat_id, mid)
        return

    if data == 'smm_main':
        _menu_main(chat_id, mid, live_balance=False)
        return
    if data == 'smm_main_ref':
        _menu_main(chat_id, mid, live_balance=True)
        return

    if data == 'smm_acc':
        _menu_account(chat_id, mid, refresh=False)
        return
    if data == 'smm_acc_ref':
        _menu_account(chat_id, mid, refresh=True)
        return
    if data == 'smm_tok_set':
        _menu_token_confirm(chat_id, mid)
        return
    if data == 'smm_tok_input':
        _set_wait(
            chat_id,
            'set_token',
            f'🔑 Отправьте ваш <b>API-ключ</b> из личного кабинета <a href="{STEAMSMM_SITE_URL}">SteamSMM</a>:',
            'smm_acc',
            mid,
        )
        return
    if data == 'smm_tok_del_ask':
        kb = _make_kb([[('✅ Да, удалить токен', 'smm_tok_del'), ('❌ Отмена', 'smm_acc')]])
        _tg_edit(chat_id, mid, '⚠️ Удалить сохранённый API-токен из настроек плагина?', kb)
        return
    if data == 'smm_tok_del':
        cfg_set('api_token', '')
        _reset_api_runtime()
        _menu_account(chat_id, mid)
        return
    if data == 'smm_tok_list':
        _menu_token_list(chat_id, mid)
        return
    if data == 'smm_tok_refresh_ask':
        kb = _make_kb([
            [('♻️ Заменить токен без пароля', 'smm_tok_refresh')],
            [('🔐 Заменить с паролем аккаунта', 'smm_tok_refresh_pw')],
            [('🔙 Назад', 'smm_acc')],
        ])
        _tg_edit(
            chat_id,
            mid,
            '♻️ <b>Обновление токена SteamSMM (POST /api/token/refresh)</b>\n\n'
            'Текущий API-ключ будет заменён новым, а новый токен автоматически сохранится в плагине.',
            kb,
        )
        return
    if data == 'smm_tok_refresh':
        client = _get_client()
        if not client:
            _menu_account(chat_id, mid)
            return
        try:
            res = client.refresh_token()
            new_tok = str(res.get('token') or res.get('api_token') or res.get('key') or '').strip()
            if new_tok:
                cfg_set('api_token', new_tok)
                _reset_api_runtime()
                _tg_send(chat_id, f'✅ Токен успешно перевыпущен и сохранён ({_mask_key(new_tok)}).')
            else:
                _tg_send(chat_id, '⚠️ API не вернул новый токен в ответе.')
        except Exception as e:
            _tg_send(chat_id, f'❌ Ошибка обновления токена: {_esc(_error_human(e))}')
        _menu_account(chat_id, None, refresh=True)
        return
    if data == 'smm_tok_refresh_pw':
        _set_wait(chat_id, 'refresh_token_pw', '🔐 Введите пароль от аккаунта SteamSMM (сообщение будет удалено):', 'smm_acc', mid)
        return
    if data == 'smm_proxy_set':
        _set_wait(
            chat_id,
            'set_proxy',
            '🛡 Отправьте прокси в формате:\n<code>http://user:pass@ip:port</code>, <code>socks5://user:pass@ip:port</code> или <code>ip:port:user:pass</code>:',
            'smm_acc',
            mid,
        )
        return
    if data == 'smm_proxy_del':
        cfg_set('proxy', '')
        _reset_api_runtime()
        _menu_account(chat_id, mid)
        return
    if data == 'smm_url_set':
        _set_wait(chat_id, 'set_base_url', f'🌐 Введите базовый URL SteamSMM API (по умолчанию <code>{STEAMSMM_DEFAULT_BASE_URL}</code>):', 'smm_acc', mid)
        return
    if data == 'smm_health':
        _tg_edit(chat_id, mid, '🩺 Проверяю эндпоинты SteamSMM API…')
        threading.Thread(target=_menu_health, args=(chat_id, mid), daemon=True).start()
        return
    if data == 'smm_api_stats':
        _menu_api_stats(chat_id, mid)
        return
    if data.startswith('smm_api_orders:'):
        page = int(data.split(':', 1)[1] or 1)
        _menu_api_orders(chat_id, mid, page)
        return

    if data == 'smm_pset':
        _menu_plugin_settings(chat_id, mid)
        return
    if data.startswith('smm_ptgl:'):
        key = data.split(':', 1)[1]
        cfg_set(key, not bool(cfg_get(key)))
        _menu_plugin_settings(chat_id, mid)
        return
    if data == 'smm_oset':
        _menu_order_settings(chat_id, mid)
        return
    if data.startswith('smm_otgl:'):
        key = data.split(':', 1)[1]
        cfg_set(key, not bool(cfg_get(key)))
        _menu_order_settings(chat_id, mid)
        return
    if data == 'smm_otgl_autodeact':
        new_val = not _autodeact_enabled()
        cfg_set('auto_lots_by_stock', new_val)
        cfg_set('auto_lots_by_balance', new_val)
        _menu_order_settings(chat_id, mid)
        return
    if data == 'smm_set_maxqty':
        _set_wait(chat_id, 'set_maxqty', '🔢 Введите максимальное количество единиц в одном заказе (1-10000):', 'smm_oset', mid)
        return
    if data == 'smm_set_syncsec':
        _set_wait(chat_id, 'set_syncsec', '⏱ Введите интервал синхронизации остатков и баланса в секундах (минимум 20):', 'smm_oset', mid)
        return
    if data == 'smm_msgs':
        _menu_buyer_messages(chat_id, mid)
        return
    if data.startswith('smm_msg_edit:'):
        key = data.split(':', 1)[1]
        cur = _buyer_messages().get(key, '')
        label = BUYER_MESSAGE_LABELS.get(key, key)
        _set_wait(
            chat_id,
            'edit_msg',
            f'✏️ <b>Редактирование шаблона: {_esc(label)}</b>\n\nТекущий текст:\n<code>{_esc(cur)}</code>\n\nОтправьте новый текст (или <code>-</code> для сброса к стандартному):',
            'smm_msgs',
            mid,
            msg_key=key,
        )
        return
    if data == 'smm_msgs_reset':
        cfg_set('buyer_messages', dict(DEFAULT_BUYER_MESSAGES))
        _menu_buyer_messages(chat_id, mid)
        return
    if data == 'smm_notif':
        _menu_notifications(chat_id, mid)
        return
    if data.startswith('smm_ntgl:'):
        key = data.split(':', 1)[1]
        cfg_set(key, not bool(cfg_get(key)))
        _menu_notifications(chat_id, mid)
        return
    if data == 'smm_set_lowbal':
        _set_wait(chat_id, 'set_lowbal', '💰 Введите порог уведомления о низком обычном балансе (в RUB, 0 - отключить):', 'smm_notif', mid)
        return
    if data == 'smm_set_balint':
        _set_wait(chat_id, 'set_balint', '⏱ Введите интервал проверки баланса в минутах (1-1440):', 'smm_notif', mid)
        return
    if data == 'smm_safety':
        _menu_safety(chat_id, mid)
        return
    if data.startswith('smm_stgl:'):
        key = data.split(':', 1)[1]
        cfg_set(key, not bool(cfg_get(key)))
        _menu_safety(chat_id, mid)
        return
    if data == 'smm_set_margin':
        _set_wait(chat_id, 'set_margin', '📉 Введите минимальную маржу в процентах (например, <code>10</code> для +10% к закупке, <code>0</code> - без убытка):', 'smm_safety', mid)
        return

    if data == 'smm_maint':
        _menu_maintenance(chat_id, mid)
        return
    if data == 'smm_logs':
        _menu_logs(chat_id, mid)
        return
    if data == 'smm_logs_dl':
        if Path(LOG_FILE).exists():
            _send_document(chat_id, LOG_FILE, '📄 Лог плагина Auto SteamSMM')
        else:
            _tg_send(chat_id, 'ℹ️ Файл лога пока не создан.')
        return
    if data == 'smm_logs_clr_ask':
        _tg_edit(chat_id, mid, '🗑 Очистить файл лога плагина?', _make_kb([[('✅ Да', 'smm_logs_clr'), ('❌ Нет', 'smm_logs')]]))
        return
    if data == 'smm_logs_clr':
        try:
            _close_file_logging(LOG_FILE)
            Path(LOG_FILE).write_text('', encoding='utf-8')
            _configure_file_logging()
        except Exception as e:
            _tg_send(chat_id, f'❌ Не удалось очистить лог: {_esc(e)}')
        _menu_logs(chat_id, mid)
        return
    if data == 'smm_cfg':
        _menu_config(chat_id, mid)
        return
    if data == 'smm_bak_create':
        try:
            p = _create_config_backup('manual')
            _tg_send(chat_id, f'✅ Резервная копия создана: <code>{_esc(p.name)}</code>')
        except Exception as e:
            _tg_send(chat_id, f'❌ Ошибка создания копии: {_esc(e)}')
        _menu_config(chat_id, mid)
        return
    if data == 'smm_bak_exp':
        try:
            p = _create_config_backup('export')
            _send_document(chat_id, str(p), '📤 Экспорт конфига Auto SteamSMM')
        except Exception as e:
            _tg_send(chat_id, f'❌ Ошибка экспорта: {_esc(e)}')
        return
    if data == 'smm_bak_imp':
        _set_wait(chat_id, 'import_backup', '📥 Отправьте ZIP-архив резервной копии Auto SteamSMM документом:', 'smm_cfg', mid)
        return
    if data == 'smm_stor_chk':
        rep = _check_restore_storage()
        _tg_edit(chat_id, mid, '🩺 <b>Проверка хранилища</b>\n\n' + '\n'.join(rep), _make_kb([[('◀️ Назад', 'smm_cfg')]]))
        return

    if data == 'smm_dbs':
        _menu_databases(chat_id, mid)
        return
    if data == 'smm_db_create':
        _menu_database_create_source(chat_id, mid)
        return
    if data == 'smm_db_new_manual':
        _set_wait(chat_id, 'db_create_name', '📝 Введите название новой базы аккаунтов (от 2 до 80 символов):', 'smm_dbs', mid, category_id=0, product_title='Ручная база')
        return
    if data.startswith('smm_db_new_ar:'):
        _menu_database_create_autoreg(chat_id, mid, int(data.split(':', 1)[1] or 0))
        return
    if data.startswith('smm_db_new_arp:'):
        cid = int(data.split(':', 1)[1] or 0)
        it = _autoreg_by_id(cid, max_age=120.0)
        ptitle = it['title'] if it else f'Авторег #{cid}'
        _set_wait(chat_id, 'db_create_name', f'📝 Введите название для базы «{_esc(ptitle)}» (от 2 до 80 символов):', 'smm_dbs', mid, category_id=cid, product_title=ptitle)
        return
    if data.startswith('smm_db:'):
        _menu_database_detail(chat_id, mid, data.split(':', 1)[1])
        return
    if data.startswith('smm_db_view:'):
        _, db_id, sec, pg = data.split(':', 3)
        _menu_database_items(chat_id, mid, db_id, sec, int(pg or 0))
        return
    if data.startswith('smm_db_exp:'):
        db_id = data.split(':', 1)[1]
        if not _send_database_export(chat_id, db_id):
            _tg_send(chat_id, 'ℹ️ В базе нет доступных аккаунтов для экспорта.')
        return
    if data.startswith('smm_db_buy:'):
        db_id = data.split(':', 1)[1]
        db = _database_by_id(db_id)
        if not db:
            _menu_databases(chat_id, mid)
            return
        _set_wait(
            chat_id,
            'db_buy_qty',
            f"🛒 <b>Пополнение базы «{_esc(db['name'])}» через SteamSMM</b>\n\n"
            f"Категория: <b>{_esc(db['product_title'])}</b> (ID <code>{db['category_id']}</code>)\n"
            'Введите количество аккаунтов для покупки:',
            f'smm_db:{db_id}',
            mid,
            database_id=db_id,
        )
        return
    if data.startswith('smm_db_imp_txt:'):
        db_id = data.split(':', 1)[1]
        _set_wait(
            chat_id,
            'db_import_text',
            '📝 Отправьте аккаунты текстом - <b>каждая строка</b> будет добавлена как отдельная позиция (дубли пропускаются):',
            f'smm_db:{db_id}',
            mid,
            database_id=db_id,
        )
        return
    if data.startswith('smm_db_imp_file:'):
        db_id = data.split(':', 1)[1]
        _set_wait(
            chat_id,
            'db_import_file',
            '📎 Отправьте файл <code>.txt</code> документом - каждая строка будет добавлена как отдельная позиция:',
            f'smm_db:{db_id}',
            mid,
            database_id=db_id,
        )
        return
    if data.startswith('smm_db_ren:'):
        db_id = data.split(':', 1)[1]
        _set_wait(chat_id, 'db_rename', '✏️ Введите новое название базы (от 2 до 80 символов):', f'smm_db:{db_id}', mid, database_id=db_id)
        return
    if data.startswith('smm_db_clr_ask:'):
        db_id = data.split(':', 1)[1]
        kb = _make_kb([[('✅ Да, очистить', f'smm_db_clr:{db_id}'), ('❌ Отмена', f'smm_db:{db_id}')]])
        _tg_edit(chat_id, mid, f'🧹 Удалить все доступные аккаунты ({_database_stock(db_id)} шт.) из этой базы?', kb)
        return
    if data.startswith('smm_db_clr:'):
        db_id = data.split(':', 1)[1]
        removed = _clear_database_accounts(db_id)
        _request_stock_check()
        _tg_send(chat_id, f'🧹 Очищено аккаунтов: <b>{removed}</b>.')
        _menu_database_detail(chat_id, None, db_id)
        return
    if data.startswith('smm_db_hcl_ask:'):
        db_id = data.split(':', 1)[1]
        kb = _make_kb([[('✅ Да, очистить', f'smm_db_hcl:{db_id}'), ('❌ Отмена', f'smm_db:{db_id}')]])
        _tg_edit(chat_id, mid, '🧾 Очистить журнал событий этой базы? (Доступные аккаунты не удаляются.)', kb)
        return
    if data.startswith('smm_db_hcl:'):
        db_id = data.split(':', 1)[1]
        _clear_database_history(db_id)
        _menu_database_detail(chat_id, mid, db_id)
        return
    if data.startswith('smm_db_del_ask:'):
        _menu_database_delete_confirm(chat_id, mid, data.split(':', 1)[1])
        return
    if data.startswith('smm_db_del:'):
        db_id = data.split(':', 1)[1]
        try:
            _delete_database(db_id)
            _tg_send(chat_id, '🗑 База аккаунтов удалена.')
        except Exception as e:
            _tg_send(chat_id, f'❌ {_esc(e)}')
        _menu_databases(chat_id, None)
        return

    if data == 'smm_lots':
        _menu_lot_settings(chat_id, mid, 0, 'all')
        return
    if data.startswith('smm_lot_sec:'):
        _, sec, pg = data.split(':', 2)
        _menu_lot_settings(chat_id, mid, int(pg or 0), sec)
        return
    if data == 'smm_lot_disc':
        _set_wait(
            chat_id,
            'discover_lots_cats',
            '🔍 <b>Поиск лотов по категориям FunPay</b>\n\n'
            'Отправьте ID всех нужных категорий/подкатегорий FunPay (или ссылки вида <code>funpay.com/lots/1234/</code>) через пробел, запятую или с новой строки.\n\n'
            'Пример: <code>1234 5678</code>',
            'smm_lots',
            mid,
        )
        return
    if data == 'smm_lot_add':
        _set_wait(chat_id, 'add_lot', '➕ Отправьте один или несколько LOT ID или ссылок на лоты FunPay (через пробел или с новой строки):', 'smm_lots', mid)
        return
    if data == 'smm_lot_gen':
        _menu_lot_general(chat_id, mid)
        return
    if data == 'smm_bulk_on':
        _tg_edit(chat_id, mid, '🟢 Включаю все лоты на FunPay…')
        threading.Thread(target=_bulk_toggle_lots_worker, args=(chat_id, True), daemon=True).start()
        return
    if data == 'smm_bulk_off':
        _tg_edit(chat_id, mid, '🔴 Выключаю все лоты на FunPay…')
        threading.Thread(target=_bulk_toggle_lots_worker, args=(chat_id, False), daemon=True).start()
        return
    if data == 'smm_bulk_forget_ask':
        _tg_edit(chat_id, mid, '⚠️ Убрать все лоты и привязки из списка плагина? (На FunPay они НЕ удаляются.)', _make_kb([[('✅ Да', 'smm_bulk_forget'), ('❌ Нет', 'smm_lot_gen')]]))
        return
    if data == 'smm_bulk_forget':
        cnt = _bulk_forget_lots(_bulk_lot_ids())
        _tg_send(chat_id, f'🧹 Убрано лотов из плагина: <b>{cnt}</b>.')
        _menu_lot_settings(chat_id, None)
        return

    if data.startswith('smm_lot:'):
        _menu_lot_detail(chat_id, mid, data.split(':', 1)[1])
        return
    if data.startswith('smm_ltype:'):
        _menu_lot_type_pick(chat_id, mid, data.split(':', 1)[1])
        return
    if data.startswith('smm_lset:'):
        _, lot_id, stype = data.split(':', 2)
        if stype == 'boost':
            _menu_lot_boost_pick(chat_id, mid, lot_id)
        elif stype == 'reward_pack':
            _set_wait(chat_id, 'set_reward_qty', f'🏆 <b>Награды Steam</b> (лот #{_esc(lot_id)})\n\nСколько наград выдавать за 1 ед. лота? (1-2000):', f'smm_lot:{lot_id}', mid, lot_id=lot_id)
        elif stype == 'commend_cs2':
            _set_wait(
                chat_id,
                'set_cs2_counts',
                f'🎯 <b>Похвала CS2</b> (лот #{_esc(lot_id)})\n\n'
                'Введите три числа через пробел или слэш: <code>Дружелюбный Учитель Лидер</code>\n'
                'Например: <code>15 15 15</code> или <code>50/50/50</code>\n'
                '<i>Максимум из трёх значений должен быть от 15 до 7500.</i>',
                f'smm_lot:{lot_id}',
                mid,
                lot_id=lot_id,
            )
        elif stype == 'autoreg':
            _menu_lot_autoreg_pick(chat_id, mid, lot_id, 0)
        elif stype == 'rental':
            _menu_lot_rental_pick(chat_id, mid, lot_id, 0)
        elif stype == 'minecraft_cape':
            _menu_lot_cape_pick(chat_id, mid, lot_id)
        elif stype == 'steam_gift':
            _set_wait(
                chat_id,
                'lot_gift_search',
                f'🎁 <b>Steam Подарки V2</b> (лот #{_esc(lot_id)})\n\n'
                'Введите название игры (например, <code>Cyberpunk</code>, <code>Rust</code>) или точный <code>sub_id</code>:',
                f'smm_lot:{lot_id}',
                mid,
                lot_id=lot_id,
            )
        elif stype == 'database':
            _menu_lot_database_pick(chat_id, mid, lot_id)
        return

    if data.startswith('smm_ldb_pick:'):
        _, lot_id, db_id = data.split(':', 2)
        db = _database_by_id(db_id)
        if not db:
            _menu_lot_database_pick(chat_id, mid, lot_id)
            return
        _, rep = _configure_lot_binding(lot_id, {
            'service_type': 'database',
            'database_id': db_id,
            'product_title': db['name'],
            'qty_per_unit': 1,
        })
        _tg_send(chat_id, f"✅ Лот #{lot_id} привязан к базе «{_esc(db['name'])}»!\n\n{rep}")
        _menu_lot_detail(chat_id, None, lot_id)
        return

    if data.startswith('smm_lboost:'):
        _, lot_id, act = data.split(':', 2)
        title = BOOST_ACTIONS.get(act, {}).get('title', act)
        _set_wait(
            chat_id,
            'set_boost_qty',
            f'📈 <b>{_esc(title)}</b> (<code>{act}</code>)\n\nВведите количество действий за 1 ед. лота (от 10 до 2000):',
            f'smm_lot:{lot_id}',
            mid,
            lot_id=lot_id,
            action_type=act,
        )
        return
    if data.startswith('smm_lprem_v:'):
        _, lot_id, var = data.split(':', 2)
        if var in COMMENT_VARIANTS:
            with _bindings_lock:
                if lot_id in _bindings:
                    _bindings[lot_id]['comment_variant'] = var
                    _save_bindings()
        _menu_lot_detail(chat_id, mid, lot_id)
        return
    if data.startswith('smm_lprem_d:'):
        lot_id = data.split(':', 1)[1]
        _set_wait(
            chat_id,
            'set_prem_delay',
            '⏱ Введите диапазон задержки Premium-комментариев в минутах (мин и макс от 5 до 720 через пробел или дефис, например <code>10 30</code>):',
            f'smm_lot:{lot_id}',
            mid,
            lot_id=lot_id,
        )
        return
    if data.startswith('smm_lqty:'):
        lot_id = data.split(':', 1)[1]
        _set_wait(chat_id, 'set_lot_qty', f'🔢 Введите новое количество за 1 ед. лота #{_esc(lot_id)}:', f'smm_lot:{lot_id}', mid, lot_id=lot_id)
        return
    if data.startswith('smm_lcs2:'):
        lot_id = data.split(':', 1)[1]
        _set_wait(
            chat_id,
            'set_cs2_counts',
            '🎯 Введите три числа (Дружелюбный Учитель Лидер), например <code>15 15 15</code>:',
            f'smm_lot:{lot_id}',
            mid,
            lot_id=lot_id,
        )
        return
    if data.startswith('smm_lrent_h:'):
        lot_id = data.split(':', 1)[1]
        _set_wait(chat_id, 'set_rent_hours', '⏱ Введите срок аренды в часах за 1 ед. лота (например, <code>24</code>):', f'smm_lot:{lot_id}', mid, lot_id=lot_id)
        return
    if data.startswith('smm_lgift_meta:'):
        lot_id = data.split(':', 1)[1]
        _set_wait(
            chat_id,
            'set_gift_meta',
            '🎁 Введите подпись подарка в формате:\n<code>Имя подарка | Описание подарка</code>\n(или просто название подарка без описания):',
            f'smm_lot:{lot_id}',
            mid,
            lot_id=lot_id,
        )
        return

    if data.startswith('smm_lautoreg:'):
        _, lot_id, pg = data.split(':', 2)
        _menu_lot_autoreg_pick(chat_id, mid, lot_id, int(pg or 0))
        return
    if data.startswith('smm_lautoreg_pick:'):
        _, lot_id, cid_s = data.split(':', 2)
        cid = int(cid_s)
        item = _autoreg_by_id(cid, max_age=120.0)
        title = item['title'] if item else f'Авторег #{cid}'
        reg = item.get('region', '') if item else ''
        _, rep = _configure_lot_binding(lot_id, {
            'service_type': 'autoreg',
            'category_id': cid,
            'region': reg,
            'product_title': title,
            'qty_per_unit': 1,
        })
        _tg_send(chat_id, f'✅ Лот #{lot_id} привязан к авторегам «{_esc(title)}»!\n\n{rep}')
        _menu_lot_detail(chat_id, None, lot_id)
        return

    if data.startswith('smm_lrental:'):
        _, lot_id, pg = data.split(':', 2)
        _menu_lot_rental_pick(chat_id, mid, lot_id, int(pg or 0))
        return
    if data.startswith('smm_lrental_search:'):
        lot_id = data.split(':', 1)[1]
        _set_wait(chat_id, 'lot_rental_search', '🔍 Введите название игры или ID для поиска в каталоге аренды:', f'smm_lrental:{lot_id}:0', mid, lot_id=lot_id)
        return
    if data.startswith('smm_lrental_pick:'):
        _, lot_id, pid_s = data.split(':', 2)
        pid = int(pid_s)
        item = _rental_by_id(pid, max_age=120.0)
        title = item['title'] if item else f'Аренда #{pid}'
        _set_wait(
            chat_id,
            'set_new_rent_hours',
            f'🔑 Выбрана игра: <b>{_esc(title)}</b> (ID <code>{pid}</code>)\n\nВведите срок аренды в часах за 1 ед. лота (например, <code>24</code>):',
            f'smm_lot:{lot_id}',
            mid,
            lot_id=lot_id,
            product_id=pid,
            product_title=title,
        )
        return

    if data.startswith('smm_lcape:'):
        _menu_lot_cape_pick(chat_id, mid, data.split(':', 1)[1])
        return
    if data.startswith('smm_lcape_pick:'):
        _, lot_id, idx_s = data.split(':', 2)
        idx = int(idx_s)
        items = list(_cape_cache.get('items') or [])
        if not items:
            items = [
                {'category_id': 0, 'cape_type': 'home', 'title': 'Minecraft Cape: Home'},
                {'category_id': 0, 'cape_type': 'builder', 'title': 'Minecraft Cape: Builder'},
            ]
        item = items[idx] if 0 <= idx < len(items) else items[0]
        _, rep = _configure_lot_binding(lot_id, {
            'service_type': 'minecraft_cape',
            'cape_type': str(item.get('cape_type') or ''),
            'category_id': int(item.get('category_id') or 0),
            'product_title': str(item.get('title') or 'Плащ Minecraft'),
            'qty_per_unit': 1,
        })
        _tg_send(chat_id, f"✅ Лот #{lot_id} привязан к плащу «{_esc(item.get('title'))}»!\n\n{rep}")
        _menu_lot_detail(chat_id, None, lot_id)
        return

    if data.startswith('smm_lgift_search:'):
        lot_id = data.split(':', 1)[1]
        _set_wait(chat_id, 'lot_gift_search', f'🎁 Введите название игры или <code>sub_id</code> для лота #{_esc(lot_id)}:', f'smm_lot:{lot_id}', mid, lot_id=lot_id)
        return
    if data.startswith('smm_lgift_pick:'):
        _, lot_id, idx_s = data.split(':', 2)
        idx = int(idx_s)
        results = _gift_search_results.get(int(chat_id)) or []
        if 0 <= idx < len(results):
            _menu_lot_gift_regions(chat_id, mid, lot_id, results[idx])
        else:
            _tg_edit(chat_id, mid, '⚠️ Результаты поиска устарели. Выполните поиск снова.', _make_kb([[('🔍 Поиск', f'smm_lgift_search:{lot_id}')]]))
        return
    if data.startswith('smm_lgift_reg:'):
        _, lot_id, sub_s, reg = data.split(':', 3)
        sub_id = int(sub_s)
        app = _gift_app_by_sub_id(sub_id)
        title = (app['title'] if app else f'Steam Gift sub:{sub_id}') + f' [{reg.upper()}]'
        sid = int(_gift_stock_cache.get('service_id') or STEAM_GIFT_DEFAULT_SERVICE_ID)
        _, rep = _configure_lot_binding(lot_id, {
            'service_type': 'steam_gift',
            'sub_id': sub_id,
            'region': reg.lower(),
            'service_id': sid,
            'product_title': title,
            'gift_name': 'Подарок',
            'gift_description': '',
        })
        _tg_send(chat_id, f'✅ Лот #{lot_id} привязан к Steam Подарку «{_esc(title)}»!\n\n{rep}')
        _menu_lot_detail(chat_id, None, lot_id)
        return

    if data.startswith('smm_lchk:'):
        lot_id = data.split(':', 1)[1]
        _tg_edit(chat_id, mid, f'🩺 Проверяю готовность лота #{_esc(lot_id)}…')
        threading.Thread(target=_run_lot_readiness_check, args=(chat_id, mid, lot_id), daemon=True).start()
        return
    if data.startswith('smm_lsync:'):
        lot_id = data.split(':', 1)[1]
        with _bindings_lock:
            b = _bindings.get(str(lot_id))
        if b:
            rep = _apply_lot_sync(lot_id, _normalize_binding(b))
            _tg_send(chat_id, rep)
        _menu_lot_detail(chat_id, mid, lot_id)
        return
    if data.startswith('smm_ltgl:'):
        lot_id = data.split(':', 1)[1]
        with _bindings_lock:
            if lot_id in _bindings:
                _bindings[lot_id]['enabled'] = not bool(_bindings[lot_id].get('enabled', True))
                _save_bindings()
        _menu_lot_detail(chat_id, mid, lot_id)
        return
    if data.startswith('smm_lfp:'):
        _, lot_id, act_s = data.split(':', 2)
        ok = _set_lot_active(lot_id, act_s == '1')
        if not ok:
            _tg_send(chat_id, f'⚠️ Не удалось изменить статус лота #{lot_id} на FunPay.')
        _menu_lot_detail(chat_id, mid, lot_id)
        return
    if data.startswith('smm_lmsgs:'):
        _menu_lot_buyer_messages(chat_id, mid, data.split(':', 1)[1])
        return
    if data.startswith('smm_lmsg_edit:'):
        _, lot_id, mkey = data.split(':', 2)
        overrides = _lot_buyer_messages(lot_id)
        is_custom = mkey in overrides
        cur = overrides.get(mkey) or _buyer_messages().get(mkey, '')
        label = BUYER_MESSAGE_LABELS.get(mkey, mkey)
        src_lbl = 'свой для этого лота' if is_custom else 'общий шаблон'
        _set_wait(
            chat_id,
            'edit_lot_msg',
            f'✏️ <b>Лот #{_esc(lot_id)} - {_esc(label)}</b> ({src_lbl})\n\n'
            f'Текущий текст:\n<code>{_esc(cur)}</code>\n\n'
            'Отправьте новый текст только для этого лота (или <code>-</code>, чтобы вернуть общий шаблон):',
            f'smm_lmsgs:{lot_id}',
            mid,
            lot_id=lot_id,
            msg_key=mkey,
        )
        return
    if data.startswith('smm_lmsgs_reset:'):
        lot_id = data.split(':', 1)[1]
        _reset_lot_buyer_messages(lot_id)
        _menu_lot_buyer_messages(chat_id, mid, lot_id)
        return
    if data.startswith('smm_ldel_menu:'):
        _menu_lot_delete_menu(chat_id, mid, data.split(':', 1)[1])
        return
    if data.startswith('smm_ldel_fp_ask:'):
        lot_id = data.split(':', 1)[1]
        text = (
            f'⚠️ <b>Подтверждение удаления лота #{_esc(lot_id)}</b>\n\n'
            'Лот будет удалён <b>и из плагина, и с площадки FunPay</b>.\n'
            'Восстановить его на FunPay будет невозможно. Продолжить?'
        )
        kb = _make_kb([
            [('💥 Да, удалить отовсюду', f'smm_ldel_fp_yes:{lot_id}')],
            [('❌ Отмена', f'smm_lot:{lot_id}')],
        ])
        _tg_edit(chat_id, mid, text, kb)
        return
    if data.startswith('smm_ldel_fp_yes:'):
        lot_id = data.split(':', 1)[1]
        fp_ok = _delete_lot_fp(lot_id)
        _remove_lot_from_plugin(lot_id)
        res_note = (
            f'✅ Лот <code>#{_esc(lot_id)}</code> удалён из плагина и с FunPay.'
            if fp_ok
            else f'⚠️ Лот <code>#{_esc(lot_id)}</code> удалён из плагина, но удалить его на FunPay не удалось (проверьте логи).'
        )
        _tg_send(chat_id, res_note)
        _menu_lot_settings(chat_id, None, 0, 'all')
        return
    if data.startswith('smm_lunbind:'):
        lot_id = data.split(':', 1)[1]
        with _bindings_lock:
            _bindings.pop(str(lot_id), None)
            _save_bindings()
        _auto_disabled.pop(str(lot_id), None)
        _save_auto_disabled()
        _menu_lot_detail(chat_id, mid, lot_id)
        return
    if data.startswith('smm_lrem:'):
        lot_id = data.split(':', 1)[1]
        _remove_lot_from_plugin(lot_id)
        _menu_lot_settings(chat_id, mid, 0, 'all')
        return

    if data == 'smm_cats':
        _menu_catalogs(chat_id, mid)
        return
    if data == 'smm_cat_boost':
        _tg_edit(chat_id, mid, '📈 Загружаю актуальные цены накрутки и наград…')
        threading.Thread(target=_menu_cat_boost, args=(chat_id, mid), daemon=True).start()
        return
    if data == 'smm_cat_cs2':
        _set_wait(
            chat_id,
            'calc_cs2',
            '🎯 <b>Калькулятор похвалы CS2</b>\n\nВведите три числа (Дружелюбный Учитель Лидер), например: <code>15 15 15</code> или <code>100 50 20</code>:',
            'smm_cats',
            mid,
        )
        return
    if data.startswith('smm_cat_ar:'):
        _menu_cat_autoreg(chat_id, mid, int(data.split(':', 1)[1] or 0))
        return
    if data.startswith('smm_cat_rent:'):
        _menu_cat_rental(chat_id, mid, int(data.split(':', 1)[1] or 0))
        return
    if data == 'smm_cat_cape':
        _menu_cat_cape(chat_id, mid)
        return
    if data == 'smm_cat_gift':
        _menu_cat_gift(chat_id, mid)
        return
    if data == 'smm_cat_gift_sync':
        _tg_edit(chat_id, mid, '🔄 Скачиваю потоковый каталог Steam Подарков (/api/v2/steam_gift/get_apps)…\n<i>Это может занять 5-20 секунд.</i>')
        def _sync_gifts():
            try:
                items = _get_gift_apps(force=True)
                _tg_send(chat_id, f'✅ Каталог Steam Подарков обновлён: загружено <b>{len(items)}</b> пакетов.')
            except Exception as e:
                _tg_send(chat_id, f'❌ Ошибка загрузки каталога подарков: {_esc(_error_human(e))}')
            _menu_cat_gift(chat_id, None)
        threading.Thread(target=_sync_gifts, daemon=True).start()
        return
    if data == 'smm_cat_gift_q':
        _set_wait(chat_id, 'cat_gift_search', '🔍 Введите название игры или <code>sub_id</code> для поиска в каталоге Steam Подарков:', 'smm_cat_gift', mid)
        return

    if data.startswith('smm_rents:'):
        _menu_rentals(chat_id, mid, int(data.split(':', 1)[1] or 0))
        return
    if data.startswith('smm_rent:'):
        _menu_rental_detail(chat_id, mid, data.split(':', 1)[1])
        return
    if data.startswith('smm_rent_st:'):
        rid = data.split(':', 1)[1]
        client = _get_client()
        if not client:
            _menu_rental_detail(chat_id, mid, rid, '❌ API-токен не задан.')
            return
        try:
            st = client.rental_status(rid)
            with _rentals_lock:
                if rid in _rentals:
                    _rentals[rid]['status'] = str(st.get('status') or _rentals[rid].get('status'))
                    if st.get('starts_at'):
                        _rentals[rid]['starts_at'] = str(st['starts_at'])
                    if st.get('ends_at'):
                        _rentals[rid]['ends_at'] = str(st['ends_at'])
                    _save_rentals()
            _menu_rental_detail(chat_id, mid, rid, f"✅ Статус обновлён: <code>{_esc(st.get('status'))}</code>")
        except Exception as e:
            _menu_rental_detail(chat_id, mid, rid, f'❌ Ошибка: {_esc(_error_human(e))}')
        return
    if data.startswith('smm_rent_code:'):
        rid = data.split(':', 1)[1]
        client = _get_client()
        if not client:
            _menu_rental_detail(chat_id, mid, rid, '❌ API-токен не задан.')
            return
        try:
            res = client.rental_guard_code(rid)
            code = str(res.get('code') or res.get('guard_code') or '-')
            _menu_rental_detail(chat_id, mid, rid, f'🔐 Код Steam Guard: <code>{_esc(code)}</code>')
        except Exception as e:
            _menu_rental_detail(chat_id, mid, rid, f'❌ {_esc(_error_human(e))}')
        return
    if data.startswith('smm_rent_ext:'):
        _, rid, hrs_s = data.split(':', 2)
        _extend_rental_action(chat_id, mid, rid, int(hrs_s))
        return
    if data.startswith('smm_rent_ext_c:'):
        rid = data.split(':', 1)[1]
        _set_wait(chat_id, 'rent_extend_custom', f'⏱ Введите количество часов для продления аренды #{_esc(rid)}:', f'smm_rent:{rid}', mid, rental_id=rid)
        return

    if data == 'smm_orders':
        _menu_orders(chat_id, mid)
        return
    if data.startswith('smm_ord:'):
        _menu_order_detail(chat_id, mid, data.split(':', 1)[1])
        return
    if data.startswith('smm_ord_chk:'):
        oid = data.split(':', 1)[1]
        with _orders_lock:
            od = dict(_pending.get(oid) or {})
        client = _get_client()
        if not od or not client:
            _menu_order_detail(chat_id, mid, oid, '❌ Нет клиента API или заказа.')
            return
        try:
            st_type = od.get('service_type')
            if st_type == 'commend_cs2' and od.get('smm_order_id'):
                d = client.commend_status(od['smm_order_id'], logs_limit=10)
                info = f"Статус: <b>{_esc(d.get('status'))}</b> · Прогресс: <code>{_esc(d.get('progress'))}</code>"
            elif st_type == 'steam_gift' and od.get('gift_custom_id'):
                d = client.gift_order_info(od['gift_custom_id'])
                code = d.get('status')
                lbl = GIFT_STATUS_LABELS.get(int(code), str(code)) if str(code).isdigit() else str(code)
                info = f'Статус подарка: <b>{_esc(lbl)}</b> (код {code})'
            elif od.get('smm_order_id'):
                d = client.get_order_status(od['smm_order_id'])
                info = f"Статус: <b>{_esc(d.get('status'))}</b> · Прогресс: <code>{_esc(d.get('progress', '-'))}</code>"
            else:
                info = 'Заказ ещё не создан в SteamSMM.'
            _menu_order_detail(chat_id, mid, oid, f'🔍 {info}')
        except Exception as e:
            _menu_order_detail(chat_id, mid, oid, f'❌ {_esc(_error_human(e))}')
        return
    if data.startswith('smm_ord_retry:'):
        oid = data.split(':', 1)[1]
        threading.Thread(target=process_order, args=(oid, True), daemon=True).start()
        _tg_edit(chat_id, mid, f'🔄 Запущен повтор выполнения заказа #{_esc(oid)}.', _make_kb([[('📋 К заказу', f'smm_ord:{oid}')], [('📜 Все заказы', 'smm_orders')]]))
        return
    if data.startswith('smm_ord_done:'):
        oid = data.split(':', 1)[1]
        with _orders_lock:
            od = _pending.get(oid)
            cost = float(od.get('cost_rub') or 0.0) if od else 0.0
        _complete_order_success(oid, cost, extra_info='Закрыт вручную администратором')
        _menu_orders(chat_id, mid)
        return
    if data.startswith('smm_ord_refund:'):
        oid = data.split(':', 1)[1]
        with _orders_lock:
            od = dict(_pending.get(oid) or {})
        if _try_refund(oid):
            _finish_order(oid, 'REFUNDED', 0.0)
            if od:
                _fp_send(od.get('chat_id'), _buyer_message('refund', order_id=oid, product_title=od.get('product_title', '')), od.get('buyer'))
            _tg_send(chat_id, f'💸 Возврат по заказу #{_esc(oid)} выполнен.')
        else:
            _tg_send(chat_id, f'❌ Не удалось выполнить возврат по заказу #{_esc(oid)}.')
        _menu_orders(chat_id, mid)
        return
    if data.startswith('smm_ord_cancel_cs2:'):
        oid = data.split(':', 1)[1]
        with _orders_lock:
            od = dict(_pending.get(oid) or {})
        smm_oid = str(od.get('smm_order_id') or '')
        client = _get_client()
        if not client or not smm_oid:
            _menu_order_detail(chat_id, mid, oid, '❌ Нельзя отменить: нет smm_order_id.')
            return
        try:
            client.commend_cancel(smm_oid)
            _menu_order_detail(chat_id, mid, oid, '🛑 Запрос на отмену похвалы CS2 отправлен! Невыполненная часть вернётся на баланс.')
        except Exception as e:
            _menu_order_detail(chat_id, mid, oid, f'❌ Ошибка отмены: {_esc(_error_human(e))}')
        return

    if data == 'smm_stats':
        _menu_stats(chat_id, mid)
        return
    if data == 'smm_stats_reset_ask':
        _tg_edit(chat_id, mid, '🗑 Сбросить локальную статистику продаж плагина?', _make_kb([[('✅ Да', 'smm_stats_reset'), ('❌ Нет', 'smm_stats')]]))
        return
    if data == 'smm_stats_reset':
        with _stats_lock:
            save_json(STATS_FILE, dict(DEFAULT_STATS))
        _menu_stats(chat_id, mid)
        return


def _text_handler(message) -> None:
    chat_id = getattr(getattr(message, 'chat', None), 'id', None)
    user_id = getattr(getattr(message, 'from_user', None), 'id', None)
    if not chat_id or int(chat_id) not in _waiting or not _is_authorized(user_id):
        return
    text = str(getattr(message, 'text', '') or '').strip()
    st = _waiting.get(int(chat_id))
    if not st:
        return
    action = str(st.get('action') or '')

    if action == 'set_token':
        _delete_user_message(message)
        if not text:
            _tg_send(chat_id, '⚠️ Пустой токен. Попробуйте снова.')
            return
        cfg_set('api_token', text)
        _reset_api_runtime()
        _waiting.pop(int(chat_id), None)
        try:
            bal = _refresh_balance()
            _tg_send(
                chat_id,
                f"✅ API-токен сохранён и проверен!\n"
                f"💰 Баланс: <b>{_fmt_rub(bal.get('balance'))}</b> (осн. {_fmt_rub(bal.get('regular_balance'))} · промо {_fmt_rub(bal.get('promo_balance'))})",
            )
        except Exception as e:
            _tg_send(chat_id, f'⚠️ Токен сохранён, но проверка баланса вернула ошибку: {_esc(_error_human(e))}')
        _menu_account(chat_id, None)
        return

    if action == 'refresh_token_pw':
        _delete_user_message(message)
        _waiting.pop(int(chat_id), None)
        client = _get_client()
        if client:
            try:
                res = client.refresh_token(password=text)
                new_tok = str(res.get('token') or res.get('api_token') or res.get('key') or '').strip()
                if new_tok:
                    cfg_set('api_token', new_tok)
                    _reset_api_runtime()
                    _tg_send(chat_id, f'✅ Новый токен получен и сохранён ({_mask_key(new_tok)}).')
                else:
                    _tg_send(chat_id, '⚠️ API не вернул новый токен.')
            except Exception as e:
                _tg_send(chat_id, f'❌ Ошибка обновления токена: {_esc(_error_human(e))}')
        _menu_account(chat_id, None, refresh=True)
        return

    if action == 'set_proxy':
        _delete_user_message(message)
        norm = _normalize_proxy_url(text)
        cfg_set('proxy', norm)
        _reset_api_runtime()
        _waiting.pop(int(chat_id), None)
        _tg_send(chat_id, f'✅ Прокси сохранён: <code>{_esc(_mask_proxy_url(norm))}</code>')
        _menu_account(chat_id, None)
        return

    if action == 'set_base_url':
        url = text.rstrip('/')
        if not url.startswith(('http://', 'https://')):
            _tg_send(chat_id, '⚠️ URL должен начинаться с http:// или https://')
            return
        cfg_set('base_url', url)
        _reset_api_runtime()
        _waiting.pop(int(chat_id), None)
        _tg_send(chat_id, f'✅ Base URL обновлён: <code>{_esc(url)}</code>')
        _menu_account(chat_id, None)
        return

    if action in ('set_maxqty', 'set_syncsec', 'set_balint'):
        if not text.isdigit():
            _tg_send(chat_id, '⚠️ Введите целое число.')
            return
        val = int(text)
        if action == 'set_maxqty':
            cfg_set('max_order_qty', max(1, min(10000, val)))
            _waiting.pop(int(chat_id), None)
            _menu_order_settings(chat_id, None)
        elif action == 'set_syncsec':
            cfg_set('fp_auto_sync_sec', max(20, min(3600, val)))
            _waiting.pop(int(chat_id), None)
            _menu_order_settings(chat_id, None)
        elif action == 'set_balint':
            cfg_set('balance_check_interval_min', max(1, min(1440, val)))
            _waiting.pop(int(chat_id), None)
            _menu_notifications(chat_id, None)
        return

    if action in ('set_lowbal', 'set_margin'):
        val = _parse_price(text)
        if action == 'set_lowbal':
            cfg_set('low_balance_threshold_rub', max(0.0, val))
            _waiting.pop(int(chat_id), None)
            _menu_notifications(chat_id, None)
        else:
            cfg_set('loss_min_margin_percent', max(0.0, min(500.0, val)))
            _waiting.pop(int(chat_id), None)
            _menu_safety(chat_id, None)
        return

    if action == 'edit_msg':
        mkey = str(st.get('msg_key') or '')
        msgs = _buyer_messages()
        if text == '-':
            msgs[mkey] = DEFAULT_BUYER_MESSAGES.get(mkey, '')
        else:
            msgs[mkey] = text
        cfg_set('buyer_messages', msgs)
        _waiting.pop(int(chat_id), None)
        _tg_send(chat_id, '✅ Шаблон сообщения сохранён.')
        _menu_buyer_messages(chat_id, None)
        return

    if action == 'edit_lot_msg':
        lot_id = str(st.get('lot_id') or '')
        mkey = str(st.get('msg_key') or '')
        if text == '-':
            _set_lot_buyer_message(lot_id, mkey, None)
            _tg_send(chat_id, f'♻️ Для лота #{lot_id} возвращён общий шаблон.')
        else:
            _set_lot_buyer_message(lot_id, mkey, text)
            _tg_send(chat_id, f'✅ Свой шаблон для лота #{lot_id} сохранён.')
        _waiting.pop(int(chat_id), None)
        _menu_lot_buyer_messages(chat_id, None, lot_id)
        return

    if action == 'discover_lots_cats':
        cat_ids = _parse_category_ids(text)
        if not cat_ids:
            _tg_send(chat_id, '⚠️ Не найдено корректных ID категорий. Отправьте числа или ссылки вида funpay.com/lots/1234/.')
            return
        _waiting.pop(int(chat_id), None)
        _tg_send(chat_id, f"🔄 Ищу ваши лоты в категориях: <b>{', '.join(str(x) for x in cat_ids)}</b>…")
        def _disc_cat_worker():
            try:
                rep = _discover_funpay_lots(category_ids=cat_ids)
                _tg_send(
                    chat_id,
                    f"✅ Поиск по категориям завершён!\n"
                    f"Найдено в категориях: <b>{rep.get('matched', 0)}</b> · Всего в списке: <b>{rep['found']}</b>.",
                )
            except Exception as e:
                _tg_send(chat_id, f'❌ Ошибка поиска лотов: {_esc(e)}')
            _menu_lot_settings(chat_id, None, 0, 'all')
        threading.Thread(target=_disc_cat_worker, daemon=True).start()
        return

    if action == 'add_lot':
        ids = _parse_lot_ids(text)
        if not ids:
            _tg_send(chat_id, '⚠️ Не найдено корректных LOT ID. Отправьте числовой ID или ссылку на лот FunPay.')
            return
        _waiting.pop(int(chat_id), None)
        added, failed = 0, 0
        for lid in ids:
            _set_lot_ignored(lid, False)
            try:
                _validate_funpay_lot(lid)
                added += 1
            except Exception:
                _cache_funpay_lot({'lot_id': lid, 'title': f'LOT {lid}', 'active': True})
                failed += 1
        _tg_send(chat_id, f'✅ Добавлено лотов: <b>{added + failed}</b>.')
        if len(ids) == 1:
            with _bindings_lock:
                already_bound = str(ids[0]) in _bindings
            if already_bound:
                _menu_lot_detail(chat_id, None, ids[0])
            else:
                _menu_lot_type_pick(chat_id, None, ids[0])
        else:
            _menu_lot_settings(chat_id, None)
        return

    if action == 'set_boost_qty':
        lot_id = str(st.get('lot_id') or '')
        act = str(st.get('action_type') or 'comment')
        if not text.isdigit() or not (10 <= int(text) <= 2000):
            _tg_send(chat_id, '⚠️ Введите целое число от 10 до 2000.')
            return
        qty = int(text)
        _waiting.pop(int(chat_id), None)
        title = f"{BOOST_ACTIONS.get(act, {}).get('title', act)} ({qty} шт.)"
        _, rep = _configure_lot_binding(lot_id, {
            'service_type': 'boost',
            'action_type': act,
            'qty_per_unit': qty,
            'product_title': title,
        })
        _tg_send(chat_id, f'✅ Лот #{lot_id} привязан к накрутке «{_esc(title)}»!\n\n{rep}')
        _menu_lot_detail(chat_id, None, lot_id)
        return

    if action == 'set_reward_qty':
        lot_id = str(st.get('lot_id') or '')
        if not text.isdigit() or not (1 <= int(text) <= 2000):
            _tg_send(chat_id, '⚠️ Введите целое число от 1 до 2000.')
            return
        qty = int(text)
        _waiting.pop(int(chat_id), None)
        title = f'Награды Steam ({qty} шт.)'
        _, rep = _configure_lot_binding(lot_id, {
            'service_type': 'reward_pack',
            'action_type': 'reward_pack',
            'qty_per_unit': qty,
            'product_title': title,
        })
        _tg_send(chat_id, f'✅ Лот #{lot_id} привязан к наградам Steam!\n\n{rep}')
        _menu_lot_detail(chat_id, None, lot_id)
        return

    if action == 'set_cs2_counts':
        lot_id = str(st.get('lot_id') or '')
        nums = [int(x) for x in re.findall(r'\d+', text)]
        if len(nums) != 3:
            _tg_send(chat_id, '⚠️ Введите ровно 3 числа: Дружелюбный Учитель Лидер (например, <code>15 15 15</code>).')
            return
        f, t, l = nums
        mx = max(f, t, l)
        if mx < 15 or mx > 7500:
            _tg_send(chat_id, '⚠️ Максимум из трёх значений должен быть от 15 до 7500.')
            return
        _waiting.pop(int(chat_id), None)
        title = f'Похвала CS2 ({f}/{t}/{l})'
        _, rep = _configure_lot_binding(lot_id, {
            'service_type': 'commend_cs2',
            'friendly': f,
            'teacher': t,
            'leader': l,
            'product_title': title,
        })
        _tg_send(chat_id, f'✅ Лот #{lot_id} привязан к «{_esc(title)}»!\n\n{rep}')
        _menu_lot_detail(chat_id, None, lot_id)
        return

    if action == 'set_prem_delay':
        lot_id = str(st.get('lot_id') or '')
        nums = [int(x) for x in re.findall(r'\d+', text)]
        if len(nums) != 2:
            _tg_send(chat_id, '⚠️ Введите 2 числа (мин и макс минут, например <code>10 30</code>).')
            return
        dmin, dmax = nums[0], nums[1]
        if dmin < 5 or dmax > 720 or dmax < dmin:
            _tg_send(chat_id, '⚠️ Допустимо: min >= 5, max <= 720 и max >= min.')
            return
        with _bindings_lock:
            if lot_id in _bindings:
                _bindings[lot_id]['delay_min_minutes'] = dmin
                _bindings[lot_id]['delay_max_minutes'] = dmax
                _save_bindings()
        _waiting.pop(int(chat_id), None)
        _menu_lot_detail(chat_id, None, lot_id)
        return

    if action == 'set_lot_qty':
        lot_id = str(st.get('lot_id') or '')
        if not text.isdigit() or int(text) < 1:
            _tg_send(chat_id, '⚠️ Введите положительное целое число.')
            return
        qty = int(text)
        with _bindings_lock:
            if lot_id in _bindings:
                b = _normalize_binding(_bindings[lot_id])
                if b['service_type'] == 'boost' and not (10 <= qty <= 2000):
                    _tg_send(chat_id, '⚠️ Для накрутки допустимо количество от 10 до 2000.')
                    return
                if b['service_type'] == 'reward_pack' and not (1 <= qty <= 2000):
                    _tg_send(chat_id, '⚠️ Для наград допустимо количество от 1 до 2000.')
                    return
                _bindings[lot_id]['qty_per_unit'] = qty
                _save_bindings()
        _waiting.pop(int(chat_id), None)
        _menu_lot_detail(chat_id, None, lot_id)
        return

    if action == 'set_rent_hours':
        lot_id = str(st.get('lot_id') or '')
        if not text.isdigit() or int(text) < 1:
            _tg_send(chat_id, '⚠️ Введите положительное число часов.')
            return
        with _bindings_lock:
            if lot_id in _bindings:
                _bindings[lot_id]['duration_hours'] = int(text)
                _save_bindings()
        _waiting.pop(int(chat_id), None)
        _menu_lot_detail(chat_id, None, lot_id)
        return

    if action == 'set_new_rent_hours':
        lot_id = str(st.get('lot_id') or '')
        pid = int(st.get('product_id') or 0)
        ptitle = str(st.get('product_title') or f'Игра #{pid}')
        if not text.isdigit() or int(text) < 1:
            _tg_send(chat_id, '⚠️ Введите положительное число часов.')
            return
        hrs = int(text)
        _waiting.pop(int(chat_id), None)
        _, rep = _configure_lot_binding(lot_id, {
            'service_type': 'rental',
            'product_id': pid,
            'duration_hours': hrs,
            'product_title': f'{ptitle} ({hrs}ч)',
        })
        _tg_send(chat_id, f'✅ Лот #{lot_id} привязан к аренде «{_esc(ptitle)}» на {hrs}ч!\n\n{rep}')
        _menu_lot_detail(chat_id, None, lot_id)
        return

    if action == 'set_gift_meta':
        lot_id = str(st.get('lot_id') or '')
        parts = [p.strip() for p in text.split('|', 1)]
        gname = parts[0] or 'Подарок'
        gdesc = parts[1] if len(parts) > 1 else ''
        with _bindings_lock:
            if lot_id in _bindings:
                _bindings[lot_id]['gift_name'] = gname[:80]
                _bindings[lot_id]['gift_description'] = gdesc[:200]
                _save_bindings()
        _waiting.pop(int(chat_id), None)
        _menu_lot_detail(chat_id, None, lot_id)
        return

    if action == 'lot_rental_search':
        lot_id = str(st.get('lot_id') or '')
        _waiting.pop(int(chat_id), None)
        _menu_lot_rental_pick(chat_id, None, lot_id, 0, query=text)
        return

    if action == 'lot_gift_search':
        lot_id = str(st.get('lot_id') or '')
        _waiting.pop(int(chat_id), None)
        _tg_send(chat_id, f'🔍 Ищу «{_esc(text)}» в каталоге Steam Подарков…')
        def _search_w():
            try:
                res = _search_gift_apps(text, limit=25)
                _menu_lot_gift_results(chat_id, None, lot_id, res, text)
            except Exception as e:
                _tg_send(chat_id, f'❌ Ошибка поиска подарков: {_esc(_error_human(e))}')
                _menu_lot_detail(chat_id, None, lot_id)
        threading.Thread(target=_search_w, daemon=True).start()
        return

    if action == 'cat_gift_search':
        _waiting.pop(int(chat_id), None)
        _tg_send(chat_id, f'🔍 Ищу «{_esc(text)}» в каталоге Steam Подарков…')
        def _cat_search_w():
            try:
                res = _search_gift_apps(text, limit=15)
                lines = [f'🎁 <b>Поиск Steam Подарков: «{_esc(text)}»</b>', '']
                if not res:
                    lines.append('Ничего не найдено.')
                for it in res[:12]:
                    regs = ', '.join(f'{k.upper()}:{v:.0f}₽' for k, v in sorted((it.get('regions') or {}).items(), key=lambda kv: kv[1])[:6])
                    lines.append(f"• <b>{_esc(it['title'])}</b> (sub: <code>{it['sub_id']}</code>)\n  {regs}")
                _tg_send(chat_id, '\n'.join(lines)[:3900], _make_kb([[('🔍 Новый поиск', 'smm_cat_gift_q')], [('🔙 Назад', 'smm_cat_gift')]]))
            except Exception as e:
                _tg_send(chat_id, f'❌ Ошибка: {_esc(_error_human(e))}', _make_kb([[('🔙 Назад', 'smm_cat_gift')]]))
        threading.Thread(target=_cat_search_w, daemon=True).start()
        return

    if action == 'calc_cs2':
        nums = [int(x) for x in re.findall(r'\d+', text)]
        if len(nums) != 3 or not (15 <= max(nums) <= 7500):
            _tg_send(chat_id, '⚠️ Введите 3 числа (Дружелюбный Учитель Лидер), где максимум от 15 до 7500.')
            return
        _waiting.pop(int(chat_id), None)
        client = _get_client()
        if not client:
            _tg_send(chat_id, '❌ API-токен не задан.')
            return
        try:
            d = client.commend_price(nums[0], nums[1], nums[2])
            _tg_send(
                chat_id,
                f'🎯 <b>Расчёт похвалы CS2 ({nums[0]}/{nums[1]}/{nums[2]})</b>\n\n'
                f"• Ботов требуется: <b>{_esc(d.get('bots_required'))}</b>\n"
                f"• Цена за бота: <b>{_fmt_rub(d.get('price_per_bot'))}</b>\n"
                f"• Итоговая стоимость: <b>{_fmt_rub(d.get('total_cost'))}</b>\n"
                f"• Скидка ранга: <b>{_esc(d.get('discount', d.get('rank_discount', '-')))}</b>",
                _make_kb([[('🔄 Посчитать ещё', 'smm_cat_cs2')], [('🔙 К каталогам', 'smm_cats')]]),
            )
        except Exception as e:
            _tg_send(chat_id, f'❌ Ошибка расчёта: {_esc(_error_human(e))}', _make_kb([[('🔙 К каталогам', 'smm_cats')]]))
        return

    if action == 'rent_extend_custom':
        rid = str(st.get('rental_id') or '')
        if not text.isdigit() or int(text) < 1:
            _tg_send(chat_id, '⚠️ Введите целое число часов (>= 1).')
            return
        _waiting.pop(int(chat_id), None)
        _extend_rental_action(chat_id, None, rid, int(text))
        return

    if action == 'db_create_name':
        cid = int(st.get('category_id') or 0)
        ptitle = str(st.get('product_title') or 'Ручная база')
        try:
            db = _create_database(text, category_id=cid, product_title=ptitle)
            _waiting.pop(int(chat_id), None)
            _tg_send(chat_id, f"✅ База «{_esc(db['name'])}» создана!")
            _menu_database_detail(chat_id, None, db['id'])
        except Exception as e:
            _tg_send(chat_id, f'❌ {_esc(e)}')
        return

    if action == 'db_rename':
        db_id = str(st.get('database_id') or '')
        try:
            db = _rename_database(db_id, text)
            _waiting.pop(int(chat_id), None)
            _tg_send(chat_id, f"✅ База переименована в «{_esc(db['name'])}».")
            _menu_database_detail(chat_id, None, db_id)
        except Exception as e:
            _tg_send(chat_id, f'❌ {_esc(e)}')
        return

    if action == 'db_import_text':
        db_id = str(st.get('database_id') or '')
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        if not lines:
            _tg_send(chat_id, '⚠️ Не найдено строк для добавления.')
            return
        try:
            res = _import_database_items(db_id, lines, source='manual_text')
            _waiting.pop(int(chat_id), None)
            _request_stock_check()
            _tg_send(chat_id, f"✅ Добавлено: <b>{res['added']}</b>, пропущено дублей: <b>{res['skipped']}</b>. Доступно: <b>{res['available']}</b>.")
            _menu_database_detail(chat_id, None, db_id)
        except Exception as e:
            _tg_send(chat_id, f'❌ {_esc(e)}')
        return

    if action == 'db_buy_qty':
        db_id = str(st.get('database_id') or '')
        if not text.isdigit() or int(text) < 1:
            _tg_send(chat_id, '⚠️ Введите положительное целое число.')
            return
        qty = int(text)
        _waiting.pop(int(chat_id), None)
        _tg_send(chat_id, f'🛒 Покупаю {qty} шт. через SteamSMM API в базу…')
        def _buy_w():
            try:
                res = _replenish_database_from_autoreg(db_id, qty)
                _request_stock_check()
                warn = f"\n⚠️ {_esc(res['warning'])}" if res.get('warning') else ''
                _tg_send(
                    chat_id,
                    f"✅ Пополнение завершено: добавлено <b>{res['added']}</b>, пропущено <b>{res['skipped']}</b>.\n"
                    f"💰 Списано: <b>{_fmt_rub(res['cost_rub'])}</b> · Всего в базе: <b>{res['available']}</b>{warn}",
                )
            except Exception as e:
                _tg_send(chat_id, f'❌ Ошибка покупки: {_esc(_error_human(e))}')
            _menu_database_detail(chat_id, None, db_id)
        threading.Thread(target=_buy_w, daemon=True).start()
        return


def _document_handler(message) -> None:
    chat_id = getattr(getattr(message, 'chat', None), 'id', None)
    user_id = getattr(getattr(message, 'from_user', None), 'id', None)
    doc = getattr(message, 'document', None)
    if not chat_id or doc is None or int(chat_id) not in _waiting or not _is_authorized(user_id):
        return
    st = _waiting.get(int(chat_id))
    if not st:
        return
    action = str(st.get('action') or '')

    if action == 'update_local':
        try:
            fi = bot.get_file(doc.file_id)
            raw = bytes(bot.download_file(fi.file_path))
            res = _install_local_update(raw)
            _waiting.pop(int(chat_id), None)
            if res.get('ok'):
                _tg_send(chat_id, f"✅ Плагин обновлён до v{res['version']} (бэкап: <code>{_esc(res['backup'])}</code>).\nВыполните <code>/restart</code>.")
            else:
                _tg_send(chat_id, f"❌ Ошибка обновления: {_esc(res.get('error'))}")
        except Exception as e:
            _tg_send(chat_id, f'❌ Ошибка загрузки файла: {_esc(e)}')
        _plugin_home(chat_id, None)
        return

    if action == 'import_backup':
        temp = Path(BACKUPS_DIR) / f'import-{int(time.time())}.zip'
        try:
            fi = bot.get_file(doc.file_id)
            temp.write_bytes(bytes(bot.download_file(fi.file_path)))
            res = _restore_backup_archive(temp)
            _waiting.pop(int(chat_id), None)
            _tg_send(chat_id, f"✅ Импорт завершён (файлов: {res['restored']}).\nРезервная копия до импорта: <code>{_esc(res['pre_backup'])}</code>")
        except Exception as e:
            _tg_send(chat_id, f'❌ Ошибка импорта: {_esc(e)}')
        finally:
            temp.unlink(missing_ok=True)
        _menu_config(chat_id, None)
        return

    if action == 'db_import_file':
        db_id = str(st.get('database_id') or '')
        try:
            fi = bot.get_file(doc.file_id)
            raw = bytes(bot.download_file(fi.file_path)).decode('utf-8-sig', errors='replace')
            lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
            res = _import_database_items(db_id, lines, source='file')
            _waiting.pop(int(chat_id), None)
            _request_stock_check()
            _tg_send(chat_id, f"✅ Загружено из файла: добавлено <b>{res['added']}</b>, пропущено дублей: <b>{res['skipped']}</b>. Доступно: <b>{res['available']}</b>.")
        except Exception as e:
            _tg_send(chat_id, f'❌ Ошибка импорта файла: {_esc(e)}')
        _menu_database_detail(chat_id, None, db_id)
        return


def _waiting_message_handler(message) -> None:
    if getattr(message, 'document', None) is not None:
        _document_handler(message)
        return
    _text_handler(message)


def _register_telegram_handlers(c) -> None:
    global admin_chat_id, _telegram_handlers_target
    target = (id(bot), id(getattr(c, 'telegram', None)))
    if _telegram_handlers_target == target:
        return

    predicate = lambda m: getattr(getattr(m, 'chat', None), 'id', None) in _waiting
    try:
        tg_register = getattr(getattr(c, 'telegram', None), 'msg_handler', None)
        if callable(tg_register):
            tg_register(_waiting_message_handler, func=predicate, content_types=['text', 'document'])
        else:
            bot.register_message_handler(_waiting_message_handler, func=predicate, content_types=['text', 'document'])
    except Exception as e:
        logger.warning(f'{LP} cannot register waiting handler: {e}')

    def _cmd_handler(message):
        global admin_chat_id
        chat_id = getattr(getattr(message, 'chat', None), 'id', None)
        if not chat_id or not _is_authorized(getattr(getattr(message, 'from_user', None), 'id', None)):
            return
        if admin_chat_id is None:
            admin_chat_id = chat_id
        _plugin_home(chat_id)

    try:
        bot.register_message_handler(_cmd_handler, commands=['steamsmm'])
    except Exception as e:
        logger.warning(f'{LP} cannot register /steamsmm: {e}')

    def _cb_safe(call):
        data = str(getattr(call, 'data', None) or '')
        chat_id = getattr(getattr(getattr(call, 'message', None), 'chat', None), 'id', None)
        try:
            _cb_router(call)
        except Exception as e:
            logger.exception(f'{LP} callback error ({data}): {e}')
            if chat_id:
                _tg_send(chat_id, f'❌ Ошибка: {_esc(str(e)[:180])}')

    try:
        bot.register_callback_query_handler(_cb_safe, func=lambda call: isinstance(getattr(call, 'data', None), str) and call.data.startswith('smm_'))
    except Exception as e:
        logger.warning(f'{LP} cannot register callbacks: {e}')

    if _CBT:
        def _open_plugin_home(call):
            try:
                bot.answer_callback_query(call.id)
            except Exception:
                pass
            chat_id = getattr(getattr(getattr(call, 'message', None), 'chat', None), 'id', None)
            message_id = getattr(getattr(call, 'message', None), 'message_id', None)
            if chat_id:
                global admin_chat_id
                if admin_chat_id is None:
                    admin_chat_id = chat_id
                _plugin_home(chat_id, message_id)

        def _plugin_entry(data):
            data = str(data or '')
            if data in (CBT_SETTINGS, f'{UUID}:0'):
                return True
            edit = getattr(_CBT, 'EDIT_PLUGIN', None)
            settings = getattr(_CBT, 'PLUGIN_SETTINGS', None)
            return bool(
                (edit is not None and data.startswith(f'{edit}:{UUID}'))
                or (settings is not None and data.startswith(f'{settings}:{UUID}'))
            )

        try:
            c.telegram.cbq_handler(_open_plugin_home, func=lambda call: _plugin_entry(getattr(call, 'data', None)))
        except Exception as e:
            logger.warning(f'{LP} cannot register plugin menu button: {e}')

    _telegram_handlers_target = target
    logger.info(f'{LP} Telegram handlers registered')


def _event_worker(kind: str, work_queue: queue.Queue, stop: threading.Event, generation: int) -> None:
    while not stop.is_set() and generation == _runtime_generation:
        try:
            key, obj, event, args = work_queue.get(timeout=0.5)
        except queue.Empty:
            continue
        try:
            if kind == 'order':
                _handle_new_order_work(obj, event, *args)
            else:
                _handle_new_message_work(obj, event, *args)
        except Exception:
            logger.exception('%s Ошибка фоновой обработки %s', LP, kind)
        finally:
            with _event_lock:
                _event_keys.discard(key)
            work_queue.task_done()


def _start_event_workers(stop: threading.Event, generation: int) -> None:
    with _event_lock:
        _event_keys.clear()
        for kind in ('order', 'message'):
            wq: queue.Queue = queue.Queue()
            _event_queues[kind] = wq
            threading.Thread(target=_event_worker, args=(kind, wq, stop, generation), daemon=True, name=f'smm-{kind}-{generation}').start()


def _enqueue_event(kind: str, obj, event, args) -> None:
    if _stop_event.is_set() or not cfg_get('plugin_enabled'):
        return
    item = getattr(event, 'order' if kind == 'order' else 'message', None) or event
    if kind == 'message':
        item = getattr(event, 'message', None)
        if item is None:
            return
        if _is_own_message(item):
            return
        text = _clean_text(str(getattr(item, 'content', None) or getattr(item, 'text', None) or ''))
        chat_id = _message_chat_id(event, item)
        author = str(getattr(item, 'author', None) or '').strip()
        clean_t = text.strip()
        is_cmd = bool(
            STOCK_COMMAND_RE.fullmatch(clean_t)
            or STOCK_COMMAND_HELP_RE.fullmatch(clean_t)
            or GUARD_COMMAND_RE.fullmatch(clean_t)
            or RENTAL_STATUS_CMD_RE.fullmatch(clean_t)
        )
        if not is_cmd and not ORDER_PAID_RE.search(text) and not _pending_awaiting_for_chat(chat_id, author):
            return
    key = (kind, str(getattr(item, 'id', None) or id(item)), str(getattr(item, 'chat_id', '')))
    with _event_lock:
        if key in _event_keys or kind not in _event_queues:
            return
        _event_keys.add(key)
        _event_queues[kind].put_nowait((key, obj, event, args))


def handle_new_order(cardinal_obj, event, *args) -> None:
    _enqueue_event('order', cardinal_obj, event, args)


def handle_new_message(cardinal_obj, event, *args) -> None:
    _enqueue_event('message', cardinal_obj, event, args)


def steamsmm_pre_init(c, *args) -> None:
    global cardinal, bot, admin_chat_id, _config, _bindings, _pending, _processed, _rentals, _stop_event, _runtime_generation
    _ensure_storage_layout()
    _configure_file_logging()

    with _runtime_lock:
        try:
            _stop_event.set()
        except Exception:
            pass
        _runtime_generation += 1
        generation = _runtime_generation
        _stop_event = threading.Event()
        runtime_stop = _stop_event

    cardinal = c
    logger.info(f'{LP} initializing v{VERSION}...')
    try:
        bot_obj = getattr(c.telegram, 'bot', None)
    except Exception:
        bot_obj = None
    globals()['bot'] = bot_obj

    with _config_lock:
        cfg = load_json(CONFIG_FILE, {})
        _config = dict(DEFAULT_CONFIG)
        _config['buyer_messages'] = dict(DEFAULT_BUYER_MESSAGES)
        if isinstance(cfg, dict):
            _config.update({k: v for k, v in cfg.items() if k in DEFAULT_CONFIG})
            msgs = dict(DEFAULT_BUYER_MESSAGES)
            if isinstance(cfg.get('buyer_messages'), dict):
                msgs.update({str(k): str(v) for k, v in cfg['buyer_messages'].items() if k in msgs})
            _config['buyer_messages'] = msgs
        if not isinstance(_config.get('lot_cache'), list):
            _config['lot_cache'] = []
        save_json(CONFIG_FILE, _config)

    with _bindings_lock:
        _bindings = _normalize_bindings(load_json(BINDINGS_FILE, {}))
        save_json(BINDINGS_FILE, _bindings)

    with _orders_lock:
        p = load_json(PENDING_FILE, {})
        _pending = p if isinstance(p, dict) else {}
        pr = load_json(PROCESSED_FILE, {})
        _processed = pr if isinstance(pr, dict) else {}
        _prune_processed_locked()
        _save_orders_state()

    with _rentals_lock:
        rt = load_json(RENTALS_FILE, {})
        _rentals = rt if isinstance(rt, dict) else {}
        _save_rentals()

    ad = load_json(AUTO_DISABLED_FILE, {})
    _auto_disabled.clear()
    if isinstance(ad, dict):
        _auto_disabled.update(ad)
    save_json(AUTO_DISABLED_FILE, _auto_disabled)

    if not Path(ORDER_LOG_FILE).exists() or _raw_json(Path(ORDER_LOG_FILE), list) is None:
        save_json(ORDER_LOG_FILE, [])
    if not Path(STATS_FILE).exists() or _raw_json(Path(STATS_FILE), dict) is None:
        save_json(STATS_FILE, dict(DEFAULT_STATS))
    _load_databases_meta()

    try:
        auth = getattr(getattr(c, 'telegram', None), 'authorized_users', None)
        if isinstance(auth, dict) and auth:
            admin_chat_id = int(list(auth.keys())[0])
    except Exception:
        admin_chat_id = None

    try:
        c.add_telegram_commands(UUID, [('steamsmm', 'Auto SteamSMM: панель управления', True)])
    except Exception as e:
        logger.warning(f'{LP} add_telegram_commands: {e}')

    if bot:
        _register_telegram_handlers(c)

    _load_lot_cooldown()
    threading.Thread(target=_recover_pending_orders_after_restart, daemon=True, name='smm-recovery').start()
    _start_event_workers(runtime_stop, generation)
    start_background_loops(runtime_stop, generation)
    logger.info(f'{LP} initialized gen={generation} bindings={len(_bindings)} pending={len(_pending)} rentals={len(_rentals)}')


def on_delete(*args) -> None:
    _stop_event.set()
    try:
        _save_orders_state()
        _save_bindings()
        _save_rentals()
        _save_auto_disabled()
    except Exception:
        pass
    logger.info(f'{LP} plugin delete: state saved')
    _close_file_logging()


BIND_TO_PRE_INIT = [steamsmm_pre_init]
BIND_TO_NEW_ORDER = [handle_new_order]
BIND_TO_NEW_MESSAGE = [handle_new_message]
BIND_TO_DELETE = [on_delete]
