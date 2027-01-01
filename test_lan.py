"""LAN address discovery regressions; no external network required."""
import argparse
import contextlib
import io
import tempfile
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

import perekin


class LanTests(unittest.TestCase):
    def test_prefers_wifi_over_default_vpn_and_ethernet(self):
        output = ('2: eth0    inet 172.16.0.4/24 scope global eth0\n'
                  '3: tun0    inet 26.26.26.1/32 scope global tun0\n'
                  '4: wlan0   inet 192.168.1.23/24 scope global wlan0\n'
                  '5: wg0     inet 10.1.2.3/24 scope global wg0\n'
                  '6: wlan1   inet 192.168.1.23/24 scope global wlan1\n')
        with patch('perekin.subprocess.run', return_value=subprocess.CompletedProcess([], 0, output)), \
             patch('perekin.interface_names', return_value=[]), \
             patch('perekin.interface_ipv4', return_value=None):
            self.assertEqual(perekin.lan_addresses(), [('wlan0', '192.168.1.23'), ('eth0', '172.16.0.4')])

    def test_android_netlink_denied_uses_known_wifi_interface(self):
        with patch('perekin.subprocess.run', side_effect=PermissionError), \
             patch('perekin.interface_names', return_value=[]), \
             patch('perekin.interface_ipv4', side_effect=lambda name: '192.168.43.5' if name == 'wlan0' else None):
            self.assertEqual(perekin.lan_addresses(), [('wlan0', '192.168.43.5')])

    def test_vpn_only_does_not_claim_wifi(self):
        with patch('perekin.subprocess.run', return_value=subprocess.CompletedProcess([], 0, '3: tun0 inet 26.26.26.1/32 scope global tun0\n')), \
             patch('perekin.interface_names', return_value=['tun0']), \
             patch('perekin.interface_ipv4', return_value=None):
            self.assertEqual(perekin.lan_addresses(), [])

    def test_manual_ipv4_validation(self):
        self.assertEqual(perekin.lan_ipv4('192.168.1.23'), '192.168.1.23')
        for invalid in ['127.0.0.1', '0.0.0.0', '224.0.0.1', '255.255.255.255', '::1', 'not-an-ip']:
            with self.subTest(invalid=invalid), self.assertRaises(argparse.ArgumentTypeError):
                perekin.lan_ipv4(invalid)

    def test_cli_prints_manual_fallback_and_local_url(self):
        with tempfile.TemporaryDirectory() as folder, \
             patch('sys.argv', ['perekin.py','--lan','--port','0','--folder',folder]), \
             patch('perekin.lan_addresses', return_value=[]), \
             patch('perekin.LimitedHTTPServer.serve_forever'), \
             contextlib.redirect_stderr(io.StringIO()) as output, \
             self.assertRaises(SystemExit) as error:
            perekin.main()
        lines=output.getvalue()
        self.assertIn('Wi-Fi IPv4 не определён',lines)
        self.assertIn('--lan-ip',lines)
        self.assertEqual(error.exception.code,2)

    def test_tls_credentials_inside_shared_folder_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); shared=root/"shared"; shared.mkdir()
            outside=root/"outside.pem"; outside.touch()
            inside=shared/"inside.pem"; inside.touch()
            alias=root/"alias.pem"; alias.symlink_to(inside)
            for cert,key in [(outside,inside),(inside,outside),(outside,alias)]:
                with self.subTest(cert=cert,key=key), \
                     patch('sys.argv',['perekin.py','--folder',str(shared),'--tls-cert',str(cert),'--tls-key',str(key)]), \
                     contextlib.redirect_stderr(io.StringIO()) as output, \
                     self.assertRaises(SystemExit) as error:
                    perekin.main()
                self.assertEqual(error.exception.code,2)
                self.assertIn("must be outside the shared folder",output.getvalue())

    def test_cli_rejects_manual_address_without_lan(self):
        with patch('sys.argv',['perekin.py','--lan-ip','192.168.1.23']), \
             contextlib.redirect_stderr(io.StringIO()) as output, \
             self.assertRaises(SystemExit) as error:
            perekin.main()
        self.assertEqual(error.exception.code,2)
        self.assertIn('--lan-ip требует --lan',output.getvalue())


if __name__ == '__main__':
    unittest.main()
