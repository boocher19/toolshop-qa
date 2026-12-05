import os
from pathlib import Path

import pytest

from builds import BUILDS

# 브라우저를 AppData 밖에 둔다 (기존 프로젝트와 같은 위치를 함께 쓴다).
os.environ.setdefault(
    "PLAYWRIGHT_BROWSERS_PATH", str(Path.home() / ".playwright-browsers")
)


@pytest.fixture(params=list(BUILDS), ids=["normal", "bughunt"])
def build_url(request):
    """테스트 하나를 두 빌드에서 한 번씩 실행한다."""
    return BUILDS[request.param]["app"]
