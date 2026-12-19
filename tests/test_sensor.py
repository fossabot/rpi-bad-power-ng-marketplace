"""Tests for Raspberry Pi Power Supply Checker NG hardware diagnostic sensors."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pytest_homeassistant_custom_component.common import MockConfigEntry
from rpi_bad_power_ng import (
    BoardInfo,
    CpuFrequencyStatus,
    FanStatus,
    HardwareMetrics,
    NvmeThermalStatus,
    PmicMetrics,
    PmicRail,
    PowerSupplyInfo,
    RtcBatteryStatus,
    ThermalTripPoint,
    UsbPdPdo,
)

from custom_components.rpi_power_ng import sensor
from custom_components.rpi_power_ng.const import DOMAIN, NAME
from custom_components.rpi_power_ng.sensor import (
    _cpu_freq_attrs,
    _cpu_temp_attrs,
    _fan_attrs,
    _fan_pwm_attrs,
    _nvme_attrs,
    _pmic_power_attrs,
    _rtc_battery_attrs,
)
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .conftest import FakeUnderVoltage, patch_new_under_voltage

if TYPE_CHECKING:
    import pytest

    from homeassistant.core import HomeAssistant


async def test_all_rpi5_hardware_sensors_and_device_info(
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Test auto-discovery of Pi 5 hardware sensors, PSU max current & DeviceInfo."""
    board = BoardInfo(
        model="Raspberry Pi 5 Model B Rev 1.0",
        revision="d04170",
        serial_number="1000000084f7b73c",
        kernel_version="6.18.59-haos-raspi",
        memory_mb=8192,
        manufacturer="Sony UK",
        processor="BCM2712",
        pcb_revision="1.0",
        psu_max_current_ma=5000,
        power_supply=PowerSupplyInfo(
            max_current_ma=5000,
            usb_max_current_enabled=True,
            usb_over_current_detected=False,
            sd_over_current_detected=False,
            official_rpi_psu=True,
            usb_pd_pdos=(
                UsbPdPdo(voltage_mv=5000, max_current_ma=5000, raw=0x0A0191F4),
                UsbPdPdo(voltage_mv=9000, max_current_ma=3000, raw=0x0002D12C),
            ),
        ),
    )
    full_metrics = HardwareMetrics(
        cpu_temperature_c=48.5,
        rp1_temperature_c=58.96,
        fan=FanStatus(
            rpm=3509,
            pwm=75,
            pwm_percent=29.4,
            cooling_state=1,
            cooling_max_state=4,
        ),
        cpu_frequency=CpuFrequencyStatus(
            current_mhz=1900.0,
            min_mhz=1500.0,
            max_mhz=2400.0,
            governor="ondemand",
        ),
        nvme=NvmeThermalStatus(
            temperature_c=39.85,
            max_c=89.85,
            crit_c=94.85,
            alarm=False,
            sensor_temperatures_c=(39.85, 40.5),
            model="FIKWOT FN501 Pro 512GB",
            firmware_rev="SN12517",
            state="live",
            pcie_link_speed="5.0 GT/s PCIe",
            pcie_link_width=1,
            pcie_max_link_speed="8.0 GT/s PCIe",
            pcie_max_link_width=4,
        ),
        cpu_trip_points=(
            ThermalTripPoint(trip_type="critical", temp_c=110.0, hysteresis_c=0.0),
            ThermalTripPoint(trip_type="active", temp_c=50.0, hysteresis_c=5.0),
        ),
        rtc_battery=RtcBatteryStatus(
            battery_voltage_v=3.05,
            charging_voltage_v=3.1,
            charging_voltage_min_v=1.3,
            charging_voltage_max_v=4.4,
        ),
        pmic=PmicMetrics(
            ext5v_v=5.104,
            vdd_core_v=0.9292,
            vdd_core_a=1.125,
            batt_v=0.0,
            total_power_w=2.613,
            rails=(PmicRail(name="VDD_CORE", voltage_v=0.9292, current_a=1.125),),
        ),
    )

    client = FakeUnderVoltage(values=[False], supports_push=False)
    patch_new_under_voltage(monkeypatch, lambda: client)
    monkeypatch.setattr(
        "custom_components.rpi_power_ng.safe_get_throttled_status", lambda: None
    )
    monkeypatch.setattr("custom_components.rpi_power_ng.get_board_info", lambda: board)
    monkeypatch.setattr(
        "custom_components.rpi_power_ng.get_hardware_metrics",
        lambda **_kwargs: full_metrics,
    )

    entry = MockConfigEntry(domain=DOMAIN, title=NAME)
    entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    # Verify enriched DeviceInfo on device registry
    dev_reg = dr.async_get(hass)
    device = dev_reg.async_get_device_by_identifier(
        (DOMAIN, entry.entry_id), entry.entry_id
    )
    assert device is not None
    assert device.manufacturer == "Raspberry Pi"
    assert device.model == "Raspberry Pi 5 Model B Rev 1.0"
    assert device.model_id == "BCM2712"
    assert device.hw_version == "Rev 1.0 (d04170)"
    assert device.serial_number == "1000000084f7b73c"
    assert device.sw_version == "6.18.59-haos-raspi"

    # 6 hardware + 4 PMIC + RTC + PSU max current + 1 power + 1 NVMe alarm = 14
    assert sensor.PARALLEL_UPDATES == 0
    ent_reg = er.async_get(hass)
    entries = er.async_entries_for_config_entry(ent_reg, entry.entry_id)
    assert len(entries) == 14

    cpu_temp = hass.states.get("sensor.raspberry_pi_cpu_temperature")
    assert cpu_temp is not None
    assert cpu_temp.state == "48.5"
    assert cpu_temp.attributes["active_trip_points_c"] == [50.0]
    assert cpu_temp.attributes["critical_trip_c"] == 110.0

    rp1_temp = hass.states.get("sensor.raspberry_pi_rp1_temperature")
    assert rp1_temp is not None
    assert rp1_temp.state == "58.96"

    fan = hass.states.get("sensor.raspberry_pi_cooling_fan_speed")
    assert fan is not None
    assert fan.state == "3509"
    assert fan.attributes["pwm"] == 75
    assert fan.attributes["pwm_percent"] == 29.4
    assert fan.attributes["cooling_state"] == 1
    assert fan.attributes["cooling_max_state"] == 4

    fan_pwm = hass.states.get("sensor.raspberry_pi_cooling_fan_duty_cycle")
    assert fan_pwm is not None
    assert fan_pwm.state == "29.4"
    assert fan_pwm.attributes["pwm"] == 75
    assert fan_pwm.attributes["cooling_state"] == 1
    assert fan_pwm.attributes["cooling_max_state"] == 4

    freq = hass.states.get("sensor.raspberry_pi_cpu_frequency")
    assert freq is not None
    assert freq.state == "1900.0"
    assert freq.attributes["min_mhz"] == 1500.0
    assert freq.attributes["max_mhz"] == 2400.0
    assert freq.attributes["governor"] == "ondemand"

    nvme = hass.states.get("sensor.raspberry_pi_nvme_temperature")
    assert nvme is not None
    assert nvme.state == "39.85"
    assert nvme.attributes["max_c"] == 89.85
    assert nvme.attributes["crit_c"] == 94.85
    assert nvme.attributes["alarm"] is False
    assert nvme.attributes["model"] == "FIKWOT FN501 Pro 512GB"
    assert nvme.attributes["firmware_rev"] == "SN12517"
    assert nvme.attributes["pcie_link_speed"] == "5.0 GT/s PCIe"
    assert nvme.attributes["pcie_link_width"] == 1
    assert nvme.attributes["sensor_temperatures_c"] == [39.85, 40.5]

    ext5v = hass.states.get("sensor.raspberry_pi_5v_input_voltage")
    assert ext5v is not None
    assert ext5v.state == "5.104"

    total_power = hass.states.get("sensor.raspberry_pi_total_pmic_power")
    assert total_power is not None
    assert total_power.state == "2.613"
    assert total_power.attributes["rails_count"] == 1

    core_v = hass.states.get("sensor.raspberry_pi_soc_core_voltage")
    assert core_v is not None
    assert core_v.state == "0.9292"

    core_a = hass.states.get("sensor.raspberry_pi_soc_core_current")
    assert core_a is not None
    assert core_a.state == "1.125"

    rtc = hass.states.get("sensor.raspberry_pi_rtc_battery_voltage")
    assert rtc is not None
    assert rtc.state == "3.05"
    assert rtc.attributes["charging_voltage_v"] == 3.1

    psu_current = hass.states.get("sensor.raspberry_pi_power_supply_max_current")
    assert psu_current is not None
    # HA converts native mA (5000) to suggested unit A (5.0).
    assert float(psu_current.state) == 5.0
    assert psu_current.attributes["official_rpi_psu"] is True
    assert psu_current.attributes["usb_max_current_enabled"] is True
    assert psu_current.attributes["usb_over_current_detected"] is False
    assert psu_current.attributes["sd_over_current_detected"] is False
    assert psu_current.attributes["usb_pd_profiles"] == ["5V/5A", "9V/3A"]

    # Simulate a later poll where hardware metrics drop out -> sensors go unavailable
    monkeypatch.setattr(
        "custom_components.rpi_power_ng.get_hardware_metrics",
        lambda **_kwargs: HardwareMetrics(),
    )
    await entry.runtime_data.hardware_coordinator.async_refresh()
    await hass.async_block_till_done()

    for entity_id in (
        "sensor.raspberry_pi_cpu_temperature",
        "sensor.raspberry_pi_rp1_temperature",
        "sensor.raspberry_pi_cooling_fan_speed",
        "sensor.raspberry_pi_cooling_fan_duty_cycle",
        "sensor.raspberry_pi_cpu_frequency",
        "sensor.raspberry_pi_nvme_temperature",
        "sensor.raspberry_pi_5v_input_voltage",
        "sensor.raspberry_pi_total_pmic_power",
        "sensor.raspberry_pi_soc_core_voltage",
        "sensor.raspberry_pi_soc_core_current",
        "sensor.raspberry_pi_rtc_battery_voltage",
    ):
        state = hass.states.get(entity_id)
        assert state is not None
        assert state.state == STATE_UNAVAILABLE


async def test_sparse_hardware_poe_fan_and_raw_revision(
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Test PoE HAT fan without RPM, sparse attributes, and raw revision."""
    board = BoardInfo(
        model="Raspberry Pi Model B",
        revision="000e",
        kernel_version="6.1.0",
    )
    sparse_metrics = HardwareMetrics(
        fan=FanStatus(rpm=None, pwm=128, pwm_percent=50.2),
        cpu_frequency=CpuFrequencyStatus(current_mhz=1200.0),
        nvme=NvmeThermalStatus(temperature_c=42.0),
    )

    client = FakeUnderVoltage(values=[False], supports_push=False)
    patch_new_under_voltage(monkeypatch, lambda: client)
    monkeypatch.setattr(
        "custom_components.rpi_power_ng.safe_get_throttled_status", lambda: None
    )
    monkeypatch.setattr("custom_components.rpi_power_ng.get_board_info", lambda: board)
    monkeypatch.setattr(
        "custom_components.rpi_power_ng.get_hardware_metrics",
        lambda **_kwargs: sparse_metrics,
    )

    entry = MockConfigEntry(domain=DOMAIN, title=NAME)
    entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    dev_reg = dr.async_get(hass)
    device = dev_reg.async_get_device_by_identifier(
        (DOMAIN, entry.entry_id), entry.entry_id
    )
    assert device is not None
    assert device.hw_version == "000e"

    # CPU, RP1, fan RPM, NVMe alarm, PSU max current & RTC (when 0V) -> not created
    assert hass.states.get("sensor.raspberry_pi_cpu_temperature") is None
    assert hass.states.get("sensor.raspberry_pi_rp1_temperature") is None
    assert hass.states.get("sensor.raspberry_pi_cooling_fan_speed") is None
    assert hass.states.get("binary_sensor.raspberry_pi_nvme_thermal_alarm") is None
    assert hass.states.get("sensor.raspberry_pi_power_supply_max_current") is None
    assert hass.states.get("sensor.raspberry_pi_rtc_battery_voltage") is None

    # PWM duty cycle sensor IS created even without tachometer RPM
    fan_pwm = hass.states.get("sensor.raspberry_pi_cooling_fan_duty_cycle")
    assert fan_pwm is not None
    assert fan_pwm.state == "50.2"
    assert fan_pwm.attributes["pwm"] == 128
    assert "cooling_state" not in fan_pwm.attributes


def test_attr_helpers_handle_none_substructures() -> None:
    """Ensure attribute extractors return empty dicts when metrics are None."""
    empty = HardwareMetrics()
    assert _cpu_temp_attrs(empty) == {}
    assert _fan_attrs(empty) == {}
    assert _fan_pwm_attrs(empty) == {}
    assert _cpu_freq_attrs(empty) == {}
    assert _nvme_attrs(empty) == {}
    assert _pmic_power_attrs(empty) == {}
    assert _rtc_battery_attrs(empty) == {}
    assert _fan_attrs(HardwareMetrics(fan=FanStatus(rpm=1500))) == {}
    assert _fan_pwm_attrs(HardwareMetrics(fan=FanStatus(pwm_percent=50.0))) == {}
