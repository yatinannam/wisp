import math

from tools.targets import AROUND, SIZES, Round, summary


def test_a_round_counts_time_and_wrong_clicks():
    turn, now = Round((500, 500), 300), 10.0
    seen = []
    while turn.target:
        x, y, size = turn.target
        if turn.at % (AROUND + 1) == 3:
            assert not turn.click(x + size, y, now)
        now += 1.5
        assert turn.click(x + size * 0.4, y, now)
        seen.append((x, y))
    assert len(turn.hits) == AROUND * len(SIZES)  # the first of each size only starts the clock
    assert summary(turn.hits) == {size: (1.5, 100 / AROUND) for size in SIZES}
    assert min(math.dist(a, b) for a, b in zip(seen[:AROUND], seen[1:])) > 500  # always across the ring


def test_wrong_clicks_before_the_clock_starts_do_not_count():
    turn = Round((500, 500), 300, sizes=(64,))
    turn.click(0, 0, 0.0)
    for i in range(AROUND + 1):
        turn.click(*turn.target[:2], float(i))
    assert sum(h["misses"] for h in turn.hits) == 0
