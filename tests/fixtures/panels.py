from copy import deepcopy


def depth(bid_price='939,500', ask_price='940,000'):
    return {
        'StockDepthBox': {
            'PriceDepthBox': {
                'BuySide': [{
                    'Pos': 1,
                    'Buyer': 'BUYER-BROKER',
                    'BuyPrice': bid_price,
                    'BuyQuantity': '2.033',
                    'NumberOfOrders': '7',
                }],
                'SellSide': [{
                    'Pos': 1,
                    'Seller': 'SELLER-BROKER',
                    'SellPrice': ask_price,
                    'SellQuantity': '1.100',
                    'NumberOfOrders': '3',
                }],
            }
        }
    }


def security_row(symbol='ALUA', panel='accionesLideres', strike=0, term='2', depth_shape='valid'):
    row = {
        'Symbol': symbol,
        'Term': term,
        'BuyQuantity': '10',
        'BuyPrice': '100.5',
        'SellPrice': '101.5',
        'SellQuantity': '11',
        'LastPrice': '101',
        'VariationRate': '1.5',
        'StartPrice': '99',
        'MaxPrice': '102',
        'MinPrice': '98',
        'PreviousClose': '99.5',
        'TotalAmountTraded': '10000',
        'TotalQuantityTraded': '100',
        'Trades': '5',
        'TradeDate': '20260810',
        'Hour': '10:15:00',
        'MaturityDate': '20261220',
        'StrikePrice': strike,
        'PutOrCall': 1,
        'Issuer': 'ALUA',
        'Panel': panel,
        'CantDias': 1,
        'ClosePrice': '100.9',
    }
    if depth_shape == 'valid':
        row.update(depth())
    elif depth_shape == 'null':
        row['StockDepthBox'] = None
    elif depth_shape == 'malformed':
        row['StockDepthBox'] = {'PriceDepthBox': {'BuySide': {'Price': 1}, 'SellSide': None}}
    return row


def depth_rows():
    return [
        security_row('VALID', depth_shape='valid'),
        security_row('MISSING', depth_shape='missing'),
        security_row('NULL', depth_shape='null'),
        security_row('MALFORMED', depth_shape='malformed'),
    ]


def panel_payload(rows):
    return {'Result': {'Stocks': deepcopy(rows)}}


def panels_by_name():
    return {
        'accionesLideres': [security_row('ALUA', 'accionesLideres')],
        'panelGeneral': [security_row('BOLT', 'panelGeneral')],
        'cedears': [security_row('AAPL', 'cedears')],
        'rentaFija': [security_row('AL30', 'rentaFija')],
        'letes': [security_row('S31A6', 'letes')],
        'obligaciones': [security_row('YMCJO', 'obligaciones')],
        'opciones': [
            security_row('ALUA', 'opciones', strike=0),
            security_row('ALUAC100', 'opciones', strike=100),
        ],
        'indices': [security_row('MERVAL', 'indices', depth_shape='missing')],
        'cauciones': [security_row('PESOS', 'cauciones')],
    }
