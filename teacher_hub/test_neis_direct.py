"""Offline tests for the Streamlit NEIS connection. No real keys or network calls."""
from http.client import HTTPMessage, HTTPSConnection
from io import BytesIO
import json
from pathlib import Path
import runpy
import socket
import ssl
from unittest import TestCase, main
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import HTTPSHandler
from urllib.response import addinfourl

import neis
from cloud import neis_direct as direct


TOKEN = "dummy-test-credential"
BASE = {"ATPT_OFCDC_SC_CODE": "B10", "SD_SCHUL_CODE": "7132117"}
PARAMS = dict(BASE, GRADE="6", TI_FROM_YMD="20261201", TI_TO_YMD="20261231")
NAME = "elsTimetable"
ROW = dict(BASE, GRADE="6", CLASS_NM="3", ALL_TI_YMD="20261203", PERIO="1", ITRT_CNTNT="수학")
QUERY = urlencode(dict(PARAMS, KEY=TOKEN, Type="json", pIndex=1, pSize=1000))


def page(name=NAME, row=ROW, code="INFO-000"):
    return {name: [{"head": [{"list_total_count": 1}, {"RESULT": {"CODE": code}}]}, {"row": [row]}]}


def connection(data, status=200):
    conn = MagicMock(spec=HTTPSConnection)
    reply = conn.getresponse.return_value
    reply.__enter__.return_value = reply
    reply.status = status
    reply.headers = {"Content-Type": "application/json", "Location": "https://example.invalid/"}
    reply.read.return_value = json.dumps(data).encode()
    return conn


class DirectTransport(TestCase):
    def setUp(self):
        self.enterContext(patch.object(direct, "_verified_until", 0))
        self.dial = self.enterContext(patch.object(socket, "create_connection"))
        self.connect = self.enterContext(patch.object(direct, "_connect"))
        self.probe = connection(page("schoolInfo", dict(BASE, SCHUL_NM="서울인헌초등학교")))
        self.actual = connection(page())
        self.connect.side_effect = [self.probe, self.actual]

    def test_keyless_probe_before_actual_request(self):
        self.assertEqual(direct.open_json(NAME, QUERY), page())
        self.assertEqual([call.args for call in self.connect.call_args_list],
                         [(direct.ADDRESS,), (direct.ADDRESS,)])
        self.probe.request.assert_called_once()
        self.assertNotIn(TOKEN, str(self.probe.mock_calls))
        method, path = self.probe.request.call_args.args[:2]
        self.assertEqual(method, "GET")
        self.assertEqual(urlsplit(path).path, "/hub/schoolInfo")
        self.assertEqual(parse_qs(urlsplit(path).query), {"Type": ["json"], "pIndex": ["1"], "pSize": ["10"]})
        self.actual.request.assert_called_once()
        self.assertEqual(self.actual.request.call_args.args[:2], ("GET", "/hub/" + NAME + "?" + QUERY))
        for connection_used in (self.probe, self.actual):
            self.assertEqual(connection_used.request.call_args.kwargs["headers"]["Host"], "open.neis.go.kr")
        self.probe.close.assert_called()
        self.actual.close.assert_called()

    def test_probe_cache_expires_but_pages_are_always_fresh(self):
        second = connection(page(row=dict(ROW, PERIO="2")))
        self.connect.side_effect = [self.probe, self.actual, second, self.probe, self.actual]
        with patch.object(direct, "monotonic", return_value=100) as clock:
            self.assertEqual(direct.open_json(NAME, QUERY), page())
            clock.return_value = 699
            self.assertEqual(direct.open_json(NAME, QUERY), page(row=dict(ROW, PERIO="2")))
            clock.return_value = 701
            self.assertEqual(direct.open_json(NAME, QUERY), page())
        self.assertEqual(self.probe.request.call_count, 2)
        self.assertEqual(self.connect.call_count, 5)

    def test_bad_probe_cannot_release_credentials(self):
        for data in [{"RESULT": {"CODE": "ERROR-335"}}, page(),
                     page("schoolInfo", {}), page("schoolInfo", dict(BASE, SCHUL_NM="A"), "ERROR-300"),
                     {"schoolInfo": [{"head": [{"RESULT": {"CODE": "INFO-000"}}]}, {"row": []}]}]:
            with self.subTest(data=data):
                first = connection(data)
                self.connect.side_effect = [first, self.actual]
                with self.assertRaises(neis.NeisError):
                    direct.open_json(NAME, QUERY)
                self.assertNotIn(TOKEN, str(first.mock_calls))
                self.actual.request.assert_not_called()

    def test_no_redirect_auth_retry_or_error_detail(self):
        for status in (301, 302, 307, 308, 401, 403, 429):
            for probe in (True, False):
                with self.subTest(status=status, probe=probe):
                    direct._verified_until = 0
                    bad = connection({"error": TOKEN}, status)
                    self.connect.reset_mock()
                    self.connect.side_effect = [bad] if probe else [self.probe, bad]
                    with self.assertRaises(neis.NeisError) as result:
                        direct.open_json(NAME, QUERY)
                    self.assertNotIn(TOKEN, str(result.exception))
                    self.assertEqual(self.connect.call_count, 1 if probe else 2)
                    bad.request.assert_called_once()
                    bad.close.assert_called()

    def test_tls_failure_never_sends_key(self):
        self.connect.side_effect = ssl.SSLCertVerificationError(TOKEN)
        with self.assertRaises(neis.NeisError) as result:
            direct.open_json(NAME, QUERY)
        self.assertNotIn(TOKEN, str(result.exception))
        self.connect.assert_called_once()
        self.actual.request.assert_not_called()

    def test_invalid_service_never_connects(self):
        for invalid in ("../schoolInfo", "schoolInfo?secret", "https://example.invalid/", ""):
            with self.assertRaises(neis.NeisError):
                direct.open_json(invalid, QUERY)
        for query in ("x\n", "x\r", "x#fragment", {}):
            with self.assertRaises(neis.NeisError):
                direct.open_json(NAME, query)
        self.connect.assert_not_called()


class SecureSocket(TestCase):
    def test_unapproved_or_local_addresses_do_not_connect(self):
        with patch.object(socket, "create_connection") as dial:
            for address in ("127.0.0.1", "192.0.2.1", "example.invalid"):
                with self.assertRaises(neis.NeisError):
                    direct._connect(address)
            dial.assert_not_called()

    def test_socket_closed_after_certificate_failure(self):
        with patch.object(socket, "create_connection") as dial, \
                patch.object(ssl.SSLContext, "wrap_socket", side_effect=ssl.SSLCertVerificationError()):
            with self.assertRaises(ssl.SSLCertVerificationError):
                direct._connect(direct.ADDRESS)
            dial.return_value.close.assert_called_once()

    def test_tls_verifies_official_hostname_and_host_header(self):
        self.assertEqual(direct.HOST, "open.neis.go.kr")
        with patch.object(socket, "create_connection") as dial, \
                patch.object(ssl.SSLContext, "wrap_socket", autospec=True) as wrap:
            conn = direct._connect(direct.ADDRESS)
            self.addCleanup(conn.close)
            self.assertEqual(dial.call_args.args[0], (direct.ADDRESS, 443))
            context = wrap.call_args.args[0]
            self.assertTrue(context.check_hostname)
            self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
            self.assertEqual(wrap.call_args.kwargs["server_hostname"], "open.neis.go.kr")
            conn.request("GET", "/hub/schoolInfo")
            headers = wrap.return_value.sendall.call_args.args[0]
            self.assertIn(b"\r\nHost: open.neis.go.kr\r\n", headers)


class PublicLookup(TestCase):
    def setUp(self):
        self.enterContext(patch.object(neis, "config", return_value={"NEIS_API_KEY": TOKEN}))
        self.enterContext(patch.object(neis, "time"))
        self.enterContext(patch.object(neis, "live_relay", None))
        self.standard = self.enterContext(patch.object(neis, "urlopen"))
        self.reader = self.enterContext(patch.object(neis, "direct_json", return_value=page()))

    def test_standard_dns_first(self):
        self.standard.return_value = BytesIO(json.dumps(page()).encode())
        self.assertEqual(neis.fetch(NAME, **PARAMS), [ROW])
        self.standard.assert_called_once()
        self.reader.assert_not_called()

    def test_cloud_startup_clears_legacy_relay_even_with_key(self):
        import streamlit as st
        # Stop at the configuration check, before building any browser assets.
        with patch.object(st, "secrets", {"NEIS_API_KEY": TOKEN}), patch.object(st, "set_page_config"), \
                patch.object(st, "cache_resource"), patch.object(neis, "config", side_effect=StopIteration), \
                patch.object(neis, "direct_open", None), patch.object(neis, "live_relay") as legacy:
            with self.assertRaises(StopIteration):
                runpy.run_path(str(Path(__file__).parent / "cloud/app.py"))
            self.assertIsNone(neis.live_relay)
            self.assertIs(neis.direct_open, direct.open_primary)
            self.assertIs(neis.direct_json, direct.open_json)
            legacy.assert_not_called()

    def test_standard_cloud_opener_rejects_redirects_before_retry(self):
        # Exercise urllib's actual redirect processing with a synthetic HTTPS response.
        with patch.object(neis, "direct_open", direct.open_primary), \
                patch.object(HTTPSHandler, "https_open") as transport, \
                patch.object(neis, "live_relay") as relay:
            for code in (301, 302, 303, 307, 308):
                with self.subTest(code=code):
                    headers = HTTPMessage()
                    headers["Location"] = "https://example.invalid/elsewhere"
                    response = addinfourl(BytesIO(), headers, "https://open.neis.go.kr/", code)
                    response.msg = "Redirect"
                    transport.reset_mock()
                    transport.side_effect = [response]
                    with self.assertRaisesRegex(neis.NeisError, "^api$") as failure:
                        neis.fetch(NAME, **PARAMS)
                    self.assertNotIn(TOKEN, str(failure.exception))
                    transport.assert_called_once()
                    self.assertEqual(transport.call_args.args[0].host, "open.neis.go.kr")
            self.standard.assert_not_called()
            self.reader.assert_not_called()
            relay.assert_not_called()

    def test_only_dns_failure_uses_verified_direct_request(self):
        self.standard.side_effect = URLError(socket.gaierror("DNS"))
        with patch.object(neis, "live_relay") as relay:
            rows = neis.fetch(NAME, **PARAMS)
            relay.assert_not_called()
        self.assertEqual(rows, [ROW])
        self.assertIsInstance(rows, neis.OfficialRows)
        self.assertNotIsInstance(rows, neis.RelayedRows)
        self.reader.assert_called_once_with(NAME, QUERY)

    def test_empty_official_result_never_replaced_by_pc_data(self):
        self.standard.side_effect = URLError(socket.gaierror("DNS"))
        self.reader.return_value = {"RESULT": {"CODE": "INFO-200"}}
        with patch.object(neis, "live_relay") as relay:
            rows = neis.fetch(NAME, **PARAMS)
            self.assertEqual(rows, [])
            self.assertIsInstance(rows, neis.OfficialRows)
            relay.assert_not_called()

    def test_tls_or_auth_failure_cannot_be_hidden_by_pc_relay(self):
        self.standard.side_effect = URLError(socket.gaierror("DNS"))
        with patch.object(neis, "live_relay") as relay:
            for error in [neis.NetworkStatus(ssl.SSLCertVerificationError(TOKEN)),
                          neis.NetworkStatus(ssl.SSLError(TOKEN)), "busy", "api", "mismatch", "format"]:
                self.reader.side_effect = neis.NeisError(error)
                with self.assertRaises(neis.NeisError) as result:
                    neis.fetch(NAME, **PARAMS)
                self.assertNotIn(TOKEN, str(result.exception))
            relay.assert_not_called()

    def test_other_failures_cannot_trigger_dns_fallback(self):
        for exc in [URLError(ssl.SSLCertVerificationError(TOKEN)), URLError(TimeoutError(TOKEN)),
                    HTTPError("", 401, TOKEN, {}, None), HTTPError("", 403, TOKEN, {}, None),
                    HTTPError("", 429, TOKEN, {}, None)]:
            self.standard.side_effect = exc
            with self.assertRaises(neis.NeisError) as result:
                neis.fetch(NAME, **PARAMS)
            self.assertNotIn(TOKEN, str(result.exception))
        self.reader.assert_not_called()

    def test_original_school_date_grade_and_auth_checks_are_preserved(self):
        self.standard.side_effect = URLError(socket.gaierror("DNS"))
        for field, value in [("SD_SCHUL_CODE", "7132118"), ("ATPT_OFCDC_SC_CODE", "C10"),
                             ("ALL_TI_YMD", "20270101"), ("GRADE", "5")]:
            self.reader.return_value = page(row=dict(ROW, **{field: value}))
            with self.assertRaisesRegex(neis.NeisError, "^mismatch$"):
                neis.fetch(NAME, **PARAMS)
        for code, expected in [("ERROR-335", "busy"), ("ERROR-300", "api")]:
            self.reader.return_value = {"RESULT": {"CODE": code, "MESSAGE": TOKEN}}
            with self.assertRaisesRegex(neis.NeisError, "^" + expected + "$"):
                neis.fetch(NAME, **PARAMS)


if __name__ == "__main__":
    main()
