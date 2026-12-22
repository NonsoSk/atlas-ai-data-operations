"""Poststratified descriptive accuracy for the frozen probability sample."""
from scipy.stats import hypergeom


def _first(low, high, predicate):
    while low < high:
        mid = (low + high) // 2
        if predicate(mid):
            high = mid
        else:
            low = mid + 1
    return low


def domain_estimate(strata, confidence=0.95):
    """Each tuple is domain, frame size, selected count, completed count, correct."""
    strata = list(strata)
    population = sum(row[1] for row in strata)
    result = dict(method="Domain poststratification conditional on sample allocation; simultaneous exact finite-population intervals",
                  confidence=confidence, population=population, domains=[], accuracy=None, interval=None)
    if not population:
        return result
    if not 0 < confidence < 1:
        raise ValueError("Confidence must be between zero and one.")
    tail = (1 - confidence) / (2 * len(strata))
    lower = upper = weighted = 0
    estimate_available = True
    complete = True
    for domain, total, selected, n, correct in strata:
        if not 0 <= correct <= n <= selected <= total or total <= 0:
            raise ValueError("Invalid frozen domain audit counts.")
        weight = total / population
        complete &= selected == n
        estimate_available &= n > 0
        if n == total:
            lo = hi = correct
        elif n == 0 or selected != n:
            lo, hi = 0, total
        else:
            max_correct = total - n + correct
            lo = _first(correct, max_correct, lambda k: hypergeom.sf(correct - 1, total, k, n) >= tail)
            hi = _first(correct, max_correct + 1, lambda k: hypergeom.cdf(correct, total, k, n) < tail) - 1
        lower += lo
        upper += hi
        if n:
            weighted += weight * correct / n
        result["domains"].append(dict(domain_id=domain, population=total, weight=weight, selected=selected,
                                      audited=n, correct=correct, interval=[lo / total, hi / total]))
    if complete:
        result["interval"] = [lower / population, upper / population]
        if estimate_available:
            result["accuracy"] = weighted
    return result


def release_domain_report(conn, release_id):
    rows = conn.execute("""SELECT domain_id, count(*), sum(selected),
        count(CASE WHEN selected=1 THEN correct END),
        sum(CASE WHEN selected=1 THEN coalesce(correct,0) ELSE 0 END)
        FROM op_items WHERE release_id=? GROUP BY domain_id ORDER BY domain_id""", (release_id,))
    return domain_estimate(rows)
