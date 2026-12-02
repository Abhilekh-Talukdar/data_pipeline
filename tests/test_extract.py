import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import MagicMock, Mock, patch


def _identity_decorator(function=None, **_kwargs):
    if function is None:
        return lambda decorated: decorated
    return function


def _load_extract_module():
    # The pipeline runs inside Mage. Stub Mage and data libraries so the loader
    # can be tested without installing Mage, pandas, or making network requests.
    pandas_stub = types.ModuleType('pandas')
    pandas_stub.read_csv = Mock(name='read_csv')
    requests_stub = types.ModuleType('requests')
    requests_stub.get = Mock(name='get')
    mage_stub = types.ModuleType('mage_ai')
    mage_stub.__path__ = []
    data_preparation_stub = types.ModuleType('mage_ai.data_preparation')
    data_preparation_stub.__path__ = []
    decorators_stub = types.ModuleType('mage_ai.data_preparation.decorators')
    decorators_stub.data_loader = _identity_decorator
    decorators_stub.test = _identity_decorator

    modules = {
        'pandas': pandas_stub,
        'requests': requests_stub,
        'mage_ai': mage_stub,
        'mage_ai.data_preparation': data_preparation_stub,
        'mage_ai.data_preparation.decorators': decorators_stub,
    }
    source = Path(__file__).resolve().parents[1] / 'extract.py'

    with patch.dict(sys.modules, modules):
        spec = importlib.util.spec_from_file_location('extract_under_test', source)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

    return module


extract = _load_extract_module()


class LoadDataFromApiTests(unittest.TestCase):
    def setUp(self):
        extract.requests.get.reset_mock()
        extract.requests.get.side_effect = None
        extract.pd.read_csv.reset_mock()
        extract.pd.read_csv.side_effect = None
        extract.pd.read_csv.return_value = object()
        self.response = MagicMock()
        self.response.raw = MagicMock(name='raw_response')
        extract.requests.get.return_value = self.response

    def test_streams_response_into_pandas_with_bounded_timeout(self):
        result = extract.load_data_from_api()

        extract.requests.get.assert_called_once_with(
            extract.API_URL,
            timeout=(5, 60),
            stream=True,
        )
        self.response.raise_for_status.assert_called_once_with()
        self.assertTrue(self.response.raw.decode_content)
        extract.pd.read_csv.assert_called_once_with(
            self.response.raw,
            sep=',',
        )
        self.response.__exit__.assert_called_once_with(None, None, None)
        self.assertIs(result, extract.pd.read_csv.return_value)

    def test_http_error_stops_before_csv_parsing_and_closes_response(self):
        self.response.raise_for_status.side_effect = RuntimeError('HTTP 503')

        with self.assertRaisesRegex(RuntimeError, 'HTTP 503'):
            extract.load_data_from_api()

        extract.pd.read_csv.assert_not_called()
        self.response.__exit__.assert_called_once()

    def test_request_timeout_or_connection_error_is_propagated(self):
        extract.requests.get.side_effect = TimeoutError('request timed out')

        with self.assertRaisesRegex(TimeoutError, 'request timed out'):
            extract.load_data_from_api()

        extract.pd.read_csv.assert_not_called()

    def test_parser_error_still_closes_stream(self):
        extract.pd.read_csv.side_effect = ValueError('invalid CSV')

        with self.assertRaisesRegex(ValueError, 'invalid CSV'):
            extract.load_data_from_api()

        self.response.__exit__.assert_called_once()


if __name__ == '__main__':
    unittest.main()
