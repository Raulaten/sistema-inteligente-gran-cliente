"""Reutilización de los mismos algoritmos y parámetros del script validado en Thonny.
Cómputo bajo demanda; no requiere ni modifica Excel.
"""
from statistics import mean
from math import sin,cos,pi
from sklearn.ensemble import RandomForestRegressor, IsolationForest
from core import validacion, huella


def rasgos(serie,i,mes):
    ultimos=serie[i-3:i]
    return [sin(2*pi*mes/12),cos(2*pi*mes/12),serie[i-1],mean(ultimos),max(ultimos)-min(ultimos)]


def ejecutar(historial):
    errores=validacion(historial)
    if errores:raise ValueError(' | '.join(errores))
    energia=[float(d['consumo_kwh']) for d in historial]
    labels=['Estacional','Media móvil 3 meses','Random Forest (experimental)']
    predictions={k:[] for k in labels}; reales=[]
    for i in range(12,24):
        pred_est=energia[i-12]
        pred_mm=mean(energia[i-3:i])
        x=[rasgos(energia,j,int(historial[j]['mes'][5:7])) for j in range(3,i)]
        y=[energia[j] for j in range(3,i)]
        rf=RandomForestRegressor(n_estimators=120,max_depth=3,min_samples_leaf=2,random_state=42,n_jobs=1)
        rf.fit(x,y)
        pred_rf=float(rf.predict([rasgos(energia,i,int(historial[i]['mes'][5:7]))])[0])
        for name,value in zip(labels,[pred_est,pred_mm,pred_rf]):predictions[name].append(value)
        reales.append(energia[i])
    mape={name:mean(abs(a-b)/a for a,b in zip(reales,predictions[name])) for name in labels}
    simple=min(labels[:2],key=lambda n:mape[n])
    ganador=labels[2] if mape[labels[2]]<mape[simple]*.95 else simple
    crecimiento=sum(energia[12:])/sum(energia[:12])-1
    est=[energia[12+i]*(1+crecimiento) for i in range(6)]
    s=energia[:]; mm=[]
    for _ in range(6):
        pred=mean(s[-3:]);mm.append(pred);s.append(pred)
    x=[rasgos(energia,i,int(historial[i]['mes'][5:7])) for i in range(3,24)]
    y=[energia[i] for i in range(3,24)]
    rf=RandomForestRegressor(n_estimators=120,max_depth=3,min_samples_leaf=2,random_state=42,n_jobs=1)
    rf.fit(x,y)
    s=energia[:]; rf_future=[]
    ultimo=int(historial[-1]['mes'][5:7])
    for k in range(6):
        mo=(ultimo+k)%12+1
        pred=float(rf.predict([rasgos(s,len(s),mo)])[0]);rf_future.append(pred);s.append(pred)
    proyecciones=dict(zip(labels,[est,mm,rf_future]))
    x_anom=[[energia[i],float(historial[i]['demanda_kw']),energia[i]/float(historial[i]['demanda_kw'])] for i in range(24)]
    iso=IsolationForest(contamination=.08,random_state=42,n_estimators=100)
    flags=iso.fit_predict(x_anom)
    anomalias=[{'mes':historial[i]['mes'],'consumo_kwh':energia[i],'demanda_kw':historial[i]['demanda_kw']} for i,f in enumerate(flags) if f==-1]
    yr,mo=map(int,historial[-1]['mes'].split('-'))
    meses=[]
    for i in range(1,7):
        m=mo+i; yy=yr+(m-1)//12; m=(m-1)%12+1;meses.append(f'{yy}-{m:02d}')
    return {'mape':mape,'modelo':ganador,'proyecciones':proyecciones,'futuro_meses':meses,'validacion':predictions,'reales':reales,
            'anomalias':anomalias,'total':sum(proyecciones[ganador]),'huella':huella(historial),'crecimiento':crecimiento}
