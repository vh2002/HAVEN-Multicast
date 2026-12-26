"""Unprivileged tests of configuration, Linux ABI inputs and socket lifecycle."""
import contextlib
import errno
import io
import json
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import haven_multicast as hm


ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "routes.example.json"
SOURCE = "192.0.2.42"
GROUP = "239.255.255.250"
ITEM = {"source": SOURCE, "group": GROUP, "in": "br100", "out": ["br110"]}
ROUTE = (SOURCE, GROUP, "br100", ["br110"])
INDEXES = {"br100": 18, "br110": 33}
LINE = f"({SOURCE},{GROUP}) Iif: br100    Oifs: br110   State: resolved"


class Configuration(unittest.TestCase):
    def load(self, value):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "config.json"
            path.write_text(value if isinstance(value, str) else json.dumps(value))
            return hm.load_config(path)

    def test_example(self):
        self.assertEqual(hm.load_config(EXAMPLE), ([ROUTE], sorted(INDEXES)))

    def test_validate_only(self):
        with patch.object(socket, "socket") as create, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(hm.main([str(EXAMPLE), "--check-config"]), 0)
            create.assert_not_called()

    def test_broken_json_never_opens_socket(self):
        with patch.object(socket, "socket") as create, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(hm.main([str(ROOT / "LICENSE")]), 78)
            create.assert_not_called()

    def test_no_implicit_defaults_or_ignored_port_fields(self):
        for config in ({}, [], {"routes": []}, {"routes": [True]}, {"routes": [{}]},
                       {"routes": [ITEM], "port": 4001}, {"routes": [dict(ITEM, port=4001)]},
                       '{"routes": [], "routes": []}', {"routes": [ITEM, ITEM]}):
            with self.subTest(config=config), self.assertRaises(ValueError):
                self.load(config)

    def test_bad_values(self):
        invalid = {
            "source": [None, 42, False, "0.0.0.0", "0.1.1.1", "127.0.0.1", "169.254.1.2",
                       "224.1.2.3", "255.255.255.255", "192.0.2.0/24", "2001:db8::1"],
            "group": ["224.0.0.251", "238.1.2.3", "192.0.2.1", "ff02::1", 42],
            "in": ["eth0", "br100.1", "br100\n", "br" + "1" * 14, None, "br110"],
            "out": [[], None, ["br110", "br110"], ["br100"], ["eth0"], [True], "br110"]
        }
        for key, values in invalid.items():
            for value in values:
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    self.load({"routes": [{**ITEM, key: value}]})

    def test_vif_limit(self):
        bridges = [f"br{i}" for i in range(32)]
        self.assertEqual(len(self.load({"routes": [dict(ITEM, out=bridges[:31])]})[1]), 32)
        with self.assertRaises(ValueError):
            self.load({"routes": [dict(ITEM, out=bridges)]})

    def test_multiple_groups(self):
        config = {"routes": [ITEM, dict(ITEM, group="239.23.1.7", out=["br110", "br130"])]}
        routes, names = self.load(config)
        self.assertEqual(len(routes), 2)
        self.assertEqual(names, ["br100", "br110", "br130"])


class RouteChecks(unittest.TestCase):
    def test_exact_match_and_unrelated_traffic(self):
        self.assertTrue(hm.route_present("(other,group) Iif: unresolved\n" + LINE, ROUTE))
        self.assertTrue(hm.route_present(LINE.replace(",", ", ").split("State")[0], ROUTE))
        self.assertTrue(hm.route_present(LINE.replace("br110", "br120 br110"),
                                         (*ROUTE[:3], ["br110", "br120"])))

    def test_drift(self):
        for bad in ["", LINE.replace(SOURCE, "192.0.2.43"), LINE.replace(GROUP, "239.1.2.3"),
                    LINE.replace("br100", "br101"), LINE.replace("br110", "br110 eth0"),
                    LINE.replace("resolved", "unresolved"), LINE.replace("br110", "br111")]:
            with self.subTest(bad=bad):
                self.assertFalse(hm.route_present(bad, ROUTE))

    def test_bridge_recreated(self):
        with patch.object(socket, "if_nametoindex", return_value=99), self.assertRaises(RuntimeError):
            hm.check([ROUTE], INDEXES)

    def test_missing_route(self):
        with patch.object(socket, "if_nametoindex", side_effect=INDEXES.get), \
                patch.object(hm.subprocess, "check_output", return_value=""), \
                self.assertRaises(RuntimeError):
            hm.check([ROUTE], INDEXES)


class Lifecycle(unittest.TestCase):
    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
        stack.enter_context(patch.object(hm, "STOP", True))
        stack.enter_context(patch.object(socket, "if_nametoindex", side_effect=INDEXES.get))
        stack.enter_context(patch.object(hm.subprocess, "check_output", return_value=LINE))
        self.create = stack.enter_context(patch.object(socket, "socket"))
        self.sock = self.create.return_value.__enter__.return_value

    def test_ifindex_absent_before_init(self):
        with patch.object(socket, "if_nametoindex", side_effect=OSError()), self.assertRaises(OSError):
            hm.run([ROUTE], sorted(INDEXES))
        self.create.assert_not_called()

    def test_busy_never_calls_done(self):
        self.sock.setsockopt.side_effect = OSError(errno.EADDRINUSE, "busy")
        self.assertEqual(hm.run([ROUTE], sorted(INDEXES)), 75)
        self.sock.setsockopt.assert_called_once_with(socket.IPPROTO_IP, hm.MRT_INIT, 1)

    def test_cleanup_on_partial_failure(self):
        self.sock.setsockopt.side_effect = [None, None, OSError("VIF failed"), None]
        with self.assertRaises(OSError):
            hm.run([ROUTE], sorted(INDEXES))
        self.assertEqual(self.sock.setsockopt.call_args.args[1], hm.MRT_DONE)

    def test_socket_contract(self):
        self.assertEqual(hm.run([ROUTE], sorted(INDEXES)), 0)
        calls = [c.args for c in self.sock.setsockopt.call_args_list]
        self.assertEqual([x[1] for x in calls], [200, 202, 202, 204, 201])
        self.assertEqual(hm.VIF.unpack(calls[2][2]), (1, 8, 1, 0, 33, bytes(4)))
        src, group, parent, ttls, *counters = hm.MFC.unpack(calls[3][2])
        self.assertEqual((socket.inet_ntoa(src), socket.inet_ntoa(group), parent),
                         (SOURCE, GROUP, 0))
        self.assertEqual(ttls, bytes([0, 1]) + bytes(30))
        self.assertEqual(counters, [0] * 4)


if __name__ == "__main__":
    unittest.main()
