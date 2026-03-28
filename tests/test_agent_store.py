import pytest

from sim_runner.agent import AgentStore
from sim_runner.jobrunner import get_src_dir


@pytest.fixture
def store(tmp_path):
    workflow = "wf1"
    get_src_dir(workflow).mkdir(parents=True)
    return AgentStore(workflow)


def test_is_submitted_false_before_submit(store):
    assert not store.is_submitted("job1")


def test_mark_submitted(store):
    store.mark_submitted("job1")
    assert store.is_submitted("job1")


def test_mark_submitted_raises_if_already_submitted(store):
    store.mark_submitted("job1")
    with pytest.raises(ValueError, match="already submitted"):
        store.mark_submitted("job1")


def test_set_status(store):
    store.mark_submitted("job1")
    store.set_status("job1", "running")
    assert store.get_to_report() == {"job1": "running"}


def test_set_reported_finished_removes_entry(store):
    store.mark_submitted("job1")
    store.set_reported("job1", "finished")
    assert not store.is_submitted("job1")


def test_get_all_ids(store):
    store.mark_submitted("job1")
    store.mark_submitted("job2")
    assert set(store.get_all_ids()) == {"job1", "job2"}


def test_get_all_ids_empty(store):
    assert store.get_all_ids() == []


def test_get_to_report_when_status_differs_from_reported(store):
    store.mark_submitted("job1")
    store.set_status("job1", "running")
    result = store.get_to_report()
    assert result == {"job1": "running"}


def test_get_to_report_empty_when_in_sync(store):
    store.mark_submitted("job1")
    store.set_reported("job1", "submitted")
    result = store.get_to_report()
    assert result == {}


def test_get_to_report_multiple_jobs(store):
    store.mark_submitted("job1")
    store.set_reported("job1", "submitted")

    store.mark_submitted("job2")
    store.set_status("job2", "running")

    result = store.get_to_report()
    assert result == {"job2": "running"}
