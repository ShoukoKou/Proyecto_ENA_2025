"""Indicadores muestrales del Laboratorio 3, ENA 2025."""
import pandas as pd
import geopandas as gpd
from modulos.configuracion import columnas_ua, ruta_crudos

AMBITO = ['ICA', 'JUNIN', 'SAN MARTIN']
RIEGO = dict(enumerate(['Exudación', 'Goteo', 'Microaspersión', 'Aspersión',
                        'Multicompuertas', 'Mangas', 'Gravedad', 'Otro'], 1))
PREGUNTAS = {'P301A_3': 'Rotación de cultivos para proteger el suelo',
             'P301A_2': 'Mezcla de tierra con materia orgánica',
             'P604': 'Información estatal sobre contaminación de alimentos',
             'P605A': 'Conocimiento de límites de contaminantes en alimentos'}
ARCHIVOS = {'08': '08_CAP300AB', '14': '14_CAP600', '01': '01_CARATULA'}


def frecuencias(base, columna, grupos):
    r = base[columna]
    marcas = base.assign(Sí=r.eq(1).fillna(False), No=r.eq(2).fillna(False),
                         Faltantes=r.isna(), Inválidas=r.notna() & ~r.isin([1, 2]))
    tabla = marcas.groupby(grupos, observed=True)[['Sí','No','Faltantes','Inválidas']].sum()
    tabla['Válidas'] = tabla['Sí'] + tabla['No']
    tabla['Total'] = tabla['Válidas'] + tabla['Faltantes'] + tabla['Inválidas']
    for respuesta in ['Sí', 'No']:
        tabla[respuesta + ' (%)'] = 100 * tabla[respuesta] / tabla['Válidas'].where(tabla['Válidas'] > 0)
    return tabla.reset_index()


def frecuencia_cosechas(base):
    # P105 y P147 identifican parcelas actuales y del periodo de referencia.
    claves = columnas_ua + ['P105','P147','P204_COD']
    g = base.groupby(claves, dropna=False)
    unidades = g.agg(cultivo=('cultivo','first'), NOMBREDD=('NOMBREDD','first'),
                     total=('P205_TOT','first'), totales=('P205_TOT','nunique'),
                     registrados=('P205_TOT','count'), filas=('P205_N','size'),
                     ordinales=('P205_N','nunique'), primero=('P205_N','min'), ultimo=('P205_N','max'))
    valido = (unidades.totales.eq(1) & unidades.registrados.eq(unidades.filas)
              & unidades.total.eq(unidades.filas) & unidades.ordinales.eq(unidades.filas)
              & unidades.primero.eq(1) & unidades.ultimo.eq(unidades.total))
    unidades['Cosechas'] = unidades.total.where(valido)
    return unidades.groupby(['NOMBREDD','cultivo']).Cosechas.agg(
        Grupos='size', Válidos='count', Mediana='median', Promedio='mean', Mínimo='min', Máximo='max').reset_index()


def superficie(base):
    ha = base.P217_SUP_ha.where(base.P217_SUP_ha.ge(0))
    return base.assign(ha=ha).groupby(['NOMBREDD','cultivo']).ha.agg(
        Registros='size', Válidos='count', Hectáreas=lambda x: x.sum(min_count=1)).reset_index()


def riego(base):
    sistemas = base.P213.map(RIEGO)
    return frecuencias(base.assign(Sistema=sistemas).dropna(subset=['Sistema']),
                       'P215', ['NOMBREDD','Sistema'])


def leer_respuestas(modulo):
    campos = {'08':['P301A_3','P301A_2','P301A_14','P301A_15'],
              '14':['P604','P605A','P607','P606_7'] + [f'P601_{i}' for i in range(1, 8)], '01':['LONGITUD','LATITUD']}
    df = pd.read_parquet(ruta_crudos / (ARCHIVOS[modulo]+'.parquet'),
                         columns=columnas_ua+campos[modulo])
    return df.loc[df.ANIO.eq(2025)].dropna(subset=columnas_ua)


def vincular(base, fuente):
    # Un registro por combinación observada, incluso si hubo varias cosechas.
    grupos = base[columnas_ua+['cultivo','NOMBREDD','NOMBREPV']].dropna(subset=columnas_ua).drop_duplicates()
    if grupos.duplicated(columnas_ua+['cultivo']).any():
        raise ValueError('La misma UA tiene nombres territoriales incompatibles.')
    return grupos.merge(fuente,on=columnas_ua,how='left',validate='many_to_one',indicator='Enlace')


def puntos_rotacion(grupo, caratula, provincias):
    if grupo.cultivo.nunique()>1:
        raise ValueError('Seleccione un solo cultivo para representar una vez cada UA.')
    puntos = grupo.merge(caratula,on=columnas_ua,how='left',validate='one_to_one')
    puntos = puntos.loc[puntos.P301A_3.isin([1,2]) & puntos.LONGITUD.between(-82,-68)
                        & puntos.LATITUD.between(-19,0)].copy()
    # Las columnas son grados geográficos. Se contrasta cada punto con su provincia.
    geo = gpd.GeoDataFrame(puntos, geometry=gpd.points_from_xy(puntos.LONGITUD,puntos.LATITUD),crs=4326)
    limites = provincias.set_index(['NOMBREDD','NOMBREPV']).geometry
    dentro = []
    for punto in geo.itertuples():
        limite = limites.get((punto.NOMBREDD, punto.NOMBREPV))
        dentro.append(limite is not None and limite.covers(punto.geometry))
    return geo.loc[dentro,['NOMBREDD','NOMBREPV','P301A_3','geometry']]


def insumos_combinados(base, respuestas):
    """Porcentajes sobre UA con ambas respuestas válidas en cada departamento."""
    unidades = base[columnas_ua + ['NOMBREDD']].dropna().drop_duplicates()
    enlaces = unidades.merge(respuestas, on=columnas_ua, how='inner', validate='one_to_one')
    completas = enlaces['P301A_14'].isin([1, 2]) & enlaces['P301A_15'].isin([1, 2])
    etiquetas = {1: 'Sí', 2: 'No'}
    pares = enlaces.loc[completas].copy()
    pares['Fertilizantes'] = pares['P301A_14'].map(etiquetas)
    pares['Plaguicidas'] = pares['P301A_15'].map(etiquetas)
    grupos = ['NOMBREDD', 'Fertilizantes', 'Plaguicidas']
    combinaciones = pd.MultiIndex.from_product(
        [sorted(unidades.NOMBREDD.unique()), etiquetas.values(), etiquetas.values()], names=grupos)
    conteos = pares.groupby(grupos).size().reindex(combinaciones, fill_value=0)
    tabla = conteos.rename('UA').reset_index()
    tabla['Pares válidos'] = tabla.groupby('NOMBREDD')['UA'].transform('sum')
    tabla['Porcentaje'] = 100 * tabla['UA'] / tabla['Pares válidos'].where(tabla['Pares válidos'] > 0)
    return tabla


def identificacion_periodo(base, respuestas):
    """Una UA por categoría de meses; P606_7 define la elegibilidad de P607."""
    campos = columnas_ua + ['NOMBREDD', 'categoria_duracion']
    unidades = base[campos].dropna().drop_duplicates()
    enlaces = unidades.merge(respuestas, on=columnas_ua, how='inner', validate='many_to_one')
    elegibles = enlaces.loc[enlaces['P606_7'].eq(0)]
    grupos = ['NOMBREDD', 'categoria_duracion']
    tabla = frecuencias(elegibles, 'P607', grupos).set_index(grupos)
    categorias = base['categoria_duracion'].cat.categories
    indice = pd.MultiIndex.from_product([sorted(base.NOMBREDD.unique()), categorias], names=grupos)
    tabla = tabla.reindex(indice)
    conteos = ['Sí', 'No', 'Faltantes', 'Inválidas', 'Válidas', 'Total']
    tabla[conteos] = tabla[conteos].fillna(0).astype(int)
    return tabla.reset_index()


def residuos_abono(base, respuestas):
    """Cada fila elegible es una UA vinculada a un grupo de cultivo."""
    enlaces = vincular(base, respuestas)
    elegibles = enlaces.loc[enlaces['P601_7'].eq(0)].copy()
    marcas = elegibles[[f'P601_{i}' for i in range(1, 7)]]
    bloque_valido = marcas.isin([0, 1]).all(axis=1) & marcas.eq(1).any(axis=1)
    elegibles['abono'] = elegibles['P601_4'].map({1: 1, 0: 2}).where(bloque_valido)
    tabla = frecuencias(elegibles, 'abono', ['NOMBREDD', 'cultivo'])
    return tabla.rename(columns={'Sí': 'Marcó abono', 'No': 'No marcó abono',
                                 'Sí (%)': 'Marcó abono (%)', 'No (%)': 'No marcó (%)',
                                 'Faltantes': 'Bloque no válido'})