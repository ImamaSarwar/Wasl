from backend import main
from rag import retrieve


def test_warm_up_loads_the_retriever(monkeypatch):
    calls = []
    monkeypatch.setattr(retrieve, "get_retriever", lambda *a, **k: calls.append(1))
    main._warm_up()
    assert calls == [1]


def test_warm_up_never_raises(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("model not downloaded")
    monkeypatch.setattr(retrieve, "get_retriever", boom)
    main._warm_up()          # must not raise: the server still starts
