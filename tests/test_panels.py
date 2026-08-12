import json

import numpy as np
import pandas as pd
import pytest

from SHDA.SHDA import SHDA
from tests.fixtures.panels import depth_rows, panel_payload, panels_by_name, security_row


class FakeResponse:
    status_code = 200

    def __init__(self, payload):
        self._payload = payload

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, panels=None, payload=None):
        self.panels = panels or panels_by_name()
        self.payload = payload
        self.posts = []

    def post(self, url, headers=None, data=None, **kwargs):
        self.posts.append({'url': url, 'headers': headers, 'data': data})
        if self.payload is not None:
            return FakeResponse(self.payload)
        panel = json.loads(data)['panel']
        return FakeResponse(panel_payload(self.panels[panel]))


def shda_with_session(session):
    hb = SHDA.__new__(SHDA)
    hb._SHDA__s = session
    hb._SHDA__host = 'offline.test'
    hb._SHDA__is_user_logged_in = True
    return hb


def assert_native_depth_numbers(depth):
    for level in depth:
        assert set(level) == {'price', 'quantity', 'orders'}
        for value in level.values():
            assert type(value) in (int, float)
            assert type(value).__module__ == 'builtins'


SECURITY_METHODS = [
    ('get_bluechips', ('24hs',)),
    ('get_galpones', ('24hs',)),
    ('get_cedear', ('24hs',)),
    ('get_bonds', ('24hs',)),
    ('get_short_term_bonds', ('24hs',)),
    ('get_corporate_bonds', ('24hs',)),
]

NO_SETTLEMENT_METHODS = [
    ('get_options', ()),
    ('get_repos', ()),
    ('get_MERVAL', ()),
]


@pytest.mark.parametrize(('method_name', 'args'), SECURITY_METHODS + NO_SETTLEMENT_METHODS)
def test_default_and_include_depth_false_preserve_output(method_name, args):
    hb = shda_with_session(FakeSession())
    method = getattr(hb, method_name)

    default = method(*args)
    explicit_false = method(*args, include_depth=False)

    assert 'bid_depth' not in default.columns
    assert 'ask_depth' not in default.columns
    pd.testing.assert_frame_equal(default, explicit_false)


def test_include_depth_uses_python_objects_and_normalizes_bad_shapes():
    hb = shda_with_session(FakeSession(payload=panel_payload(depth_rows())))

    df = hb.get_bluechips('24hs', include_depth=True)

    assert list(df.columns[-2:]) == ['bid_depth', 'ask_depth']
    assert df.loc[0, 'bid_depth'] == [{'price': 939.5, 'quantity': 2033, 'orders': 7}]
    assert df.loc[0, 'ask_depth'] == [{'price': 940, 'quantity': 1100, 'orders': 3}]
    assert isinstance(df.loc[0, 'bid_depth'], list)
    assert isinstance(df.loc[0, 'bid_depth'][0], dict)
    assert set(df.loc[0, 'bid_depth'][0]) == {'price', 'quantity', 'orders'}
    assert set(df.loc[0, 'ask_depth'][0]) == {'price', 'quantity', 'orders'}
    assert df.loc[1, 'bid_depth'] == []
    assert df.loc[2, 'bid_depth'] == []
    assert df.loc[3, 'ask_depth'] == []


def test_include_depth_omits_raw_position_and_broker_fields():
    hb = shda_with_session(FakeSession(payload=panel_payload([security_row('ALUA')])))

    df = hb.get_bluechips('24hs', include_depth=True)
    public_keys = set(df.loc[0, 'bid_depth'][0]) | set(df.loc[0, 'ask_depth'][0])

    forbidden_keys = {
        'position', 'Pos', 'broker', 'Buyer', 'Seller',
        'BuyPrice', 'BuyQuantity', 'SellPrice', 'SellQuantity', 'NumberOfOrders',
    }
    assert public_keys.isdisjoint(forbidden_keys)


def test_include_depth_parses_argentine_numeric_strings():
    hb = shda_with_session(FakeSession(payload=panel_payload([security_row('ALUA')])))

    df = hb.get_bluechips('24hs', include_depth=True)
    bid_level = df.loc[0, 'bid_depth'][0]

    assert bid_level['price'] == 939.5
    assert bid_level['quantity'] == 2033
    assert bid_level['orders'] == 7
    assert isinstance(bid_level['orders'], (int, float))


def test_include_depth_returns_native_numbers_not_numpy_or_pandas_scalars():
    row = security_row('ALUA')
    buy_level = row['StockDepthBox']['PriceDepthBox']['BuySide'][0]
    sell_level = row['StockDepthBox']['PriceDepthBox']['SellSide'][0]
    buy_level.update({
        'BuyPrice': np.float64(951.5),
        'BuyQuantity': np.int64(10),
        'NumberOfOrders': np.float64(1.0),
    })
    sell_level.update({
        'SellPrice': np.float64(952.0),
        'SellQuantity': np.int64(11),
        'NumberOfOrders': np.int64(2),
    })
    hb = shda_with_session(FakeSession(payload=panel_payload([row])))

    df = hb.get_bluechips('24hs', include_depth=True)

    assert df.loc[0, 'bid_depth'] == [{'price': 951.5, 'quantity': 10, 'orders': 1}]
    assert df.loc[0, 'ask_depth'] == [{'price': 952, 'quantity': 11, 'orders': 2}]
    assert_native_depth_numbers(df.loc[0, 'bid_depth'])
    assert_native_depth_numbers(df.loc[0, 'ask_depth'])


def test_include_depth_omits_pd_na_nan_and_non_finite_levels():
    row = security_row('ALUA')
    price_depth = row['StockDepthBox']['PriceDepthBox']
    price_depth['BuySide'] = [
        {'BuyPrice': pd.NA, 'BuyQuantity': '10', 'NumberOfOrders': '1'},
        {'BuyPrice': '951,500', 'BuyQuantity': np.nan, 'NumberOfOrders': '1'},
        {'BuyPrice': '951,500', 'BuyQuantity': '10', 'NumberOfOrders': np.inf},
    ]
    price_depth['SellSide'] = [
        {'SellPrice': None, 'SellQuantity': '11', 'NumberOfOrders': '2'},
        {'SellPrice': 'not-a-number', 'SellQuantity': '11', 'NumberOfOrders': '2'},
    ]
    hb = shda_with_session(FakeSession(payload=panel_payload([row])))

    df = hb.get_bluechips('24hs', include_depth=True)

    assert df.loc[0, 'bid_depth'] == []
    assert df.loc[0, 'ask_depth'] == []


def test_include_depth_returns_deep_copies():
    rows = [security_row('ALUA')]
    hb = shda_with_session(FakeSession(payload=panel_payload(rows)))

    df = hb.get_bluechips('24hs', include_depth=True)
    df.loc[0, 'bid_depth'][0]['price'] = 1

    assert rows[0]['StockDepthBox']['PriceDepthBox']['BuySide'][0]['BuyPrice'] == '939,500'


def test_options_keep_depth_after_non_option_rows_are_filtered():
    hb = shda_with_session(FakeSession())


    df = hb.get_options(include_depth=True)

    assert len(df) == 1
    assert df.iloc[0]['symbol'] == 'ALUAC100'
    assert df.iloc[0]['bid_depth'] == [{'price': 939.5, 'quantity': 2033, 'orders': 7}]


def test_repos_keep_index_with_depth_columns():
    hb = shda_with_session(FakeSession())

    df = hb.get_repos(include_depth=True)

    assert list(df.index.names) == ['symbol', 'settlement']
    assert list(df.columns[-2:]) == ['bid_depth', 'ask_depth']


def test_merval_absent_depth_is_empty_list():
    hb = shda_with_session(FakeSession())

    df = hb.get_MERVAL(include_depth=True)

    assert df.loc[0, 'bid_depth'] == []
    assert df.loc[0, 'ask_depth'] == []


def test_unsafe_depth_alignment_raises_explicit_method_error():
    hb = shda_with_session(FakeSession())
    append_depth = hb._SHDA__append_depth

    with pytest.raises(ValueError, match='Depth is unsupported for get_bluechips: unsafe row alignment'):
        append_depth(pd.DataFrame([{'symbol': 'ALUA'}]), [security_row('ALUA'), security_row('BOLT')], 'get_bluechips', True)


def test_removed_48hs_settlement_raises_before_http():
    session = FakeSession()
    hb = shda_with_session(session)

    with pytest.raises(ValueError, match="BYMA removed/deprecated settlement '48hs'.*spot.*24hs"):
        hb.get_bluechips('48hs')

    assert session.posts == []
