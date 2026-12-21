import datetime

from pypanasmart.energy import EnergyMeter, COUNTER_KWH, SMOOTH_HEADROOM

T0 = datetime.datetime(2026, 12, 20, 10, 0, 0)


def at(minutes):
    return T0 + datetime.timedelta(minutes=minutes)


def meter_with_rate():
    m = EnergyMeter()
    m.update_counter(99, at(-10))
    m.update_counter(100, at(0))    # first step: start of an interval
    m.update_counter(101, at(30))   # 0.1 kWh in 30 min
    return m


def test_fills_in_between_steps_at_last_rate():
    m = meter_with_rate()
    assert m.energy_kwh == 0.2
    assert m.smoothed_kwh(at(45)) == 0.25
    assert m.smoothed_kwh(at(55)) == round(0.2 + 0.1 * 25 / 30, 3)


def test_stays_below_next_step_and_snaps_to_counter():
    m = meter_with_rate()
    late = m.smoothed_kwh(at(120))
    assert late == round(0.3 - SMOOTH_HEADROOM, 3)
    m.update_counter(102, at(125))
    assert m.smoothed_kwh(at(125)) == 0.3


def test_never_goes_down_when_appliance_stops():
    m = meter_with_rate()
    shown = m.smoothed_kwh(at(45))
    assert m.smoothed_kwh(at(50), running=False) == shown
    assert m.smoothed_kwh(at(90), running=False) == shown


def test_no_rate_after_a_stop_or_a_long_gap():
    m = meter_with_rate()
    m.smoothed_kwh(at(40), running=False)
    m.update_counter(102, at(100))
    assert m.step_rate is None
    assert m.smoothed_kwh(at(110)) == 0.3
    m2 = EnergyMeter()
    m2.update_counter(1, at(0))
    m2.update_counter(2, at(4 * 60))
    assert m2.smoothed_kwh(at(4 * 60 + 30)) == 0.1


def test_first_step_gives_no_rate():
    m = EnergyMeter()
    m.update_counter(5, at(0))
    m.update_counter(6, at(10))
    assert m.smoothed_kwh(at(10)) == 0.1
    m3 = EnergyMeter()
    m3.update_counter(5, at(0))
    assert m3.smoothed_kwh(at(20)) == 0


def test_restore_keeps_exact_meter_under_smoothed_value():
    m = meter_with_rate()
    shown = m.smoothed_kwh(at(45))
    state = m.export_state()
    fresh = EnergyMeter()
    assert fresh.restore(shown, state)
    assert fresh.energy_kwh == 0.2
    fresh.update_counter(101, at(50))
    fresh.update_counter(102, at(60))
    assert fresh.energy_kwh == 0.3
    assert fresh.smoothed_kwh(at(60)) >= shown


def test_cloud_source_is_not_smoothed():
    m = EnergyMeter()
    m.update_cloud({T0.date(): [0.5] * 11}, at(5))
    assert m.smoothed_kwh(at(30)) == m.energy_kwh


def test_rate_is_averaged_over_several_steps():
    m = EnergyMeter()
    m.update_counter(99, at(-10))
    m.update_counter(100, at(0))
    m.update_counter(101, at(20))    # 20 min
    m.update_counter(102, at(60))    # 40 min
    m.update_counter(103, at(90))    # 30 min: 0.3 kWh in 90 min
    assert m.smoothed_kwh(at(105)) == round(0.4 + 0.3 * 15 / 90, 3)
    m.update_counter(104, at(120))   # oldest interval drops out
    assert m.smoothed_kwh(at(130)) == round(0.5 + 0.3 * 10 / 100, 3)


def test_fill_in_goes_on_after_a_restart():
    m = meter_with_rate()
    before = m.smoothed_kwh(at(40))
    state = m.export_state()
    fresh = EnergyMeter()
    fresh.restore(before, state)
    assert fresh.energy_kwh == 0.2
    assert fresh.smoothed_kwh(at(45)) == 0.25
    fresh.update_counter(102, at(60))
    assert fresh.smoothed_kwh(at(75)) == round(0.3 + 0.1 * 15 / 30, 3)


def test_restart_without_steps_in_state():
    m = meter_with_rate()
    state = m.export_state()
    del state['step_history']
    fresh = EnergyMeter()
    fresh.restore(None, state)
    assert fresh.smoothed_kwh(at(45)) == 0.2
