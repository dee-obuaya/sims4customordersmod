"""
Research command for the pickup step: what do baked items look like to the game?

In the cheat console (Ctrl+Shift+C), with baked items in your Sim's inventory:
    customorders.inspect_inventory
Prints each item's name, definition ID, recipe, quality and tags. Also written to
custom_orders.log, so long lists don't get cut off.
"""
import services
import sims4.commands

from .safety import guard

_logger = None


def set_logger(logger):
    global _logger
    _logger = logger


def _describe(obj):
    parts = ["{}".format(obj)]
    definition = getattr(obj, "definition", None)
    if definition is not None:
        parts.append("definition id {}".format(definition.id))
    try:
        process = obj.get_crafting_process()
        recipe = getattr(process, "recipe", None) if process is not None else None
        if recipe is not None:
            parts.append("recipe {} ({})".format(recipe.__name__, getattr(recipe, "guid64", "?")))
    except Exception as exc:
        parts.append("recipe unreadable: {}".format(exc))
    try:
        from crafting.crafting_tunable import CraftingTuning
        quality_state = CraftingTuning.QUALITY_STATE
        if obj.has_state(quality_state):
            parts.append("quality {}".format(getattr(obj.get_state(quality_state), "__name__", "?")))
    except Exception as exc:
        parts.append("quality unreadable: {}".format(exc))
    try:
        import tag
        names = []
        for value in sorted(obj.get_tags()):
            try:
                names.append(tag.Tag(value).name)
            except Exception:
                names.append(str(value))  # a tag the game's list doesn't name, e.g. from a mod
        parts.append("tags [{}]".format(", ".join(names)))
    except Exception as exc:
        parts.append("tags unreadable: {}".format(exc))
    stack = getattr(obj, "stack_count", None)
    if callable(stack):
        parts.append("stack {}".format(stack()))
    return " | ".join(parts)


@sims4.commands.Command("customorders.inspect_inventory", command_type=sims4.commands.CommandType.Live)
def _inspect_inventory(_connection=None):
    output = sims4.commands.CheatOutput(_connection)
    with guard("customorders.inspect_inventory"):
        sim = services.get_active_sim()
        inventory = getattr(sim, "inventory_component", None) if sim is not None else None
        if inventory is None:
            output("No active Sim inventory found.")
            return
        objects = list(inventory)
        output("{} item(s) in {}'s inventory:".format(len(objects), sim.sim_info.first_name))
        for obj in objects:
            line = _describe(obj)
            output(line)
            if _logger is not None:
                _logger.info("[inspect_inventory] " + line)