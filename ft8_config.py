"""Central configuration for SDRangel FT8 Analytics."""

from pathlib import Path
import tomllib

ROOT = Path(__file__).resolve().parent

with (ROOT / "config.example.toml").open("rb") as f:
    CONFIG = tomllib.load(f)

local = ROOT / "config.local.toml"

if local.exists():
    with local.open("rb") as f:
        for section, values in tomllib.load(f).items():
            CONFIG.setdefault(section, {}).update(values)

DB = ROOT / "ft8.sqlite"
LOGDIR = Path(CONFIG["sdrangel"]["logdir"]).expanduser()
API = CONFIG["sdrangel"]["api"].rstrip("/")

BROKER = CONFIG["mqtt"]["broker"]
PORT = int(CONFIG["mqtt"]["port"])
TOPIC_BASE = CONFIG["mqtt"]["topic_base"].rstrip("/")

HA_DEVICE_ID = CONFIG["homeassistant"]["device_id"]
HA_DEVICE_NAME = CONFIG["homeassistant"]["device_name"]
HA_ENTITY_PREFIX = CONFIG["homeassistant"]["entity_prefix"]
