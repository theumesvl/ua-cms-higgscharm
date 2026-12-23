"""Helpers of notebooks/utilities (analysis/postprocess/notebook_tools.py)."""
import hist
import numpy as np

from analysis.postprocess import notebook_tools as nt


def make(variations, content):
    """x (2 bins) x flavour x variation; content[variation] = weight of the filled bins"""
    h = hist.Hist(
        hist.axis.Regular(2, 0, 2, name="x"),
        hist.axis.IntCategory([0, 4, 5], name="flavour"),
        hist.axis.StrCategory([], name="variation", growth=True),
        storage=hist.storage.Weight(),
    )
    for v in variations:
        h.fill(x=[0.5, 1.5, 5.0], flavour=[0, 4, 5], variation=v, weight=content[v])
    return h


def value(h, variation):
    return h[{"variation": variation}].sum(flow=True).value


def test_sort_keeps_every_variation_with_its_label():
    # a 3-cycle: applying the inverse permutation (the old notebook) would fail here
    content = {"bUp": 2.0, "nominal": 1.0, "aUp": 3.0}
    h = make(["bUp", "nominal", "aUp"], content)
    ordered, changed = nt.sort_histogram_axes(h)
    assert changed
    assert list(ordered.axes["variation"]) == ["nominal", "aUp", "bUp"]
    for v in content:
        assert np.array_equal(h[{"variation": v}].view(flow=True),
                              ordered[{"variation": v}].view(flow=True))
    assert nt.sort_histogram_axes(ordered) == (ordered, False)


def test_sum_eras_uses_nominal_for_a_missing_variation():
    a = make(["nominal", "s22Up"], {"nominal": 1.0, "s22Up": 2.0})
    b = make(["s23Up", "nominal"], {"nominal": 10.0, "s23Up": 20.0})
    total = nt.sum_eras([a, b])
    assert value(total, "nominal") == 3 * 11
    assert value(total, "s22Up") == 3 * (2 + 10)
    assert value(total, "s23Up") == 3 * (1 + 20)


def test_tag_efficiency_counts_the_same_flavour():
    edges = (np.linspace(0, 1, 3), np.linspace(0, 1, 3))
    c = np.zeros((4, 4))
    c[2, 2], c[1, 1] = 3.0, 1.0  # passes both cuts / fails both
    light = np.zeros((4, 4))
    light[1, 1] = 5.0
    eff, used = nt.tag_efficiency({"c": c, "light": light}, edges, 0.45, 0.5)
    assert used == (0.5, 0.5)
    assert eff == {"c": 0.75, "light": 0.0}


def test_top_norm_factor():
    def process(yield_):
        return {"n": make(["nominal"], {"nominal": yield_ / 3})}

    processed = {"Data": process(120.0), "tt": process(80.0),
                 "Single Top": process(20.0), "DY+Jets": process(10.0)}
    factor, error, _ = nt.top_norm_factor(processed)
    assert np.isclose(factor, 1.1)
    assert error > 0
