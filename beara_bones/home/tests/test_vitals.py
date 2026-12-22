"""Tests of the home app: vitals."""

import json
import tempfile
from pathlib import Path
from typing import Any
from unittest import mock

import requests
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from home.vitals import Vitals, get_vitals, parse, with_host_fallbacks

NETDATA_FIXTURE = Path(__file__).resolve().parents[1] / "testdata" / "netdata_allmetrics.json"


def _netdata_charts() -> dict[str, Any]:
    charts: dict[str, Any] = json.loads(NETDATA_FIXTURE.read_text())
    return charts


class PiVitalsParseTests(TestCase):
    """Netdata's allmetrics JSON becomes a handful of summary numbers."""

    def test_parse_reads_each_vital(self) -> None:
        vitals = parse(_netdata_charts())
        assert vitals.cpu_pct is not None and round(vitals.cpu_pct, 1) == 12.1  # everything but idle
        assert vitals.temp_c == 46.738  # the CPU sensor, not the RP1 chip
        assert vitals.mem_used_gb is not None and round(vitals.mem_used_gb, 2) == 2.42
        assert vitals.mem_total_gb is not None and round(vitals.mem_total_gb) == 8
        assert vitals.uptime_label == "23 days"
        assert vitals.disk_used_pct is not None and round(vitals.disk_used_pct) == 7  # "/" only, not /boot
        assert vitals.disk_total_gb is not None and round(vitals.disk_total_gb) == 487
        assert vitals.net_in_mbps is not None and round(vitals.net_in_mbps, 2) == 0.41
        assert vitals.net_out_mbps is not None and round(vitals.net_out_mbps, 2) == 1.39  # sent is negative

    def test_parse_leaves_out_missing_vitals(self) -> None:
        charts = _netdata_charts()
        vitals = parse({"system.uptime": charts["system.uptime"]})
        assert vitals.uptime_s == 1987654
        assert vitals.cpu_pct is None and vitals.temp_c is None and vitals.disk_used_pct is None
        assert parse({}).empty

    def test_parse_reads_root_disk_by_newer_name(self) -> None:
        charts = _netdata_charts()
        charts["disk_space._"] = charts.pop("disk_space./")
        vitals = parse(charts)
        assert vitals.disk_used_pct is not None and round(vitals.disk_used_pct) == 7

    def test_host_fallbacks_fill_temperature_and_disk(self) -> None:
        """Netdata in Docker sees neither the host's / nor a sensor; read them from the host."""
        with tempfile.TemporaryDirectory() as root:
            for name, kind, milli in (
                ("thermal_zone0", "gpu-thermal", "39000"),
                ("thermal_zone1", "cpu-thermal", "51234"),
            ):
                zone = Path(root) / name
                zone.mkdir()
                (zone / "type").write_text(kind + "\n")
                (zone / "temp").write_text(milli + "\n")
            (Path(root) / "thermal_zone2").mkdir()  # unreadable zones are skipped
            usage = mock.Mock(total=500_000_000_000, used=90_000_000_000, free=410_000_000_000)
            with (
                mock.patch("home.vitals.THERMAL_ROOT", Path(root)),
                mock.patch("home.vitals.shutil.disk_usage", return_value=usage),
            ):
                vitals = with_host_fallbacks(Vitals(cpu_pct=9.0))
        assert vitals.temp_c == 51.234  # the CPU zone, not the GPU one
        assert vitals.disk_used_pct == 18.0
        assert vitals.disk_total_gb == 500.0
        assert vitals.cpu_pct == 9.0

    def test_host_fallbacks_keep_netdata_values(self) -> None:
        with mock.patch("home.vitals.shutil.disk_usage") as disk_usage:
            vitals = with_host_fallbacks(parse(_netdata_charts()))
        disk_usage.assert_not_called()
        assert vitals.temp_c == 46.738

    def test_host_fallbacks_without_sensors(self) -> None:
        with (
            tempfile.TemporaryDirectory() as root,
            mock.patch("home.vitals.THERMAL_ROOT", Path(root)),
            mock.patch("home.vitals.shutil.disk_usage", side_effect=OSError),
        ):
            vitals = with_host_fallbacks(Vitals(cpu_pct=9.0))
        assert vitals.temp_c is None and vitals.disk_used_pct is None

    def test_uptime_label_units(self) -> None:
        assert Vitals(uptime_s=86400).uptime_label == "1 day"
        assert Vitals(uptime_s=3 * 3600 + 5).uptime_label == "3 hours"
        assert Vitals(uptime_s=60).uptime_label == "1 minute"
        assert Vitals(uptime_s=20).uptime_label == "just now"
        assert Vitals().uptime_label is None


@override_settings(NETDATA_URL="http://netdata.test:19999")
class PiVitalsTests(TestCase):
    """The About page's live vitals section, fetched from Netdata and cached briefly."""

    def setUp(self) -> None:
        cache.clear()
        self.addCleanup(cache.clear)

    def _ok(self) -> mock.MagicMock:
        response = mock.MagicMock()
        response.json.return_value = _netdata_charts()
        return response

    def test_get_vitals_is_cached(self) -> None:
        with mock.patch("home.vitals.requests.get", return_value=self._ok()) as get:
            first, second = get_vitals(), get_vitals()
        assert first == second and first is not None
        get.assert_called_once()
        assert get.call_args.args[0] == "http://netdata.test:19999/api/v1/allmetrics"

    def test_get_vitals_uses_host_fallbacks(self) -> None:
        charts = {k: v for k, v in _netdata_charts().items() if k.startswith("system.")}
        response = mock.MagicMock()
        response.json.return_value = charts
        with (
            mock.patch("home.vitals.requests.get", return_value=response),
            mock.patch("home.vitals._host_temperature", return_value=50.0),
            mock.patch("home.vitals._host_disk", return_value=(18.0, 500.0)),
        ):
            vitals = get_vitals()
        assert vitals is not None
        assert (vitals.temp_c, vitals.disk_used_pct, vitals.disk_total_gb) == (50.0, 18.0, 500.0)

    def test_get_vitals_caches_failure(self) -> None:
        with mock.patch("home.vitals.requests.get", side_effect=requests.ConnectionError) as get:
            assert get_vitals() is None
            assert get_vitals() is None
        get.assert_called_once()

    def test_about_shows_live_vitals(self) -> None:
        with mock.patch("home.vitals.requests.get", return_value=self._ok()):
            response = self.client.get(reverse("home:about"))
        self.assertContains(response, "Right now on the Pi")
        self.assertContains(response, reverse("home:pi_vitals"))
        self.assertContains(response, "47°C")
        self.assertContains(response, "23 days")
        self.assertContains(response, "of the 487 GB SSD used")

    def test_vitals_partial_without_netdata(self) -> None:
        with mock.patch("home.vitals.requests.get", side_effect=requests.Timeout):
            response = self.client.get(reverse("home:pi_vitals"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "isn't sharing its vitals right now")

    def test_vitals_partial_only_shows_numbers(self) -> None:
        with mock.patch("home.vitals.requests.get", return_value=self._ok()):
            body = self.client.get(reverse("home:pi_vitals")).content.decode()
        for private in ("cpu_thermal", "rp1", "InOctets", "netdata.test"):
            assert private not in body

    @override_settings(NETDATA_URL="")
    def test_about_hides_section_when_disabled(self) -> None:
        with mock.patch("home.vitals.requests.get") as get:
            response = self.client.get(reverse("home:about"))
        self.assertNotContains(response, "Right now on the Pi")
        get.assert_not_called()
