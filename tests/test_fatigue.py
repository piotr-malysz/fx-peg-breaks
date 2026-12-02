import numpy as np

from pegbreaks.fatigue import StreamingRainflow, batch_damage


def test_matches_astm_rainflow():
    rng = np.random.default_rng(0)
    for seed in range(20):
        path = np.cumsum(rng.standard_normal(800) * 0.004)
        for m in (1, 2, 3):
            ref, mine, full_ref, full_mine = batch_damage(path, gate=0.005, m=m)
            # four-point and ASTM three-point counting agree on full cycles; they split the residue differently
            # ASTM can close one more cycle out of what the four-point method keeps in the residue
            assert len(full_ref) - len(full_mine) in (0, 1)
            missing = list(full_ref)
            for r in full_mine:
                j = int(np.argmin(np.abs(np.array(missing) - r)))
                assert abs(missing[j] - r) < 1e-12
                missing.pop(j)
            assert abs(ref - mine) / ref < 0.02, (seed, m, ref, mine)


def test_no_lookahead():
    rng = np.random.default_rng(1)
    path = np.cumsum(rng.standard_normal(500) * 0.004)
    sr = StreamingRainflow(0.005, ms=(2,))
    d_stream = []
    for v in path:
        sr.update(v)
        d_stream.append(sr.damage()[2])
    for t in (50, 200, 499):
        sr2 = StreamingRainflow(0.005, ms=(2,))
        for v in path[:t + 1]:
            sr2.update(v)
        assert np.isclose(sr2.damage()[2], d_stream[t])


def test_flat_path_has_no_damage():
    sr = StreamingRainflow(0.005, ms=(2,))
    for v in np.full(300, 1.0) + np.random.default_rng(2).standard_normal(300) * 1e-4:
        sr.update(v)
    assert sr.damage()[2] < 1e-3


def test_sequence_variant_order_dependent():
    a = StreamingRainflow(0.001, ms=(2,), betas=(0.5,)); a.seq_m = 2
    b = StreamingRainflow(0.001, ms=(2,), betas=(0.5,)); b.seq_m = 2
    for r in (0.002, 0.002, 0.006):
        a._close(r)
    for r in (0.006, 0.002, 0.002):
        b._close(r)
    assert np.isclose(a.closed[2], b.closed[2])
    assert not np.isclose(a.seq[0.5], b.seq[0.5])


def test_multiplicative_form_is_order_free():
    """The D += d (1 + beta D) rule used in the drafts gives the same damage in any order."""
    def run(ds, beta=0.5):
        D = 0.0
        for d in ds:
            D += d * (1 + beta * D)
        return D
    assert np.isclose(run([1, 1, 9]), run([9, 1, 1]))
