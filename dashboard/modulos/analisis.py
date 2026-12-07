import pandas as pd

from modulos.configuracion import columnas_ua, categorias


from modulos.datos import fuentes
from modulos.indicadores import indicadores, analisis_graficos


def columna_cultivo(capitulo, generalizada):
    fuente = fuentes[capitulo]
    return fuente.columna_general if generalizada else fuente.columna_original


def filtrar_ambito(df, departamento='Todos', provincia='Todas'):
    if departamento != 'Todos':
        df = df[df['NOMBREDD'] == departamento]
    if provincia != 'Todas':
        df = df[df['NOMBREPV'] == provincia]
    return df.copy()


def tabla_mapa(df, columna, indicador, nivel, cultivo='Todos'):
    claves = ['NOMBREDD'] if nivel == 'departamento' else ['NOMBREDD', 'NOMBREPV']
    df = df.dropna(subset=claves).copy()
    universo = df.copy() if cultivo != 'Todos' and indicador in ['ua', 'registros'] else None
    if cultivo != 'Todos' and indicador in ['ua', 'registros', 'duracion']:
        df = df[df[columna] == cultivo].copy()

    if indicador == 'diversidad':
        tabla = df.dropna(subset=[columna]).groupby(claves)[columna].nunique().reset_index(name='valor')
    elif indicador == 'ua':
        tabla = (
            df.dropna(subset=columnas_ua)
            .drop_duplicates(subset=columnas_ua)
            .groupby(claves).size().reset_index(name='valor')
        )
    elif indicador == 'registros':
        tabla = df.groupby(claves).size().reset_index(name='valor')
    elif indicador in ['principal', 'concentracion']:
        tabla = (
            df.groupby(claves + [columna]).size().reset_index(name='cantidad')
            .sort_values(['cantidad', columna], ascending=[False, True])
            .drop_duplicates(subset=claves)
            .rename(columns={columna: 'Cultivo principal'})
        )
        totales = df.groupby(claves).size().reset_index(name='Total registros')
        tabla = tabla.merge(totales, on=claves, how='left')
        tabla['valor'] = tabla['cantidad']
        if indicador == 'concentracion':
            tabla['valor'] = tabla['cantidad'] / tabla['Total registros'] * 100
    elif indicador == 'duracion':
        tabla = (
            df.dropna(subset=['duracion_meses']).groupby(claves)['duracion_meses']
            .agg(valor='mean', intervalos_validos='count').reset_index()
        )
    elif indicador == 'participacion':
        tabla = df.groupby(claves).size().reset_index(name='Total registros')
        cantidad = df[df[columna] == cultivo].groupby(claves).size().reset_index(name='Registros del cultivo')
        tabla = tabla.merge(cantidad, on=claves, how='left')
        tabla['Registros del cultivo'] = tabla['Registros del cultivo'].fillna(0).astype(int)
        tabla['valor'] = tabla['Registros del cultivo'] / tabla['Total registros'] * 100
    else:
        raise ValueError('Indicador no reconocido')
    if universo is not None:
        if indicador == 'ua':
            universo = universo.dropna(subset=columnas_ua)
        cobertura = universo[claves].drop_duplicates()
        tabla = cobertura.merge(tabla, on=claves, how='left')
        tabla['valor'] = tabla['valor'].fillna(0).astype(int)
    return tabla


def tabla_grafico(df, capitulo, tipo, columna, top=10):
    if tipo == 'frecuencia':
        tabla = df.groupby(columna).size().reset_index(name='Registros').rename(columns={columna: 'Cultivo'})
        tabla['Participación (%)'] = tabla['Registros'] / tabla['Registros'].sum() * 100
        return tabla.sort_values(['Registros', 'Cultivo'], ascending=[False, True]).head(top)
    if tipo == 'diversidad_departamento':
        codigo = 'P204_COD' if columna == 'P204_NOM' else columna
        return df.groupby('NOMBREDD')[codigo].nunique().reset_index(name='Cultivos distintos').rename(columns={'NOMBREDD': 'Departamento'})
    if tipo == 'varios':
        codigo = 'P204_COD' if columna == 'P204_NOM' else columna
        tabla = df.dropna(subset=columnas_ua).groupby(columnas_ua + ['NOMBREDD'])[codigo].nunique().reset_index(name='Cultivos')
        tabla['varios'] = tabla['Cultivos'] > 1
        tabla = tabla.groupby('NOMBREDD')['varios'].agg(Porcentaje='mean', UA='size').reset_index()
        tabla['Porcentaje'] *= 100
        return tabla.rename(columns={'NOMBREDD': 'Departamento'})
    if tipo in ['departamentos', 'region', 'participacion_departamento']:
        df = df.copy()
        eje = 'NOMBREDD'
        nombre = 'Departamento'
        if tipo == 'region':
            eje = 'REGION'
            nombre = 'Región'
            df[eje] = df[eje].replace({1:'Costa', '1':'Costa', 2:'Sierra', '2':'Sierra', 3:'Selva', '3':'Selva'})
            df = df[df[eje].isin(['Costa', 'Sierra', 'Selva'])]
        tabla = df.groupby([eje, columna]).size().reset_index(name='Registros')
        totales = df.groupby(eje).size().reset_index(name='Total')
        tabla = tabla.merge(totales, on=eje, how='left')
        tabla['Participación (%)'] = tabla['Registros'] / tabla['Total'] * 100
        if fuentes[capitulo].limitar_distribucion:
            tabla = tabla[tabla[columna].isin(df[columna].value_counts().head(top).index)]
        return tabla.rename(columns={eje: nombre, columna: 'Cultivo'})
    if tipo == 'relacion':
        codigo = 'P204_COD' if columna == 'P204_NOM' else columna
        return df.groupby(['NOMBREDD', 'NOMBREPV']).agg(Registros=(codigo, 'size'), Diversidad=(codigo, 'nunique')).reset_index().rename(columns={'NOMBREDD':'Departamento', 'NOMBREPV':'Provincia'})
    df = df.dropna(subset=['duracion_meses']).copy()
    if tipo == 'categorias':
        tabla = df['categoria_duracion'].value_counts(sort=False).reindex(categorias, fill_value=0).rename_axis('Categoría').reset_index(name='Registros')
        tabla['Participación (%)'] = tabla['Registros'] / len(df) * 100 if len(df) else float('nan')
        return tabla if len(df) else tabla.iloc[:0]
    if tipo == 'meses':
        return df.groupby([columna, 'P206_INI_MES']).size().reset_index(name='Registros').rename(columns={columna:'Cultivo', 'P206_INI_MES':'Mes'})
    if tipo == 'variacion':
        df['diferencia'] = (df['duracion_meses'] - df.groupby(columna)['duracion_meses'].transform('mean')).abs()
        return df.groupby(columna).agg(Registros=('duracion_meses','count'), Promedio=('duracion_meses','mean'), Variación=('diferencia','mean')).reset_index().rename(columns={columna:'Cultivo'}).sort_values('Variación', ascending=False)
    eje = 'NOMBREDD' if tipo == 'duracion_departamento' else columna
    nombre = 'Departamento' if tipo == 'duracion_departamento' else 'Cultivo'
    return df.groupby(eje)['duracion_meses'].agg(Promedio='mean', Mediana='median', Mínimo='min', Máximo='max', Registros='count').reset_index().rename(columns={eje:nombre}).sort_values('Promedio', ascending=False)
