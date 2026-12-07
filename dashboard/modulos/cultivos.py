import pandas as pd


familias_cultivos = {
    'PAPA': ['PAPA'],
    'MAIZ': ['MAIZ'],
    'FRIJOL': ['FRIJOL', 'FREJOL'],
    'HABA': ['HABA', 'HABAS'],
    'CAFE': ['CAFE'],
    'LIMON': ['LIMON'],
    'ARROZ': ['ARROZ'],
    'PALTO': ['PALTO', 'PALTA'],
    'CAMOTE': ['CAMOTE'],
    'MANGO': ['MANGO'],
    'MANDARINA': ['MANDARINA'],
    'CACAO': ['CACAO'],
    'TRIGO': ['TRIGO'],
    'NARANJO': ['NARANJO', 'NARANJA'],
    'YUCA': ['YUCA'],
    'PLATANO': ['PLATANO'],
    'MANZANO': ['MANZANO', 'MANZANA'],
    'CEBOLLA': ['CEBOLLA'],
    'AJO': ['AJO'],
    'TOMATE': ['TOMATE'],
    'ZANAHORIA': ['ZANAHORIA'],
    'LECHUGA': ['LECHUGA'],
    'QUINUA': ['QUINUA', 'QUINOA'],
    'CEBADA': ['CEBADA'],
    'AVENA': ['AVENA'],
    'ARVEJA': ['ARVEJA', 'ARVEJAS'],
    'LENTEJA': ['LENTEJA'],
    'GARBANZO': ['GARBANZO'],
    'PALLAR': ['PALLAR'],
    'ALGODON': ['ALGODON'],
    'CAÑA DE AZUCAR': ['CAÑA DE AZUCAR'],
    'UVA': ['UVA', 'VID'],
    'OLIVO': ['OLIVO', 'ACEITUNA'],
    'PAPAYA': ['PAPAYA'],
    'PIÑA': ['PIÑA'],
    'MARACUYA': ['MARACUYA'],
    'FRESA': ['FRESA'],
    'SANDIA': ['SANDIA'],
    'MELON': ['MELON'],
    'ZAPALLO': ['ZAPALLO'],
    'AJI': ['AJI'],
    'PEPINO': ['PEPINO'],
    'BETARRAGA': ['BETARRAGA'],
    'COL': ['COL'],
    'REPOLLO': ['REPOLLO'],
    'ALFALFA': ['ALFALFA'],
    'RYE GRASS': ['RYE GRASS', 'RAIGRAS', 'RAIGRASS'],
    'TREBOL': ['TREBOL'],
    'PASTO ELEFANTE': ['PASTO ELEFANTE'],
    'PASTO KIKUYO': ['PASTO KIKUYO'],
    'PASTO BRAQUIARIA': ['PASTO BRAQUIARIA'],
    'PASTO BRIZANTA': ['PASTO BRIZANTA'],
    'PASTO DACTYLIS': ['PASTO DACTYLIS'],
    'PASTO KING GRASS': ['PASTO KING GRASS'],
    'PASTO CASTILLA': ['PASTO CASTILLA'],
    'SORGO': ['SORGO'],
    'TUNA': ['TUNA'],
    'HIGO': ['HIGO', 'HIGUERA'],
    'PERAL': ['PERAL', 'PERA'],
    'DURAZNO': ['DURAZNO', 'MELOCOTON'],
    'COCO': ['COCO'],
    'LUCUMA': ['LUCUMA'],
    'CHIRIMOYA': ['CHIRIMOYA'],
    'GUANABANA': ['GUANABANA'],
    'GRANADILLA': ['GRANADILLA'],
    'OCA': ['OCA'],
    'OLLUCO': ['OLLUCO'],
    'MASHUA': ['MASHUA'],
    'KIWICHA': ['KIWICHA'],
    'MANI': ['MANI'],
    'GIRASOL': ['GIRASOL'],
    'SOYA': ['SOYA', 'SOJA'],
}

equivalencias_manuales = {
    'PAPA DEL AIRE': 'PAPA DEL AIRE',
    'PAPA LISA': 'PAPA LISA',
    'CEBOLLA CHINA': 'CEBOLLA CHINA',
    'PEPINO DULCE': 'PEPINO DULCE',
    'TOMATE DE ARBOL': 'TOMATE DE ARBOL',
    'COL CHINA': 'COL CHINA',
    'COL DE BRUSELAS': 'COL DE BRUSELAS',
    'AJI PAPRIKA': 'AJI PAPRIKA',
    'CAFE DE MONTE': 'CAFE DE MONTE',
    'LIMON DULCE': 'LIMON DULCE',
    'FRIJOL DE PALO': 'FRIJOL DE PALO',
}

def generalizar_cultivos(df, columna):
    df = df.copy()

    df["cultivo_normalizado"] = (
        df[columna]
        .astype("string")
        .str.strip()
        .str.upper()
        .str.replace("Ã‘", "Ñ", regex=False)
        .str.replace("Ñ", "__ENIE__", regex=False)
        .str.normalize("NFKD")
        .str.encode("ascii", errors="ignore")
        .str.decode("ascii")
        .str.replace("__ENIE__", "Ñ", regex=False)
        .str.replace(r"\s+", " ", regex=True)
        .replace("", pd.NA)
    )

    df["cultivo_general"] = df["cultivo_normalizado"].copy()

    for cultivo_general, nombres in familias_cultivos.items():
        for nombre in nombres:
            coincide = (
                df["cultivo_normalizado"].eq(nombre)
                | df["cultivo_normalizado"].str.startswith(nombre + " ")
            ).fillna(False)

            df.loc[coincide, "cultivo_general"] = cultivo_general

    for nombre, cultivo_general in equivalencias_manuales.items():
        coincide = df["cultivo_normalizado"].eq(nombre).fillna(False)
        df.loc[coincide, "cultivo_general"] = cultivo_general

    return df
