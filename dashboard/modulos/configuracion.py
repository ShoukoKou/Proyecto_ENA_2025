from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]
ruta_crudos = BASE_DIR / "data" / "raw"
ruta_procesados = BASE_DIR / "data" / "processed"

departamentos = ["LIMA", "ICA", "AREQUIPA", "JUNIN", "SAN MARTIN"]

columnas_ua = ["ANIO", "CCDD", "CCPP", "CCDI", "NSEGM", "ID_PROD", "UA"]
columnas_fecha = ["P206_INI_MES", "P206_INI_ANIO", "P207_FIN_MES", "P207_FIN_ANIO"]

lista_caniete = {
    "CAÃ‘ETE": "CANIETE",
    "CAÑETE": "CANIETE",
    "CAÑ\x91ETE": "CANIETE",
    "CANETE": "CANIETE"
}

cultivos_seleccionados = [
    "FRIJOL", "MAIZ", "HABA",
    "ARROZ CASCARA", "PALTO",
    "PAPA AMARGA", "PAPA AMARILLA", "PAPA BLANCA",
    "PAPA COLOR", "PAPA HUAYRO", "PAPA NATIVA",
    "CAMOTE", "MANGO", "MANDARINA", "CACAO",
    "TRIGO", "CAFE", "LIMON", "NARANJO",
    "YUCA", "PLATANO", "MANZANO"
]

categorias = ["Muy corto", "Corto", "Mediano", "Largo", "Muy largo"]
