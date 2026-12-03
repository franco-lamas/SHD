# Simple Homebroker Data API (SHDA)
## Overview
Simple Homebroker Data API (SHDA) es una API para conectar cualquier script de python al mercado para recibir información de cotizaciones en tiempo real. Fue desarrollada en conjunto por Marcelo Colom, [St1tch](https://twitter.com/St1tch_BL) y [Franco Lamas](https://www.linkedin.com/in/franco-lamas/), ademas utliza parte del codigo de [pyhomebroker](https://github.com/crapher/pyhomebroker) desarrollada por [Diego Degese](https://twitter.com/diegodegese).

**Necesita una cuenta en uno de los [Brokers Soportados](#Brokers-Soportados).**

# Uso
## Inicialización

    import SHDA
    hb=SHDA.SHDA(broker,dni,user,password)

## Datos de mercados
| Plazo |Parametro|
| ------------ | :------------: |
| 24hs |"24hs"|
| CI |"spot"|

BYMA removió el plazo histórico de contado normal. Use `"24hs"` o `"spot"`.

### Cotizaciones de Bonos

    hb.get_bonds("24hs")

### Cotizaciones de Letras

    hb.get_short_term_bonds("24hs")

### Cotizaciones de Bonos Coporativos
    hb.get_corporate_bonds("24hs")

### Cotizaciones del Panel MERVAL

    hb.get_bluechips("24hs")

### Cotizaciones del Panel General

    hb.get_galpones("24hs")

### Cotizaciones de CEDEAR

    hb.get_cedear("24hs")

### Profundidad de mercado

Las cotizaciones de panel mantienen su salida tradicional por defecto. Para agregar las columnas `bid_depth` y `ask_depth`, use `include_depth=True`:

    hb.get_bluechips("24hs", include_depth=True)

### Cotizaciones de los índices 

    hb.get_MERVAL()
    
### Cotizaciones de opciones

    hb.get_options()

### Cotizaciones de Favoritos
Esta opcion no necesita parametros.

    hb.get_personal_portfolio()

### Tenencias online

Con una sesión autenticada de Home Broker TM, consultá las tenencias indicando
el comitente explícitamente; no se descubre automáticamente. El resultado reúne
DataFrames separados para posiciones, totales y vencimientos, sin repetir los
totales por posición:

```python
from SHDA.portfolio import OnlinePortfolioFrames

online = hb.get_portfolio.online(comitente)
assert isinstance(online, OnlinePortfolioFrames)
print(online.positions)
print(online.totals)
print(online.maturities)

# Cada sección se exporta por separado, si se necesita.
online.positions.to_csv("positions.csv", index=False)
online.totals.to_csv("totals.csv", index=False)
online.maturities.to_csv("maturities.csv", index=False)
```

`hb.account(comitente)` conserva su salida anterior, pero está deprecado, no recibirá nuevas actualizaciones y será eliminado en una versión futura. Emite `DeprecationWarning`; para el nuevo resultado, usá `hb.get_portfolio.online(comitente)`.

### Tenencias resumidas

La consulta Resumido usa datos autenticados de Home Broker TM y requiere el
comitente explícito. Su contrato es distinto del de Online: devuelve posiciones
y agregados de cartera, moneda y resumen de especies en dos DataFrames.

```python
from SHDA.portfolio import SummaryPortfolioFrames

resumido = hb.get_portfolio.resumido(comitente)
assert isinstance(resumido, SummaryPortfolioFrames)
print(resumido.positions)
print(resumido.currency_groups)
```

`currency_groups` conserva una fila de cartera, seguida por cada moneda y sus
resúmenes de especies. `positions` conserva la moneda y la etiqueta de resumen
correspondientes a cada posición. Los porcentajes conservan la unidad informada
por TM; no se asume equivalencia con Online ni con datos públicos de BYMA.


## Brokers Soportados

| Broker|Byma Id|
| ------------ | :------------: |
|Buenos Aires Valores S.A.|12|
|Proficio Investment S.A.|20|
|Tomar Inversiones S.A.|81|
|Bell Investments S.A.|88|
|RIG Valores S.A.|91|
|Soluciones Financieras S.A.|94|
|Maestro y Huerres S.A.|127|
|Bolsa de Comercio del Chaco|153|
|Prosecurities S.A.|164|
|Servente y Cia. S.A.|186|
|Alfy Inversiones S.A.|201|
|Invertir en Bolsa S.A.|203|
|Futuro Bursátil S.A.|209|
|Sailing S.A.|233|
|Negocios Financieros y Bursátiles S.A. (Cocos Capital)|265|
|Veta Capital S.A.|284|
# Instalacion

Requiere Python 3.9 a 3.12. Instalación vía pip (las dependencias runtime se instalan automáticamente):

    pip install SHDA --upgrade --no-cache-dir

`requirements.txt` contiene las versiones fijadas para el entorno de desarrollo; no es necesario instalarlo para usar el paquete.
    
 
 ## Atribuciones y marcas

Home Broker una marca registrada de Estudio Gallo S.R.L.
Agradecemos a Diego Degese por crear y compartir [pyhomebroker](https://github.com/crapher/pyhomebroker)

## To-do List
- Revisar el parser de tenencias Online para incluir los activos que llegan directamente en `Activos[]` sin `Subtotal` (por ejemplo, efectivo); agregar fixture y prueba sintéticos.



# DISCLAIMER

La información es mostrada “tal cual es”, puede ser incorrecta o contener errores, eso es responsabilidad de cada sitio. No somos responsables por el uso indebido de los Scripts.
