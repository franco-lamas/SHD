from dataclasses import FrozenInstanceError
from copy import deepcopy

import pandas as pd
import pytest

from SHDA.SHDA import SHDA
from SHDA.portfolio import OnlinePortfolioFrames, Portfolio


RESUMIDO_POSITION_COLUMNS = [
    'currency', 'summary_label', 'symbol', 'description', 'quantity', 'price',
    'amount', 'cost', 'variation', 'result', 'previous_price',
    'daily_variation', 'daily_result',
]
RESUMIDO_GROUP_COLUMNS = [
    'level', 'currency', 'summary_label', 'quantity', 'price', 'amount',
    'result', 'daily_result',
]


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


def resumido_payload():
    return {'Success': True, 'Error': {'Descripcion': 'ignored'}, 'Result': {
        'Activos': [
            {'Moneda': 'ARS', 'Resultado': '14,5', 'ResultadoDia': '-15,5',
             'Subtotal': '16,5', 'Especies': [
                 {'DETA': 'summary A', 'CANT': '1', 'PCIO': '2', 'IMPO': '3',
                  'Detalle': [
                      {'TICK': 'AAA', 'AMPL': 'synthetic A', 'CANT': '1.234,5',
                       'PCIO': '2,5', 'IMPO': '3,5', 'CAN0': '4,5', 'CAN3': '-5,5',
                       'GTOS': '6,5', 'CAN2': '7,5', 'GTIA': '8,5', 'AVEN': '9,5'},
                      {'TICK': None, 'AMPL': None, 'CANT': None},
                  ]},
                 {'DETA': 'summary B', 'CANT': '10', 'PCIO': '11', 'IMPO': '12',
                  'Detalle': [{'TICK': 'BBB', 'AMPL': 'synthetic B'}]},
             ]},
            {'Moneda': 'USD', 'Subtotal': 'synthetic subtotal', 'Especies': [
                {'DETA': 'summary C', 'Detalle': [{'TICK': 'CCC'}]},
            ]},
        ],
        'TotalPosicion': '13,5',
    }}


def test_resumido_contract_mapping_ordering_and_request():
    from SHDA.portfolio import SummaryPortfolioFrames

    client, session = client_for(resumido_payload())
    result = client.get_portfolio.resumido(' synthetic ')
    assert isinstance(result, SummaryPortfolioFrames)
    assert list(result.positions.columns) == RESUMIDO_POSITION_COLUMNS
    assert [str(dtype) for dtype in result.positions.dtypes] == [
        'string', 'string', 'string', 'string', 'Float64', 'Float64', 'Float64',
        'Float64', 'Float64', 'Float64', 'Float64', 'Float64', 'Float64']
    assert list(result.currency_groups.columns) == RESUMIDO_GROUP_COLUMNS
    assert [str(dtype) for dtype in result.currency_groups.dtypes] == [
        'string', 'string', 'string', 'Float64', 'Float64', 'Float64', 'Float64', 'Float64']
    assert result.positions[['currency', 'summary_label', 'symbol']].values.tolist() == [
        ['ARS', 'summary A', 'AAA'], ['ARS', 'summary A', pd.NA],
        ['ARS', 'summary B', 'BBB'], ['USD', 'summary C', 'CCC']]
    assert result.positions.iloc[0].tolist() == [
        'ARS', 'summary A', 'AAA', 'synthetic A', 1234.5, 2.5, 3.5, 4.5,
        -5.5, 6.5, 7.5, 8.5, 9.5]
    groups = result.currency_groups
    assert groups[['level', 'currency', 'summary_label']].values.tolist() == [
        ['portfolio', pd.NA, pd.NA], ['currency', 'ARS', pd.NA],
        ['species_summary', 'ARS', 'summary A'],
        ['species_summary', 'ARS', 'summary B'], ['currency', 'USD', pd.NA],
        ['species_summary', 'USD', 'summary C']]
    assert groups.iloc[0]['amount'] == 13.5
    assert groups.iloc[0][['quantity', 'price', 'result', 'daily_result']].isna().all()
    assert groups.iloc[1][['amount', 'result', 'daily_result']].tolist() == [16.5, 14.5, -15.5]
    assert groups.iloc[2][['quantity', 'price', 'amount']].tolist() == [1.0, 2.0, 3.0]
    assert groups.iloc[2][['result', 'daily_result']].isna().all()
    assert len(result.positions) == 4 and len(groups) == 6
    with pytest.raises(FrozenInstanceError):
        result.positions = pd.DataFrame()
    url, kwargs = session.posts[0]
    assert url == 'https://offline.test/Consultas/GetConsulta'
    assert kwargs['json'] == {'comitente': ' synthetic ', 'consolida': '0', 'proceso': '38',
                              'fechaDesde': None, 'fechaHasta': None, 'tipo': None,
                              'especie': None, 'comitenteMana': None}


def test_resumido_empty_nulls_and_optional_children():
    client, _ = client_for({'Success': True, 'Result': {'Activos': []}})
    result = client.get_portfolio.resumido('synthetic')
    assert result.positions.empty
    assert list(result.positions.columns) == RESUMIDO_POSITION_COLUMNS
    assert list(result.currency_groups.columns) == RESUMIDO_GROUP_COLUMNS
    assert len(result.currency_groups) == 1
    assert pd.isna(result.currency_groups.iloc[0]['amount'])
    client, _ = client_for({'Success': True, 'Result': {'Activos': [
        {'Moneda': None}, {'Moneda': 'ARS', 'Especies': None},
        {'Moneda': 'USD', 'Especies': [{'DETA': None, 'Detalle': None}]},
    ], 'TotalPosicion': None}})
    result = client.get_portfolio.resumido('synthetic')
    assert result.positions.empty
    assert result.currency_groups['level'].tolist() == [
        'portfolio', 'currency', 'currency', 'currency', 'species_summary']
    assert result.currency_groups.iloc[0]['amount'] is pd.NA


@pytest.mark.parametrize('bad', [
    None, [], {}, {'Success': False}, {'Success': 1, 'Result': {}},
    {'Success': True, 'Result': None}, {'Success': True, 'Result': {}},
    {'Success': True, 'Result': {'Activos': None}},
    {'Success': True, 'Result': {'Activos': {}}},
    {'Success': True, 'Result': {'Activos': [None]}},
    {'Success': True, 'Result': {'Activos': [{'Especies': {}}]}},
    {'Success': True, 'Result': {'Activos': [{'Especies': [None]}]}},
    {'Success': True, 'Result': {'Activos': [{'Especies': [{'Detalle': {}}]}]}},
    {'Success': True, 'Result': {'Activos': [{'Especies': [{'Detalle': [None]}]}]}},
    ValueError('unsafe synthetic JSON detail'),
])
def test_resumido_invalid_shapes_are_safe(bad):
    client, _ = client_for(bad)
    with pytest.raises(ValueError, match='^Invalid online portfolio response$'):
        client.get_portfolio.resumido('synthetic')


@pytest.mark.parametrize('value', [None, '', '  ', '\t'])
def test_resumido_invalid_comitente_does_not_post(value):
    client, session = client_for(resumido_payload())
    with pytest.raises(ValueError, match='comitente'):
        client.get_portfolio.resumido(value)
    assert session.posts == []


def test_resumido_http_error_is_status_only():
    client, _ = client_for(resumido_payload(), status=503)
    with pytest.raises(ValueError, match='^Error al realizar la solicitud: 503$'):
        client.get_portfolio.resumido('synthetic')


def test_account_preserves_request_and_output_with_warning():
    data = {'Result': {'Activos': [{'IMPO': 7}, {'Subtotal': [{'TICK': 'SYN', 'CANT': 2}]}]}}
    client, session = client_for(deepcopy(data))
    with pytest.warns(DeprecationWarning):
        frame = client.account('synthetic')
    assert list(frame.columns) == ['IMPO', 'ESPE', 'TESP', 'NERE', 'GTOS', 'DETA', 'TIPO', 'Hora', 'AMPL', 'DIVI', 'TICK', 'CANT', 'PCIO', 'CAN3', 'CAN2', 'CAN0']
    assert frame.iloc[0][['IMPO', 'ESPE']].tolist() == [7, 'Cash']
    assert frame.iloc[1][['TICK', 'CANT']].tolist() == ['SYN', 2]
    assert session.posts[0][1]['json'] == {'comitente': 'synthetic', 'consolida': '0', 'proceso': '22', 'fechaDesde': None, 'fechaHasta': None, 'tipo': None, 'especie': None, 'comitenteMana': None}
