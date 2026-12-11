"""Emissions Minimizer engine.

Every car that parks while ParkSmart runs is credited with the search time it
avoided; that time is converted to fuel and CO2. These are modelled estimates,
not tailpipe measurements.

    t_saved   = T_baseline - T_guided                  (min per car)
    F_saved   = N * t_saved / 60 * r                   (litres)
    CO2_saved = F_saved * EF                           (kg)
"""


class EmissionsEngine:
    def __init__(self, baseline_min=4.5, guided_min=0.5,
                 burn_l_per_h=0.6, ef_kg_per_l=2.31):
        self.saved_per_car = baseline_min - guided_min
        self.burn = burn_l_per_h
        self.ef = ef_kg_per_l
        self.cars = 0

    def record_park(self, n=1):
        self.cars += n

    def totals(self):
        minutes = self.cars * self.saved_per_car
        fuel = minutes / 60 * self.burn
        return {"cars_guided": self.cars,
                "idle_min_saved": round(minutes, 1),
                "fuel_l_saved": round(fuel, 2),
                "co2_kg_saved": round(fuel * self.ef, 2)}
