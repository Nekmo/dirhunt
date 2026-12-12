import unittest

import requests
from click.testing import CliRunner

from dirhunt import __version__
from dirhunt.management import hunt, latest_release
from dirhunt.tests._compat import patch, Mock


def fake_response(payload=None, json_side_effect=None, status_side_effect=None):
    response = Mock()
    response.raise_for_status.side_effect = status_side_effect
    if json_side_effect is not None:
        response.json.side_effect = json_side_effect
    else:
        response.json.return_value = payload
    return response


class TestLatestRelease(unittest.TestCase):
    def test_returns_version_from_pypi_json_api(self):
        with patch('dirhunt.management.requests.get',
                   return_value=fake_response({'info': {'version': '1.2.3'}})) as mock_get:
            self.assertEqual(latest_release('dirhunt'), '1.2.3')
        mock_get.assert_called_once_with('https://pypi.org/pypi/dirhunt/json', timeout=10)

    def test_missing_version_returns_none(self):
        with patch('dirhunt.management.requests.get', return_value=fake_response({'info': {}})):
            self.assertIsNone(latest_release('dirhunt'))

    def test_malformed_payload_returns_none(self):
        with patch('dirhunt.management.requests.get', return_value=fake_response(['nope'])):
            self.assertIsNone(latest_release('dirhunt'))

    def test_network_error_returns_none(self):
        with patch('dirhunt.management.requests.get', side_effect=requests.ConnectionError('down')):
            self.assertIsNone(latest_release('dirhunt'))

    def test_http_error_returns_none(self):
        with patch('dirhunt.management.requests.get',
                   return_value=fake_response(status_side_effect=requests.HTTPError('404'))):
            self.assertIsNone(latest_release('dirhunt'))

    def test_bad_json_returns_none(self):
        with patch('dirhunt.management.requests.get',
                   return_value=fake_response(json_side_effect=ValueError('no json'))):
            self.assertIsNone(latest_release('dirhunt'))


class TestVersionOption(unittest.TestCase):
    def invoke_version(self, latest):
        with patch('dirhunt.management.latest_release', return_value=latest):
            return CliRunner().invoke(hunt, ['--version'])

    def test_latest_release(self):
        result = self.invoke_version(__version__)
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn('You are running Dirhunt v{}'.format(__version__), result.output)
        self.assertIn('This is the latest release', result.output)

    def test_newer_release_available(self):
        result = self.invoke_version('9.9.9')
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn('There is a new version available: 9.9.9', result.output)

    def test_unknown_latest_release_does_not_crash(self):
        result = self.invoke_version(None)
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn('Could not check for the latest release.', result.output)


class TestExcludeIncludeFlags(unittest.TestCase):
    def test_mutually_exclusive_flags_is_a_usage_error(self):
        result = CliRunner().invoke(hunt, ['http://example.com', '-x', 'html', '-i', 'blank'])
        self.assertEqual(result.exit_code, 2, result.output)
        self.assertIn('--exclude-flags and --include-flags are mutually exclusive.', result.output)
        self.assertNotIsInstance(result.exception, TypeError)
