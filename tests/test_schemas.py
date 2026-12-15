import pytest
from pydantic import ValidationError

from app.schemas import TaskFilters, unique_ids


@pytest.mark.parametrize("ids", [[1, 1], [1, 2, 1]])
def test_duplicate_members(ids):
    with pytest.raises(ValueError, match="Участник указан дважды"):
        unique_ids(ids)


@pytest.mark.parametrize(
    "value", ["2026-02-29", "01.01.2026", "2026-01-01T12:00:00"]
)
def test_invalid_date(value):
    with pytest.raises(ValidationError):
        TaskFilters(date=value)
