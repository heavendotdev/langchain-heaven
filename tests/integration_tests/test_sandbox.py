import os
from uuid import uuid4

import pytest
from heaven import Heaven
from langchain_tests.integration_tests import SandboxIntegrationTests

from langchain_heaven import HeavenSandbox


@pytest.mark.filterwarnings("ignore::pytest.PytestRemovedIn10Warning")
class TestHeavenStandard(SandboxIntegrationTests):
    @pytest.fixture(scope="class")
    def sandbox(self):
        """Use one fresh Computer for the contract suite."""
        with HeavenSandbox.create(
            client=Heaven(),
            name="sbx-test-d-" + uuid4().hex[:10],
            pool=os.environ["HEAVEN_POOL"],
            organization=os.getenv("HEAVEN_ORGANIZATION"),
        ) as backend:
            # The standard suite invokes both python and python3. The default
            # image ships python3. Install an alias only in this disposable VM.
            alias = backend.execute(
                "command -v python >/dev/null || sudo ln -s /usr/bin/python3 /usr/local/bin/python"
            )
            assert alias.exit_code == 0
            yield backend

    def test_current_filesystem_contract(self, sandbox, sandbox_test_root):
        directory = sandbox_test_root + "/nested"
        path = directory + "/f.txt"
        assert sandbox.write(path, "one").error is None
        assert sandbox.write(path, "two").error is None
        assert sandbox.download_files([path])[0].content == b"two"
        assert sandbox.execute(f"mkdir -p {directory}/subdir").exit_code == 0
        result = sandbox.glob("*", path=directory)
        assert result.error is None
        assert result.matches == [{"path": path, "is_dir": False}]
