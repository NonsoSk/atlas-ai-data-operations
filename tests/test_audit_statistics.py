from atlas.audit_statistics import domain_estimate
from scipy.stats import hypergeom


def test_design_weights_and_incomplete_samples():
    rows = [(1, 90, 3, 3, 0), (2, 10, 9, 9, 9)]
    result = domain_estimate(rows)
    assert result["accuracy"] == 0.1
    assert result["interval"][0] <= 0.1 <= result["interval"][1]
    assert domain_estimate([(1, 10, 5, 4, 3)])["interval"] is None
    unsampled = domain_estimate([(1, 1, 1, 1, 1), (2, 1, 0, 0, 0)])
    assert unsampled["accuracy"] is None and unsampled["interval"] == [0.5, 1]
    assert domain_estimate([(1, 4, 4, 4, 3)])["interval"] == [0.75, 0.75]


def test_exact_interval_coverage_over_all_true_counts():
    total, sample = 19, 7
    intervals = [domain_estimate([(1, total, sample, sample, k)])["interval"] for k in range(sample+1)]
    for truth in range(total+1):
        coverage = sum(hypergeom.pmf(k, total, truth, sample) for k, (lo, hi) in enumerate(intervals)
                       if lo <= truth / total <= hi)
        assert coverage >= 0.95 - 1e-12
