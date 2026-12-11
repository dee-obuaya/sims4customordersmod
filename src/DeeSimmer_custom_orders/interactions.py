"""
"Ask About Custom Orders": the owner clicks a customer, the customer asks
for something, and the player accepts or declines.

The interaction class is referenced by our XML tuning; Lot51 Core's
TuningInjector adds it to Sims, so no game files are overridden.
"""
import services
import sims4.resources
from business.business_enums import BusinessType
from date_and_time import create_time_span
from event_testing.results import TestResult
from interactions.base.immediate_interaction import ImmediateSuperInteraction
from sims4.localization import LocalizationHelperTuning
from ui.ui_dialog import UiDialogOkCancel

from .pickup import pending_orders_between
from .profiles import BAKERY, generate_request
from .safety import guard
from .storage import order_store

# Our "Accept Custom Orders" business activity (ClubInteractionGroup tuning)
ACCEPT_ORDERS_ACTIVITY_ID = 15552207156421105321
DEPOSIT_PERCENT = 30  # Standard preset; becomes a setting later


def _get_accept_orders_activity():
    manager = services.get_instance_manager(sims4.resources.Types.CLUB_INTERACTION_GROUP)
    return manager.get(ACCEPT_ORDERS_ACTIVITY_ID)


def get_order_taking_business(owner_sim_info):
    """The business on this lot, if it's this Sim's, open, and accepts custom orders."""
    manager = services.business_service().get_business_manager_for_zone()
    if manager is None or manager.business_type != BusinessType.SMALL_BUSINESS:
        return None
    if manager.owner_sim_id != owner_sim_info.sim_id or not manager.is_open:
        return None
    activity = _get_accept_orders_activity()
    if activity is None:
        return None  # our .package is missing
    rules = getattr(manager, "customer_rules", None) or ()
    if not any(getattr(rule, "action", None) is activity for rule in rules):
        return None
    return manager


def is_valid_customer(sim_info, owner_sim_info):
    if sim_info is None or sim_info.sim_id == owner_sim_info.sim_id:
        return False
    household = sim_info.household
    if household is None or getattr(household, "hidden", False):
        return False  # e.g. the placeholder Sim in a storage household
    if household.id == owner_sim_info.household_id:
        return False
    return getattr(sim_info, "is_teen_or_older", True)


def _text(text):
    return lambda *_, **__: LocalizationHelperTuning.get_raw_text(text)


class AskAboutCustomOrdersInteraction(ImmediateSuperInteraction):

    @classmethod
    def _test(cls, target, context, **kwargs):
        with guard("AskAboutCustomOrders._test"):
            actor = context.sim
            if actor is None or target is None or not getattr(target, "is_sim", False):
                return TestResult(False, "Target is not a Sim")
            if not order_store.can_save:
                return TestResult(False, "Orders are unavailable in this save")
            if get_order_taking_business(actor.sim_info) is None:
                return TestResult(False, "No open business here that accepts custom orders")
            if not is_valid_customer(target.sim_info, actor.sim_info):
                return TestResult(False, "Not a possible customer")
            if pending_orders_between(actor.sim_id, target.sim_id):
                # One open order per customer: avoids confusing pickups and stops
                # repeated asking from farming deposits.
                return TestResult(False, "This customer already has an order in progress")
            return TestResult.TRUE
        return TestResult(False, "Error while testing; see custom_orders.log")

    def _run_interaction_gen(self, timeline):
        with guard("AskAboutCustomOrders.run"):
            owner = self.sim.sim_info
            customer = self.target.sim_info
            business = get_order_taking_business(owner)
            if business is None:
                return True
            request = generate_request(BAKERY, DEPOSIT_PERCENT)
            _show_request_dialog(owner, customer, business, request)
        return True
        yield  # makes this a generator, as the game expects; never reached


def _show_request_dialog(owner, customer, business, request):
    days_text = "1 day" if request.days == 1 else "{} days".format(request.days)
    description = (
        "{name} would like a {item}, ready in {days}.\n\n"
        "Price: \u00a7{price}\nDeposit paid now: \u00a7{deposit}"
    ).format(name=customer.first_name, item=request.item.name, days=days_text,
             price=request.price, deposit=request.deposit)

    dialog = UiDialogOkCancel.TunableFactory().default(
        owner,
        title=_text("Custom Order Request"),
        text=_text(description),
        text_ok=_text("Accept"),
        text_cancel=_text("Decline"),
    )

    def on_response(dialog):
        with guard("AskAboutCustomOrders.response"):
            if dialog.accepted:
                _accept(owner, customer, business, request)
            # Declining: nothing to save. Reputation effects come later.

    dialog.add_listener(on_response)
    dialog.show_dialog()


def _accept(owner, customer, business, request):
    now = services.time_service().sim_now
    order = order_store.add_order(
        owner_sim_id=owner.sim_id,
        customer_sim_id=customer.sim_id,
        item_key=request.item.key,
        quality_required=0,
        price=request.price,
        deposit=request.deposit,
        created_ticks=now.absolute_ticks(),
        due_ticks=(now + create_time_span(days=request.days)).absolute_ticks(),
        channel="walk_in",
        status="pending",
    )
    if request.deposit > 0:
        business.modify_funds(request.deposit, from_item_sold=False)
