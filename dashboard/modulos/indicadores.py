"""Catálogo ampliable de indicadores y gráficos del dashboard.

Cada entrada conserva la fuente interna y el tipo de cálculo. Las claves
son nombres visibles y no deben incluir identificadores de archivos.
"""

from modulos.datos import fuentes


indicadores = {
    'Diversidad de cultivos': ('A', 'diversidad', 'Cultivos distintos', 'Greens'),
    'Unidades agropecuarias': ('A', 'ua', 'UA identificadas', 'Blues'),
    'Cultivo más frecuente': ('A', 'principal', 'Registros del cultivo principal', 'Cividis'),
    'Concentración del cultivo principal': ('A', 'concentracion', '% de registros', 'YlGn'),
    'Registros agrícolas': ('A', 'registros', 'Registros', 'Teal'),
    'Diversidad de cultivos seleccionados': ('AB', 'diversidad', 'Cultivos distintos', 'Greens'),
    'Duración promedio de cosecha': ('AB', 'duracion', 'Meses', 'Purples'),
    'Participación de un cultivo seleccionado': ('AB', 'participacion', '% de registros', 'YlOrBr'),
}

analisis_graficos = {
    'Cultivos más registrados': ('A', 'frecuencia'),
    'Diversidad por departamento': ('A', 'diversidad_departamento'),
    'UA con más de un cultivo': ('A', 'varios'),
    'Cultivos por departamento': ('A', 'departamentos'),
    'Cultivos por región natural': ('A', 'region'),
    'Registros y diversidad por provincia': ('A', 'relacion'),
    'Cultivos seleccionados más registrados': ('AB', 'frecuencia'),
    'Cultivos seleccionados por departamento': ('AB', 'departamentos'),
    'Categorías de duración de cosecha': ('AB', 'categorias'),
    'Duración promedio por cultivo': ('AB', 'promedio'),
    'Duración por departamento': ('AB', 'duracion_departamento'),
    'Meses de inicio de cosecha': ('AB', 'meses'),
    'Variación de duración de cosecha': ('AB', 'variacion'),
    'Participación de cultivos seleccionados por departamento': ('AB', 'participacion_departamento'),
}


categorias_analisis = {
    "diversidad": "Diversidad agrícola",
    "diversidad_departamento": "Diversidad agrícola",
    "varios": "Diversidad agrícola",
    "ua": "Distribución geográfica",
    "departamentos": "Distribución geográfica",
    "region": "Distribución geográfica",
    "principal": "Frecuencia y concentración",
    "concentracion": "Frecuencia y concentración",
    "registros": "Frecuencia y concentración",
    "frecuencia": "Frecuencia y concentración",
    "participacion": "Frecuencia y concentración",
    "participacion_departamento": "Frecuencia y concentración",
    "duracion": "Temporalidad agrícola",
    "categorias": "Temporalidad agrícola",
    "promedio": "Temporalidad agrícola",
    "duracion_departamento": "Temporalidad agrícola",
    "meses": "Temporalidad agrícola",
    "variacion": "Temporalidad agrícola",
    "relacion": "Relaciones estadísticas"
}


def etiqueta_analisis(nombre, catalogo):
    tipo = catalogo[nombre][1]
    categoria = categorias_analisis.get(tipo, "Otros análisis")
    return f"{categoria} · {nombre}"


def opciones_analisis(catalogo):
    return sorted(catalogo, key=lambda nombre: etiqueta_analisis(nombre, catalogo))


def validar_catalogos():
    for catalogo in [indicadores, analisis_graficos]:
        for nombre, definicion in catalogo.items():
            if definicion[0] not in fuentes:
                raise ValueError(f"Fuente no registrada para: {nombre}")
