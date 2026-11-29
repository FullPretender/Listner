from listner.state import State, StateMachine


def ready_machine():
    sm = StateMachine()
    assert sm.model_ready()
    return sm


def test_initial_state_is_loading_and_blocks_recording():
    sm = StateMachine()
    assert sm.state == State.LOADING
    assert not sm.start_recording()
    assert sm.toggle() is None


def test_full_cycle():
    sm = ready_machine()
    assert sm.start_recording() and sm.state == State.RECORDING
    assert sm.stop_recording() and sm.state == State.TRANSCRIBING
    assert sm.finish_transcribing() and sm.state == State.IDLE


def test_busy_ignores_new_start():
    sm = ready_machine()
    sm.start_recording()
    sm.stop_recording()
    assert not sm.start_recording()
    assert sm.toggle() is None
    assert sm.state == State.TRANSCRIBING


def test_toggle_actions():
    sm = ready_machine()
    assert sm.toggle() == "start"
    assert sm.toggle() == "stop"
    assert sm.toggle() is None  # transcribing
    sm.finish_transcribing()
    assert sm.toggle() == "start"


def test_cancel_returns_to_idle():
    sm = ready_machine()
    sm.start_recording()
    assert sm.cancel_recording()
    assert sm.state == State.IDLE
    assert not sm.cancel_recording()


def test_model_failure_and_retry():
    sm = StateMachine()
    assert sm.model_failed() and sm.state == State.ERROR
    assert not sm.start_recording()
    assert sm.retry_load() and sm.state == State.LOADING
    assert sm.model_ready()


def test_on_change_callback():
    seen = []
    sm = StateMachine(on_change=lambda old, new: seen.append((old, new)))
    sm.model_ready()
    sm.start_recording()
    assert seen == [(State.LOADING, State.IDLE), (State.IDLE, State.RECORDING)]
