import pytest
from fastapi.testclient import TestClient
from citationcop.app import create_app
from citationcop.config import Settings
from citationcop.storage import Store

@pytest.fixture
def settings(tmp_path):
    return Settings(data_dir=tmp_path,llm_enabled=False,external_search=False,providers={})

@pytest.fixture
def store(settings): return Store(settings.data_dir)

@pytest.fixture
def client(settings):
    with TestClient(create_app(settings),headers={"X-CitationCop":"1"}) as c: yield c
