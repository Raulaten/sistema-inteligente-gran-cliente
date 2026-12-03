"""Comparación mensual de factura previa frente a costo GC hipotético.

Procesa archivos solo en memoria: NO almacena facturas, imágenes ni texto.
El resultado no equivale a una factura real ni valida la modalidad Gran Cliente.
"""
from __future__ import annotations

import calendar
from io import BytesIO
import math
import re


def numero_es(valor):
    """Convierte montos legibles (38,993.32 o 38.993,32) en float."""
    x = re.sub(r'[^0-9,.-]', '', str(valor)).strip()
    if not x or x in ('-', '.', ','):
        raise ValueError('No se encontró un importe numérico.')
    if ',' in x and '.' in x:
        if x.rfind(',') > x.rfind('.'):
            x = x.replace('.', '').replace(',', '.')
        else:
            x = x.replace(',', '')
    elif ',' in x:
        grupos = x.split(',')
        if len(grupos[-1]) == 3 and len(grupos)>1:
            x = x.replace(',', '')
        else:
            x = x.replace(',', '.')
    elif '.' in x:
        grupos = x.split('.')
        if len(grupos[-1]) == 3 and len(grupos)>1:
            x = x.replace('.', '')
    return float(x)


_NUM = r'([0-9][0-9.,\s]*)'


def _extraer_campo(texto, expresiones):
    for patron in expresiones:
        m = re.search(patron, texto, flags=re.IGNORECASE | re.MULTILINE)
        if m:
            try:
                valor = numero_es(m.group(1))
                if math.isfinite(valor):return valor
            except ValueError:
                pass
    return None


def parsear_texto_factura(texto):
    """Sugerencias, no lectura definitiva. La persona confirma cada valor."""
    texto = texto.replace('\u00a0', ' ').replace('：', ':')
    r = {
        'consumo_kwh': _extraer_campo(texto, [
            rf'consumo\s+(?:total\s+)?(?:de\s+)?energ[ií]a\s*\(?kwh\)?\s*[:=]?\s*{_NUM}',
            rf'consumo\s*\(?kwh\)?\s*[:=]?\s*{_NUM}',
            rf'energ[ií]a\s+consumida\s*\(?kwh\)?\s*[:=]?\s*{_NUM}',
        ]),
        'demanda_kw': _extraer_campo(texto, [
            rf'demanda\s+(?:m[aá]xima|facturable|registrada)\s*\(?kw\)?\s*[:=]?\s*{_NUM}',
            rf'demanda\s*\(?kw\)?\s*[:=]?\s*{_NUM}',
        ]),
        'total_actual': _extraer_campo(texto, [
            rf'total\s+facturado\s*(?:\(?(?:b/\.|usd|\$)\)?)?\s*[:=]?\s*(?:B/\.\s*|\$\s*)?{_NUM}',
            rf'total\s+a\s+pagar\s*(?:\(?(?:b/\.|usd|\$)\)?)?\s*[:=]?\s*(?:B/\.\s*|\$\s*)?{_NUM}',
            rf'importe\s+a\s+pagar\s*(?:\(?(?:b/\.|usd|\$)\)?)?\s*[:=]?\s*(?:B/\.\s*|\$\s*)?{_NUM}',
        ]),
        'mes': None,
    }
    m = re.search(r'(?:per[ií]odo|mes\s+facturado|mes)\s*(?:de\s+facturaci[oó]n)?\s*[:=]?\s*(20\d{2})\s*[-/]\s*(0?[1-9]|1[0-2])\b', texto, flags=re.IGNORECASE)
    if m:
        r['mes'] = f'{int(m.group(1)):04d}-{int(m.group(2)):02d}'
    else:
        m = re.search(r'(?:per[ií]odo|mes\s+facturado|mes)\s*(?:de\s+facturaci[oó]n)?\s*[:=]?\s*(0?[1-9]|1[0-2])\s*[/\-]\s*(20\d{2})\b', texto, flags=re.IGNORECASE)
        if m:r['mes'] = f'{int(m.group(2)):04d}-{int(m.group(1)):02d}'
    return r


def texto_pdf_nativo(datos, max_bytes=8*1024*1024, max_paginas=5):
    """Extrae texto de PDF digital (no escaneados); solo en memoria."""
    if not isinstance(datos, (bytes, bytearray)) or not datos.startswith(b'%PDF'):
        raise ValueError('El archivo no parece un PDF válido.')
    if len(datos)>max_bytes:
        raise ValueError('El PDF supera el límite de 8 MB del comparador.')
    from pypdf import PdfReader
    try:
        reader = PdfReader(BytesIO(datos))
        if reader.is_encrypted:
            raise ValueError('El PDF está protegido; introduce los valores manualmente.')
        textos=[]
        for pg in list(reader.pages)[:max_paginas]:
            textos.append(pg.extract_text() or '')
        contenido='\n'.join(textos).strip()
        if not contenido:
            raise ValueError('Es un PDF escaneado o sin texto seleccionable: introduce los datos manualmente.')
        return contenido
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError('No pudimos leer este PDF. Introduce los valores manualmente.') from exc


def comparar_factura(datos, parametros):
    """Reproduce los conceptos del escenario Base de core.costos para UN mes.

    El monto actual proviene de una factura verificada por el usuario;
    los componentes de GC provienen de tarifas académicas hipotéticas.
    """
    mes = str(datos.get('mes','')).strip()
    if not re.fullmatch(r'20\d{2}-(0[1-9]|1[0-2])', mes):
        raise ValueError('Indica el período con formato AAAA-MM, por ejemplo 2025-08.')
    ano,month = map(int,mes.split('-'))
    dias = calendar.monthrange(ano,month)[1]
    def positivo(key, label):
        try:val=float(datos[key])
        except (KeyError,TypeError,ValueError):raise ValueError(f'Falta un valor válido para {label}.')
        if not math.isfinite(val) or val<=0:raise ValueError(f'{label} debe ser mayor que cero.')
        return val
    energia = positivo('consumo_kwh','consumo (kWh)')
    demanda = positivo('demanda_kw','demanda máxima (kW)')
    factura = positivo('total_actual','total realmente facturado (B/.)')
    precio = positivo('precio_gc','precio de energía GC (B/./kWh)')
    try:otros=float(datos.get('otros_gc',0))
    except (TypeError,ValueError):raise ValueError('Otros cargos GC debe ser numérico.')
    if not math.isfinite(otros) or otros<0:raise ValueError('Otros cargos GC no puede ser negativo.')
    if energia>demanda*dias*24:
        raise ValueError(f'Factor de carga físicamente imposible: {energia/(demanda*dias*24):.1%} (superior al 100 %).')
    p=parametros
    componentes = {
        'Energía contratada (hipotética)': energia*precio,
        'Cargo fijo GC': float(p['gc_fijo']),
        'Mercado (hipotético)': energia*float(p['gc_mercado']),
        'Transmisión (hipotética)': energia*float(p['gc_transmision']),
        'Distribución (hipotética)': demanda*float(p['gc_distribucion']),
        'Potencia (hipotética)': demanda*float(p['gc_potencia']),
        'SOI (hipotético)': demanda*float(p['gc_soi']),
        'Estampilla (prorrateo académico)': demanda*float(p['gc_estampilla'])/12,
        'Otros cargos introducidos manualmente': otros,
    }
    total_gc = sum(componentes.values())
    regulado_modelo = (float(p['reg_fijo'])+energia*(float(p['reg_energia'])+float(p['reg_cvc']))+
                       demanda*float(p['reg_demanda']))
    diferencia=factura-total_gc
    return {
        'mes':mes,'dias':dias,'consumo_kwh':energia,'demanda_kw':demanda,
        'factor_carga':energia/(demanda*dias*24),
        'total_actual':factura,'precio_gc':precio,'otros_gc':otros,
        'componentes_gc':componentes,'gc_simulado':total_gc,
        'regulado_modelo':regulado_modelo,'desviacion_regulado':factura-regulado_modelo,
        'diferencia_indicativa':diferencia,'porcentaje_indicativo':diferencia/factura,
        'estado':'SIMULACIÓN / NO FACTURABLE',
        'advertencia':'Los cargos GC no representan cotización ni factura. Faltan documentos, impuestos, descuentos, ajustes, zona ETESA y verificación de cargos y doble facturación.'
    }
