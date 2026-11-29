"""Shared fixtures: synthetic resume PDFs + ground-truth labels.

Any test that takes a ``resume_id`` argument is parametrized over every
fixture id. ``resume_fixtures`` (session-scoped) regenerates the PDFs with
tests/fixtures/make_fixtures.py if any are missing.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def _load_generator():
    spec = importlib.util.spec_from_file_location("make_fixtures", FIXTURES_DIR / "make_fixtures.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


make_fixtures = _load_generator()
RESUME_IDS: tuple[str, ...] = make_fixtures.RESUME_IDS


def pytest_generate_tests(metafunc):
    if "resume_id" in metafunc.fixturenames:
        metafunc.parametrize("resume_id", RESUME_IDS)


@pytest.fixture(scope="session")
def resume_fixtures() -> dict[str, tuple[bytes, dict]]:
    """{id: (pdf_bytes, expected_json)} for every synthetic resume."""
    if make_fixtures.fixtures_missing(FIXTURES_DIR):
        make_fixtures.generate(FIXTURES_DIR)
    return {
        rid: (
            (FIXTURES_DIR / "resumes" / f"{rid}.pdf").read_bytes(),
            json.loads((FIXTURES_DIR / "expected" / f"{rid}.json").read_text(encoding="utf-8")),
        )
        for rid in RESUME_IDS
    }
