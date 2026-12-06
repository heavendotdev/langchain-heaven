"""Track assertions in langchain-tests 1.2.0 that predate Deep Agents 0.7.45."""

from importlib.metadata import version

import pytest

_LEGACY_EXPECTATIONS = {
    "test_write_existing_file_fails": "Deep Agents write replaces existing files.",
    "test_glob_with_directories": "Deep Agents glob returns regular files.",
    "test_glob": "Deep Agents returns absolute paths for permission checks.",
    "test_glob_basic_pattern": "Deep Agents returns absolute paths for permission checks.",
    "test_glob_hidden_files_explicitly": "Deep Agents returns absolute paths for permission checks.",
    "test_glob_with_character_class": "Deep Agents returns absolute paths for permission checks.",
    "test_glob_with_question_mark": "Deep Agents returns absolute paths for permission checks.",
}


def pytest_collection_modifyitems(items):
    if (version("langchain-tests"), version("deepagents")) != ("1.2.0", "0.7.45"):
        return
    for item in items:
        reason = _LEGACY_EXPECTATIONS.get(item.name)
        if item.cls and item.cls.__name__ == "TestHeavenStandard" and reason:
            item.add_marker(
                pytest.mark.xfail(reason=reason, raises=AssertionError, strict=True)
            )
