"""Read what our matching needs from a game object: recipe name, tag names, quality."""


class ItemInfo:
    def __init__(self, obj, recipe_name, tag_names, quality_name):
        self.obj = obj
        self.recipe_name = recipe_name
        self.tag_names = tag_names
        self.quality_name = quality_name


def read_item(obj):
    """Returns ItemInfo for a crafted item, or None for anything that isn't crafted."""
    get_process = getattr(obj, "get_crafting_process", None)
    if get_process is None:
        return None
    process = get_process()
    recipe = getattr(process, "recipe", None) if process is not None else None
    if recipe is None:
        return None
    import tag
    tag_names = set()
    for value in obj.get_tags():
        try:
            tag_names.add(tag.Tag(value).name)
        except Exception:
            pass  # unnamed tags (e.g. from other mods) can't match our rules anyway
    quality_name = None
    from crafting.crafting_tunable import CraftingTuning
    quality_state = CraftingTuning.QUALITY_STATE
    if obj.has_state(quality_state):
        quality_name = getattr(obj.get_state(quality_state), "__name__", None)
    return ItemInfo(obj, recipe.__name__, tag_names, quality_name)
