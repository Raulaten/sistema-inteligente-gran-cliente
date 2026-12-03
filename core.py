"""Motor autónomo; fórmulas verificadas contra Excel académico (2024–2025).
Las tarifas de demostración NO son tarifas oficiales. No infiere elegibilidad legal.
"""
from __future__ import annotations
from copy import deepcopy
from datetime import date
import hashlib
import json
import calendar

SCENARIOS = {
    'Base': (1.0, 1.0, 1.0, 1.0),
    'Consumo +10%': (1.1, 1.0, 1.0, 1.0),
    'Demanda +15%': (1.0, 1.15, 1.0, 1.0),
    'Precio GC +10%': (1.0, 1.0, 1.1, 1.0),
    'Tarifa reg. +10%': (1.0, 1.0, 1.0, 1.1),
}
CATEGORIES = {'regulado':'Cliente regulado','gc':'Gran Cliente','auto':'Autogeneración'}


def validacion(historial):
    errores=[]
    if len(historial)!=24: errores.append('Se requieren 24 meses completos y consecutivos.')
    anterior=None
    for i,row in enumerate(historial):
        etiqueta=row.get('mes','')
        try:
            yr,mo=map(int,str(etiqueta).split('-')[:2]); assert 1<=mo<=12
            indice=yr*12+mo
            kwh=float(row['consumo_kwh']); kw=float(row['demanda_kw']); dias=int(row['dias'])
            if anterior is not None and indice!=anterior+1: errores.append(f'{etiqueta}: meses no consecutivos.')
            anterior=indice
            if kwh<=0 or kw<=0: errores.append(f'{etiqueta}: consumo y demanda deben ser positivos.')
            if dias!=calendar.monthrange(yr,mo)[1]: errores.append(f'{etiqueta}: días no coinciden con el calendario.')
            if kwh>kw*dias*24: errores.append(f'{etiqueta}: factor de carga superior al 100 %.')
        except (KeyError,ValueError,TypeError,AssertionError): errores.append(f'Fila {i+1}: fecha o lectura inválida.')
    return list(dict.fromkeys(errores))


def fiscalizar_parametros(p):
    errores=[]
    for k,v in p.items():
        if k in ('cliente','distribuidora'):continue
        try:
            f=float(v)
            if f<0:errores.append(f'El parámetro {k} no puede ser negativo.')
            if k=='auto_vida' and f<=0:errores.append('La vida útil debe ser mayor que cero.')
        except (TypeError,ValueError):errores.append(f'El parámetro {k} debe ser numérico.')
    return errores


def costos(historial, parametros, escenario='Base'):
    if escenario not in SCENARIOS:raise ValueError(f'Escenario desconocido: {escenario}')
    errores=validacion(historial)+fiscalizar_parametros(parametros)
    if errores:raise ValueError(' | '.join(errores))
    ce,cd,pg,pr=SCENARIOS[escenario]
    p=parametros
    meses=[]
    for r in historial:
        e=float(r['consumo_kwh'])*ce
        d=float(r['demanda_kw'])*cd
        reg=e*(p['reg_energia']*pr+p['reg_cvc'])+d*p['reg_demanda']+p['reg_fijo']
        gc=p['gc_fijo']+e*(p['gc_energia']*pg+p['gc_mercado']+p['gc_transmision'])+d*(p['gc_distribucion']+p['gc_potencia']+p['gc_soi']+p['gc_estampilla']/12)
        aut=p['auto_fijo']+e*(p['auto_variable']+p['auto_mantenimiento'])+d*p['auto_respaldo']+p['auto_inversion']/(p['auto_vida']*12)
        meses.append({'mes':r['mes'],'consumo_kwh':e,'demanda_kw':d,'regulado':reg,'gc':gc,'auto':aut,'diferencia':reg-gc,'factor_carga':e/(d*r['dias']*24)})
    ultimos=meses[-12:]
    anuales={k:sum(m[k] for m in ultimos) for k in CATEGORIES}
    diferencia=anuales['regulado']-anuales['gc']
    return {'mensual':meses,'anual':anuales,'diferencia':diferencia,'porcentaje':diferencia/anuales['regulado'] if anuales['regulado'] else 0,
            'menor_costo':CATEGORIES[min(anuales,key=anuales.get)],'escenario':escenario,
            'consumo_24m':sum(float(r['consumo_kwh']) for r in historial),'consumo_12m':sum(float(r['consumo_kwh']) for r in historial[-12:]),
            'demanda_maxima':max(float(r['demanda_kw']) for r in historial)}


def huella(historial):
    texto='\n'.join(f"{x['mes']}|{float(x['consumo_kwh']):.6f}|{float(x['demanda_kw']):.6f}|{int(x['dias'])}" for x in historial)
    return hashlib.sha256(texto.encode('utf-8')).hexdigest()


def cargar_demo(ruta):
    with open(ruta,encoding='utf-8') as f:return json.load(f)


def comprobacion_ensa(kwh=200000,kw=300):
    # Tarifas documentales históricas ENSA MTD (sep–dic 2026), NO factura.
    regulado=10.03+kwh*.15672+kw*15.23
    red_gc=10.04+kwh*.02406+kw*13.15
    return {'regulado_basico':regulado,'red_gc_parcial':red_gc,'cargos_pendientes':6,
            'estado':'NO VALIDADO','periodo':'sep–dic 2026', 'no_facturable':True}
