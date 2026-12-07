from modulos.indicadores import analisis_graficos


espacios_graficos = [
    ('izq1', 'Cultivos más registrados'),
    ('izq2', 'Cultivos por región natural'),
    ('der1', 'Duración promedio por cultivo'),
    ('der2', 'Categorías de duración de cosecha')
]

tipos_complejos = {'departamentos', 'region', 'participacion_departamento', 'meses', 'relacion'}


def distribuir_graficos(selecciones):
    filas = []
    simples = []

    for clave, predeterminado in espacios_graficos:
        seleccionado = selecciones.get(clave, predeterminado)
        tipo = analisis_graficos.get(seleccionado, analisis_graficos[predeterminado])[1]
        espacio = (clave, predeterminado)

        if tipo in tipos_complejos:
            if simples:
                filas.append(simples)
                simples = []
            filas.append([espacio])
        else:
            simples.append(espacio)
            if len(simples) == 2:
                filas.append(simples)
                simples = []

    if simples:
        filas.append(simples)

    return filas
