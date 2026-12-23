"""Every layout a user can have, by the name config.json stores."""

from .classic import ClassicLayout

LAYOUTS = {
    "classic": ClassicLayout,
}
DEFAULT_LAYOUT = "classic"
