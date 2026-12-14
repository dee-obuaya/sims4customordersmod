"""
Phase 0 test: can our script read the small business star rating?

In-game, open the cheat console (Ctrl+Shift+C) and type:
    customorders.rating
"""
import services
import sims4.commands
from business.business_enums import BusinessType


def _find_business_for_sim(tracker, sim_info):
    """Ask the tracker for this Sim's business. Returns (manager, how) or (None, None).
    We don't know yet whether the game expects a sim_id or a sim_info, so try both."""
    for label, arg in (("sim_id", sim_info.sim_id), ("sim_info", sim_info)):
        try:
            manager = tracker.get_business_manager_for_sim(arg)
        except Exception:
            continue
        if manager is not None:
            return manager, label
    return None, None


@sims4.commands.Command("customorders.rating", command_type=sims4.commands.CommandType.Live)
def _show_business_rating(_connection=None):
    output = sims4.commands.CheatOutput(_connection)
    business_service = services.business_service()

    # 1. The business on the lot we're standing on, if any
    lot_manager = business_service.get_business_manager_for_zone()
    if lot_manager is None:
        output("This lot: no business attached.")
    else:
        output("This lot: business type {}, rating {} stars".format(
            lot_manager.business_type, lot_manager.get_star_rating()))

    # 2. Each Sim in the active household, looked up through the small business tracker
    household = services.active_household()
    tracker = business_service.get_business_tracker_for_household(
        household.id, BusinessType.SMALL_BUSINESS)
    if tracker is None:
        output("No small business tracker for this household.")
        return

    found_any = False
    for sim_info in household.sim_info_gen():
        manager, how = _find_business_for_sim(tracker, sim_info)
        if manager is None:
            continue
        found_any = True
        output("{}'s business: rating {} stars (hidden score {:.1f}), open: {} (found by {})".format(
            sim_info.full_name, manager.get_star_rating(), getattr(manager, "_star_rating_value", -1),
            manager.is_open, how))
    if not found_any:
        output("No Sim in this household has a small business.")