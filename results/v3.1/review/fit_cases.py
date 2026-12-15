"""Check labeled fit pairs across development seeds without querying a model."""

from itertools import product

from swarm.v3.model_stations import CASES, DEVELOPMENT_SEEDS, scenario
from tests.test_v3_station_admission import _possible


def check():
    count = 0
    for seed, station, case, swap in product(
        DEVELOPMENT_SEEDS, ("fine", "parallel", "coarse"), range(CASES), (0, 1)
    ):
        trial = scenario(seed, station, case, swap)
        target = next(row for row in trial.view["public"] if row[0] == trial.work["target"])
        possible = [row[0] for row in trial.view["held"] if _possible(row, target)]
        if possible != [trial.work["source"]]:
            raise ValueError((seed, station, case, swap, possible, trial.work))
        count += 1
    return count


if __name__ == "__main__":
    print(check())
