import pandas as pd
import requests

if 'data_loader' not in globals():
    from mage_ai.data_preparation.decorators import data_loader
if 'test' not in globals():
    from mage_ai.data_preparation.decorators import test


API_URL = 'https://storage.googleapis.com/uber-data-engineering-project-darshil/uber_data.csv'
REQUEST_TIMEOUT = (5, 60)  # connect timeout, read timeout


@data_loader
def load_data_from_api(*args, **kwargs):
    """Stream the source CSV into pandas without buffering a second full copy."""
    with requests.get(API_URL, timeout=REQUEST_TIMEOUT, stream=True) as response:
        response.raise_for_status()
        # Requests exposes the urllib3 response; enable transparent gzip decoding
        # before pandas reads from the streaming file-like object.
        response.raw.decode_content = True
        return pd.read_csv(response.raw, sep=',')


@test
def test_output(output, *args) -> None:
    """
    Template code for testing the output of the block.
    """
    assert output is not None, 'The output is undefined'
