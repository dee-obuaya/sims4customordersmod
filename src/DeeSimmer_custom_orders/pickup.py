"""
"Hand Over Custom Order": the owner gives a customer the item they ordered.

Order of operations matters: the item is removed from the inventory FIRST.
Only if that succeeds is the customer charged and the order marked collected,
so a failure part-way can never pay out without the item leaving, or take
the item without recording the sale.
"""
import services
from business.business_enums import BusinessType
from date_and_time import DateAndTime
from event_testing.results import TestResult
from interactions.base.immediate_interaction import ImmediateSuperInteraction
from lot51_core.utils.dialog import DialogHelper

from .deadlines import GIVE_UP_HOURS, fail_order
from .item_info import read_item
from .matching import quality_rank
from .profiles import find_item
from .reputation import apply_to_order, describe
from .reputation_rules import points_for_pickup
from .safety import MOD_NAME, guard
from .storage import order_store

TIP_PERCENT = 10  # on time and Excellent or better; becomes a setting later


def pending_orders_between(owner_sim_id, customer_sim_id):
    orders = [o for o in order_store.all_orders()
              if o.status == "pending" and o.owner_sim_id == owner_sim_id and o.customer_sim_id == customer_sim_id]
    return sorted(orders, key=lambda o: o.due_ticks)


def find_matching_items(sim, order):
    """Matching items in the Sim's inventory, best quality first."""
    item = find_item(order.item_key)
    inventory = getattr(sim, "inventory_component", None)
    if item is None or inventory is None:
        return []
    matches = []
    for obj in list(inventory):
        info = read_item(obj)
        if info is None or not item.match.matches(info.recipe_name, info.tag_names):
            continue
        if quality_rank(info.quality_name) < order.quality_required:
            continue
        matches.append(info)
    matches.sort(key=lambda info: quality_rank(info.quality_name), reverse=True)
    return matches


def _notify(owner_sim_info, text):
    DialogHelper.create_notification(
        title=DialogHelper.get_raw_text(MOD_NAME),
        text=DialogHelper.get_raw_text(text),
    ).show_dialog()


class HandOverCustomOrderInteraction(ImmediateSuperInteraction):

    @classmethod
    def _test(cls, target, context, **kwargs):
        with guard("HandOverCustomOrder._test"):
            actor = context.sim
            if actor is None or target is None or not getattr(target, "is_sim", False):
                return TestResult(False, "Target is not a Sim")
            if not order_store.can_save:
                return TestResult(False, "Orders are unavailable in this save")
            if not pending_orders_between(actor.sim_id, target.sim_id):
                return TestResult(False, "No pending order for this customer")
            return TestResult.TRUE
        return TestResult(False, "Error while testing; see custom_orders.log")

    def _run_interaction_gen(self, timeline):
        with guard("HandOverCustomOrder.run"):
            _hand_over(self.sim, self.target)
        return True
        yield  # makes this a generator, as the game expects; never reached


def _hand_over(owner_sim, customer_sim):
    owner, customer = owner_sim.sim_info, customer_sim.sim_info
    orders = pending_orders_between(owner.sim_id, customer.sim_id)
    if not orders:
        return
    order = orders[0]  # the one due soonest
    item = find_item(order.item_key)
    item_name = item.name if item else order.item_key

    # The hourly check may not have run yet: past the limit, the customer has already given up.
    if (services.time_service().sim_now - DateAndTime(order.due_ticks)).in_hours() > GIVE_UP_HOURS:
        fail_order(order, "customer gave up before pickup")
        return

    matches = find_matching_items(owner_sim, order)
    if not matches:
        _notify(owner, "{} is waiting for a {}, but {} doesn't have one to hand over. "
                       "It needs to be a full platter in {}'s inventory."
                .format(customer.first_name, item_name, owner.first_name, owner.first_name))
        return
    chosen = matches[0]

    # 1. Take the item. If this fails, stop before any money moves.
    inventory = owner_sim.inventory_component
    if not inventory.try_remove_object_by_id(chosen.obj.id):
        _notify(owner, "Couldn't take the {} from the inventory, so nothing was charged.".format(item_name))
        return
    chosen.obj.destroy(source=owner_sim, cause="Custom order handed over")

    # 2. Work out timing and payment.
    now = services.time_service().sim_now
    hours_late = (now - DateAndTime(order.due_ticks)).in_hours()
    on_time = hours_late <= 0
    balance = order.price - order.deposit
    tip = 0
    if on_time and quality_rank(chosen.quality_name) >= quality_rank("Quality_Excellent"):
        tip = order.price * TIP_PERCENT // 100

    # 3. Get paid and record it.
    business = _get_owner_business(owner)
    if business is not None and balance + tip > 0:
        business.modify_funds(balance + tip, from_item_sold=False)
    order.status = "collected"

    # 4. Reputation, applied last: if it fails, the sale is already complete.
    excellent = quality_rank(chosen.quality_name) >= quality_rank("Quality_Excellent")
    wanted = points_for_pickup(hours_late, excellent)
    applied = 0
    with guard("reputation for order #{}".format(order.order_id)):
        applied = apply_to_order(order, business, wanted)

    if on_time:
        timing = "on time"
    else:
        days_late = int(hours_late // 24) + 1
        timing = "{} day{} late".format(days_late, "" if days_late == 1 else "s")
    tip_text = " plus a \u00a7{} tip".format(tip) if tip else ""
    _notify(owner, "{} picked up the {} ({}) and paid the remaining \u00a7{}{}.{}"
            .format(customer.first_name, item_name, timing, balance, tip_text, describe(applied, wanted)))


def _get_owner_business(owner_sim_info):
    tracker = services.business_service().get_business_tracker_for_household(
        owner_sim_info.household_id, BusinessType.SMALL_BUSINESS)
    if tracker is None:
        return None
    return tracker.get_business_manager_for_sim(owner_sim_info.sim_id)
