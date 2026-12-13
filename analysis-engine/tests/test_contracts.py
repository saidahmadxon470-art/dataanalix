import dataclasses

import pytest

from dataanalix_engine import Operation, OperationResult


class RowCount:
    name = "row_count"
    version = "1"

    def run(self, data, params):
        return OperationResult(self.name, self.version, {"rows": len(data)})


def test_an_implementation_satisfies_the_contract():
    operation = RowCount()

    assert isinstance(operation, Operation)
    assert operation.run([1, 2, 3], {}).values == {"rows": 3}


def test_results_are_immutable():
    result = OperationResult("row_count", "1", {"rows": 0})

    with pytest.raises(dataclasses.FrozenInstanceError):
        result.version = "2"
