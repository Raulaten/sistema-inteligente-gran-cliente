from io import BytesIO
from datetime import datetime
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,KeepTogether
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.enums import TA_CENTER
from xml.sax.saxutils import escape


def pdf_report(parametros,resultado,modelo=None):
    buff=BytesIO();doc=SimpleDocTemplate(buff,pagesize=A4,rightMargin=38,leftMargin=38,topMargin=46,bottomMargin=38)
    style=getSampleStyleSheet();style.add(ParagraphStyle(name='GCMain',parent=style['Title'],fontSize=17,leading=21,textColor=HexColor('#0E2D3C'),spaceAfter=16))
    style.add(ParagraphStyle(name='GCSub',parent=style['Heading2'],textColor=HexColor('#087F85'),spaceBefore=14))
    style.add(ParagraphStyle(name='GCTiny',parent=style['Normal'],fontSize=9,leading=13))
    parts=[Paragraph('Sistema Inteligente | Gran Cliente',style['GCMain']),Paragraph('Informe técnico de simulación académica',style['Heading2']),
           Paragraph(f"Cliente: {escape(str(parametros['cliente']))} | Distribuidora de referencia: {escape(str(parametros['distribuidora']))}",style['Normal']),
           Paragraph('Historial: 2024–2025 (caso ficticio) | Últimos 12 meses evaluados',style['GCTiny']),Spacer(1,10)]
    a=resultado['anual'];lineas=[['Concepto','Resultado (B/.)'],['Cliente regulado',f"{a['regulado']:,.2f}"],['Gran Cliente',f"{a['gc']:,.2f}"],['Autogeneración',f"{a['auto']:,.2f}"],['Diferencia regulado - GC',f"{resultado['diferencia']:,.2f}"],['Diferencia porcentual',f"{resultado['porcentaje']:.2%}"]]
    t=Table(lineas,colWidths=[330,175]);t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),HexColor('#087F85')),('TEXTCOLOR',(0,0),(-1,0),HexColor('#FFFFFF')),('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('ROWBACKGROUNDS',(0,1),(-1,-1),[HexColor('#FFFFFF'),HexColor('#EEF5F4')]),('BOTTOMPADDING',(0,0),(-1,-1),8),('TOPPADDING',(0,0),(-1,-1),8),('ALIGN',(1,1),(1,-1),'RIGHT')]))
    parts += [Paragraph('Evaluación económica',style['GCSub']),t]
    if modelo:
        parts += [Paragraph('Pronósticos y modelos',style['GCSub']),Paragraph(f"Modelo preferido: {escape(modelo['modelo'])} | Proyección de seis meses: {modelo['total']:,.0f} kWh",style['Normal'])]
        for nombre,mape in modelo['mape'].items():parts.append(Paragraph(f"{escape(nombre)}: MAPE {mape:.2%}",style['GCTiny']))
        parts.append(Paragraph(f"Alertas Isolation Forest: {len(modelo['anomalias'])}. Proyección retrospectiva de 2026, no pronóstico vigente.",style['GCTiny']))
    parts += [Paragraph('Control técnico y limitaciones',style['GCSub']),
              Paragraph('Resultado provisional y académico. Las tarifas de simulación son hipotéticas. No se verificaron contrato de generación, habilitación regulatoria, ubicación/zona de ETESA, cargos completos, CVC ni posible doble facturación. La diferencia económica no es un ahorro contractual y no se recomienda migración.',style['GCTiny']),
              Spacer(1,16),Paragraph(f"Generado el {datetime.now():%d/%m/%Y %H:%M} | Archivo automático de demostración",style['GCTiny'])]
    doc.build(parts);return buff.getvalue()
