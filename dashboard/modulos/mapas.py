import json

import geopandas as gpd
import pandas as pd
import plotly.graph_objects as go
from shapely.geometry import MultiPolygon
from shapely.geometry.polygon import orient
from shapely.validation import make_valid

from modulos.configuracion import ruta_procesados, lista_caniete, departamentos


rutas_mapas = [
    ruta_procesados / 'LIM_DEPARTAMENTAL_PERU_MIN.json',
    ruta_procesados / 'LIM_PROVINCIAL_PERU_MIN.json'
]


def corregir_geometria(geometria):
    if geometria is None or geometria.is_empty:
        return None

    if not geometria.is_valid:
        geometria = make_valid(geometria)

    if geometria.geom_type == 'Polygon':
        return orient(geometria, sign=-1.0)

    if geometria.geom_type in ['MultiPolygon', 'GeometryCollection']:
        poligonos = []
        for parte in geometria.geoms:
            parte = corregir_geometria(parte)
            if parte is None:
                continue
            if parte.geom_type == 'Polygon':
                poligonos.append(parte)
            elif parte.geom_type == 'MultiPolygon':
                poligonos.extend(parte.geoms)
        if poligonos:
            return MultiPolygon(poligonos)

    return None


def cargar_mapas():
    mapas = []
    for ruta in rutas_mapas:
        mapa = gpd.read_file(ruta)
        if mapa.crs is None:
            raise ValueError(f'El archivo {ruta.name} no tiene CRS definido.')
        mapa = mapa.to_crs(4326)
        mapa['geometry'] = mapa.geometry.apply(corregir_geometria)
        mapa = mapa[mapa.geometry.notna() & ~mapa.geometry.is_empty].copy()
        mapa['NOMBREDD'] = mapa['NOMBDEP'].str.strip().str.upper()
        claves = ['NOMBREDD']
        if 'NOMBPROV' in mapa.columns:
            mapa['NOMBREPV'] = mapa['NOMBPROV'].str.strip().str.upper().replace(lista_caniete)
            claves.append('NOMBREPV')
        mapa = mapa[claves + ['geometry']].dissolve(by=claves, as_index=False)
        mapa['geometry'] = mapa.geometry.apply(corregir_geometria)
        mapa = mapa[mapa.geometry.notna() & ~mapa.geometry.is_empty].copy()
        mapa['id_geo'] = mapa[claves].astype(str).agg('|'.join, axis=1)
        mapas.append(mapa)
    return tuple(mapas)


def preparar_mapa(geometria, tabla):
    claves = ['NOMBREDD', 'NOMBREPV'] if 'NOMBREPV' in geometria else ['NOMBREDD']
    return geometria.merge(tabla, on=claves, how='left', validate='one_to_one')


def crear_mapa(mapa, unidad, paleta, vmax, provincia='Todas', altura=435):
    mapa = mapa.copy()
    mapa['geometry'] = mapa.geometry.apply(corregir_geometria)
    mapa = mapa[mapa.geometry.notna() & ~mapa.geometry.is_empty].copy()

    figura = go.Figure()
    geojson = json.loads(mapa[['id_geo', 'geometry']].to_json())
    provincial = 'NOMBREPV' in mapa
    nombres = 'NOMBREPV' if provincial else 'NOMBREDD'
    referencias = []
    porcentaje = unidad.startswith('%')
    decimales = 1 if porcentaje or unidad == 'Meses' else 0
    sufijo = '%' if porcentaje else ''

    def etiqueta(fila):
        if pd.isna(fila['valor']):
            return 'Sin datos' if fila['NOMBREDD'] in departamentos else 'Fuera del estudio'
        return f"{fila['valor']:,.{decimales}f}{sufijo}"

    for valido in [False, True]:
        datos = mapa[mapa['valor'].notna() == valido].copy()
        if datos.empty:
            continue
        textos = []
        for _, fila in datos.iterrows():
            texto = f"{fila[nombres].title()}<br>{etiqueta(fila)}"
            if 'Cultivo principal' in fila and pd.notna(fila['Cultivo principal']):
                texto += f"<br>{fila['Cultivo principal']}"
            textos.append(texto)
        figura.add_trace(go.Choropleth(
            geojson=geojson,
            featureidkey='properties.id_geo',
            locations=datos['id_geo'].tolist(),
            z=datos['valor'].astype(float).tolist() if valido else [0] * len(datos),
            zmin=0,
            zmax=max(vmax, 1) if valido else 1,
            colorscale=paleta if valido else [[0,'#d5dad7'],[1,'#d5dad7']],
            showscale=valido,
            colorbar=dict(title=dict(text=unidad, side='right', font=dict(size=11)), len=.64, thickness=11, x=1.01, xanchor='left'),
            marker_line_color='#667a71',
            marker_line_width=.65,
            text=textos,
            hovertemplate='%{text}<extra></extra>',
            name='Con datos' if valido else 'Sin datos / fuera del estudio'
        ))
        referencias.append(datos['id_geo'].tolist())

    if provincial:
        datos = mapa.copy()
    else:
        datos = mapa[mapa['NOMBREDD'].isin(departamentos)].copy()
    if not datos.empty:
        puntos = datos.geometry.representative_point()
        textos = [f"{fila[nombres].title()}<br>{etiqueta(fila)}" for _, fila in datos.iterrows()]
        figura.add_trace(go.Scattergeo(
            lon=puntos.x.tolist(), lat=puntos.y.tolist(),
            mode='text', text=textos, textfont=dict(size=9, color='#152f27'),
            hoverinfo='text', showlegend=False
        ))
        referencias.append(datos['id_geo'].tolist())
    if provincial and provincia != 'Todas':
        seleccion = mapa[mapa['NOMBREPV'] == provincia]
        if not seleccion.empty:
            figura.add_trace(go.Choropleth(
                geojson=geojson, featureidkey='properties.id_geo', locations=seleccion['id_geo'].tolist(),
                z=[0]*len(seleccion), colorscale=[[0,'rgba(0,0,0,0)'],[1,'rgba(0,0,0,0)']],
                showscale=False, marker_line_color='#cf781c', marker_line_width=3,
                hoverinfo='skip'
            ))
            referencias.append(seleccion['id_geo'].tolist())
    figura.update_geos(fitbounds='locations', visible=False, projection_type='mercator', bgcolor='white')
    figura.update_layout(height=altura, margin=dict(l=8,r=85,t=12,b=8), paper_bgcolor='white', showlegend=False)
    return figura, referencias


def resolver_click(eventos, referencias):
    if not eventos:
        return None
    evento = eventos[0]
    try:
        traza = int(evento['curveNumber'])
        indice = int(evento.get('pointIndex', evento.get('pointNumber')))
        if traza < 0 or indice < 0:
            return None
        return referencias[traza][indice].split('|')
    except (KeyError, IndexError, TypeError, ValueError):
        return None
