from app.agent import root_agent, app

def test_workflow_init():
    assert root_agent is not None
    assert root_agent.name == "ecobuddy_workflow"
    assert app is not None
