from collections import Counter

from baselines.revision_0015_seed import CATEGORIES, GRANTS, MODERATION_POLICY, PERMISSIONS, ROLES, TECHNOLOGIES, technology_slug
from scripts.schema_inventory import seed_inventory


def expected_seed():
    technologies = []
    for kind, names in TECHNOLOGIES:
        for name in names:
            technologies.append((name, technology_slug(name), kind, len(technologies)))
    return {
        "roles": list(ROLES),
        "permissions": list(PERMISSIONS),
        "grants": sorted(GRANTS),
        "categories": sorted((name, slug, order) for order, (name, slug) in enumerate(CATEGORIES)),
        "technologies": sorted(technologies, key=lambda row: row[1]),
        "moderation_policy": [(MODERATION_POLICY["id"], MODERATION_POLICY["intake_enabled"], MODERATION_POLICY["reports_per_hour"])],
    }


def seed_differences(connection, exact=False):
    expected = expected_seed()
    observed = seed_inventory(connection)
    differences = []
    for key in expected:
        required = Counter(tuple(row) for row in expected[key])
        present = Counter(tuple(row) for row in observed[key])
        missing = sorted((required - present).elements())
        extra = sorted((present - required).elements()) if exact else []
        if missing or extra:
            differences.append({"seed": key, "missing_required": missing, "unexpected": extra})
    return differences
