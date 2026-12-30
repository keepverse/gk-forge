"""seedsmith.adapters.fantasy — the fantasy pack's legion corpora (vertical slice).

Two kinds (`legion-unit`, `legion-action`), two dimensions (`role`, `size`), no channels
(magnitudes come from the pack's tier bands resolved in gk-core, never from a model).
One real illegal combination: a double-wide unit may not be ranged — ranged legion units
are single-hex by pack rule, so the `False` branch of `legal_combinations` is exercised
by construction, not merely declared.
"""
from __future__ import annotations

from ..base import Dimension, KindSpec, RegistrySet

LEGION_UNIT = KindSpec(
    kind="legion-unit", directory="legion", namespace="legion-unit",
    required=frozenset({"id", "tier"}),
    optional=frozenset({"name", "role", "size", "flying", "basicAttack", "actions", "abilities", "artCreature"}),
)
LEGION_ACTION = KindSpec(
    kind="legion-action", directory="legion", namespace="legion-action",
    required=frozenset({"id"}),
    optional=frozenset({"name", "command", "delivery", "rangedFollowsUnitRole", "retaliation", "notes"}),
)

ROLE = Dimension(id="role", values=("melee", "ranged"), field="role",
                 applies_to=frozenset({"legion-unit"}))
SIZE = Dimension(id="size", values=("single", "double"), field="size",
                 applies_to=frozenset({"legion-unit"}))


def _legal(dim_a: str, value_a: str, dim_b: str, value_b: str) -> bool:
    pair = {(dim_a, value_a), (dim_b, value_b)}
    if pair == {("role", "ranged"), ("size", "double")}:
        return False
    return True


REGISTRIES = RegistrySet(
    vocabularies={
        "abilities": frozenset({
            "legion.charge-immunity",
            "legion.shooter",
            "legion.flying",
            "legion.extra-retaliation",
            "legion.jousting",
        }),
        # allocated partitions — Coverage/EmptyPartition diffs this against occupied ones
        "partitions": frozenset({"legion"}),
    },
    versions={"abilities": 1, "partitions": 1},
)


class FantasyAdapter:
    """Implements `SeedAdapter` structurally, like every other adapter."""

    def kinds(self) -> list[KindSpec]:
        return [LEGION_UNIT, LEGION_ACTION]

    def dimensions(self) -> list[Dimension]:
        return [ROLE, SIZE]

    def legal_combinations(self):
        return _legal

    def registries(self) -> RegistrySet:
        return REGISTRIES

    def channels(self) -> list:
        # No battle channels: legion magnitudes are pack tier bands resolved by the
        # gk-core consumer, so the numerics-dependent metrics report NOT_MEASURED
        # on this corpus rather than inventing a channel the pack does not declare.
        return []
