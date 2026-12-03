# Sistema Inteligente de Análisis de Gran Cliente

Aplicación web con **seis secciones**, cálculos automáticos, gráficos interactivos, Random Forest, Isolation Forest, controles físicos y exportación de informes PDF. Se migraron los datos ficticios y las fórmulas del Excel académico corregido (2024–2025).

## Ejecución local

1. Instala Python 3.11 o 3.12.
2. Abre una terminal en esta carpeta.
3. Ejecuta `python -m pip install -r requirements.txt`.
4. Ejecuta `python -m streamlit run app.py`.
5. Abre la dirección local que indique Streamlit.

## Publicación en internet (Streamlit Community Cloud)

1. Crea un repositorio en GitHub y carga **el contenido de esta carpeta** (`app.py`, `core.py`, `ml_engine.py`, `reports.py`, `requirements.txt`, `data/`, `.streamlit/`).
2. En https://share.streamlit.io/ conecta GitHub y selecciona el repositorio, rama y `app.py`.
3. Publica. El servicio proporciona una URL `*.streamlit.app`; no es necesario tener Thonny ni Excel en las computadoras de los visitantes.
4. Verifica en el enlace las seis secciones y las pruebas de referencia. No publiques datos personales o reales en un repositorio público.

La aplicación guarda entradas en la **sesión del navegador**, no en una base de datos persistente. Las modificaciones se perderán al finalizar/reiniciar la sesión; exporta el estudio como JSON o CSV si deseas conservarlo. En fase futura puede añadirse autenticación y almacenamiento.

## Cálculos reutilizados

- Costo regulado mensual = cargo fijo + energía × (precio energético × multiplicador tarifario + CVC) + demanda × precio de demanda.
- Gran Cliente = cargo fijo + energía × (contrato × multiplicador GC + mercado + transmisión) + demanda × (distribución + potencia + SOI + estampilla anual/12).
- Autogeneración = cargo fijo + energía × (variable + mantenimiento) + demanda × respaldo + inversión/(vida útil × 12). Este último reparto es **simplificación contable**, no evaluación financiera del CAPEX.
- Factor de carga = energía/(demanda × días × 24). Valores superiores al 100 % bloquean los cálculos.
- Se comparan cinco escenarios con identificadores invariables, sin BUSCARV ni nombres de hojas Excel.
- IA: validación *walk-forward* de 2025 y pronóstico de seis meses posterior al historial. Para el caso 2024–2025, enero–junio 2026 es una **simulación retrospectiva**.

## Control técnico y limitaciones

La oferta del generador, cargos del modelo, inversiones y porcentajes son **hipotéticos**. El módulo ENSA MTD contiene importes de **referencia histórica sep–dic 2026** y **no certifica** vigencia, facturación, responsabilidad de pago o elegibilidad. Los cargos ETESA, SOI, CVC, contrato y ubicación requieren comprobación. **No se recomienda migración con estos resultados**.

## Archivos

- `app.py`: seis secciones Streamlit.
- `core.py`: cálculo económico, escenarios, calidad de datos.
- `ml_engine.py`: modelos y anomalías.
- `reports.py`: informe PDF.
- `data/caso_demostracion.json`: caso ficticio tomado del Excel corregido.
- `tests/test_core.py`: pruebas de regresión.
