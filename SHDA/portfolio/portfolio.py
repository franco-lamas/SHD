import datetime
from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class OnlinePortfolioFrames:
    positions: pd.DataFrame
    totals: pd.DataFrame
    maturities: pd.DataFrame


@dataclass(frozen=True)
class SummaryPortfolioFrames:
    positions: pd.DataFrame
    currency_groups: pd.DataFrame


_POSITION_FIELDS = {
    'category': None, 'symbol': 'TICK', 'description': 'AMPL', 'status': 'DETA',
    'quantity': 'CANT', 'price': 'PCIO', 'amount': 'IMPO', 'portfolio_share': 'CAN2',
    'cost': 'CAN0', 'variation': 'CAN3', 'result': 'GTOS', 'time': 'Hora',
}
_TOTAL_FIELDS = {'level': None, 'label': None, 'quantity': 'CANT', 'exchange_rate': 'TCAM', 'amount': 'IMPO'}
_MATURITY_FIELDS = {'category': None, 'symbol': None, 'maturity': 'DETA', 'balance': 'IMPO', 'guarantee': 'GTIA'}
_SUMMARY_POSITION_FIELDS = {
    'currency': None, 'summary_label': None, 'symbol': 'TICK', 'description': 'AMPL',
    'quantity': 'CANT', 'price': 'PCIO', 'amount': 'IMPO', 'cost': 'CAN0',
    'variation': 'CAN3', 'result': 'GTOS', 'previous_price': 'CAN2',
    'daily_variation': 'GTIA', 'daily_result': 'AVEN',
}
_SUMMARY_GROUP_FIELDS = {
    'level': None, 'currency': None, 'summary_label': None, 'quantity': None,
    'price': None, 'amount': None, 'result': None, 'daily_result': None,
}
_SHAPE_ERROR = 'Invalid online portfolio response'


def _object(value):
    if not isinstance(value, dict):
        raise ValueError(_SHAPE_ERROR)
    return value


def _items(value, optional=False):
    if optional and value is None:
        return []
    if not isinstance(value, list):
        raise ValueError(_SHAPE_ERROR)
    return [_object(item) for item in value]


def _frame(rows, fields, text_columns):
    frame = pd.DataFrame(rows, columns=fields)
    for column in fields:
        if column in text_columns:
            frame[column] = frame[column].astype('string')
        else:
            values = frame[column].map(
                lambda value: value.replace('.', '').replace(',', '.') if isinstance(value, str) else value
            )
            frame[column] = pd.to_numeric(values, errors='coerce').astype('Float64')
    return frame


def _parse_online(result):
    result = _object(result)
    assets = _items(result.get('Activos'))
    totals = _object(result.get('Totales'))
    positions, maturities = [], []
    for asset in assets:
        for subtotal in _items(asset.get('Subtotal'), optional=True):
            position = {name: subtotal.get(source) for name, source in _POSITION_FIELDS.items() if source}
            position['category'] = asset.get('ESPE')
            positions.append(position)
            for maturity in _items(subtotal.get('APERTURA'), optional=True):
                maturities.append({
                    'category': asset.get('ESPE'), 'symbol': subtotal.get('TICK'),
                    'maturity': maturity.get('DETA'), 'balance': maturity.get('IMPO'),
                    'guarantee': maturity.get('GTIA'),
                })
    total_rows = [{'level': 'portfolio', 'label': 'Total Portafolio',
                   'amount': totals.get('TotalPosicion')}]
    for detail in _items(totals.get('Detalle'), optional=True):
        total_rows.append({'level': 'detail', 'label': detail.get('DETA'),
                           'quantity': detail.get('CANT'), 'exchange_rate': detail.get('TCAM'),
                           'amount': detail.get('IMPO')})
    return OnlinePortfolioFrames(
        positions=_frame(positions, _POSITION_FIELDS, {'category', 'symbol', 'description', 'status', 'time'}),
        totals=_frame(total_rows, _TOTAL_FIELDS, {'level', 'label'}),
        maturities=_frame(maturities, _MATURITY_FIELDS, {'category', 'symbol', 'maturity'}),
    )


def _parse_resumido(result):
    result = _object(result)
    assets = _items(result.get('Activos'))
    positions = []
    groups = [{'level': 'portfolio', 'amount': result.get('TotalPosicion')}]
    for asset in assets:
        currency = asset.get('Moneda')
        groups.append({'level': 'currency', 'currency': currency,
                       'amount': asset.get('Subtotal'), 'result': asset.get('Resultado'),
                       'daily_result': asset.get('ResultadoDia')})
        for species in _items(asset.get('Especies'), optional=True):
            label = species.get('DETA')
            groups.append({'level': 'species_summary', 'currency': currency,
                           'summary_label': label, 'quantity': species.get('CANT'),
                           'price': species.get('PCIO'), 'amount': species.get('IMPO')})
            for detail in _items(species.get('Detalle'), optional=True):
                position = {name: detail.get(source) for name, source in _SUMMARY_POSITION_FIELDS.items() if source}
                position.update(currency=currency, summary_label=label)
                positions.append(position)
    return SummaryPortfolioFrames(
        positions=_frame(positions, _SUMMARY_POSITION_FIELDS,
                         {'currency', 'summary_label', 'symbol', 'description'}),
        currency_groups=_frame(groups, _SUMMARY_GROUP_FIELDS,
                               {'level', 'currency', 'summary_label'}),
    )


class Portfolio:
    """
    Clase Portfolio que interactúa con una API para obtener y procesar información de activos de un comitente
    en una fecha específica y en una moneda determinada.
    
    Atributos:
        headers (dict): Encabezados HTTP que se utilizan en las solicitudes a la API.
        host (str): Host o dominio donde se realiza la consulta.
        session (requests.Session): Sesión de solicitud HTTP que mantiene la persistencia entre las solicitudes.
    """

    def __init__(self, headers, host, session):
        """
        Constructor de la clase Portfolio.

        Parámetros:
            headers (dict): Encabezados HTTP que se utilizan en las solicitudes a la API.
            host (str): Host o dominio donde se realiza la consulta.
            session (requests.Session): Sesión de solicitud HTTP.
        """
        self.__headers = headers
        self.__host = host
        self.__s = session
        
    def online(self, comitente):
        """Return the authenticated TM Online portfolio as separate frames."""
        if comitente is None or not str(comitente).strip():
            raise ValueError('comitente is required')
        payload = {
            'comitente': str(comitente), 'consolida': '0', 'proceso': '22',
            'fechaDesde': None, 'fechaHasta': None, 'tipo': None,
            'especie': None, 'comitenteMana': None,
        }
        response = self.__s.post(f'https://{self.__host}/Consultas/GetConsulta', json=payload)
        if response.status_code != 200:
            raise ValueError(f'Error al realizar la solicitud: {response.status_code}')
        try:
            envelope = response.json()
        except ValueError:
            raise ValueError(_SHAPE_ERROR) from None
        if not isinstance(envelope, dict) or envelope.get('Success') is not True:
            raise ValueError(_SHAPE_ERROR)
        return _parse_online(envelope.get('Result'))

    def resumido(self, comitente):
        """Return authenticated TM Resumido positions and aggregate groups."""
        if comitente is None or not str(comitente).strip():
            raise ValueError('comitente is required')
        payload = {
            'comitente': str(comitente), 'consolida': '0', 'proceso': '38',
            'fechaDesde': None, 'fechaHasta': None, 'tipo': None,
            'especie': None, 'comitenteMana': None,
        }
        response = self.__s.post(f'https://{self.__host}/Consultas/GetConsulta', json=payload)
        if response.status_code != 200:
            raise ValueError(f'Error al realizar la solicitud: {response.status_code}')
        try:
            envelope = response.json()
        except ValueError:
            raise ValueError(_SHAPE_ERROR) from None
        if not isinstance(envelope, dict) or envelope.get('Success') is not True:
            raise ValueError(_SHAPE_ERROR)
        return _parse_resumido(envelope.get('Result'))

    def by_date(self, comitente, date, moneda):
        """
        Obtiene los activos de un comitente en una fecha específica y en una moneda determinada, 
        procesando la respuesta de la API para devolverla en formato DataFrame.

        Parámetros:
            comitente (str): ID del comitente.
            date (str): Fecha en formato "YYYY-MM-DD" para la consulta.
            moneda (str): Moneda en la que se requiere obtener los activos ("ARS" o "USD").

        Retorna:
            pd.DataFrame: DataFrame con los datos procesados de los activos.

        Lanza:
            ValueError: Si la moneda no es válida o si la fecha no tiene el formato esperado.
        """
        
        # Convertir la fecha en un objeto datetime
        try:
            date = datetime.datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            raise ValueError(f"La fecha '{date}' no tiene el formato correcto (YYYY-MM-DD).")

        # Formatear la fecha al formato "DD/MM/YYYY"
        date = date.strftime("%d/%m/%Y")

        # Mapa de monedas para determinar el proceso
        proceso_map = {"ARS": 10, "USD": 91}

        # Validar que la moneda sea válida
        if moneda not in proceso_map:
            raise ValueError(f"Moneda '{moneda}' no válida.")

        # Cargar los datos a consultar en un diccionario
        payload = {
            "comitente": str(comitente),
            "consolida": "0",
            "proceso": str(proceso_map.get(moneda)),
            "fechaDesde": str(date),
            "tipo": "00"
        }

        # Realizar la solicitud a la API
        response = self.__s.post(f"https://{self.__host}/Consultas/GetConsulta", json=payload)
        
        # Verificar si la respuesta fue exitosa
        if response.status_code != 200:
            raise ValueError(f"Error al realizar la solicitud: {response.status_code}")
        
        # Convertir la respuesta JSON en un objeto Python
        portfolio = response.json()

        # Inicializar una lista para almacenar los activos procesados
        activos = []

        # Iterar sobre los activos obtenidos de la respuesta
        for activo in portfolio['Result']['Activos']:
            for subtotal in activo['Subtotal']:
                # Crear un diccionario con los datos relevantes del activo y su subtotal
                activo_data = {
                    'symbol': subtotal['TICK'],
                    'description': subtotal['AMPL'],
                    'position_size': subtotal['CANT'],
                    'position_price': subtotal['CAN0'],
                    'date_close': subtotal['PCIO'],
                    'position': subtotal['IMPO'],                    
                    'PNL': subtotal['GTOS'],
                    'group': activo['ESPE'],                    
                }
                # Agregar los datos procesados del activo a la lista
                activos.append(activo_data)

        # Convertir la lista de activos en un DataFrame de pandas
        activos_df=pd.DataFrame(activos)

        tenencia_disponible = next(
                (item["IMPO"] for item in portfolio["Result"]["Activos"] if item["ESPE"] == "Cuenta Corriente"),
                None
            )

        activos_df.loc[activos_df['group'] == 'Cuenta Corriente', 'position'] = tenencia_disponible
        activos_df.loc[activos_df['group'] == 'Cuenta Corriente', 'description'] = "Liquidez"
        # Retornar el DataFrame con los datos procesados
        return activos_df
