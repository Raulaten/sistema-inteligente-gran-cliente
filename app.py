"""Aplicación web académica: Sistema Inteligente de Gran Cliente."""
from __future__ import annotations
from pathlib import Path
import io
import json
from datetime import datetime

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from core import cargar_demo, costos, validacion, fiscalizar_parametros, SCENARIOS, comprobacion_ensa, huella
from ml_engine import ejecutar as ejecutar_ia
from reports import pdf_report, pdf_comparacion_factura
from invoice_compare import comparar_factura, parsear_texto_factura, texto_pdf_nativo

ROOT=Path(__file__).parent
st.set_page_config(page_title='Sistema Inteligente | Gran Cliente',page_icon='⚡',layout='wide',initial_sidebar_state='expanded')
st.markdown('''<style>
.block-container{padding-top:1.8rem;padding-bottom:2.6rem;max-width:1500px}
[data-testid="stSidebar"]{background:#0e2d3c}
[data-testid="stSidebar"] *{color:#eaf8f6!important}
[data-testid="stSidebar"] [data-testid="stRadio"] label{padding:.24rem 0}
h1,h2,h3{color:inherit}
.gc-hero{background:linear-gradient(105deg,#0e2d3c,#115462);color:#fff;padding:1.5rem 1.8rem;border-radius:16px;margin:0 0 1rem}
.gc-hero h1{color:#fff;font-size:1.65rem;margin:0 0 .3rem;font-weight:800}
.gc-hero p{margin:0;color:#cfe9e7;font-size:.95rem}
.gc-note{padding:.75rem 1rem;border-left:4px solid #087f85;background:#153e4a;color:#eaf8f6;border-radius:4px;margin-bottom:.8rem}
[data-testid="stMetric"]{background-color:#153E4A!important;border:1px solid #287482!important;border-radius:12px!important;padding:16px!important}
[data-testid="stMetricValue"],[data-testid="stMetricValue"] *{color:#FFFFFF!important;font-size:1.55rem!important}
[data-testid="stMetricLabel"],[data-testid="stMetricLabel"] *{color:#C5E8E8!important}
</style>''',unsafe_allow_html=True)

CASE=cargar_demo(ROOT/'data'/'caso_demostracion.json')
if 'historial' not in st.session_state:st.session_state.historial=CASE['historial']
if 'parametros' not in st.session_state:st.session_state.parametros=CASE['parametros']
if 'escenario' not in st.session_state:st.session_state.escenario='Base'
if 'ia' not in st.session_state:st.session_state.ia=None
if 'cargos' not in st.session_state:st.session_state.cargos={
    'Energía contratada':'PENDIENTE','Cargo fijo ENSA':'APLICA','Uso red ENSA energía':'APLICA','Uso red ENSA demanda':'APLICA',
    'Potencia generación ENSA':'PENDIENTE','ETESA seguimiento demanda':'PENDIENTE','ETESA estampilla demanda':'PENDIENTE',
    'ETESA SOI consumidores':'PENDIENTE','Otros cargos y ajustes':'PENDIENTE'}

PAGES=['Panel Principal','Datos del Cliente','Tarifas y Contrato','Comparación de Costos','IA y Pronósticos','Informe Final']
with st.sidebar:
    st.markdown('### ⚡ GRAN CLIENTE')
    st.caption('Evaluación energética · Análisis económico · IA')
    seccion=st.radio('Navegación',PAGES,label_visibility='collapsed')
    st.divider()
    st.caption('Modo académico · Datos ficticios de demostración')
    if st.button('↺ Restablecer caso de prueba',use_container_width=True):
        st.session_state.historial=cargar_demo(ROOT/'data'/'caso_demostracion.json')['historial']
        st.session_state.parametros=cargar_demo(ROOT/'data'/'caso_demostracion.json')['parametros']
        st.session_state.escenario='Base';st.session_state.ia=None
        st.session_state.pop('factura_confirmada',None)
        st.rerun()

st.markdown(f'<div class="gc-hero"><h1>{seccion}</h1><p>Sistema Inteligente de Análisis de Gran Cliente · Panamá · Simulación académica</p></div>',unsafe_allow_html=True)

hist=st.session_state.historial
p=st.session_state.parametros
errors=validacion(hist)+fiscalizar_parametros(p)
scenario=st.session_state.escenario
calc=costos(hist,p,scenario) if not errors else None
ia=st.session_state.ia
ia_actual=bool(ia and ia.get('huella')==huella(hist))
PLOT=['#0d5269','#0c9696','#f29d54']


def moneda(x):return f'B/. {x:,.2f}'
def kwhfmt(x):return f'{x:,.0f} kWh'
def grafico(fig):
    fig.update_layout(template='plotly_white',font=dict(family='Arial'),margin=dict(l=15,r=10,t=45,b=15),legend_title_text='',hovermode='x unified')
    st.plotly_chart(fig,use_container_width=True)
def cabecera(text):st.subheader(text)
def advertencias():
    if errors:
        for e in errors:st.error(e)
        st.warning('Se bloquearon los costos y los pronósticos hasta corregir las entradas.')
    else:st.success('24 registros consecutivos, calendario y factores de carga: verificados.')

def grafica_costos(result):
    d=pd.DataFrame({'Alternativa':['Regulada','Gran Cliente','Autogeneración'],'Costo (B/.)':[result['anual']['regulado'],result['anual']['gc'],result['anual']['auto']]})
    fig=px.bar(d,x='Alternativa',y='Costo (B/.)',color='Alternativa',color_discrete_sequence=PLOT,text='Costo (B/.)',title='Costos anuales · últimos 12 meses')
    fig.update_traces(texttemplate='%{text:,.0f}',textposition='outside');fig.update_layout(showlegend=False)
    grafico(fig)

def grafica_historial(rows,y,title):
    df=pd.DataFrame(rows)
    fig=px.line(df,x='mes',y=y,markers=True,title=title,color_discrete_sequence=[PLOT[0]])
    fig.update_layout(xaxis_title='Mes');grafico(fig)

if seccion=='Panel Principal':
    col1,col2=st.columns([1.05,1.75])
    with col1:
        st.session_state.escenario=st.selectbox('Escenario económico',list(SCENARIOS),index=list(SCENARIOS).index(scenario))
        scenario=st.session_state.escenario
        if not errors:calc=costos(hist,p,scenario)
        if errors:st.error('Datos inválidos: se ha bloqueado la comparación económica.')
        elif calc:
            a=calc['anual']
            m1,m2=st.columns(2);m1.metric('Cliente regulado',moneda(a['regulado']));m2.metric('Gran Cliente',moneda(a['gc']))
            m3,m4=st.columns(2);m3.metric('Autogeneración',moneda(a['auto']));m4.metric('Diferencia simulada',moneda(calc['diferencia']))
            st.metric('Diferencia porcentual',f"{calc['porcentaje']:.2%}")
            st.info('Menor costo matemático: '+calc['menor_costo']+'. No implica habilitación ni recomendación contractual.')
            st.caption('Escenario: '+scenario+' · Los cargos son hipotéticos.')
    with col2:
        if calc:grafica_costos(calc)
    if calc:
        monthly=calc['mensual'][-12:]
        grafica_historial(monthly,'consumo_kwh','Consumo mensual · último año')
    st.markdown('<div class="gc-note"><b>Validación:</b> Estudio provisional. Los cargos de ENSA/ETESA y la elegibilidad del Gran Cliente requieren documentación y contratos verificables.</div>',unsafe_allow_html=True)

elif seccion=='Datos del Cliente':
    st.markdown('Edita consumos y demandas; los costos y gráficos se recalculan al instante. La IA exige volver a ejecutarla cuando cambian los datos.')
    up=st.file_uploader('Importar historial CSV (24 filas: mes, consumo_kwh, demanda_kw, dias)',type=['csv'])
    if up is not None and st.button('Cargar este CSV'):
        try:
            dfup=pd.read_csv(up)
            cols=['mes','consumo_kwh','demanda_kw','dias']
            if not all(k in dfup for k in cols):raise ValueError('Faltan columnas obligatorias: '+', '.join(cols))
            nueva=dfup[cols].to_dict('records')
            problemas=validacion(nueva)
            if problemas:raise ValueError(' | '.join(problemas))
            st.session_state.historial=nueva;st.session_state.ia=None;st.rerun()
        except Exception as ex:st.error(f'No se pudo cargar el archivo: {ex}')
    df=pd.DataFrame(hist)
    edited=st.data_editor(df,column_config={
        'mes':st.column_config.TextColumn('Mes (AAAA-MM)',disabled=True),
        'consumo_kwh':st.column_config.NumberColumn('Consumo (kWh)',min_value=0,step=1000,format='%.0f'),
        'demanda_kw':st.column_config.NumberColumn('Demanda (kW)',min_value=0,step=1,format='%.0f'),
        'dias':st.column_config.NumberColumn('Días',disabled=True,format='%d')},hide_index=True,num_rows='fixed',use_container_width=True,key='historial_editor')
    nuevas=edited.to_dict('records')
    # Detecta cambios y mantiene la marca de IA como desactualizada comparando hashes.
    if nuevas!=hist:
        st.session_state.historial=nuevas;st.rerun()
    advertencias()
    s1,s2,s3=st.columns(3)
    s1.metric('Energía histórica',kwhfmt(sum(float(r.get('consumo_kwh') or 0) for r in hist)))
    s2.metric('Demanda máxima',f"{max(float(r.get('demanda_kw') or 0) for r in hist):,.0f} kW")
    s3.metric('Estado IA','Actualizado' if ia_actual else 'Ejecutar / Desactualizado')
    c1,c2=st.columns(2)
    with c1:grafica_historial(hist,'consumo_kwh','Consumo histórico · 24 meses')
    with c2:grafica_historial(hist,'demanda_kw','Demanda máxima · 24 meses')
    if not errors:
        df2=pd.DataFrame(hist);df2['factor_carga_pct']=df2['consumo_kwh']/(df2['demanda_kw']*df2['dias']*24)*100
        grafica_historial(df2.to_dict('records'),'factor_carga_pct','Factor de carga (%)')
    st.download_button('Descargar historial CSV',data=pd.DataFrame(hist).to_csv(index=False).encode('utf-8-sig'),file_name='historial_cliente.csv',mime='text/csv')

elif seccion=='Tarifas y Contrato':
    st.warning('Las tarifas editables de la simulación son HIPOTÉTICAS. No corresponden a una factura ni reemplazan los pliegos oficiales.')
    specs=[('Tarifa regulada',[('reg_fijo','Cargo fijo','B/./mes'),('reg_energia','Energía','B/./kWh'),('reg_demanda','Demanda','B/./kW-mes'),('reg_cvc','CVC','B/./kWh')]),
           ('Gran Cliente',[('gc_fijo','Cargo fijo','B/./mes'),('gc_energia','Energía contratada','B/./kWh'),('gc_distribucion','Distribución','B/./kW-mes'),('gc_potencia','Potencia','B/./kW-mes'),('gc_mercado','Mercado','B/./kWh'),('gc_transmision','Transmisión','B/./kWh'),('gc_estampilla','Estampilla','B/./kW-año'),('gc_soi','SOI','B/./kW-mes')]),
           ('Autogeneración',[('auto_variable','Variable','B/./kWh'),('auto_mantenimiento','Mantenimiento','B/./kWh'),('auto_fijo','Fijo','B/./mes'),('auto_respaldo','Respaldo','B/./kW-mes'),('auto_inversion','Inversión','B/.'),('auto_vida','Vida útil','años')])]
    with st.form('tarifas_form'):
        cliente=st.text_input('Cliente académico',value=p['cliente'])
        updates={'cliente':cliente}
        for titulo,items in specs:
            st.markdown('#### '+titulo)
            cols=st.columns(3)
            for i,(key,label,unidad) in enumerate(items):
                with cols[i%3]:updates[key]=st.number_input(f'{label} ({unidad})',min_value=0.,value=float(p[key]),step=.001 if '/kWh' in unidad else 1.,format='%.5f' if '/kWh' in unidad else '%.2f',key='rate_'+key)
        if st.form_submit_button('Aplicar tarifas y recalcular',type='primary'):
            st.session_state.parametros={**p,**updates};st.rerun()
    st.divider()
    cabecera('Control documental ENSA / ETESA')
    st.caption('La aplicabilidad no se infiere automáticamente; marcar INCLUIDO o NO APLICA exige evidencia contractual o regulatoria.')
    opciones=['APLICA','INCLUIDO','NO APLICA','PENDIENTE']
    with st.form('control_cargos'):
        cambios={}
        cols=st.columns(2)
        for i,(name,estado) in enumerate(st.session_state.cargos.items()):
            with cols[i%2]:cambios[name]=st.selectbox(name,opciones,index=opciones.index(estado),key='cargo_'+str(i))
        if st.form_submit_button('Guardar evaluación documental'):
            st.session_state.cargos=cambios;st.rerun()
    pendientes=sum(s=='PENDIENTE' for s in st.session_state.cargos.values())
    st.metric('Cargos pendientes',pendientes)
    oficial=comprobacion_ensa()
    c1,c2=st.columns(2);c1.metric('ENSA MTD regulado · referencia 2026',moneda(oficial['regulado_basico']))
    c2.metric('ENSA red GC · subtotal parcial',moneda(oficial['red_gc_parcial']))
    st.error('NO FACTURABLE / NO VALIDADO. No sumar un subtotal parcial como si fuera factura integral.')
    st.caption('Fuentes históricas para consultar: ASEP, cargos por uso de redes de distribución de grandes clientes (ENSA sep–dic 2026) y pliego ETESA 2026–2027. Vigencia y sujeto facturado pendientes de validar.')

elif seccion=='Comparación de Costos':
    if errors:advertencias()
    else:
        a=calc['anual'];grafica_costos(calc)
        c1,c2=st.columns(2)
        with c1:
            d=pd.DataFrame(calc['mensual'][-12:]).rename(columns={
                'regulado':'Cliente regulado','gc':'Gran Cliente','auto':'Autogeneración'})
            fig=px.line(d,x='mes',y=['Cliente regulado','Gran Cliente','Autogeneración'],
                        title='Costo mensual por alternativa',
                        labels={'value':'Costo mensual (B/.)','variable':'Alternativa','mes':'Mes'},
                        color_discrete_sequence=PLOT)
            grafico(fig)
        with c2:
            d=pd.DataFrame(calc['mensual'][-12:]);d['diferencia_acumulada']=d['diferencia'].cumsum()
            fig=px.area(d,x='mes',y='diferencia_acumulada',title='Diferencia acumulada (B/.)',
                        labels={'mes':'Mes','diferencia_acumulada':'Diferencia acumulada (B/.)'},
                        color_discrete_sequence=[PLOT[1]])
            grafico(fig)
        st.subheader('Sensibilidad al precio contractual')
        puntos=[]
        for mult in [.8,.9,1,1.1,1.2,1.3,1.4,1.5]:
            nuevo={**p,'gc_energia':p['gc_energia']*mult}
            cv=costos(hist,nuevo,scenario)
            puntos.append({'Multiplicador del precio GC (×)':mult,'Diferencia estimada (B/.)':cv['diferencia']})
        grafico(px.line(pd.DataFrame(puntos),x='Multiplicador del precio GC (×)',
                        y='Diferencia estimada (B/.)',markers=True,
                        title='Sensibilidad al precio contractual · escenario académico'))
        st.caption('Las sensibilidades solo exploran premisas académicas; no representan ofertas de mercado.')
        st.download_button('Descargar costos mensuales CSV',pd.DataFrame(calc['mensual']).to_csv(index=False).encode('utf-8-sig'),'costos_mensuales.csv','text/csv')

        # Comparación por factura: misma pestaña, sin añadir un séptimo módulo.
        st.divider()
        st.subheader('Comparador de Facturas · antes y después')
        st.markdown('Carga una **factura regulada** y compara el monto del período con un **costo GC simulado** usando consumo, demanda y el precio de energía indicado. Este comparador es mensual e **independiente del selector de escenarios anuales**. No genera una factura comercial ni un ahorro validado.')
        st.warning('La aplicación es pública. Para la exposición usa el PDF FICTICIO de ejemplo. No cargues facturas reales con nombres, cuentas, direcciones, códigos o datos personales sin anonimizar y autorización.')
        factura_demo=ROOT/'data'/'Factura_Ficticia_2025-08.pdf'
        if factura_demo.exists():
            st.download_button('📄 Descargar factura ficticia para demostrar', factura_demo.read_bytes(),
                               file_name='Factura_Ficticia_2025-08.pdf',mime='application/pdf')
        factura_archivo=st.file_uploader('Subir factura: PDF digital o imagen PNG/JPG',
                                         type=['pdf','png','jpg','jpeg'],key='factura_pdf_carga',
                                         help='PDF digital: intentamos detectar campos. PDF escaneado o foto: revisar e introducir manualmente. Máximo 8 MB.')
        if factura_archivo is not None:
            extension=Path(factura_archivo.name).suffix.lower()
            b=factura_archivo.getvalue()
            if len(b)>8*1024*1024:
                st.error('La factura supera 8 MB. Utiliza una copia de menor tamaño.')
            elif extension=='.pdf':
                if st.button('Leer PDF y sugerir datos',key='leer_factura_pdf'):
                    try:
                        sugerencia=parsear_texto_factura(texto_pdf_nativo(b))
                        campos={'factura_mes':'mes','factura_energia':'consumo_kwh',
                                'factura_demanda':'demanda_kw','factura_total':'total_actual'}
                        reconocidos=[]
                        for widget,clave in campos.items():
                            if sugerencia.get(clave) is not None:
                                st.session_state[widget]=sugerencia[clave]
                                reconocidos.append(clave)
                        st.session_state.pop('factura_confirmada',None)
                        st.session_state['factura_lectura_info']=(
                            'Campos sugeridos: '+(', '.join(reconocidos) if reconocidos else 'ninguno')+
                            '. Confirma los datos con la factura antes de comparar.')
                        st.rerun()
                    except ValueError as exc:st.error(str(exc))
            else:
                st.image(b,caption='Imagen de factura: comprueba los importes e introdúcelos manualmente.',width=480)
                st.info('Las fotografías no se interpretan automáticamente en esta versión. Usa los datos impresos para completar el formulario.')
        if st.session_state.get('factura_lectura_info'):
            st.info(st.session_state['factura_lectura_info'])
        if st.button('Usar ejemplo ficticio (agosto de 2025)',key='factura_poner_demo'):
            st.session_state.update({'factura_mes':'2025-08','factura_energia':240000.0,
                                     'factura_demanda':362.0,'factura_total':38993.32,
                                     'factura_precio_gc':float(p['gc_energia']), 'factura_otros_gc':0.0})
            st.session_state.pop('factura_confirmada',None)
            st.session_state['factura_lectura_info']='Ejemplo completamente ficticio; importes de referencia del motor académico.'
            st.rerun()
        st.markdown('#### Revisar los datos antes de calcular')
        with st.form('form_comparador_factura'):
            c1,c2=st.columns(2)
            with c1:
                st.text_input('Período facturado (AAAA-MM)',value='2025-08',key='factura_mes')
                st.number_input('Consumo facturado (kWh)',min_value=0.0,value=0.0,step=1000.0,
                                format='%.2f',key='factura_energia')
                st.number_input('Demanda máxima de la factura (kW)',min_value=0.0,value=0.0,
                                step=1.0,format='%.2f',key='factura_demanda')
            with c2:
                st.number_input('Monto TOTAL de la factura anterior (B/.)',min_value=0.0,value=0.0,
                                step=10.0,format='%.2f',key='factura_total')
                st.number_input('Precio ofertado GC (B/./kWh) · HIPOTÉTICO',min_value=0.00001,
                                value=float(p['gc_energia']),step=.001,format='%.5f',key='factura_precio_gc')
                st.number_input('Otros cargos GC documentados añadidos (B/.)',min_value=0.0,
                                value=0.0,step=10.0,format='%.2f',key='factura_otros_gc',
                                help='Agregar solo si están identificados. Cero NO significa que todos los demás cargos no apliquen.')
            hacer=st.form_submit_button('⚡ Comparar la factura',type='primary')
        if hacer:
            datos={'mes':st.session_state['factura_mes'],
                   'consumo_kwh':st.session_state['factura_energia'],
                   'demanda_kw':st.session_state['factura_demanda'],
                   'total_actual':st.session_state['factura_total'],
                   'precio_gc':st.session_state['factura_precio_gc'],
                   'otros_gc':st.session_state['factura_otros_gc']}
            try:
                comparar_factura(datos,p) # Validar antes de persistir la entrada en sesión.
                st.session_state['factura_confirmada']=datos
            except ValueError as exc:
                st.session_state.pop('factura_confirmada',None)
                st.error('No se pudo comparar: '+str(exc))
        if st.session_state.get('factura_confirmada'):
            try:
                comparacion=comparar_factura(st.session_state['factura_confirmada'],p)
                st.error('SIMULACIÓN NO FACTURABLE: no se ha acreditado contrato GC, todos los cargos aplicables ni habilitación. No interpretar la diferencia como ahorro real.')
                x,y,z=st.columns(3)
                x.metric('Factura regulada anterior (ingresada)',moneda(comparacion['total_actual']))
                y.metric('Gran Cliente · costo hipotético',moneda(comparacion['gc_simulado']))
                z.metric('Diferencia indicativa',moneda(comparacion['diferencia_indicativa']),
                         f"{comparacion['porcentaje_indicativo']:.2%} indicativo",delta_color='off')
                df_fact=pd.DataFrame({'Alternativa':['Factura anterior','GC hipotético'],
                                      'Monto (B/.)':[comparacion['total_actual'],comparacion['gc_simulado']]})
                fig_fact=px.bar(df_fact,x='Alternativa',y='Monto (B/.)',color='Alternativa',
                                text='Monto (B/.)',color_discrete_sequence=[PLOT[0],PLOT[1]],
                                title='Factura anterior frente a costo mensual GC simulado')
                fig_fact.update_traces(texttemplate='%{text:,.2f}',textposition='outside')
                fig_fact.update_layout(showlegend=False)
                grafico(fig_fact)
                st.caption(f"Período {comparacion['mes']} · consumo {comparacion['consumo_kwh']:,.0f} kWh · demanda {comparacion['demanda_kw']:,.0f} kW · factor de carga {comparacion['factor_carga']:.1%}")
                st.markdown('#### Desglose del costo GC simulado')
                st.dataframe(pd.DataFrame([{'Concepto':k,'Costo estimado (B/.)':round(v,2)}
                                           for k,v in comparacion['componentes_gc'].items()]),
                             hide_index=True,use_container_width=True)
                delta_modelo=abs(comparacion['desviacion_regulado'])
                if delta_modelo>max(1.0,comparacion['total_actual']*.02):
                    st.warning(f"La factura ingresada difiere B/. {delta_modelo:,.2f} del modelo regulado académico. Puede tener ajustes, impuestos, descuentos u otra estructura tarifaria; no son directamente equivalentes.")
                st.caption('El valor 0 en otros cargos NO demuestra que estén exentos. ENSA/ETESA, zona, impuestos, CVC, potencia, duplicidades y vigencia requieren respaldo. Los conceptos de esta simulación NO usan automáticamente las tarifas ENSA documentales.')
                st.download_button('📄 Descargar comparación de factura en PDF',
                                   pdf_comparacion_factura(p,comparacion),
                                   file_name='Comparacion_Factura_Gran_Cliente_NO_FACTURABLE.pdf',
                                   mime='application/pdf',type='primary',key='descargar_factura_simulada')
            except ValueError as exc:
                st.error('Datos de factura inválidos: '+str(exc))

elif seccion=='IA y Pronósticos':
    st.markdown('Ejecuta los modelos desde esta misma página. Random Forest e Isolation Forest no necesitan Thonny ni archivo Excel.')
    if errors:advertencias()
    else:
        if not ia_actual:
            st.warning('IA pendiente o DESACTUALIZADA: el historial actual no coincide con el último análisis.')
        else:
            st.success('Resultados de IA actualizados para el historial vigente.')
        if st.button('🧠 Ejecutar análisis inteligente',type='primary'):
            with st.spinner('Calculando validación y anomalías...'):
                st.session_state.ia=ejecutar_ia(hist)
            st.rerun()
        if ia:
            if not ia_actual:st.error('Los resultados mostrados abajo corresponden al historial anterior. No utilizarlos como vigentes.')
            st.metric('Modelo seleccionado',ia['modelo']);st.metric('Consumo estimado · 6 meses',kwhfmt(ia['total']))
            df=pd.DataFrame({'Método':list(ia['mape']),'MAPE (%)':[v*100 for v in ia['mape'].values()]})
            grafico(px.bar(df,x='Método',y='MAPE (%)',title='Comparación de modelos · menor es mejor',color='Método',color_discrete_sequence=PLOT))
            tabla=pd.DataFrame({'mes':ia['futuro_meses'],'Estacional':ia['proyecciones']['Estacional'],
                                'Media móvil':ia['proyecciones']['Media móvil 3 meses'],
                                'Random Forest':ia['proyecciones']['Random Forest (experimental)']})
            grafico(px.line(tabla,x='mes',y=['Estacional','Media móvil','Random Forest'],
                            markers=True,title='Proyecciones retrospectivas según método',
                            labels={'value':'Consumo estimado (kWh)','mes':'Mes',
                                    'variable':'Modelo predictivo'}))
            st.markdown('**Alertas de Isolation Forest:** '+str(len(ia['anomalias'])))
            st.dataframe(pd.DataFrame(ia['anomalias']),hide_index=True,use_container_width=True)
            st.download_button('Descargar pronósticos CSV',tabla.to_csv(index=False).encode('utf-8-sig'),'pronosticos.csv','text/csv',disabled=not ia_actual)
            st.caption('El método seleccionado es el más preciso entre los métodos simples, salvo que Random Forest mejore al menos un 5 % relativo. Las anomalías son alertas estadísticas, no errores demostrados.')

elif seccion=='Informe Final':
    if errors:advertencias()
    else:
        st.markdown("#### Equipo desarrollador")

        with st.container(border=True):
            col1, col2, col3 = st.columns(3)

            with col1:
                st.markdown("**Raúl Atencio**")

            with col2:
                st.markdown("**Emelda Herrera**")

            with col3:
                st.markdown("**Ariadna Arjona**")
        cols=st.columns(3)
        cols[0].metric('Costo regulado',moneda(calc['anual']['regulado']))
        cols[1].metric('Costo Gran Cliente',moneda(calc['anual']['gc']))
        cols[2].metric('Diferencia académica',moneda(calc['diferencia']))
        grafica_costos(calc)
        st.markdown('#### Diagnóstico')
        st.write('**Cliente:**',p['cliente'])
        st.write('**Escenario:**',scenario)
        st.write('**Energía histórica:**',kwhfmt(calc['consumo_24m']))
        st.write('**Estado:** Simulación académica; no validado para decisión regulatoria o contractual.')
        st.write('**IA:**','ACTUALIZADA' if ia_actual else 'PENDIENTE / DESACTUALIZADA')
        if ia_actual:st.write('**Modelo y pronóstico:**',ia['modelo'],f"· {ia['total']:,.0f} kWh")
        st.warning('DICTAMEN: la comparación permite analizar alternativas con premisas ficticias. No se puede recomendar migración real sin contrato, habilitación, zona ETESA y cargos completos.')
        pdf=pdf_report(p,calc,ia if ia_actual else None)
        st.download_button('📄 Descargar informe técnico en PDF',data=pdf,file_name='Informe_Tecnico_Gran_Cliente.pdf',mime='application/pdf',type='primary')
        st.download_button('Descargar datos y parámetros (JSON)',data=json.dumps({'historial':hist,'parametros':p,'escenario':scenario},ensure_ascii=False,indent=2),file_name='estudio_gran_cliente.json',mime='application/json')

st.divider()
st.caption('Proyecto académico · Cifras de demostración no oficiales · No cargar información confidencial en una versión pública · Motor de cálculo basado en el Excel de referencia.')
