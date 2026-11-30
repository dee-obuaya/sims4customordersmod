"""
Does a baked item count as what the customer ordered?

Pure Python, no game imports: it works on the item's recipe tuning name and
tag names, so it can be tested outside the game. The game-side code reads
those from the object and passes them in.

An item matches a rule when:
  - it has every tag in `require_tags` (e.g. Food_Multi: a full platter), and
  - it has any tag in `any_tags`, OR its recipe name contains one of
    `name_keywords` (a fallback for custom content that lacks the right tags).
Keywords are deliberately specific: "cake" alone would also match pancakes.
"""


class MatchRule:
    def __init__(self, any_tags=(), name_keywords=(), require_tags=("Food_Multi",)):
        self.any_tags = frozenset(any_tags)
        self.name_keywords = tuple(k.lower() for k in name_keywords)
        self.require_tags = frozenset(require_tags)

    def matches(self, recipe_name, tag_names):
        tags = set(tag_names)
        if not self.require_tags.issubset(tags):
            return False
        if self.any_tags & tags:
            return True
        name = (recipe_name or "").lower()
        return any(keyword in name for keyword in self.name_keywords)


# Quality states as the game names them, lowest first. Unknown states rank as -1.
QUALITY_ORDER = ("Quality_Poor", "Quality_Normal", "Quality_Good", "Quality_Excellent", "Quality_Outstanding")


def quality_rank(quality_state_name):
    try:
        return QUALITY_ORDER.index(quality_state_name)
    except ValueError:
        return -1
