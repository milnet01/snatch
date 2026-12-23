"""Every layout a user can have, by the name config.json stores."""

from .classic import ClassicLayout
from .one_list import OneListLayout
from .one_step import OneStepLayout
from .side_by_side import SideBySideLayout

LAYOUTS = {
    "one_step": OneStepLayout,
    "side_by_side": SideBySideLayout,
    "one_list": OneListLayout,
    "classic": ClassicLayout,
}
# What Settings calls each.
LAYOUT_NAMES = {
    "one_step": "One step at a time",
    "side_by_side": "Side by side",
    "one_list": "One box, one list",
    "classic": "Classic",
}
DEFAULT_LAYOUT = "one_step"
