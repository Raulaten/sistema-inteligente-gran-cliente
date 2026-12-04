"""Informe PDF vectorial del caso académico, sin dependencias de Excel o Kaleido."""
from __future__ import annotations
from io import BytesIO
from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.graphics.shapes import Drawing, Rect, Line, String, Circle, PolyLine
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak,
)

AZUL = HexColor('#0E2D3C')
AZUL_GRAF = HexColor('#155871')
TURQUESA = HexColor('#0C9696')
NARANJA = HexColor('#F29D54')
GRIS = HexColor('#587078')
CLARO = HexColor('#EAF4F3')


def _costos_grafico(anual):
    """Barras vectoriales de las tres alternativas, sin motor de imágenes externo."""
    w, h = 508, 183
    d = Drawing(w, h)
    d.add(Rect(0, 0, w, h, fillColor=HexColor('#FFFFFF'), strokeColor=None))
    x0, y0, ytop = 42, 40, 154
    valores = [('Regulada', float(anual['regulado']), AZUL_GRAF),
               ('Gran Cliente', float(anual['gc']), TURQUESA),
               ('Autogeneración', float(anual['auto']), NARANJA)]
    techo = max(v for _, v, _ in valores) * 1.17
    for step in range(5):
        val = techo * step / 4
        y = y0 + (ytop - y0) * step / 4
        d.add(Line(x0, y, w - 12, y, strokeColor=HexColor('#D9E5E5'), strokeWidth=.55))
        d.add(String(36, y-3, f'{val/1000:,.0f}k', textAnchor='end', fontSize=8, fillColor=GRIS))
    for i, (nombre, valor, color) in enumerate(valores):
        x = x0 + 57 + i*150
        bh = (valor/techo)*(ytop-y0)
        d.add(Rect(x, y0, 80, bh, fillColor=color, strokeColor=None))
        d.add(String(x+40, y0+bh+7, f'B/. {valor:,.0f}', fontSize=9,
                     fontName='Helvetica-Bold', textAnchor='middle', fillColor=AZUL))
        d.add(String(x+40, 21, nombre, textAnchor='middle', fontSize=9, fillColor=AZUL))
    return d


def _pronostico_grafico(modelo):
    """Curvas retrospectivas por método, generadas como gráficos vectoriales en PDF."""
    names = [('Estacional', AZUL_GRAF), ('Media móvil 3 meses', TURQUESA),
             ('Random Forest (experimental)', NARANJA)]
    proyecciones = modelo.get('proyecciones', {})
    datos = [(nombre, [float(x) for x in proyecciones.get(nombre, [])], color)
             for nombre, color in names]
    n = len(modelo.get('futuro_meses', []))
    if n < 2 or any(len(vals) != n for _, vals, _ in datos):
        return Paragraph('No hay suficientes datos para dibujar el gráfico.', getSampleStyleSheet()['Normal'])
    valores = [v for _, fila, _ in datos for v in fila]
    mi, ma = min(valores), max(valores)
    margen = max((ma-mi)*.22, ma*.04, 1.)
    mi, ma = max(0., mi-margen), ma+margen
    w, h = 508, 200
    d = Drawing(w, h)
    d.add(Rect(0, 0, w, h, fillColor=HexColor('#FFFFFF'), strokeColor=None))
    x0, x1, y0, y1 = 48, w-20, 40, 151
    def posx(i): return x0+i*(x1-x0)/(n-1)
    def posy(y): return y0+(y-mi)/(ma-mi)*(y1-y0)
    for i in range(4):
        val=mi+i*(ma-mi)/3
        yy=posy(val)
        d.add(Line(x0,yy,x1,yy,strokeColor=HexColor('#D9E5E5'),strokeWidth=.5))
        d.add(String(x0-7, yy-3, f'{val/1000:,.0f}k', textAnchor='end', fontSize=8, fillColor=GRIS))
    for i, mes in enumerate(modelo['futuro_meses']):
        label=str(mes)
        if len(label)>=7 and label[4]=='-':label=label[5:7]+'/'+label[:4]
        d.add(String(posx(i), 25, label, textAnchor='middle', fontSize=8, fillColor=AZUL))
    for name, vals, color in datos:
        d.add(PolyLine([coord for i,v in enumerate(vals) for coord in (posx(i),posy(v))],
                       strokeColor=color,strokeWidth=1.8,fillColor=None))
        for i,v in enumerate(vals):
            d.add(Circle(posx(i),posy(v),2.25,fillColor=color,strokeColor=None))
    xx=30
    for name, _, color in datos:
        visible='Random Forest' if name.startswith('Random') else ('Media móvil' if name.startswith('Media') else name)
        d.add(Line(xx,180,xx+12,180,strokeColor=color,strokeWidth=3))
        d.add(String(xx+16,177,visible,fontSize=8.4,fillColor=AZUL))
        xx += {'Estacional':130,'Media móvil 3 meses':130}.get(name,142)
    return d


def _footer(c, doc):
    c.saveState()
    ww,_=A4
    c.setStrokeColor(HexColor('#C7DDDD'));c.line(38,32,ww-38,32)
    c.setFont('Helvetica',8);c.setFillColor(GRIS)
    c.drawString(38,21,'Sistema Inteligente de Gran Cliente | Simulación académica')
    c.drawRightString(ww-38,21,f'Página {doc.page}')
    c.restoreState()


def pdf_report(parametros, resultado, modelo=None):
    """Retorna PDF en bytes; sólo utiliza el estado vigente transmitido por la app."""
    buff = BytesIO()
    doc = SimpleDocTemplate(buff, pagesize=A4, rightMargin=40, leftMargin=40,
                            topMargin=42, bottomMargin=51, title='Informe técnico | Gran Cliente',
                            author='Sistema Inteligente de Gran Cliente')
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name='GCTitle',parent=styles['Title'],fontName='Helvetica-Bold',
                              fontSize=17,leading=21,textColor=AZUL,spaceAfter=12))
    styles.add(ParagraphStyle(name='GCSection',parent=styles['Heading2'],fontName='Helvetica-Bold',
                              fontSize=12.5,leading=16,textColor=TURQUESA,spaceBefore=11,spaceAfter=7))
    styles.add(ParagraphStyle(name='GCNormal',parent=styles['Normal'],fontSize=9.2,leading=13.5,
                              textColor=AZUL,spaceAfter=5))
    styles.add(ParagraphStyle(name='GCSmall',parent=styles['Normal'],fontSize=8.5,leading=12,
                              textColor=GRIS,spaceAfter=4))
    a=resultado['anual']
    first,last=resultado['mensual'][0]['mes'],resultado['mensual'][-1]['mes']
    partes=[
        Paragraph('Sistema Inteligente | Gran Cliente',styles['GCTitle']),
        Paragraph('Informe técnico automatizado de simulación académica',styles['GCSection']),
        Paragraph('Cliente: <b>'+escape(str(parametros.get('cliente','Caso demostrativo')))
                  +'</b> | Distribuidora de referencia: <b>'+escape(str(parametros.get('distribuidora','ENSA')))
                  +'</b>',styles['GCNormal']),
        Paragraph('Equipo desarrollador',styles['GCSection']),
        Paragraph('Raúl Atencio · Emelda Herrera · Ariadna Arjona',styles['GCNormal']),
        Paragraph(f'Historial ficticio: {first} a {last} · Escenario: '+
                  escape(str(resultado.get('escenario','Base'))),styles['GCSmall']),
        Paragraph(f"Energía de 24 meses: {resultado['consumo_24m']:,.0f} kWh · "
                  f"Demanda máxima: {resultado['demanda_maxima']:,.0f} kW",styles['GCSmall']),
        Paragraph('Evaluación económica · últimos 12 meses',styles['GCSection']),
    ]
    tabla=[['Alternativa / indicador','Importe'],
           ['Cliente regulado',f"B/. {a['regulado']:,.2f}"],
           ['Gran Cliente',f"B/. {a['gc']:,.2f}"],
           ['Autogeneración',f"B/. {a['auto']:,.2f}"],
           ['Diferencia estimada regulado - GC',f"B/. {resultado['diferencia']:,.2f}"],
           ['Diferencia porcentual (no contractual)',f"{resultado['porcentaje']:.2%}"]]
    t=Table(tabla,colWidths=[330,179],hAlign='LEFT')
    t.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),TURQUESA),('TEXTCOLOR',(0,0),(-1,0),HexColor('#FFFFFF')),
        ('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,-1),9),
        ('ROWBACKGROUNDS',(0,1),(-1,-1),[HexColor('#FFFFFF'),CLARO]),
        ('BOTTOMPADDING',(0,0),(-1,-1),8),('TOPPADDING',(0,0),(-1,-1),8),
        ('ALIGN',(1,1),(1,-1),'RIGHT'),('VALIGN',(0,0),(-1,-1),'MIDDLE'),
    ]))
    partes.extend([t,Spacer(1,8),_costos_grafico(a),
                   Paragraph('Metodología del cálculo',styles['GCSection']),
                   Paragraph('Se evaluaron 24 registros mensuales ficticios de energía y demanda. La comparación económica '
                             'utiliza los últimos 12 meses y parámetros configurados para tres alternativas. '
                             'Los costos incluyen componentes hipotéticos de energía, demanda y otros cargos; '
                             'no equivalen a facturas.' if modelo else
                             'Comparación de los últimos 12 meses del historial ficticio, con energía, '
                             'demanda y cargos simulados.', styles['GCNormal'])])
    if modelo:
        partes.append(PageBreak())
        partes.append(Paragraph('Inteligencia artificial y pronósticos',styles['GCTitle']))
        partes.append(Paragraph('Evaluación retrospectiva de los métodos · datos de 2024–2025',styles['GCSmall']))
        partes.append(Paragraph('Modelo seleccionado: <b>'+escape(str(modelo.get('modelo','—')))
                  +f"</b> · Proyección semestral: <b>{modelo.get('total',0):,.0f} kWh</b>",styles['GCNormal']))
        met=[['Método','Error MAPE (%)']]+[[escape(str(n)),f'{v:.2%}'] for n,v in modelo.get('mape',{}).items()]
        tm=Table(met,colWidths=[333,176],hAlign='LEFT')
        tm.setStyle(TableStyle([
            ('BACKGROUND',(0,0),(-1,0),TURQUESA),('TEXTCOLOR',(0,0),(-1,0),HexColor('#FFFFFF')),
            ('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('ROWBACKGROUNDS',(0,1),(-1,-1),[HexColor('#FFFFFF'),CLARO]),
            ('FONTSIZE',(0,0),(-1,-1),9),('BOTTOMPADDING',(0,0),(-1,-1),7),
            ('TOPPADDING',(0,0),(-1,-1),7),('ALIGN',(1,1),(1,-1),'RIGHT')]))
        partes.extend([Spacer(1,7),tm,Spacer(1,10),_pronostico_grafico(modelo),
                       Paragraph('Detección de observaciones atípicas',styles['GCSection'])])
        anomalias=modelo.get('anomalias',[])
        partes.append(Paragraph(f'Isolation Forest identificó <b>{len(anomalias)} posibles anomalías</b> '
                                'en el historial ficticio. Son alertas estadísticas y requieren interpretación técnica.',styles['GCNormal']))
        for arow in anomalias[:4]:
            partes.append(Paragraph(
                escape(str(arow.get('mes','Mes no especificado')))+': '+
                f"{float(arow.get('consumo_kwh',0)):,.0f} kWh; "
                f"{float(arow.get('demanda_kw',0)):,.0f} kW",styles['GCSmall']))
        partes.append(Paragraph('La proyección enero–junio de 2026 es retrospectiva respecto de la fecha del estudio; '
                                'no constituye un pronóstico futuro vigente.',styles['GCSmall']))
    else:
        partes.append(Paragraph('IA pendiente: ejecutar nuevamente el análisis para incluir pronósticos.',styles['GCSmall']))
    partes.extend([
        Paragraph('Control técnico y limitaciones',styles['GCSection']),
        Paragraph('Estudio <b>provisional y académico</b>. Las tarifas del motor económico son hipotéticas; '
                  'no se acreditaron contrato de generación, habilitación, zona ETESA, cargos completos, CVC ni '
                  'ausencia de doble facturación. La diferencia de costos NO constituye ahorro contractual ni '
                  'autoriza recomendar migración.' if modelo else
                  'Resultado académico con tarifas hipotéticas; faltan contrato, habilitación, zona ETESA y cargos '
                  'verificados. La diferencia NO es ahorro contractual ni recomendación de migración.',
                  styles['GCNormal']),
        Paragraph('Referencias documentales: pliegos ASEP de redes ENSA y transmisión ETESA, '
                  'sujetos a revisión de vigencia, aplicabilidad y condición del agente. '
                  'La comparación académica no sustituye dicha comprobación.',styles['GCSmall']) if modelo else Spacer(1,0),
        Spacer(1,8),
        Paragraph(f'Generado automáticamente el {datetime.now():%d/%m/%Y %H:%M}',styles['GCSmall'])
    ])
    doc.build(partes,onFirstPage=_footer,onLaterPages=_footer)
    return buff.getvalue()


def pdf_comparacion_factura(parametros, comparacion):
    """Informe de contraste; NO es una factura comercial ni representa cargos validados."""
    buff=BytesIO()
    doc=SimpleDocTemplate(buff,pagesize=A4,rightMargin=42,leftMargin=42,
                          topMargin=44,bottomMargin=52,
                          title='Comparación de factura - simulación NO facturable')
    styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name='InvTitle',parent=styles['Title'],fontSize=16,leading=20,
                              textColor=AZUL,spaceAfter=10))
    styles.add(ParagraphStyle(name='InvHead',parent=styles['Heading2'],fontSize=11.5,
                              textColor=TURQUESA,spaceBefore=11,spaceAfter=6))
    styles.add(ParagraphStyle(name='InvBody',parent=styles['Normal'],fontSize=9,leading=13,
                              textColor=AZUL,spaceAfter=5))
    styles.add(ParagraphStyle(name='InvWarn',parent=styles['Normal'],fontSize=9,leading=13,
                              textColor=HexColor('#8C321F'),spaceAfter=5))
    comp=comparacion
    partes=[
        Paragraph('SISTEMA INTELIGENTE | GRAN CLIENTE',styles['InvTitle']),
        Paragraph('COMPARACIÓN MENSUAL · NO ES UNA FACTURA',styles['InvHead']),
        Paragraph('SIMULACIÓN ACADÉMICA / NO FACTURABLE / NO VALIDADA',styles['InvWarn']),
        Paragraph(f"Caso: {escape(str(parametros.get('cliente','Cliente académico')))}. "
                  f"Período: <b>{escape(comp['mes'])}</b>. "
                  f"Consumo: <b>{comp['consumo_kwh']:,.0f} kWh</b>; "
                  f"demanda: <b>{comp['demanda_kw']:,.0f} kW</b>.",styles['InvBody']),
        Paragraph('La factura anterior es un importe ingresado y revisado por el usuario. '
                  'Gran Cliente es un cálculo hipotético con parámetros del modelo académico. '
                  'No se ha leído ni reproducido el documento original como factura sustituta.',styles['InvBody']),
        Paragraph('Contraste de importes',styles['InvHead'])
    ]
    resumen=[['Concepto','Importe'],
             ['Factura regulada anterior (declarada)',f"B/. {comp['total_actual']:,.2f}"],
             ['Gran Cliente - costo simulado',f"B/. {comp['gc_simulado']:,.2f}"],
             ['Diferencia indicativa (NO ahorro real)',f"B/. {comp['diferencia_indicativa']:,.2f}"],
             ['Diferencia porcentual indicativa',f"{comp['porcentaje_indicativo']:.2%}"]]
    t=Table(resumen,colWidths=[345,160],hAlign='LEFT')
    t.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),TURQUESA),('TEXTCOLOR',(0,0),(-1,0),HexColor('#FFFFFF')),
        ('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),
        ('FONTSIZE',(0,0),(-1,-1),9),('ROWBACKGROUNDS',(0,1),(-1,-1),[HexColor('#FFFFFF'),CLARO]),
        ('VALIGN',(0,0),(-1,-1),'MIDDLE'),('ALIGN',(1,1),(1,-1),'RIGHT'),
        ('TOPPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),7)]))
    partes.extend([t,Spacer(1,8),Paragraph('Detalle de conceptos Gran Cliente (HIPOTÉTICOS)',styles['InvHead'])])
    rows=[['Concepto','Importe (B/.)']]
    for nombre,valor in comp['componentes_gc'].items():
        rows.append([nombre,f'{valor:,.2f}'])
    rows.append(['TOTAL GC simulado',f"{comp['gc_simulado']:,.2f}"])
    subt=Table(rows,colWidths=[345,160],hAlign='LEFT')
    subt.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),TURQUESA),('TEXTCOLOR',(0,0),(-1,0),HexColor('#FFFFFF')),
        ('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTNAME',(0,-1),(-1,-1),'Helvetica-Bold'),
        ('FONTSIZE',(0,0),(-1,-1),8.2),('ROWBACKGROUNDS',(0,1),(-1,-2),[HexColor('#FFFFFF'),CLARO]),
        ('BACKGROUND',(0,-1),(-1,-1),HexColor('#D1EAE7')),
        ('VALIGN',(0,0),(-1,-1),'MIDDLE'),('ALIGN',(1,1),(1,-1),'RIGHT'),
        ('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5)]))
    partes.extend([subt,Spacer(1,8),Paragraph('Limitaciones y condiciones pendientes',styles['InvHead']),
                   Paragraph('No se comprobó un contrato de generación ni la elegibilidad del cliente; '
                             'la zona ETESA, los cargos por redes, potencia, SOI, impuestos, subsidios, '
                             'ajustes y posible doble cobro requieren documentación. '
                             'Los importes omitidos NO se presumen cero. La comparación NO equivale '
                             'a un ahorro garantizado ni recomienda cambiar de modalidad.',styles['InvWarn']),
                   Paragraph('Importe regulado calculado por el modelo (solo contraste académico): '
                             f"B/. {comp['regulado_modelo']:,.2f}. "
                             f"Diferencia frente al total declarado: B/. {comp['desviacion_regulado']:,.2f}.",styles['InvBody']),
                   Spacer(1,8),
                   Paragraph(f'Generado el {datetime.now():%d/%m/%Y %H:%M} · Documento de simulación',styles['InvBody'])])
    doc.build(partes,onFirstPage=_footer,onLaterPages=_footer)
    return buff.getvalue()
