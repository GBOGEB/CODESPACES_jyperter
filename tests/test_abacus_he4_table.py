"""The committed He-4 table comes from ABACUS and plugs into the density helpers."""
import pytest

from src.helium_flow import density_at, reference_isobar_table
from src.property_table_backend import ControlledPropertyTable, ABACUS_HE4, abacus_he4_table


def test_isobar_table_runs_on_abacus_values():
    frame = reference_isobar_table(abacus_he4_table())
    assert frame["density_evidence"].str.startswith("COOLPROP_CONTROLLED_EXPORT:GBOGEB/ABACUS@").all()
    # At 300 K the historical ratio estimate is close, but drifts with pressure.
    estimate = reference_isobar_table()["rho_reference_or_backend"]
    error = estimate / frame["rho_reference_or_backend"] - 1
    assert abs(error.iloc[0]) < 1e-3
    assert 0.005 < error.iloc[-1] < 0.01


def test_ratio_estimate_is_unusable_near_the_critical_point():
    """Why a backend matters: near 6 K and 3 bar the ideal-gas estimate is far too low."""
    estimate, _ = density_at(300000, 6.0)
    governed, _ = density_at(300000, 6.0, abacus_he4_table())
    assert governed / estimate > 1.5


def test_hepak_range_is_absent_and_refused():
    table = abacus_he4_table()
    assert min(point.temperature_k for point in table.points) > 4.5
    with pytest.raises(KeyError):
        table(300000, 4.5)


def test_export_cannot_be_used_as_production_evidence():
    assert abacus_he4_table().receipt()["production_credit_allowed"] is False
    with pytest.raises(ValueError, match="disallows production credit"):
        ControlledPropertyTable(ABACUS_HE4 / "points.csv", ABACUS_HE4 / "manifest.json")
