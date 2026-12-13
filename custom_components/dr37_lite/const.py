"""Konstanten von DR-37 Lite."""

DOMAIN = "dr37_lite"

CONF_URL = "url"
CONF_NAME = "name"
CONF_INTERVAL = "interval"      # Minuten
CONF_LIMIT = "price_limit"
CONF_AGB = "agb_ok"
CONF_NOTIFY = "notify_service"
CONF_DROP_START = "drop_start"        # Uhrzeit, ab der das Drop-Zeitfenster gilt (lokale Zeit)
CONF_DROP_END = "drop_end"            # Uhrzeit, zu der es endet
CONF_DROP_DATE = "drop_date"          # optional: nur an diesem Tag, sonst taeglich
CONF_PERCENT = "price_drop_percent"   # nur noch zum Aufraeumen alter Eintraege
CONF_DROP_INTERVAL = "drop_interval"    # Minuten im Zeitfenster
CONF_PERSISTENT = "persistent_notification"   # Meldung auch in Home Assistant anzeigen

DEFAULT_INTERVAL = 60
MIN_INTERVAL = 1
MAX_INTERVAL = 1440
DEFAULT_DROP_INTERVAL = 2
MAX_DROP_INTERVAL = 60

STORAGE_VERSION = 1

# Zustaende der Quelle
STATUS_OK = "ok"
STATUS_BLOCKED = "blocked"
STATUS_UNREADABLE = "unreadable"
STATUS_ERROR = "error"
STATUS_FORBIDDEN = "forbidden"
STATUS_NEW = "new"
STATUSES = [STATUS_OK, STATUS_BLOCKED, STATUS_UNREADABLE, STATUS_ERROR, STATUS_FORBIDDEN, STATUS_NEW]

# Ereignis auf dem Bus; die Art steht in event_data["type"]
EVENT = "dr37_lite_event"
EVENT_PRICE_DROP = "price_drop"
EVENT_BACK_IN_STOCK = "back_in_stock"
EVENT_OUT_OF_STOCK = "out_of_stock"
EVENT_BELOW_LIMIT = "below_limit"
EVENT_NEW_LOW = "new_low"

DEFAULT_CURRENCY = "EUR"
