import math

import pytest

from groovee.app.drum_spinner import DrumSpinner, N_PADS, pad_glow, stick_angles

TAU = 2 * math.pi


def test_two_sticks_are_opposite_each_other_and_turn_with_the_phase():
    a, b = stick_angles(0.0)
    assert (b - a) % TAU == pytest.approx(math.pi)
    a2, _ = stick_angles(0.25)
    assert (a2 - a) % TAU == pytest.approx(TAU / 4)


def test_a_pad_is_brightest_the_moment_a_stick_reaches_it_then_fades():
    for pad in range(N_PADS):
        phase = pad / N_PADS  # stick one is exactly on this pad
        assert pad_glow(phase, pad) == pytest.approx(1.0)
    later = pad_glow(0.02, 0)
    assert 0 < later < 1
    assert pad_glow(0.02 + 0.2, 0) == 0.0  # long gone


def test_a_pad_the_stick_has_not_reached_yet_is_dark():
    assert pad_glow(0.0, 1) == 0.0


def test_the_second_stick_lights_the_opposite_pads():
    assert pad_glow(0.0, N_PADS // 2) == pytest.approx(1.0)


def test_spinner_runs_only_while_started_and_advances(qtbot):
    s = DrumSpinner(); qtbot.addWidget(s)
    assert not s.running
    s.start()
    assert s.running
    p = s.phase
    s.advance(0.5)
    assert s.phase != p
    s.stop()
    assert not s.running


def test_spinner_stops_its_timer_when_hidden_and_resumes_when_shown(qtbot):
    s = DrumSpinner(); qtbot.addWidget(s)
    s.start(); s.show()
    assert s._timer.isActive()
    s.hide()
    assert not s._timer.isActive()
    s.show()
    assert s._timer.isActive()


def test_spinner_paints_something(qtbot):
    s = DrumSpinner(size=72); qtbot.addWidget(s)
    s.advance(0.3)
    img = s.grab().toImage()
    assert not img.isNull() and img.width() == 72
    colours = {img.pixel(x, y) for x in range(0, 72, 2) for y in range(0, 72, 2)}
    assert len(colours) > 4  # sticks and pads, not a blank square
