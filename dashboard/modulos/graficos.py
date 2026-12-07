import pandas as pd
import plotly.express as px
import streamlit as st

from modulos.analisis import columna_cultivo, filtrar_ambito, tabla_grafico
from modulos.indicadores import analisis_graficos, etiqueta_analisis, opciones_analisis
from modulos.datos import fuentes
from modulos.configuracion import departamentos


meses = ['Ene','Feb','Mar','Abr','May','Jun','Jul','Ago','Sep','Oct','Nov','Dic']


def crear_grafico(tabla, tipo, ancho_completo=True):
    if tipo in ['departamentos', 'region', 'participacion_departamento', 'meses']:
        eje = 'Región' if tipo == 'region' else 'Mes' if tipo == 'meses' else 'Departamento'
        valor = 'Participación (%)' if tipo == 'participacion_departamento' else 'Registros'
        matriz = tabla.pivot(index='Cultivo', columns=eje, values=valor)
        if tipo == 'meses':
            matriz = matriz.reindex(columns=range(1,13), fill_value=0).fillna(0)
            matriz.columns = meses
        else:
            matriz = matriz.fillna(0)
        matriz = matriz.loc[matriz.sum(axis=1).sort_values(ascending=False).index]
        figura = px.imshow(matriz, color_continuous_scale='YlGnBu', aspect='auto', labels=dict(color=valor))
        figura.update_layout(coloraxis_colorbar=dict(thickness=8, len=.7))
    elif tipo == 'relacion':
        figura = px.scatter(tabla, x='Registros', y='Diversidad', color='Departamento', hover_name='Provincia', color_discrete_sequence=px.colors.qualitative.Safe)
        figura.update_layout(legend=dict(orientation='h', y=-.28))
    elif tipo == 'categorias':
        figura = px.bar(tabla, x='Categoría', y='Registros', hover_data=['Participación (%)'], color='Categoría', color_discrete_sequence=px.colors.qualitative.Safe)
        figura.update_layout(showlegend=False)
    else:
        eje = 'Cultivo' if 'Cultivo' in tabla else 'Departamento'
        valor = {'frecuencia':'Registros','diversidad_departamento':'Cultivos distintos','varios':'Porcentaje','variacion':'Variación'}.get(tipo,'Promedio')
        paleta = 'Purples' if valor in ['Variación','Promedio'] else 'Greens' if valor in ['Registros','Cultivos distintos'] else 'Blues'
        figura = px.bar(tabla.sort_values(valor, ascending=False), x=valor, y=eje, orientation='h', color=valor, color_continuous_scale=paleta, hover_data=[c for c in tabla.columns if c not in [eje,valor]])
        figura.update_yaxes(autorange='reversed')
        figura.update_layout(coloraxis_showscale=False)
        if valor == 'Porcentaje':
            figura.update_xaxes(range=[0,100], ticksuffix='%')
        if valor in ['Variación','Promedio']:
            figura.update_xaxes(title=f'{valor} (meses)')
    if tipo in ['departamentos', 'region', 'participacion_departamento', 'meses']:
        altura = max(420, 30 * matriz.shape[0] + 120)
    elif tipo == 'relacion':
        altura = 480
    elif tipo == 'categorias':
        altura = 380
    else:
        altura = max(360, 28 * len(tabla) + 100)

    figura.update_layout(
        height=altura,
        margin=dict(l=12, r=20, t=20, b=65 if tipo == 'relacion' else 25),
        font=dict(size=12 if ancho_completo else 11),
        paper_bgcolor='white',
        plot_bgcolor='white'
    )
    figura.update_xaxes(automargin=True)
    figura.update_yaxes(automargin=True)
    return figura


def mostrar_grafico(datos, generalizada, clave, predeterminado, ancho_completo=True):
    opciones = opciones_analisis(analisis_graficos)
    with st.container(border=True):
        seleccionado = st.selectbox('Análisis', opciones, index=opciones.index(predeterminado), key=f'analisis_{clave}', format_func=lambda nombre: etiqueta_analisis(nombre, analisis_graficos))
        capitulo, tipo = analisis_graficos[seleccionado]
        columna = columna_cultivo(capitulo, generalizada)
        df = datos[capitulo]
        sufijo = f'{clave}_{capitulo}_{tipo}_{columna}'
        filtros_1, filtros_2 = st.columns(2)
        with filtros_1:
            departamento = st.selectbox('Departamento', ['Todos'] + departamentos, key=f'dep_{sufijo}')
        base = filtrar_ambito(df, departamento)
        provincias = sorted(base['NOMBREPV'].dropna().unique().tolist()) if departamento != 'Todos' else []
        with filtros_2:
            provincia = st.selectbox('Provincia', ['Todas'] + provincias, disabled=departamento=='Todos', key=f'prov_{sufijo}_{departamento}')
        base = filtrar_ambito(base, provincia=provincia)
        cultivos = sorted(base[columna].dropna().unique().tolist())
        permite = tipo not in ['varios','diversidad_departamento','relacion']
        filtros_3, filtros_4 = st.columns(2)
        with filtros_3:
            cultivo = st.selectbox('Cultivo', ['Todos'] + cultivos, disabled=not permite, key=f'cul_{sufijo}_{departamento}_{provincia}')
        if not permite:
            cultivo = 'Todos'
        with filtros_4:
            top = st.selectbox('Máximo de cultivos', [5,10,15,20], index=1, key=f'top_{sufijo}', disabled=not (tipo in ['frecuencia','region'] or (tipo=='departamentos' and fuentes[capitulo].limitar_distribucion)))
        conservar_total = tipo in ['frecuencia','departamentos','region','participacion_departamento']
        if cultivo != 'Todos' and not conservar_total:
            base = base[base[columna] == cultivo].copy()
        limite = max(1, base[columna].nunique()) if cultivo != 'Todos' and conservar_total else top
        tabla = tabla_grafico(base, capitulo, tipo, columna, limite)
        if cultivo != 'Todos' and conservar_total:
            tabla = tabla[tabla['Cultivo'] == cultivo]
        if tabla.empty:
            st.info('Sin información para esta selección.')
            return
        figura = crear_grafico(tabla, tipo, ancho_completo)
        st.plotly_chart(figura, use_container_width=True, config={'displaylogo':False,'displayModeBar':False}, key=f'grafico_{clave}')
