from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def fixture_bytes():
    def _ler(rel: str) -> bytes:
        return (FIXTURES / rel).read_bytes()

    return _ler
