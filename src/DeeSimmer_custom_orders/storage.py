"""
Saving and loading orders inside the player's save file.

Uses Lot51 Core's SaveBasedConfig (data kept on a hidden household that the
game won't delete) with three protections of our own:
  1. SafeUnpickler: saved data can only rebuild plain data, never run code.
  2. Validation: every order is checked; bad entries are skipped and logged.
  3. Data-loss guard: if the saved data can't be read, we never save over it.
"""
from lot51_core.services.events import event_handler, CoreEvent
from lot51_core.utils.dialog import DialogHelper
from lot51_core.utils.save_based_config import SaveBasedConfig

from .orders import Order, PayloadError, build_payload, parse_payload
from .safe_pickle import SafeUnpickler
from .safety import MOD_NAME, safe_entry_point

# Unique name; Lot51 Core derives the hidden household's name from it.
CONFIG_NAME = "DeeSimmer_CustomOrders_OrderData"
PAYLOAD_KEYS = ("version", "next_order_id", "orders")


class OrderStore:

    def __init__(self):
        self._config = None
        self._logger = None
        self._notify_load_failure = False
        self.reset()

    def init(self, logger):
        self._logger = logger
        self._config = SaveBasedConfig(CONFIG_NAME, logger, default_data={}, unpickler=SafeUnpickler)

    def reset(self):
        """Forget everything; used before loading and when leaving a save."""
        self._orders = {}
        self._next_id = 1
        self._loaded = False
        self._load_failed = False

    @property
    def can_save(self):
        return self._loaded and not self._load_failed

    # ----- loading and saving -----

    def load(self):
        self.reset()
        try:
            self._config.load()  # SafeUnpickler runs here
            # SaveBasedConfig keeps the loaded data in _config; it may be anything, so check it.
            raw = getattr(self._config, "_config", None)
            if raw is not None and not isinstance(raw, dict):
                raise PayloadError("saved data is not a dict")
            raw = {key: raw[key] for key in PAYLOAD_KEYS if raw and key in raw}
            self._orders, self._next_id, problems = parse_payload(raw)
        except Exception as exc:
            self._load_failed = True
            self._notify_load_failure = True
            self._logger.error("Could not read saved orders, so they will NOT be saved over: {}".format(exc))
            return
        for problem in problems:
            self._logger.warn("Saved orders: {}".format(problem))
        self._loaded = True
        self._logger.info("Loaded {} order(s).".format(len(self._orders)))

    def save(self):
        if not self.can_save:
            self._logger.warn("Skipping order save: saved orders were not read successfully.")
            return
        for key, value in build_payload(self._orders, self._next_id).items():
            self._config.set(key, value)
        self._config.save()
        self._logger.info("Saved {} order(s).".format(len(self._orders)))

    # ----- working with orders -----

    def add_order(self, **fields):
        if not self.can_save:
            raise RuntimeError("Orders are unavailable in this save (saved data could not be read)")
        fields["order_id"] = self._next_id
        order = Order.from_dict(fields)  # same validation as loaded data
        self._orders[order.order_id] = order
        self._next_id += 1
        return order

    def all_orders(self):
        return sorted(self._orders.values(), key=lambda o: o.order_id)

    def clear(self):
        self._orders.clear()

    def show_load_failure_notice(self):
        if not self._notify_load_failure:
            return
        self._notify_load_failure = False
        DialogHelper.create_notification(
            title=DialogHelper.get_raw_text(MOD_NAME),
            text=DialogHelper.get_raw_text(
                "Custom orders in this save couldn't be read, so they've been left untouched "
                "and won't be changed. Details are in custom_orders.log in your Mods folder."),
        ).show_dialog()


order_store = OrderStore()


@event_handler(CoreEvent.HOUSEHOLDS_AND_SIMS_LOADED)
@safe_entry_point
def _load_orders(*args, **kwargs):
    order_store.load()


@event_handler(CoreEvent.GAME_PRE_SAVE)
@safe_entry_point
def _save_orders(*args, **kwargs):
    order_store.save()


@event_handler(CoreEvent.CLIENT_DISCONNECT)
@safe_entry_point
def _forget_orders(*args, **kwargs):
    # Leaving the save (e.g. to the main menu): don't carry orders into another save.
    order_store.reset()


@event_handler(CoreEvent.LOADING_SCREEN_LIFTED)
@safe_entry_point
def _maybe_warn_player(*args, **kwargs):
    order_store.show_load_failure_notice()
