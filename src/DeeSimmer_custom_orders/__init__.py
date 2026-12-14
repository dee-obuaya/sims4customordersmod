"""
Custom Orders - Phase 0 "hello world".

Shows one in-game notification after the loading screen lifts, to prove
that our script, Python 3.7 compiling, packaging and Lot51 Core all work.
"""
from lot51_core.services.events import event_handler, CoreEvent
from lot51_core.utils.dialog import DialogHelper
from lot51_core.utils.log import Logger
from lot51_core.utils.paths import get_mod_root

MOD_NAME = "Custom Orders"
VERSION = "0.0.1"

# The log file is written next to our .ts4script in the Mods folder.
mod_root = get_mod_root(__file__, depth=2)
logger = Logger("CustomOrders", mod_root, "custom_orders.log", version=VERSION)

from .safety import safe_entry_point, set_mod_logger  # noqa: E402
set_mod_logger(logger)

from .storage import order_store  # noqa: E402
order_store.init(logger)

_has_greeted = False  # only greet once per game session, not after every travel


@event_handler(CoreEvent.LOADING_SCREEN_LIFTED)
@safe_entry_point
def _say_hello(*args, **kwargs):
    global _has_greeted
    if _has_greeted:
        return
    _has_greeted = True

    logger.info("Loading screen lifted, showing hello notification.")
    dialog = DialogHelper.create_notification(
        title=DialogHelper.get_raw_text(MOD_NAME),
        text=DialogHelper.get_raw_text("Hello! Custom Orders is loaded and running."),
    )
    dialog.show_dialog()

# Phase 0 test command; importing the module registers it with the game.
from . import rating_check  # noqa: F401
from . import error_check  # noqa: F401
from . import order_debug  # noqa: F401
from . import interactions  # noqa: F401
from . import pickup  # noqa: F401
from . import reputation  # noqa: E402
reputation.set_logger(logger)
from . import deadlines  # noqa: E402
deadlines.set_logger(logger)
from . import inventory_debug  # noqa: E402
inventory_debug.set_logger(logger)