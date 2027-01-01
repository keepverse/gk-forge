"""Tests for seedsmith.adapters.actions (spec-corpus-loader.md, module A-C1).

    python -m pytest gk-forge/tools/seedsmith/tests/test_actions_adapter.py -v

Structural tests only (KindSpecs, closed vocabularies, registries, dimensions/legal_combinations) —
the load algorithm itself (Corpus.load wiring, findings, edges) is covered separately in
test_corpus_loader.py, mirroring the split test_items_adapter.py / test_corpus.py already use.
"""
from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from seedsmith.adapters.actions import ActionsAdapter  # noqa: E402
from seedsmith.adapters.actions.kinds import KINDS  # noqa: E402
from seedsmith.adapters.actions.vocab import (  # noqa: E402
    ACTION_KINDS, AREA_SHAPES, CATEGORIES, PAIRING_ROLES, RELATIONS, SCOPES, STATUSES, TAGS,
    TARGET_MODES, load_accepted_family_ids, load_family_ids, load_family_map_keys,
)
from seedsmith.adapters.registry import known_adapter_names, resolve_adapter  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[3]

# `REPO_ROOT`-relative joins below ask which repository actually carries the path. A prefix-keyed
# rewrite is wrong: `data`, `data/seed` and `data/seed/creatures` all resolve back to gk-forge,
# because nearest-match-wins and gk-forge owns its own generator inputs. `or REPO_ROOT` is
# load-bearing - `owning_base` returns None for a path no repository carries, where
# `content_root()` would RAISE.

from seedsmith.workspace_roots import owning_base  # noqa: E402


def _owned(relative: str) -> "Path":
    """The repository carrying `relative`, joined to it; this one when none carries it."""
    return (owning_base(relative, REPO_ROOT) or REPO_ROOT) / relative


class RegistryWiringTests(unittest.TestCase):
    """Acceptance #5."""

    def test_actions_is_registered(self) -> None:
        self.assertIn("actions", known_adapter_names())

    def test_resolve_adapter_returns_the_adapter(self) -> None:
        self.assertIsInstance(resolve_adapter("actions"), ActionsAdapter)


class KindSpecTests(unittest.TestCase):
    """Acceptance #6b — every one of the ten kinds carries its OWN id_pattern, never one shared
    `action.`-only pattern (the spec's own F-correction)."""

    def test_ten_kinds(self) -> None:
        # The count is fully implied by the set equality below -- never pinned separately
        # (population-pin SE3.5, 2026-09-20).
        self.assertEqual({k.kind for k in KINDS}, {
            "action-seed", "action-brief", "action-reject", "action-review", "action-coverage",
            "action-innate", "action-type-weights", "action-role-lean",
            "action-characteristic-pool", "action-config",
        })

    def test_every_kind_except_config_has_its_own_id_pattern(self) -> None:
        for kind_spec in KINDS:
            if kind_spec.kind == "action-config":
                self.assertIsNone(kind_spec.id_pattern)
            else:
                self.assertIsNotNone(kind_spec.id_pattern, kind_spec.kind)

    def test_id_patterns_are_pairwise_distinct(self) -> None:
        patterns = [k.id_pattern.pattern for k in KINDS if k.id_pattern is not None]
        self.assertEqual(len(patterns), len(set(patterns)))

    def test_action_seed_ids_do_not_match_the_other_kinds_patterns(self) -> None:
        # The exact defect the F-correction fixes: a brief id, an innate pick id, a weights row id
        # must NOT be swallowed by action-seed's own pattern (and vice versa).
        action_seed = next(k for k in KINDS if k.kind == "action-seed")
        other_ids = {
            "action-brief": "brief.species.cherrybomb.002",
            "action-type-weights": "weights.species.cherrybomb",
            "action-role-lean": "lean.cherrybomb",
            "action-coverage": "cell.species.attack.5-10.enabler",
            "action-innate": "innate.cherrybomb",
        }
        for kind, sample_id in other_ids.items():
            with self.subTest(kind=kind):
                self.assertIsNone(action_seed.id_pattern.match(sample_id))
                own_pattern = next(k for k in KINDS if k.kind == kind).id_pattern
                self.assertIsNotNone(own_pattern.match(sample_id))

    def test_action_seed_schema_matches_spec_step_4_exactly(self) -> None:
        action_seed = next(k for k in KINDS if k.kind == "action-seed")
        self.assertEqual(action_seed.required, {
            "id", "scope", "category", "rungBand", "targetMode", "relation", "atomFamilies",
            "pairingRole",
        })
        # `description` was added here on 2026-09-08 (`seedsmith-content-standard`,
        # `content-completeness-actions`, Task 8) and RETIRED on 2026-10-05. The widening was
        # additive and legitimate while it lived, and it is now subtracted, because nothing read it:
        # `ActionRow` carries `DescriptionKey` and no `Description`, `ActionCorpusBriefJson.Parse`
        # parses `descriptionKey` and no `description` element, and the sentence a player reads
        # resolves through `ItemCard.GrantedActionLines` -> `LookupString(a.DescriptionKey)` against
        # gk-content's display catalog. `descriptionKey` is untouched and still required there. The
        # set below is still pinned EXACTLY, not loosened to a subset check -- a future re-add of
        # any field fails this line, which is the point of a transcription of §3 step 4.
        self.assertEqual(action_seed.optional, {
            "scopeKey", "areaShape", "tags", "kindHint", "structureAxes", "pairedPayoffFamily",
            "motifsUsed", "name",
        })
        # Redundant with the exact pin above — which fires first — and kept deliberately for the one
        # case the pin cannot cover: if a future edit ever "fixes" a schema drift by weakening this
        # to a subset check, the subset check would accept a returning `description` silently, and
        # this line is what still fails, with a message naming the retirement. Mutated to confirm it
        # can fail; not a second, independent contract.
        self.assertNotIn("description", action_seed.optional,
                         "`description` was retired 2026-10-05 — it has no reader anywhere; prose "
                         "belongs to gk-content, resolved through `descriptionKey`")
        self.assertEqual(action_seed.reference_fields, {"atomFamilies", "pairedPayoffFamily", "scopeKey"})

    def test_action_seed_sample_ids_match_its_own_pattern(self) -> None:
        action_seed = next(k for k in KINDS if k.kind == "action-seed")
        for sample in ("action.general.0001", "action.family.cherry.001", "action.species.cherrybomb.001"):
            with self.subTest(sample=sample):
                self.assertIsNotNone(action_seed.id_pattern.match(sample))




class FamilyAndPairingVocabularyTests(unittest.TestCase):
    """The two data-derived (not C#-derived) vocabularies §2's "DECIDED" section adds."""

    def test_atom_family_count_tracks_the_live_corpus(self) -> None:
        # A JOIN to the live affix-family corpus, never a pinned count — the owner's item seed
        # commits grow it as content ships (validation-ssot.md). nodegen's own
        # test_nodegen_vocab sentinel tracks the same source, so the two stay in step.
        # AC-F1 (2026-09-24): the ADAPTER's accepted namespace is the affix families PLUS the fx
        # effect families (a committed row may name either); the GENERATOR pool `load_family_ids`
        # stays affix-only. Assert the registry equals the accepted union, never re-derive it.
        regs = ActionsAdapter().registries()
        self.assertEqual(regs.vocabularies["atomFamily"], load_accepted_family_ids())
        print(f"atom families (accepted namespace): {len(regs.vocabularies['atomFamily'])}")

    def test_pairing_keys_match_the_live_pairings_file(self) -> None:
        pairings_path = _owned("data/seed/actions/pairings.json")
        doc = json.loads(pairings_path.read_text(encoding="utf-8"))
        regs = ActionsAdapter().registries()
        self.assertEqual(regs.vocabularies["pairingKey"], frozenset(doc.keys()))

    def test_family_map_keys_are_exactly_the_live_family_map(self) -> None:
        # The vocabulary IS the live `family-map.json` family values. That map is a population
        # derived from the species roster (it grows per shipped species), so its size is a reading —
        # the contract is the join to the loader, never a pinned 242 (validation-ssot.md).
        regs = ActionsAdapter().registries()
        self.assertEqual(regs.vocabularies["familyMapKey"], load_family_map_keys())
        for family_id in regs.vocabularies["familyMapKey"]:
            self.assertTrue(family_id and isinstance(family_id, str))
        print(f"familyMapKey: {len(regs.vocabularies['familyMapKey'])} family ids")


class LegalCombinationsTests(unittest.TestCase):
    """base.py's own trap: a `LegalityFn` returning True unconditionally silently disables the
    check. `areaShape` is real-rule-not-invented-example: `ActionTargetSpec.Shape` is documented
    `Area`-only (`ActionTargetSpec.cs:86`)."""

    def setUp(self) -> None:
        self.legal = ActionsAdapter().legal_combinations()

    def test_area_shape_illegal_outside_area_target_mode(self) -> None:
        self.assertFalse(self.legal("targetMode", "single", "areaShape", "row"))

    def test_area_shape_legal_under_area_target_mode(self) -> None:
        self.assertTrue(self.legal("targetMode", "area", "areaShape", "row"))

    def test_unrelated_pairs_are_legal(self) -> None:
        self.assertTrue(self.legal("category", "attack", "relation", "enemy"))


class ChannelsTests(unittest.TestCase):
    def test_no_channels_seeds_carry_no_magnitude(self) -> None:
        # Constraint 1: an atom names a POOL; a generated action-seed carries no number at all.
        self.assertEqual(ActionsAdapter().channels(), [])


if __name__ == "__main__":
    unittest.main()
