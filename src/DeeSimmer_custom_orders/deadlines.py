"""
Late orders: a customer gives up once their order is more than
GIVE_UP_HOURS past its due moment. The order is marked failed, the
deposit goes back to the customer, and the player is told.

Runs every in-game hour and whenever a loading screen lifts. Because it
compares timestamps rather than counting ticks, time that passed while
the player was elsewhere is handled too.
"""
import alarms
import services
from business.business_enums import BusinessType
from date_and_time import DateAndTime, create_time_span
from lot51_core.services.events import event_handler, CoreEvent
from lot51_core.utils.dialog import DialogHelper

from .profiles import find_item
from .reputation import apply_to_order, describe
from .reputation_rules import GAVE_UP_POINTS
from .safety import MOD_NAME, guard, safe_entry_point
from .storage import order_store

GIVE_UP_HOURS = 48  # "the customer gives up after 2 Sim days late"

_logger = None
_alarm_handle = None


def set_logger(logger):
    global _logger
    _logger = logger


def hours_late(order, now=None):
    now = now or services.time_service().sim_now
    return (now - DateAndTime(order.due_ticks)).in_hours()


def has_given_up(order, now=None):
    return hours_late(order, now) > GIVE_UP_HOURS


def get_owner_business(owner_sim_id):
    owner = services.sim_info_manager().get(owner_sim_id)
    if owner is None:
        return None
    tracker = services.business_service().get_business_tracker_for_household(
        owner.household_id, BusinessType.SMALL_BUSINESS)
    return tracker.get_business_manager_for_sim(owner_sim_id) if tracker is not None else None


def _money_snapshot(business):
    """
    Money that a refund could come out of. A small business draws on the owner's
    household funds (the in-game test showed the refund leaving the household
    total), so watching the business's own funds alone missed it. Checking both
    works whichever pool the game uses: we only ask whether the total went down.
    """
    total = 0
    funds = getattr(business, "funds", None)
    if funds is not None:
        total += funds.money
    household = services.household_manager().get(business.owner_household_id) \
        if business.owner_household_id is not None else None
    if household is not None:
        total += household.funds.money
    return total


def fail_order(order, reason):
    """Mark failed and refund the deposit. Safe to call once per order."""
    if order.status != "pending":
        return
    order.status = "failed"
    refunded = False
    business = get_owner_business(order.owner_sim_id)
    if business is not None and order.deposit > 0:
        before = _money_snapshot(business)
        business.modify_funds(-order.deposit, from_item_sold=False)
        refunded = _money_snapshot(business) < before
    applied = 0
    with guard("reputation for order #{}".format(order.order_id)):
        applied = apply_to_order(order, business, GAVE_UP_POINTS)
    if _logger is not None:
        _logger.info("Order #{} failed ({}); deposit refunded: {}".format(order.order_id, reason, refunded))
    _notify_failure(order, refunded, describe(applied, GAVE_UP_POINTS))


def _notify_failure(order, refunded, reputation_text=""):
    owner = services.sim_info_manager().get(order.owner_sim_id)
    if owner is None or owner.household_id != services.active_household_id():
        return  # only tell the player about their own household's orders
    customer = services.sim_info_manager().get(order.customer_sim_id)
    customer_name = customer.first_name if customer is not None else "A customer"
    item = find_item(order.item_key)
    item_name = item.name if item is not None else order.item_key
    if refunded:
        money_text = "and got their \u00a7{} deposit back".format(order.deposit)
    else:
        money_text = "but there wasn't enough money to refund their \u00a7{} deposit".format(order.deposit)
    DialogHelper.create_notification(
        title=DialogHelper.get_raw_text(MOD_NAME),
        text=DialogHelper.get_raw_text("{} gave up waiting for their {} {}.{}"
                                       .format(customer_name, item_name, money_text, reputation_text)),
    ).show_dialog()


def check_overdue_orders():
    if not order_store.can_save:
        return
    now = services.time_service().sim_now
    for order in order_store.all_orders():
        if order.status == "pending" and has_given_up(order, now):
            with guard("fail_order #{}".format(order.order_id)):  # one bad order can't stop the rest
                fail_order(order, "customer gave up")


def _on_hourly_alarm(_handle):
    with guard("hourly order check"):
        check_overdue_orders()


def _start_hourly_check():
    global _alarm_handle
    _stop_hourly_check()
    _alarm_handle = alarms.add_alarm(order_store, create_time_span(hours=1), _on_hourly_alarm,
                                     repeating=True, repeating_time_span=create_time_span(hours=1))


def _stop_hourly_check():
    global _alarm_handle
    if _alarm_handle is not None:
        alarms.cancel_alarm(_alarm_handle)
        _alarm_handle = None


@event_handler(CoreEvent.LOADING_SCREEN_LIFTED)
@safe_entry_point
def _on_loading_screen_lifted(*args, **kwargs):
    check_overdue_orders()
    _start_hourly_check()


@event_handler(CoreEvent.CLIENT_DISCONNECT)
@safe_entry_point
def _on_disconnect(*args, **kwargs):
    _stop_hourly_check()