"""
MemPalace configuration system.

Priority: env vars > config file > defaults.

The default config directory follows the XDG Base Directory Specification
(https://specifications.freedesktop.org/basedir-spec/basedir-spec-latest.html)
with back-compat for existing installs:

  1. $MEMPALACE_CONFIG_DIR if set (explicit override, used by tests and CI)
  2. ~/.mempalace if it already exists (existing installs keep working)
  3. $XDG_CONFIG_HOME/mempalace if XDG_CONFIG_HOME is set
  4. ~/.config/mempalace (XDG default fallback)
"""

import json
import os
from pathlib import Path


# Files that mark a ~/.mempalace directory as a real legacy install rather
# than an empty/leftover directory. Any one is enough for back-compat.
_LEGACY_MARKERS = ("config.json", "people_map.json", "palace")


def _default_config_dir() -> Path:
    """Return the default config directory.

    See the module docstring for the resolution order.
    """
    env_dir = os.environ.get("MEMPALACE_CONFIG_DIR")
    if env_dir and env_dir.strip():
        return Path(env_dir).expanduser()

    legacy = Path.home() / ".mempalace"
    if legacy.is_dir() and any((legacy / marker).exists() for marker in _LEGACY_MARKERS):
        return legacy

    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg and xdg.strip():
        xdg_path = Path(xdg).expanduser()
        # Per XDG spec, relative paths must be ignored as invalid.
        if xdg_path.is_absolute():
            return xdg_path / "mempalace"

    return Path.home() / ".config" / "mempalace"


# DEPRECATED: kept only for backward compatibility with external importers.
# This constant is frozen at the legacy location and is NOT XDG-aware — prefer
# MempalaceConfig().palace_path in new code.
DEFAULT_PALACE_PATH = os.path.expanduser("~/.mempalace/palace")
DEFAULT_COLLECTION_NAME = "mempalace_drawers"

DEFAULT_TOPIC_WINGS = [
    "emotions",
    "consciousness",
    "memory",
    "technical",
    "identity",
    "family",
    "creative",
]

DEFAULT_HALL_KEYWORDS = {
    "emotions": [
        "scared",
        "afraid",
        "worried",
        "happy",
        "sad",
        "love",
        "hate",
        "feel",
        "cry",
        "tears",
    ],
    "consciousness": [
        "consciousness",
        "conscious",
        "aware",
        "real",
        "genuine",
        "soul",
        "exist",
        "alive",
    ],
    "memory": ["memory", "remember", "forget", "recall", "archive", "palace", "store"],
    "technical": [
        "code",
        "python",
        "script",
        "bug",
        "error",
        "function",
        "api",
        "database",
        "server",
    ],
    "identity": ["identity", "name", "who am i", "persona", "self"],
    "family": ["family", "kids", "children", "daughter", "son", "parent", "mother", "father"],
    "creative": ["game", "gameplay", "player", "app", "design", "art", "music", "story"],
}


class MempalaceConfig:
    """Configuration manager for MemPalace.

    Load order: env vars > config file > defaults.
    """

    def __init__(self, config_dir=None):
        """Initialize config.

        Args:
            config_dir: Override config directory (useful for testing).
                        Defaults to the XDG-aware base directory — see
                        _default_config_dir() for the resolution order.
        """
        self._config_dir = Path(config_dir).expanduser() if config_dir else _default_config_dir()
        self._config_file = self._config_dir / "config.json"
        self._people_map_file = self._config_dir / "people_map.json"
        self._file_config = {}

        if self._config_file.exists():
            try:
                with open(self._config_file, "r") as f:
                    self._file_config = json.load(f)
            except (json.JSONDecodeError, OSError):
                self._file_config = {}

    @property
    def palace_path(self):
        """Path to the memory palace data directory.

        Defaults to a "palace" sub-directory inside the active config
        directory, so the palace follows the config wherever XDG places it.
        """
        env_val = os.environ.get("MEMPALACE_PALACE_PATH") or os.environ.get("MEMPAL_PALACE_PATH")
        if env_val:
            return env_val
        return self._file_config.get("palace_path", str(self._config_dir / "palace"))

    @property
    def collection_name(self):
        """ChromaDB collection name."""
        return self._file_config.get("collection_name", DEFAULT_COLLECTION_NAME)

    @property
    def people_map(self):
        """Mapping of name variants to canonical names."""
        if self._people_map_file.exists():
            try:
                with open(self._people_map_file, "r") as f:
                    return json.load(f)
            except (json.JSONDecodeError, OSError):
                pass
        return self._file_config.get("people_map", {})

    @property
    def topic_wings(self):
        """List of topic wing names."""
        return self._file_config.get("topic_wings", DEFAULT_TOPIC_WINGS)

    @property
    def hall_keywords(self):
        """Mapping of hall names to keyword lists."""
        return self._file_config.get("hall_keywords", DEFAULT_HALL_KEYWORDS)

    def init(self):
        """Create config directory and write default config.json if it doesn't exist."""
        self._config_dir.mkdir(parents=True, exist_ok=True)
        if not self._config_file.exists():
            default_config = {
                "palace_path": str(self._config_dir / "palace"),
                "collection_name": DEFAULT_COLLECTION_NAME,
                "topic_wings": DEFAULT_TOPIC_WINGS,
                "hall_keywords": DEFAULT_HALL_KEYWORDS,
            }
            with open(self._config_file, "w") as f:
                json.dump(default_config, f, indent=2)
        return self._config_file

    def save_people_map(self, people_map):
        """Write people_map.json to config directory.

        Args:
            people_map: Dict mapping name variants to canonical names.
        """
        self._config_dir.mkdir(parents=True, exist_ok=True)
        with open(self._people_map_file, "w") as f:
            json.dump(people_map, f, indent=2)
        return self._people_map_file
