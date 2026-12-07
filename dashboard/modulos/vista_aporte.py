import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from modulos.aporte import (AMBITO, ARCHIVOS, PREGUNTAS, frecuencia_cosechas, frecuencias,
                            identificacion_periodo, insumos_combinados, leer_respuestas,
                            puntos_rotacion, residuos_abono, riego, superficie, vincular)
from modulos.configuracion import ruta_crudos
from modulos.mapas import crear_mapa, preparar_mapa


VISTAS = ['P215 · Cosecha completa', 'P217_SUP_ha · Superficie cosechada',
          'P205_TOT · Frecuencia de cosechas', 'P213 × P215 · Sistema de riego']
VISTAS += [f'{codigo} · {titulo}' for codigo, titulo in PREGUNTAS.items()]
VISTAS += ['P301A_3 · Mapa de puntos', 'P301A_14 × P301A_15 · Uso combinado de insumos',
           'P607 · Identificación por periodo de cosecha', 'P601_4 · Residuos agrícolas como abono']
NOMBRES = {'NOMBREDD': 'Departamento', 'NOMBREPV': 'Provincia', 'cultivo': 'Cultivo',
           'categoria_duracion': 'Periodo de cosecha'}


@st.cache_data
def fuente(modulo, version):
    return leer_respuestas(modulo)


def cargar(modulo):
    ruta = ruta_crudos / (ARCHIVOS[modulo] + '.parquet')
    if not ruta.exists():
        st.warning(f'Falta {ruta.name} en data/raw para esta vista.')
        st.stop()
    return fuente(modulo, ruta.stat().st_mtime_ns)


def porcentaje(numerador, denominador):
    return f'{100 * numerador / denominador:.2f} %' if denominador else '—'


def indicadores(*pares):
    for columna, (nombre, valor) in zip(st.columns(len(pares)), pares):
        columna.metric(nombre, valor)


def mostrar_tabla(tabla, archivo, indicadores_en_filas=False):
    visible = tabla.rename(columns=NOMBRES)
    if indicadores_en_filas:
        visible = visible.set_index('Departamento').T.rename_axis('Indicador').reset_index()
    st.dataframe(visible.round(2), hide_index=True, use_container_width=True,
                 height=min(300, 36 * (len(visible) + 1) + 3))
    st.download_button('Descargar CSV', tabla.to_csv(index=False).encode('utf-8-sig'),
                       archivo + '.csv', 'text/csv', key='csv_' + archivo)


def seleccionar_territorio(clave):
    puntos = st.session_state[clave].selection.points
    if puntos and puntos[0].get('customdata'):
        st.session_state['pendiente_mapa'] = puntos[0]['customdata'][0].split('|')


def figura_territorial(mapa, provincia, unidad=None, maximo=None):
    figura, referencias = crear_mapa(mapa, unidad or '', 'YlGn', maximo or 1, provincia, altura=345)
    por_id = mapa.set_index('id_geo')
    for traza, ids in zip(figura.data, referencias):
        destinos = por_id.loc[ids, 'destino'] if 'destino' in por_id else ids
        traza.customdata = [[destino] for destino in destinos]
        traza.hovertext = por_id.loc[ids, 'consulta'].tolist()
        traza.hovertemplate = '%{hovertext}<extra></extra>'
        if traza.type == 'scattergeo':
            traza.text = por_id.loc[ids, 'etiqueta'].tolist()
            traza.textfont = dict(size=11, color='#162d25', shadow='0 0 3px white, 0 0 2px white')
            traza.textposition = 'middle right'
            traza.mode = 'markers+text'
            traza.marker = dict(size=5, color='#e1a347')
    figura.update_layout(margin=dict(l=0, r=20, t=0, b=0), clickmode='event+select',
                         dragmode='pan', hoverlabel=dict(bgcolor='white'))
    # Con las coordenadas de las etiquetas primero, Plotly dibuja los límites locales sin pedir un mapa mundial.
    figura.data = tuple(sorted(figura.data, key=lambda t: t.type != 'scattergeo'))
    return figura


def mostrar_mapa(figura, clave):
    st.plotly_chart(figura, key=clave, theme=None, use_container_width=True,
                    config={'scrollZoom': True, 'displaylogo': False},
                    on_select=lambda: seleccionar_territorio(clave), selection_mode='points')


def resumen_geografico(base, claves, codigo):
    if codigo == 'P215':
        return frecuencias(base, codigo, claves)
    ha = base.P217_SUP_ha.where(base.P217_SUP_ha.ge(0))
    grupos = base.assign(ha=ha).groupby(claves).ha
    return grupos.agg(**{'Registros válidos': 'count',
                         'Hectáreas': lambda x: x.sum(min_count=1)}).reset_index()


def nombre_territorial(nombre):
    return nombre.replace('|', ' · ').title().replace('Junin', 'Junín').replace('San Martin', 'San Martín')


def mapa_y_tabla(base, limites, claves, provincia, codigo, clave):
    tabla = resumen_geografico(base, claves, codigo)
    mapa = preparar_mapa(limites, tabla)
    completa = codigo == 'P215'
    medida = 'Sí (%)' if completa else 'Hectáreas'
    mapa['valor'] = mapa[medida]
    maximo = 100 if completa else mapa.valor.max()
    unidad = '% Sí' if completa else 'ha'
    etiquetas, consultas = [], []
    for _, fila in mapa.iterrows():
        if pd.isna(fila.valor):
            etiqueta = 'Sin datos válidos'
            consulta = f'{nombre_territorial(fila.id_geo)}<br>{etiqueta} · 0 válidas'
        elif completa:
            etiqueta = f'{fila.valor:.2f} %'
            consulta = (f"{nombre_territorial(fila.id_geo)}<br>Cosecha completa: {etiqueta}"
                        f"<br>Válidas: {int(fila['Válidas'])} · Sí: {int(fila['Sí'])} · No: {int(fila['No'])}")
        else:
            etiqueta = f'{fila.valor:,.2f} ha'
            consulta = f"{nombre_territorial(fila.id_geo)}<br>{etiqueta}<br>Registros válidos: {int(fila['Registros válidos'])}"
        nombre = nombre_territorial(fila[claves[-1]])
        etiquetas.append(nombre if 'NOMBREPV' in claves else f'{nombre}<br>{etiqueta}')
        consultas.append(consulta)
    mapa['consulta'] = consultas
    mapa['etiqueta'] = etiquetas
    figura = figura_territorial(mapa, provincia, unidad, maximo if pd.notna(maximo) and maximo > 0 else 1)
    figura.update_layout(height=420, margin=dict(l=12, r=12, t=8, b=64))
    figura.update_traces(colorbar=dict(orientation='h', x=.5, xanchor='center', y=-.04,
                                       yanchor='top', len=.68, thickness=9, title_side='right'),
                         selector=dict(type='choropleth'))
    # Chupaca y Huancayo están próximas; sus nombres se leen a lados distintos de los puntos.
    posiciones = ['bottom center' if nombre == 'Chupaca' else 'top center' for nombre in etiquetas]
    figura.update_traces(textposition=posiciones, selector=dict(type='scattergeo'))
    izquierda, derecha = st.columns([1.45, 1])
    with izquierda:
        st.markdown('**Cosecha completa por territorio**' if completa else '**Superficie cosechada por territorio**')
        mostrar_mapa(figura, clave)
        st.caption('Gris: sin datos válidos. Escala fija de 0 a 100 %.' if completa else
                   'Gris: sin datos válidos. La escala abarca desde cero hasta el máximo del mapa actual.')
    with derecha:
        st.markdown('**Resumen territorial**')
        columnas = claves + (['Sí (%)', 'Válidas', 'Sí', 'No', 'Faltantes', 'Inválidas'] if completa else
                             ['Hectáreas', 'Registros válidos'])
        visible = mapa[columnas].copy()
        conteos = [c for c in columnas if c not in claves + [medida]]
        visible[conteos] = visible[conteos].fillna(0).astype(int)
        if provincia != 'Todas':
            visible = visible.sort_values('NOMBREPV', key=lambda s: s.ne(provincia), kind='stable')
        mostrar_tabla(visible, codigo + '_territorio')
        st.caption('Haz clic para seleccionar un territorio. La tabla conserva el contexto del mapa.')


def mapa_rotacion(base, limites, claves, provincia, cultivo, clave):
    grupo = vincular(base, cargar('08'))
    geo = puntos_rotacion(grupo, cargar('01'), limites)
    resumen = frecuencias(grupo, 'P301A_3', claves).rename(columns={'Total': 'UA del grupo'})
    n_puntos = geo.groupby(claves).size().rename('Con punto').reset_index()
    territorios = limites[claves].drop_duplicates()
    resumen = territorios.merge(resumen, on=claves, how='left', validate='one_to_one')
    conteos = ['UA del grupo', 'Válidas', 'Sí', 'No']
    resumen[conteos] = resumen[conteos].fillna(0).astype(int)
    resumen = resumen.merge(n_puntos, how='left', on=claves, validate='one_to_one')
    resumen['Con punto'] = resumen['Con punto'].fillna(0).astype(int)
    resumen['Sin punto'] = resumen['UA del grupo'] - resumen['Con punto']
    validas = int(resumen['Válidas'].sum())
    indicadores(('UA con respuesta válida', validas), ('Rotación declarada', porcentaje(resumen['Sí'].sum(), validas)),
                ('Cobertura espacial', porcentaje(len(geo), len(grupo))))
    mapa = limites.copy()
    if claves == ['NOMBREDD']:
        # En la vista conjunta, un clic lleva primero al departamento.
        mapa['destino'] = mapa.NOMBREDD
    else:
        mapa['destino'] = mapa.id_geo
    mapa = mapa.assign(etiqueta='', valor=float('nan'), consulta=mapa.id_geo.str.replace('|', ' · ', regex=False))
    figura = figura_territorial(mapa, provincia)
    figura.update_traces(colorscale=[[0, '#f1f4f2'], [1, '#f1f4f2']], selector=dict(type='choropleth', name='Sin datos / fuera del estudio'))
    figura.update_traces(mode='text', hoverinfo='skip', hovertemplate=None, selector=dict(type='scattergeo'))
    figura.update_layout(showlegend=True, legend=dict(orientation='h', y=1, yanchor='top'))
    for codigo, nombre, color in [(1, 'Sí', '#226980'), (2, 'No', '#ca7028')]:
        filas = geo.loc[geo.P301A_3.eq(codigo)].copy()
        filas['territorio'] = filas[claves].agg('|'.join, axis=1) if len(filas) else []
        figura.add_trace(go.Scattergeo(lon=filas.geometry.x, lat=filas.geometry.y, name=nombre,
            mode='markers', showlegend=True, marker=dict(size=6, opacity=.75, color=color),
            text=filas.NOMBREDD.str.title() + ' · ' + filas.NOMBREPV.str.title(),
            customdata=filas[['territorio']], hovertemplate='%{text}<br>Rotación: ' + nombre + '<extra></extra>'))
    izquierda, derecha = st.columns([1.1, 1])
    with izquierda:
        st.markdown('**Rotación declarada por la UA**')
        mostrar_mapa(figura, clave)
        st.caption(f'{len(geo)} de {len(grupo)} UA del grupo {cultivo} tienen un punto representable. Los puntos coincidentes se superponen.')
    with derecha:
        st.markdown('**Adopción y cobertura por territorio**')
        mostrar_tabla(resumen[claves + ['UA del grupo', 'Válidas', 'Sí', 'No', 'Sí (%)', 'Con punto', 'Sin punto']],
                      'P301A_3_cobertura', indicadores_en_filas=claves == ['NOMBREDD'])
        st.caption('La adopción se calcula entre respuestas válidas, incluso sin punto. La cobertura divide las UA representables entre todas las UA del grupo.')


def mostrar_barras(figura):
    figura.update_layout(height=350, margin=dict(t=15, b=20))
    if figura.layout.xaxis.title.text == 'Cultivo' and len({x for traza in figura.data for x in traza.x}) > 8:
        figura.update_xaxes(tickangle=-55, automargin=True)
        figura.update_layout(height=415, legend=dict(orientation='h', x=0, y=1.02, yanchor='bottom'))
    st.plotly_chart(figura, use_container_width=True)


def mostrar_aporte(base, departamentos, provincias, departamento, provincia):
    territorios = AMBITO if departamento == 'Todos' else [departamento]
    contexto = base.loc[base.NOMBREDD.isin(territorios)]
    limites = departamentos if departamento == 'Todos' else provincias
    limites = limites.loc[limites.NOMBREDD.isin(territorios)]
    claves = ['NOMBREDD'] if departamento == 'Todos' else ['NOMBREDD', 'NOMBREPV']
    base = contexto if provincia == 'Todas' else contexto.loc[contexto.NOMBREPV.eq(provincia)]
    vista = st.sidebar.selectbox('Análisis', VISTAS)
    puntos = vista.endswith('puntos')
    opciones = sorted(contexto.cultivo.dropna().unique())
    if puntos:
        opciones = [c for c in ['MAIZ', 'PAPA BLANCA', 'PAPA AMARILLA'] if c in opciones]
    else:
        opciones = ['Todos'] + opciones
    cultivo = st.sidebar.selectbox('Grupo de cultivo', opciones)
    if cultivo != 'Todos':
        contexto = contexto.loc[contexto.cultivo.eq(cultivo)]
        base = base.loc[base.cultivo.eq(cultivo)]
    ambito = ', '.join(nombre_territorial(t) for t in territorios)
    if provincia != 'Todas':
        ambito += ' · Provincia de ' + nombre_territorial(provincia)
    st.subheader(vista)
    grupo_visible = 'Todos los cultivos' if cultivo == 'Todos' else cultivo
    st.markdown(f'**{ambito}** · {grupo_visible}')
    codigo = vista.split()[0]
    clave = f'geo_{vista}_{departamento}_{provincia}_{cultivo}'
    if puntos:
        prov = provincias.loc[provincias.NOMBREDD.isin(territorios)]
        if provincia != 'Todas':
            prov = prov.loc[prov.NOMBREPV.eq(provincia)]
        # La verificación espacial siempre usa los límites provinciales.
        mapa_rotacion(base, prov, claves, provincia, cultivo, clave)
        return
    if codigo in ['P215', 'P217_SUP_ha']:
        if codigo == 'P215':
            validas = base.P215.isin([1, 2]).sum()
            indicadores(('Respuestas válidas', validas), ('Cosecha completa', porcentaje(base.P215.eq(1).sum(), validas)),
                        ('Registros sin respuesta', base.P215.isna().sum()))
        else:
            ha = base.P217_SUP_ha.where(base.P217_SUP_ha.ge(0))
            indicadores(('Hectáreas acumuladas', f'{ha.sum():,.2f}' if ha.notna().any() else '—'),
                        ('Registros válidos', ha.count()), ('Cultivos con superficie válida', base.loc[ha.notna(), 'cultivo'].nunique()))
        mapa_y_tabla(contexto, limites, claves, provincia, codigo, clave)
    if base.empty:
        st.info('Sin registros para esta selección.')
        return
    if codigo=='P215':
        tabla = frecuencias(base,codigo,['NOMBREDD'])
        barras = tabla.melt('NOMBREDD',['Sí (%)','No (%)'],var_name='Respuesta',value_name='Porcentaje')
        mostrar_barras(px.bar(barras,x='NOMBREDD',y='Porcentaje',color='Respuesta',barmode='stack',
                        color_discrete_map={'Sí (%)': '#176748', 'No (%)': '#e5ac50'}, text_auto='.1f',range_y=[0,100],labels=NOMBRES))
        if validas:
            st.caption(f"En el ámbito seleccionado, {int(base.P215.eq(1).sum())} de {validas} registros con respuesta válida declararon haber cosechado toda la superficie sembrada.")
        else:
            st.info('Sin respuestas válidas a P215 para esta selección.')
        st.caption('El denominador incluye las respuestas 1 y 2. En los datos de 2025 los registros permanentes carecen de P215.')
        detalle = frecuencias(base,codigo,['NOMBREDD','cultivo'])
    elif codigo=='P213':
        detalle = riego(base)
        st.caption('Porcentaje afirmativo entre registros con sistema identificado y P215 válida, dentro de cada sistema y departamento. El secano carece de P213.')
        mostrar_barras(px.bar(detalle,x='Sistema',y='Sí (%)',color='NOMBREDD',barmode='group',labels=NOMBRES,hover_data=['Válidas'],range_y=[0,100]))
    elif codigo in ['P205_TOT','P217_SUP_ha']:
        frecuencia = codigo=='P205_TOT'
        detalle = frecuencia_cosechas(base) if frecuencia else superficie(base)
        medida = 'Promedio' if frecuencia else 'Hectáreas'
        st.caption('Cosechas por parcela y cultivo oficial, con un total por serie completa.' if frecuencia else
                   'Se acumulan las hectáreas de cada registro de cosecha. Una parcela puede contribuir varias veces a la suma.')
        mostrar_barras(px.bar(detalle,x='cultivo',y=medida,color='NOMBREDD',barmode='group',labels=NOMBRES,hover_data=['Válidos']))
    elif codigo == 'P301A_14':
        detalle = insumos_combinados(base, cargar('08'))
        barras = detalle.copy()
        barras['Insumos'] = 'Fertilizantes ' + barras.Fertilizantes + ' / Plaguicidas ' + barras.Plaguicidas
        st.caption('Cada UA cuenta una vez. La base incluye solo pares con ambas respuestas válidas.')
        mostrar_barras(px.bar(barras, x='Insumos', y='Porcentaje', color='NOMBREDD', barmode='group',
                               labels=NOMBRES, hover_data=['UA', 'Pares válidos'], range_y=[0, 100]))
    elif codigo == 'P607':
        detalle = identificacion_periodo(base, cargar('14'))
        st.caption('UA con P606_7 = 0 y respuesta válida a P607. Una UA puede pertenecer a varias categorías de cosecha.')
        mostrar_barras(px.bar(detalle, x='categoria_duracion', y='Sí (%)', color='NOMBREDD',
                               barmode='group', labels=NOMBRES, hover_data=['Sí', 'Válidas'], range_y=[0, 100]))
    elif codigo == 'P601_4':
        detalle = residuos_abono(base, cargar('14'))
        st.caption('UA agrícolas con P601_7 = 0 y bloque de residuos válido. Cada UA cuenta una vez por cultivo.')
        mostrar_barras(px.bar(detalle, x='cultivo', y='Marcó abono (%)', color='NOMBREDD',
                               barmode='group', labels=NOMBRES, hover_data=['Marcó abono', 'Válidas'], range_y=[0, 100]))
    else:
        modulo = '08' if codigo.startswith('P3') else '14'
        grupos = vincular(base,cargar(modulo))
        sin_enlace = grupos.Enlace.eq('left_only').sum()
        detalle = frecuencias(grupos.loc[grupos.Enlace.eq('both')],codigo,['NOMBREDD','cultivo'])
        st.caption(f'Una UA por grupo de cultivo. Porcentaje sobre respuestas válidas. {sin_enlace} combinaciones sin enlace. La respuesta describe a la UA en general.')
        mostrar_barras(px.bar(detalle,x='cultivo',y='Sí (%)',color='NOMBREDD',barmode='group',labels=NOMBRES, hover_data=['Sí','Válidas'],range_y=[0,100]))
    with st.expander('Tabla por grupo y descarga', expanded=codigo not in ['P215', 'P217_SUP_ha']):
        mostrar_tabla(detalle, codigo + '_resumen')
