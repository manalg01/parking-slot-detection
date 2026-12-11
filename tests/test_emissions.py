from emissions import EmissionsEngine


def test_worked_example_from_guide():
    """200 cars -> 800 min -> 8.0 L -> 18.5 kg CO2 (guide, Module 4)."""
    e = EmissionsEngine()
    e.record_park(200)
    t = e.totals()
    assert t["cars_guided"] == 200
    assert t["idle_min_saved"] == 800.0
    assert t["fuel_l_saved"] == 8.0
    assert round(t["co2_kg_saved"], 1) == 18.5


def test_diesel_factor_and_zero():
    e = EmissionsEngine(ef_kg_per_l=2.68)
    assert e.totals()["co2_kg_saved"] == 0
    e.record_park()
    assert e.totals()["co2_kg_saved"] == round(4.0 / 60 * 0.6 * 2.68, 2)
