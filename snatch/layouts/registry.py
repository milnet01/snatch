"""Every layout a user can have, by the name config.json stores."""

from .classic import ClassicLayout
from .one_step import OneStepLayout

LAYOUTS = {
    "one_step": OneStepLayout,
    "classic": ClassicLayout,
}
DEFAULT_LAYOUT = "one_step"
