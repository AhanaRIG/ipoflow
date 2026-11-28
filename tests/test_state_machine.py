from app.state_machine import Status, can_transition


def test_happy_path_is_allowed():
    path = [
        Status.RECEIVED,
        Status.VALIDATING,
        Status.ACCEPTED,
        Status.MANDATE_PENDING,
        Status.MANDATE_APPROVED,
        Status.CLOSED,
    ]
    for current, target in zip(path, path[1:]):
        assert can_transition(current, target)


def test_skipping_states_is_not_allowed():
    assert not can_transition(Status.RECEIVED, Status.ACCEPTED)
    assert not can_transition(Status.ACCEPTED, Status.MANDATE_APPROVED)


def test_terminal_states_have_no_exits():
    for terminal in (Status.REJECTED, Status.CLOSED):
        assert all(not can_transition(terminal, target) for target in Status)


def test_resolved_mandate_cannot_flip():
    assert not can_transition(Status.MANDATE_EXPIRED, Status.MANDATE_APPROVED)
    assert not can_transition(Status.MANDATE_APPROVED, Status.MANDATE_FAILED)
