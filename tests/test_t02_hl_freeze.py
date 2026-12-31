import ast
import copy

from experiments.t02_hl.run import DEV, SIZES, draw, source
from experiments.t02_hl.seal import choose


def test_disjoint_public_namespaces():
    prev = set()
    for name, size in SIZES.items():
        ids = draw(name, 0)
        assert ids == draw(name, 0)
        assert len(set(ids)) == size
        assert prev.isdisjoint(ids)
        prev.update(ids)


def test_tuning_changes_only_top_level_numbers():
    def signature(v):
        tree = ast.parse(source(v))
        for node in tree.body:
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant):
                assert type(node.value.value) in (int, float)
                node.value.value = None
        return ast.dump(tree)

    h0 = signature("h0")
    assert {signature(v) for v in DEV if v.startswith("b")} == {h0}
    assert len({source(v) for v in DEV[:5]}) == 5


def test_preregistered_order():
    base = dict(violations=0, worst=10, successes=85, steps=39070)
    stats = {v: copy.copy(base) for v in DEV}
    assert choose(stats) == dict(A="h0", B="h0", C="h0")
    stats["b1"].update(worst=13, successes=91, violations=1)
    stats["b2"].update(worst=12, successes=86)
    stats["b3"].update(worst=11, successes=88)
    stats["b4"].update(worst=12, successes=86, steps=39069)
    stats["h1"].update(successes=86)
    stats["h2"].update(successes=87, steps=50000)
    assert choose(stats) == dict(A="h0", B="b4", C="h2")
