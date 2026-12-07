import pandas as pd
import streamlit as st
import hashlib
import logging
from streamlit_plotly_events import plotly_events

from modulos.aporte import AMBITO
from modulos.configuracion import departamentos, columnas_ua
from modulos.datos import cargar_fuentes, rutas_fuentes
from modulos.analisis import columna_cultivo, filtrar_ambito, tabla_mapa
from modulos.indicadores import indicadores, etiqueta_analisis, opciones_analisis, validar_catalogos
from modulos.mapas import rutas_mapas, cargar_mapas, preparar_mapa, crear_mapa, resolver_click
from modulos.graficos import mostrar_grafico
from modulos.distribucion import espacios_graficos, distribuir_graficos


st.set_page_config(page_title='Perfil agrícola analítico | ENA 2025', page_icon='🌱', layout='wide', initial_sidebar_state='expanded')

st.markdown('''<style>
.block-container {padding-top:4rem;padding-bottom:2rem;max-width:1800px;}
[data-testid="stSidebar"] {background:#edf4ef;}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] {color:#183d31;}
[data-testid="stMetric"] {border:1px solid #dce6df;border-radius:8px;padding:8px 12px;background:#fff;}
[data-testid="stMetricValue"] {font-size:1.45rem;color:#155b41;}
[data-testid="stMetricLabel"] {font-size:.78rem;}
.ena-header {background:#14573f;color:white;padding:11px 18px;border-radius:8px;border-bottom:4px solid #cead52;font-size:1.45rem;font-weight:700;}
.ena-sub {color:#52645b;font-size:.78rem;margin:5px 0;}
</style>''', unsafe_allow_html=True)


@st.cache_data(show_spinner='Cargando datos de la ENA…')
def datos_cache(versiones):
    return cargar_fuentes()


@st.cache_data(show_spinner='Preparando límites geográficos…')
def mapas_cache(versiones):
    return cargar_mapas()


def versiones(rutas):
    return tuple((str(ruta), ruta.stat().st_mtime_ns, ruta.stat().st_size) for ruta in rutas)


st.markdown('<div class="ena-header">PERFIL AGRÍCOLA ANALÍTICO : ENA 2025</div><div class="ena-sub">Encuesta Nacional Agropecuaria · Resultados muestrales sin expansión</div>', unsafe_allow_html=True)

try:
    validar_catalogos()
    datos = datos_cache(versiones(rutas_fuentes()))
    mapa_departamentos, mapa_provincias = mapas_cache(versiones(rutas_mapas))
except Exception as error:
    logging.exception('Error al cargar fuentes o límites geográficos')
    st.error('No se pudieron cargar los datos del proyecto.')
    st.info('Verifica los archivos en data/raw y data/processed. Consulta README.md y la terminal para ver el detalle técnico.')
    st.stop()

if 'pendiente_mapa' in st.session_state:
    seleccion = st.session_state.pop('pendiente_mapa')
    st.session_state['departamento_mapa'] = seleccion[0]
    st.session_state['provincia_mapa'] = seleccion[1] if len(seleccion)>1 else 'Todas'

st.sidebar.header('Explorar información')


def cambiar_departamento():
    st.session_state['provincia_mapa'] = 'Todas'


def restablecer():
    st.session_state['departamento_mapa'] = 'Todos'
    st.session_state['provincia_mapa'] = 'Todas'


seccion = st.sidebar.radio('Sección', ['Perfil agrícola general', 'Cosecha, buenas prácticas e inocuidad'])
complementaria = seccion == 'Cosecha, buenas prácticas e inocuidad'

opciones_departamentos = AMBITO if complementaria else departamentos
if st.session_state.get('departamento_mapa', 'Todos') not in ['Todos'] + opciones_departamentos:
    restablecer()

st.sidebar.button('Restablecer ámbito geográfico', on_click=restablecer, use_container_width=True)
departamento = st.sidebar.selectbox('Departamento', ['Todos']+opciones_departamentos, key='departamento_mapa', on_change=cambiar_departamento)
provincias = sorted(mapa_provincias.loc[mapa_provincias['NOMBREDD']==departamento,'NOMBREPV'].unique().tolist())
if st.session_state.get('provincia_mapa', 'Todas') not in ['Todas']+provincias:
    st.session_state['provincia_mapa'] = 'Todas'
provincia = st.sidebar.selectbox('Provincia', ['Todas']+provincias, disabled=departamento=='Todos', key='provincia_mapa')
if complementaria:
    from modulos.vista_aporte import mostrar_aporte
    mostrar_aporte(datos['AB'], mapa_departamentos, mapa_provincias, departamento, provincia)
    st.stop()

generalizada = st.sidebar.radio('Clasificación de cultivos', ['Original del análisis', 'Generalizada']) == 'Generalizada'
indicador = st.sidebar.selectbox(
    'Indicador del mapa y tabla',
    opciones_analisis(indicadores),
    index=opciones_analisis(indicadores).index('Diversidad de cultivos'),
    format_func=lambda nombre: etiqueta_analisis(nombre, indicadores)
)
capitulo, tipo, unidad, paleta = indicadores[indicador]
columna = columna_cultivo(capitulo, generalizada)
base = datos[capitulo]
cultivos = sorted(base[columna].dropna().unique().tolist())
permite_cultivo = tipo in ['registros','ua','duracion','participacion']
if tipo == 'participacion':
    opciones = cultivos
    if opciones:
        cultivo = st.sidebar.selectbox('Cultivo (participación)', opciones, index=opciones.index('FRIJOL') if 'FRIJOL' in opciones else 0, key=f'cultivo_mapa_{tipo}_{columna}')
    else:
        cultivo = 'FRIJOL'
else:
    cultivo = st.sidebar.selectbox('Cultivo', ['Todos']+cultivos, disabled=not permite_cultivo, key=f'cultivo_mapa_{tipo}_{columna}')
    if not permite_cultivo:
        cultivo = 'Todos'
st.sidebar.divider()

# Indicadores de contexto: geografía del mapa, sin filtro de cultivo.
ambito_a = filtrar_ambito(datos['A'], departamento, provincia)
ambito_ab = filtrar_ambito(datos['AB'], departamento, provincia)
col_a = columna_cultivo('A', generalizada)
ua = ambito_a.dropna(subset=columnas_ua).drop_duplicates(subset=columnas_ua).shape[0]
validos = ambito_ab['duracion_meses'].dropna()
cols = st.columns(4)
cols[0].metric('UA identificadas', f'{ua:,}' if len(ambito_a) else '—')
cols[1].metric('Cultivos distintos', f"{ambito_a[col_a].nunique():,}" if len(ambito_a) else '—')
cols[2].metric('Registros de cultivos seleccionados', f'{len(ambito_ab):,}' if len(ambito_ab) else '—')
cols[3].metric('Duración media de cosecha', f'{validos.mean():.1f} meses' if len(validos) else '—')
st.caption('Indicadores del ámbito geográfico, sin restringir cultivo. Se calculan sobre sus respectivas fuentes sin sumar registros entre ellas.')

st.subheader('Análisis geográfico')
izquierda, derecha = st.columns([1.6, 1], gap='medium')

with izquierda:
    with st.container(border=True):
        st.markdown(f'**{indicador}**')
        nivel = 'departamento' if departamento=='Todos' else 'provincia'
        geometria = mapa_departamentos if nivel=='departamento' else mapa_provincias[mapa_provincias['NOMBREDD']==departamento]
        if geometria.empty:
            st.warning('No hay geometría disponible para este ámbito.')
        else:
            tabla = tabla_mapa(base, columna, tipo, nivel, cultivo)
            # Escalas fijas por nivel e indicador entre los departamentos y clasificaciones.
            columnas = [columna_cultivo(capitulo, False), columna_cultivo(capitulo, True)]
            maximos = []
            for col in columnas:
                # Al filtrar un cultivo se usa la escala de referencia sin filtro;
                # para participación y concentración el máximo es siempre 100%.
                if tipo not in ['participacion','concentracion']:
                    referencia = tabla_mapa(base, col, tipo, nivel)
                    if referencia['valor'].notna().any():
                        maximos.append(float(referencia['valor'].max()))
            # Un subconjunto puede tener mayor duración media que el conjunto.
            if tipo == 'duracion' and base['duracion_meses'].notna().any():
                maximos.append(float(base['duracion_meses'].max()))
            vmax = 100 if tipo in ['participacion','concentracion'] else max(maximos+[1])
            mapa = preparar_mapa(geometria, tabla)
            figura, referencias = crear_mapa(mapa, unidad, paleta, vmax, provincia, altura=620)
            firma = hashlib.sha1(repr((departamento, provincia, indicador, generalizada, cultivo)).encode()).hexdigest()[:16]
            eventos = plotly_events(figura, click_event=True, hover_event=False, select_event=False, override_height=620, key=f'mapa_{firma}')
            destino = resolver_click(eventos, referencias)
            if destino and destino[0] in departamentos:
                actual = [departamento] if provincia=='Todas' else [departamento, provincia]
                if destino != actual:
                    st.session_state['pendiente_mapa'] = destino
                    st.rerun()
            st.caption('Gris: sin datos o fuera del estudio. Clic en un departamento o provincia. La provincia elegida conserva el contexto departamental y se bordea en naranja.')
            if tipo == 'participacion':
                st.caption(f'{cultivo}: registros del cultivo / registros de todos los cultivos seleccionados × 100.')
            elif tipo == 'principal':
                st.caption('Color: frecuencia del cultivo principal. Su nombre aparece al pasar el cursor y en la tabla.')
            if tipo == 'duracion':
                st.caption('Intervalo de cosecha en meses; escala común basada en la mayor duración válida individual.')

with derecha:
    with st.container(border=True):
        if geometria.empty:
            st.info('No hay tabla disponible para este ámbito.')
        else:
            tabla_visible = mapa.drop(columns=['geometry','id_geo']).copy()
            tabla_visible = tabla_visible[tabla_visible['NOMBREDD'].isin(departamentos)]
            if provincia != 'Todas' and 'NOMBREPV' in tabla_visible:
                tabla_visible = tabla_visible[tabla_visible['NOMBREPV']==provincia]
            tabla_visible = tabla_visible.sort_values('valor', ascending=False, na_position='last')
            tabla_visible = tabla_visible.rename(columns={'NOMBREDD':'Departamento','NOMBREPV':'Provincia','valor':unidad,'cantidad':'Registros principales','intervalos_validos':'Intervalos válidos'})
            st.markdown('**Tabla del indicador geográfico**')
            st.dataframe(pd.DataFrame(tabla_visible).round(2), hide_index=True, use_container_width=True, height=520)

st.divider()
st.subheader('Análisis estadístico')

selecciones = {
    clave: st.session_state.get(f'analisis_{clave}', predeterminado)
    for clave, predeterminado in espacios_graficos
}

for fila in distribuir_graficos(selecciones):
    if len(fila) == 1:
        clave, predeterminado = fila[0]
        mostrar_grafico(datos, generalizada, clave, predeterminado, ancho_completo=True)
    else:
        columnas_graficos = st.columns(2, gap='medium')
        for espacio, (clave, predeterminado) in zip(columnas_graficos, fila):
            with espacio:
                mostrar_grafico(datos, generalizada, clave, predeterminado, ancho_completo=False)

st.caption('Fuente: Encuesta Nacional Agropecuaria (ENA) 2025. Frecuencia de registros ≠ producción. Mapas de límites del proyecto. No se aplican factores de expansión.')
