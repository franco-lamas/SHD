from dataclasses import FrozenInstanceError
from copy import deepcopy

import pandas as pd
import pytest

from SHDA.SHDA import SHDA
from SHDA.portfolio import OnlinePortfolioFrames, Portfolio


class FakeResponse:
    def __init__(self, payload, status=200):
        self.payload = payload
        self.status_code = status

    def json(self):
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


class FakeSession:
    def __init__(self, payload, status=200):
        self.response = FakeResponse(payload, status)
        self.posts = []

    def post(self, url, **kwargs):
        self.posts.append((url, kwargs))
        return self.response


def client_for(payload, status=200):
    session = FakeSession(payload, status)
    client = SHDA.__new__(SHDA)
    client._SHDA__s = session
    client._SHDA__host = 'offline.test'
    client._SHDA__is_user_logged_in = True
    client.get_portfolio = Portfolio({}, 'offline.test', session)
    return client, session


def payload():
    return {'Success': True, 'Error': {'Descripcion': 'ignored'}, 'Result': {
        'Activos': [{'ESPE': 'category', 'Subtotal': [{
            'TICK': 'SYN', 'AMPL': 'synthetic', 'DETA': 'available',
            'CANT': '1.234,5', 'PCIO': '2,5', 'IMPO': '3,5',
            'CAN2': '4,5', 'CAN0': '5,5', 'CAN3': '-6,5',
            'GTOS': '7,5', 'Hora': '12:00',
            'APERTURA': [{'DETA': 'first', 'IMPO': '8,5', 'GTIA': '9,5'},
                         {'DETA': 'second', 'IMPO': None, 'GTIA': '-'}],
        }]}],
        'Totales': {'TotalPosicion': '10,5', 'Detalle': [
            {'DETA': 'synthetic detail', 'CANT': '11,5', 'TCAM': '12,5',
             'IMPO': '13,5', 'Hora': 'ignored', 'TIPO': 'ignored'}]}}}


POSITION_COLUMNS = ['category', 'symbol', 'description', 'status', 'quantity', 'price',
                    'amount', 'portfolio_share', 'cost', 'variation', 'result', 'time']
TOTAL_COLUMNS = ['level', 'label', 'quantity', 'exchange_rate', 'amount']
MATURITY_COLUMNS = ['category', 'symbol', 'maturity', 'balance', 'guarantee']


def assert_schema(frame, columns, text):
    assert list(frame.columns) == columns
    assert [str(dtype) for dtype in frame.dtypes] == [
        'string' if column in text else 'Float64' for column in columns]


def test_online_maps_sections_and_request():
    client, session = client_for(payload())
    result = client.get_portfolio.online(' synthetic ')
    assert isinstance(result, OnlinePortfolioFrames)
    assert_schema(result.positions, POSITION_COLUMNS, {'category', 'symbol', 'description', 'status', 'time'})
    assert_schema(result.totals, TOTAL_COLUMNS, {'level', 'label'})
    assert_schema(result.maturities, MATURITY_COLUMNS, {'category', 'symbol', 'maturity'})
    assert result.positions.iloc[0].tolist() == ['category', 'SYN', 'synthetic', 'available', 1234.5, 2.5, 3.5, 4.5, 5.5, -6.5, 7.5, '12:00']
    assert result.maturities.iloc[0].tolist() == ['category', 'SYN', 'first', 8.5, 9.5]
    assert result.maturities.iloc[1][['category', 'symbol', 'maturity']].tolist() == ['category', 'SYN', 'second']
    assert result.maturities.iloc[1][['balance', 'guarantee']].isna().all()
    assert result.totals.iloc[0][['level', 'label', 'amount']].tolist() == ['portfolio', 'Total Portafolio', 10.5]
    assert result.totals.iloc[0][['quantity', 'exchange_rate']].isna().all()
    assert result.totals.iloc[1].tolist() == ['detail', 'synthetic detail', 11.5, 12.5, 13.5]
    assert len(result.positions) == 1 and len(result.totals) == 2
    with pytest.raises(FrozenInstanceError):
        result.positions = pd.DataFrame()
    url, kwargs = session.posts[0]
    assert url == 'https://offline.test/Consultas/GetConsulta'
    assert kwargs['json'] == {'comitente': ' synthetic ', 'consolida': '0', 'proceso': '22',
                              'fechaDesde': None, 'fechaHasta': None, 'tipo': None,
                              'especie': None, 'comitenteMana': None}


def test_empty_and_nullable_sections():
    client, _ = client_for({'Success': True, 'Result': {'Activos': [], 'Totales': {}}})
    result = client.get_portfolio.online('synthetic')
    assert_schema(result.positions, POSITION_COLUMNS, {'category', 'symbol', 'description', 'status', 'time'})
    assert_schema(result.maturities, MATURITY_COLUMNS, {'category', 'symbol', 'maturity'})
    assert_schema(result.totals, TOTAL_COLUMNS, {'level', 'label'})
    assert result.positions.empty and result.maturities.empty
    assert len(result.totals) == 1 and pd.isna(result.totals.iloc[0]['amount'])
    client, _ = client_for({'Success': True, 'Result': {'Activos': [
        {'Subtotal': None}, {'Subtotal': [{'CANT': 'invalid'}, {'APERTURA': None}]}],
        'Totales': {'Detalle': None}}})
    result = client.get_portfolio.online('synthetic')
    assert len(result.positions) == 2 and result.positions.isna().all().all()
    assert result.maturities.empty and len(result.totals) == 1


@pytest.mark.parametrize('value', [None, '', '  ', '\t'])
def test_invalid_comitente_does_not_post(value):
    client, session = client_for(payload())
    with pytest.raises(ValueError, match='comitente'):
        client.get_portfolio.online(value)
    assert session.posts == []


@pytest.mark.parametrize('bad', [None, [], {}, {'Success': False}, {'Success': 1, 'Result': {}},
    {'Success': True, 'Result': None}, {'Success': True, 'Result': {}},
    {'Success': True, 'Result': {'Activos': None, 'Totales': {}}},
    {'Success': True, 'Result': {'Activos': [], 'Totales': None}},
    {'Success': True, 'Result': {'Activos': [None], 'Totales': {}}},
    {'Success': True, 'Result': {'Activos': [{'Subtotal': {}}], 'Totales': {}}},
    {'Success': True, 'Result': {'Activos': [{'Subtotal': [None]}], 'Totales': {}}},
    {'Success': True, 'Result': {'Activos': [{'Subtotal': [{'APERTURA': {}}]}], 'Totales': {}}},
    {'Success': True, 'Result': {'Activos': [{'Subtotal': [{'APERTURA': [None]}]}], 'Totales': {}}},
    {'Success': True, 'Result': {'Activos': [], 'Totales': {'Detalle': {}}}},
    {'Success': True, 'Result': {'Activos': [], 'Totales': {'Detalle': [None]}}},
    ValueError('unsafe JSON detail')])
def test_invalid_shapes_are_safe(bad):
    client, _ = client_for(bad)
    with pytest.raises(ValueError, match='^Invalid online portfolio response$'):
        client.get_portfolio.online('synthetic')


def test_http_error_is_status_only():
    client, _ = client_for(payload(), status=503)
    with pytest.raises(ValueError, match='^Error al realizar la solicitud: 503$'):
        client.get_portfolio.online('synthetic')


def test_account_preserves_request_and_output_with_warning():
    data = {'Result': {'Activos': [{'IMPO': 7}, {'Subtotal': [{'TICK': 'SYN', 'CANT': 2}]}]}}
    client, session = client_for(deepcopy(data))
    with pytest.warns(DeprecationWarning):
        frame = client.account('synthetic')
    assert list(frame.columns) == ['IMPO', 'ESPE', 'TESP', 'NERE', 'GTOS', 'DETA', 'TIPO', 'Hora', 'AMPL', 'DIVI', 'TICK', 'CANT', 'PCIO', 'CAN3', 'CAN2', 'CAN0']
    assert frame.iloc[0][['IMPO', 'ESPE']].tolist() == [7, 'Cash']
    assert frame.iloc[1][['TICK', 'CANT']].tolist() == ['SYN', 2]
    assert session.posts[0][1]['json'] == {'comitente': 'synthetic', 'consolida': '0', 'proceso': '22', 'fechaDesde': None, 'fechaHasta': None, 'tipo': None, 'especie': None, 'comitenteMana': None}
