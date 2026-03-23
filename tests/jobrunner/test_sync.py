from simrun.jobrunner.sync import (
    get_main_flow_content,
    get_message_flow_content,
)


def test_get_main_flow_content():
    content = get_main_flow_content()
    assert "message_workflow_id=${CYLC_WORKFLOW_NAME}_messenger" in content


def test_get_message_flow_content():
    content = get_message_flow_content()
    assert 'external-trigger = send_message("trigger")' in content
