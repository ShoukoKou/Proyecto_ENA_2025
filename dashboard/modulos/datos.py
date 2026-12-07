from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import pandas as pd
import numpy as np

from modulos.configuracion import (
    departamentos, lista_caniete, cultivos_seleccionados,
    columnas_ua, columnas_fecha, categorias, ruta_crudos
)
from modulos.cultivos import generalizar_cultivos


def validar_columnas(df, columnas):
    faltantes = [columna for columna in columnas if columna not in df.columns]

    if faltantes:
        raise ValueError("Columnas faltantes: " + ", ".join(faltantes))


def limpiar_geografia(df):
    df = df.copy()

    for columna in ["NOMBREDD", "NOMBREPV"]:
        df[columna] = (
            df[columna]
            .astype("string")
            .str.strip()
            .str.upper()
            .replace("", pd.NA)
        )

    df["NOMBREPV"] = df["NOMBREPV"].replace(lista_caniete)

    df = df[df["NOMBREDD"].isin(departamentos)].copy()

    return df


def preparar_cap200a(df):
    validar_columnas(
        df,
        ["NOMBREDD", "NOMBREPV", "P204_NOM", "P204_COD", "REGION"] + columnas_ua
    )

    df_03_CAP200A_limp = limpiar_geografia(df)
    df_03_CAP200A_limp = generalizar_cultivos(df_03_CAP200A_limp, "P204_NOM")

    return df_03_CAP200A_limp


def preparar_cap200ab(df):
    validar_columnas(
        df,
        ["NOMBREDD", "NOMBREPV", "P204_NOM"] + columnas_fecha
    )

    df_03_CAP200AB_limp = limpiar_geografia(df)

    df_03_CAP200AB_limp["cultivo"] = (
        df_03_CAP200AB_limp["P204_NOM"]
        .fillna("")
        .str.upper()
        .str.strip()
        .str.replace("Á", "A")
        .str.replace("É", "E")
        .str.replace("Í", "I")
        .str.replace("Ó", "O")
        .str.replace("Ú", "U")
    )

    for patron, cultivo in [
        ("FRIJOL|FREJOL", "FRIJOL"), ("MAIZ", "MAIZ"),
        ("HABA", "HABA"), ("CAFE", "CAFE"), ("LIMON", "LIMON")
    ]:
        df_03_CAP200AB_limp.loc[
            df_03_CAP200AB_limp["cultivo"].str.contains(patron, na=False),
            "cultivo"
        ] = cultivo

    df_03_CAP200AB_limp = df_03_CAP200AB_limp[
        df_03_CAP200AB_limp["cultivo"].isin(cultivos_seleccionados)
    ].copy()

    df_03_CAP200AB_limp = generalizar_cultivos(df_03_CAP200AB_limp, "cultivo")

    for columna in columnas_fecha:
        df_03_CAP200AB_limp[columna] = pd.to_numeric(
            df_03_CAP200AB_limp[columna],
            errors="coerce"
        )

    fechas_validas = (
        df_03_CAP200AB_limp[columnas_fecha].mod(1).eq(0).all(axis=1)
        & df_03_CAP200AB_limp["P206_INI_MES"].between(1, 12)
        & df_03_CAP200AB_limp["P207_FIN_MES"].between(1, 12)
        & df_03_CAP200AB_limp["P206_INI_ANIO"].between(1900, 2100)
        & df_03_CAP200AB_limp["P207_FIN_ANIO"].between(1900, 2100)
    )

    df_03_CAP200AB_limp["duracion_meses"] = (
        (df_03_CAP200AB_limp["P207_FIN_ANIO"] - df_03_CAP200AB_limp["P206_INI_ANIO"]) * 12
        + df_03_CAP200AB_limp["P207_FIN_MES"]
        - df_03_CAP200AB_limp["P206_INI_MES"]
        + 1
    )

    df_03_CAP200AB_limp.loc[
        ~fechas_validas | (df_03_CAP200AB_limp["duracion_meses"] < 1),
        "duracion_meses"
    ] = np.nan

    df_03_CAP200AB_limp["categoria_duracion"] = pd.cut(
        df_03_CAP200AB_limp["duracion_meses"],
        bins=[0, 3, 6, 9, 12, np.inf],
        labels=categorias
    )

    return df_03_CAP200AB_limp


@dataclass(frozen=True)
class FuenteDatos:
    ruta: Path
    preparar: Callable[[pd.DataFrame], pd.DataFrame]
    columna_original: str
    columna_general: str = "cultivo_general"
    limitar_distribucion: bool = False


# Identificadores internos: no se muestran en la interfaz.
fuentes = {
    "A": FuenteDatos(
        ruta=ruta_crudos / "03_CAP200A.parquet",
        preparar=preparar_cap200a,
        columna_original="P204_NOM",
        limitar_distribucion=True
    ),
    "AB": FuenteDatos(
        ruta=ruta_crudos / "03_CAP200AB.parquet",
        preparar=preparar_cap200ab,
        columna_original="cultivo"
    )
}


def cargar_fuente(clave):
    fuente = fuentes[clave]
    df = pd.read_parquet(fuente.ruta)

    return fuente.preparar(df)


def rutas_fuentes():
    return [fuente.ruta for fuente in fuentes.values()]


def cargar_fuentes():
    return {clave: cargar_fuente(clave) for clave in fuentes}


def cargar_datos(capitulo):
    # Compatibilidad con la versión anterior.
    clave = {"CAP200A": "A", "CAP200AB": "AB"}.get(capitulo, capitulo)
    return cargar_fuente(clave)


def filtrar_datos(df, departamento="Todos", provincia="Todas", columna=None, cultivo="Todos"):
    df = df.copy()

    if departamento != "Todos":
        df = df[df["NOMBREDD"] == departamento].copy()

    if provincia != "Todas":
        df = df[df["NOMBREPV"] == provincia].copy()

    if columna is not None and cultivo != "Todos":
        df = df[df[columna] == cultivo].copy()

    return df
